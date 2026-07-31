"""
Chat WebApp Endpoints - Interfaz de chat para clientes sin Telegram
Responsabilidades:
- Renderizar interfaz de chat para cada negocio
- Procesar mensajes del usuario
- Integrar con pipeline RAG existente
- Gestionar sesiones de chat vía Redis
"""

from fastapi import APIRouter, Request, HTTPException, Depends, status
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from datetime import datetime
from zoneinfo import ZoneInfo
import logging
import asyncio
import json
import time
import os
import secrets

from app.database import get_database
from app.models import Business
from app.schemas.chat import (
    ChatMessageRequest, 
    ChatMessageResponse, 
    ChatHistoryResponse,
    ChatMessage,
    MessageRole
)
from app.services.conversation_context_service import conversation_context_service
from app.services.intent_analyzer import intent_analyzer
from app.services.retrieval_strategy import get_retrieval_config
from app.services.rag_service import rag_service
from app.services.unified_conversation_with_tools import unified_conversation_with_tools

_logger = logging.getLogger(__name__)

# Zona horaria de La Habana, Cuba (UTC-5/UTC-4 con horario de verano)
HAVANA_TZ = ZoneInfo("America/Havana")

router = APIRouter()

# Configurar templates
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(os.path.dirname(CURRENT_DIR))
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")

templates = Jinja2Templates(directory=TEMPLATES_DIR)


# ==================== RATE LIMITING ====================
# Diccionario simple para rate limiting: {session_id: [timestamps]}
rate_limit_storage = {}
MAX_MESSAGES_PER_MINUTE = 10


def check_rate_limit(session_id: str) -> bool:
    """
    Verifica si el usuario ha excedido el límite de mensajes por minuto
    Returns: True si está dentro del límite, False si lo excedió
    """
    current_time = time.time()
    
    if session_id not in rate_limit_storage:
        rate_limit_storage[session_id] = []
    
    # Limpiar timestamps antiguos (más de 60 segundos)
    rate_limit_storage[session_id] = [
        ts for ts in rate_limit_storage[session_id]
        if current_time - ts < 60
    ]
    
    # Verificar límite
    if len(rate_limit_storage[session_id]) >= MAX_MESSAGES_PER_MINUTE:
        return False
    
    # Agregar timestamp actual
    rate_limit_storage[session_id].append(current_time)
    return True


def markdown_to_plain_text(text: str) -> str:
    """Convierte markdown a texto plano para chat web"""
    import re

    # Mantener formato básico pero quitar sintaxis markdown
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE) # Encabezados: ### Texto → Texto
    text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)  # Negrita
    text = re.sub(r'\*(.*?)\*', r'\1', text)      # Cursiva
    text = re.sub(r'`(.*?)`', r'\1', text)        # Código
    text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)  # Links
    return text


# Textos de feedback mostrados al usuario durante la ejección de tools
TOOL_STATUS_MESSAGES = {
    "check_availability":   "Ya te digo...",
    "get_available_slots":  "Reviso los horarios y te digo...",
    "create_appointment":   "Ya te agendo...",
    "search_products":      "Ya te digo...",
    "create_order":         "Te creo el pedido...",
}


async def _prepare_chat_context(message_data: ChatMessageRequest, db: Session) -> dict:
    """
    Valida la solicitud y recupera el contexto de Redis.
    El intent analysis y RAG retrieval se ejecutan dentro del generador SSE
    para poder emitir eventos de progreso durante esas fases.
    Lanza HTTPException en errores de validación.
    """
    if not check_rate_limit(message_data.session_id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demasiados mensajes. Por favor espera un momento."
        )

    business = db.query(Business).filter(
        Business.id == message_data.business_id
    ).first()

    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Negocio con ID {message_data.business_id} no encontrado"
        )

    if not business.chatbot_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El chatbot no está habilitado para este negocio"
        )

    chat_id = f"webapp_{message_data.session_id}_{message_data.business_id}"
    full_context = conversation_context_service.get_context(chat_id, -1)

    _logger.info(
        f"[WebChat/SSE] Mensaje recibido de sesión {message_data.session_id[:10]}... "
        f"para negocio '{business.name}' (historial: {len(full_context)} mensajes)"
    )

    full_context.append({
        "role": "user",
        "content": message_data.message,
        "timestamp": time.time()
    })

    MAX_MESSAGES_FOR_LLM = 15
    llm_context = full_context[-MAX_MESSAGES_FOR_LLM:] if len(full_context) > MAX_MESSAGES_FOR_LLM else full_context

    user_message = message_data.message
    if len(llm_context) > 1:
        conversation_context = f"Conversación continua del chat web.\n\nHistorial reciente (últimos {len(llm_context)-1} mensajes):\n"
        for msg in llm_context[:-1]:
            role = "Cliente" if msg["role"] == "user" else "Asistente"
            conversation_context += f"{role}: {msg['content']}\n"
        conversation_context += f"\nNueva consulta del cliente: {user_message}"
    else:
        conversation_context = f"Nueva conversación del chat web.\nPrimera consulta: {user_message}"

    return {
        "business": business,
        "chat_id": chat_id,
        "full_context": full_context,
        "llm_context": llm_context,
        "conversation_context": conversation_context,
        "user_message": user_message,
    }


async def _stream_event_generator(
    message_data: ChatMessageRequest,
    ctx: dict,
    db: Session
):
    """
    Generador SSE para /api/v1/chat/stream.
    Emite: status (intent, RAG, tools), message (burbujas del bot), done, error.
    """
    # ── Manual mode check (human takeover) ───────────────────────────
    if conversation_context_service.is_manual_mode(ctx["chat_id"]):
        # Save user message to context without AI response
        conversation_context_service.save_context(ctx["chat_id"], ctx["full_context"], max_messages=-1)
        _logger.info(f"[WebChat/SSE] Modo manual activo para {ctx['chat_id']}, bot pausado")
        yield f"event: done\ndata: {json.dumps({'manual_mode': True})}\n\n"
        return
    # ── Intent analysis ──────────────────────────────────────────────
    yield f"event: status\ndata: {json.dumps({'text': 'Mmm...'})}\n\n"

    intent_analysis = await intent_analyzer.analyze_light(
        user_message=ctx["user_message"],
        conversation_context=ctx["llm_context"][-3:] if len(ctx["llm_context"]) > 1 else []
    )
    _logger.info(f"[WebChat/SSE] Intención detectada: {intent_analysis.intention}")

    # ── RAG retrieval ────────────────────────────────────────────────
    retrieval_config = get_retrieval_config(intent_analysis.intention)
    retrieved_documents = []
    if not retrieval_config.skip_retrieval:
        yield f"event: status\ndata: {json.dumps({'text': 'Déjame ver...'})}\n\n"
        retrieved_documents = await rag_service.retrieve_from_vector_db(
            query=intent_analysis.expanded_query,
            business_id=message_data.business_id,
            k=retrieval_config.k,
            doc_types=retrieval_config.doc_types,
            metadata_filters=retrieval_config.metadata_filters,
            k_distribution=retrieval_config.k_distribution
        )
        _logger.info(f"[WebChat/SSE] Documentos recuperados: {len(retrieved_documents)}")

    # ── Pipeline (tools loop) ─────────────────────────────────────────
    queue: asyncio.Queue = asyncio.Queue()

    async def status_callback(event_key: str):
        await queue.put(("status", event_key))

    async def run_pipeline():
        try:
            result = await unified_conversation_with_tools.process_message_with_tools(
                user_message=ctx["user_message"],
                conversation_context=ctx["conversation_context"],
                business_id=message_data.business_id,
                chat_id=ctx["chat_id"],
                db=db,
                retrieved_documents=retrieved_documents,
                intent_analysis=intent_analysis,
                status_callback=status_callback
            )
            await queue.put(("result", result))
        except Exception as e:
            _logger.error(f"[WebChat/SSE] Error en pipeline: {e}", exc_info=True)
            await queue.put(("error", str(e)))

    asyncio.create_task(run_pipeline())

    while True:
        kind, data = await queue.get()

        if kind == "status":
            tool_name = data.replace("tool:", "")
            text = TOOL_STATUS_MESSAGES.get(tool_name, "Procesando...")
            yield f"event: status\ndata: {json.dumps({'text': text})}\n\n"

        elif kind == "result":
            messages_to_send = data.get("messages", [])
            if not messages_to_send:
                messages_to_send = [{"content": "Disculpa, no pude procesar tu consulta. ¿Podrías reformularla?"}]

            for msg in messages_to_send:
                if isinstance(msg, dict) and msg.get("content"):
                    msg["content"] = markdown_to_plain_text(msg["content"])
                    _logger.info(f"[WebChat/SSE] [Assistant] Mensaje: {msg['content']}")

            message_contents = [
                f"{msg['content']}[COPY:{msg['copyable_value']}]"
                if msg.get("type") == "copyable" and msg.get("copyable_value")
                else msg.get("content", "")
                for msg in messages_to_send
                if isinstance(msg, dict) and msg.get("content")
            ]
            combined = (
                "\n\n---MSG-BREAK---\n\n".join(message_contents)
                if len(message_contents) > 1
                else (message_contents[0] if message_contents else "")
            )
            plain_response = markdown_to_plain_text(combined)

            assistant_timestamp = time.time()
            ctx["full_context"].append({
                "role": "assistant",
                "content": plain_response,
                "timestamp": assistant_timestamp
            })
            conversation_context_service.save_context(ctx["chat_id"], ctx["full_context"], max_messages=-1)

            _logger.info(
                f"[WebChat/SSE] Respuesta enviada a sesión {message_data.session_id[:10]}... "
                f"({len(plain_response)} caracteres)"
            )

            for msg in messages_to_send:
                delay = msg.get("delay_seconds", 0)
                if delay and delay > 0:
                    await asyncio.sleep(delay)
                yield f"event: message\ndata: {json.dumps(msg, default=str)}\n\n"

            message_id = f"msg_{int(time.time() * 1000)}_{secrets.token_hex(4)}"
            havana_time = datetime.fromtimestamp(assistant_timestamp, tz=HAVANA_TZ)
            yield f"event: done\ndata: {json.dumps({'message_id': message_id, 'timestamp': havana_time.isoformat()})}\n\n"
            break

        elif kind == "error":
            yield f"event: error\ndata: {json.dumps({'detail': 'Error al procesar tu mensaje. Por favor intenta de nuevo.'})}\n\n"
            break


# ==================== ENDPOINTS ====================

@router.get("/chat/{business_slug}", response_class=HTMLResponse)
async def render_chat_interface(
    business_slug: str,
    request: Request,
    preload: str = "",
    db: Session = Depends(get_database)
):
    """
    Renderiza la interfaz de chat para un negocio específico.
    URL: /chat/{business_slug} (ej: /chat/salonodalis)
    
    Esta es la página principal que los usuarios abren desde Instagram/Facebook.
    """
    try:
        # Verificar que el negocio existe por slug
        business = db.query(Business).filter(
            Business.slug == business_slug
        ).first()
        
        if not business:
            _logger.warning(f"[WebChat] Intento de acceso a negocio inexistente: {business_slug}")
            return templates.TemplateResponse(
                "error.html",
                {
                    "request": request,
                    "error_title": "Negocio no encontrado",
                    "error_message": f"El negocio '{business_slug}' no existe o no está disponible."
                },
                status_code=404
            )
        
        # Verificar que el chatbot está habilitado
        if not business.chatbot_enabled:
            return templates.TemplateResponse(
                "error.html",
                {
                    "request": request,
                    "error_title": "Chat no disponible",
                    "error_message": f"El chat de {business.name} no está disponible en este momento."
                },
                status_code=403
            )
        
        # Preparar datos para el template
        context = {
            "request": request,
            "business": business,
            "business_id": business.id,
            "business_slug": business.slug,
            "business_name": business.name,
            "business_description": business.description or "",
            "welcome_message": business.welcome_message or "¡Hola! ¿En qué puedo ayudarte?",
            "business_type": business.business_type.value if business.business_type else "service",
            "preload_message": preload,
        }
        
        _logger.info(f"[WebChat] Renderizando interfaz para negocio '{business.name}' (slug: {business.slug}, ID: {business.id})")
        
        return templates.TemplateResponse(
            "chat/chat_wrapper.html",
            context
        )
        
    except Exception as e:
        _logger.error(f"[WebChat] Error renderizando chat para business {business_slug}: {e}", exc_info=True)
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error_title": "Error al cargar el chat",
                "error_message": "Ocurrió un error al intentar cargar el chat. Por favor intenta de nuevo más tarde."
            },
            status_code=500
        )


@router.post("/api/v1/chat/send", response_model=ChatMessageResponse)
async def send_chat_message(
    message_data: ChatMessageRequest,
    db: Session = Depends(get_database)
):
    """
    Procesa un mensaje del usuario y retorna la respuesta del chatbot.
    
    Este endpoint integra con el mismo pipeline RAG que usa Telegram:
    1. Obtener contexto de Redis
    2. Análisis de intención
    3. Retrieval RAG
    4. Procesamiento con OpenAI Tools
    5. Guardar contexto actualizado
    """
    try:
        # ═══════════════════════════════════════════════════════════════
        # PASO 1: VALIDACIONES
        # ═══════════════════════════════════════════════════════════════
        
        # Verificar rate limit
        if not check_rate_limit(message_data.session_id):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Demasiados mensajes. Por favor espera un momento."
            )
        
        # Verificar que el negocio existe
        business = db.query(Business).filter(
            Business.id == message_data.business_id
        ).first()
        
        if not business:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Negocio con ID {message_data.business_id} no encontrado"
            )
        
        if not business.chatbot_enabled:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="El chatbot no está habilitado para este negocio"
            )
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 2: RECUPERAR CONTEXTO DE REDIS
        # ═══════════════════════════════════════════════════════════════
        
        # Usar prefijo "webapp_" para diferenciar de sesiones de Telegram
        chat_id = f"webapp_{message_data.session_id}_{message_data.business_id}"
        
        # Recuperar TODO el historial de Redis (sin límite)
        full_context = conversation_context_service.get_context(chat_id, -1)
        
        _logger.info(
            f"[WebChat] Mensaje recibido de sesión {message_data.session_id[:10]}... "
            f"para negocio '{business.name}' (historial completo: {len(full_context)} mensajes)"
        )
        
        # Agregar mensaje del usuario al historial completo
        current_timestamp = time.time()
        full_context.append({
            "role": "user",
            "content": message_data.message,
            "timestamp": current_timestamp
        })
        
        # Para el LLM: usar solo últimos 15 mensajes (balance entre contexto y eficiencia)
        MAX_MESSAGES_FOR_LLM = 15
        llm_context = full_context[-MAX_MESSAGES_FOR_LLM:] if len(full_context) > MAX_MESSAGES_FOR_LLM else full_context
        
        # Formatear contexto limitado para el modelo
        user_message = message_data.message
        
        if len(llm_context) > 1:
            conversation_context = f"Conversación continua del chat web.\n\nHistorial reciente (últimos {len(llm_context)-1} mensajes):\n"
            for msg in llm_context[:-1]:
                role = "Cliente" if msg["role"] == "user" else "Asistente"
                conversation_context += f"{role}: {msg['content']}\n"
            conversation_context += f"\nNueva consulta del cliente: {user_message}"
        else:
            conversation_context = f"Nueva conversación del chat web.\nPrimera consulta: {user_message}"
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 3: ANÁLISIS DE INTENCIÓN
        # ═══════════════════════════════════════════════════════════════
        
        intent_analysis = await intent_analyzer.analyze_light(
            user_message=user_message,
            conversation_context=llm_context[-3:] if len(llm_context) > 1 else []
        )
        
        _logger.info(f"[WebChat] Intención detectada: {intent_analysis.intention}")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 4: RECUPERACIÓN RAG
        # ═══════════════════════════════════════════════════════════════
        
        retrieval_config = get_retrieval_config(intent_analysis.intention)
        
        retrieved_documents = []
        if not retrieval_config.skip_retrieval:
            retrieved_documents = await rag_service.retrieve_from_vector_db(
                query=intent_analysis.expanded_query,
                business_id=message_data.business_id,
                k=retrieval_config.k,
                doc_types=retrieval_config.doc_types,
                metadata_filters=retrieval_config.metadata_filters,
                k_distribution=retrieval_config.k_distribution
            )
            _logger.info(f"[WebChat] Documentos recuperados: {len(retrieved_documents)}")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 5: PROCESAMIENTO CON OPENAI TOOLS
        # ═══════════════════════════════════════════════════════════════
        
        unified_response_data = await unified_conversation_with_tools.process_message_with_tools(
            user_message=user_message,
            conversation_context=conversation_context,
            business_id=message_data.business_id,
            chat_id=chat_id,
            db=db,
            retrieved_documents=retrieved_documents,
            intent_analysis=intent_analysis
        )
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 6: EXTRAER Y FORMATEAR RESPUESTA
        # ═══════════════════════════════════════════════════════════════
        
        messages_to_send = unified_response_data.get("messages", [])
        _logger.debug(f"[WebChat] Mensajes generados por el modelo: {len(messages_to_send)}")

        if not messages_to_send:
            _logger.warning("[WebChat] No hay mensajes en la respuesta del modelo")
            messages_to_send = [{
                "content": "Disculpa, no pude procesar tu consulta. ¿Podrías reformularla?"
            }]
        
        # Combinar mensajes múltiples con separador visual
        # Aplicar markdown stripping a cada mensaje (el frontend usa msg.content directamente)
        for msg in messages_to_send:
            if isinstance(msg, dict) and msg.get("content"):
                msg["content"] = markdown_to_plain_text(msg["content"])
                _logger.info(f"[WebChat] [Assistant] Mensaje procesado: {msg['content']}")

        message_contents = [
            # Para mensajes copiables, embeber el valor con marcador para persistencia en historial
            f"{msg['content']}[COPY:{msg['copyable_value']}]" if msg.get("type") == "copyable" and msg.get("copyable_value") else msg.get("content", "")
            for msg in messages_to_send
            if isinstance(msg, dict) and msg.get("content")
        ]
        
        # Si hay múltiples mensajes, usar separador técnico (el frontend los dividirá)
        if len(message_contents) > 1:
            combined_response = "\n\n---MSG-BREAK---\n\n".join(message_contents)
            _logger.info(f"[WebChat] Combinando {len(message_contents)} mensajes con separador ---MSG-BREAK---")
        else:
            combined_response = "\n\n".join(message_contents) if message_contents else \
                "Hola, soy tu asistente virtual. ¿En qué puedo ayudarte?"
        
        # Convertir markdown a texto plano
        plain_response = markdown_to_plain_text(combined_response)
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 7: GUARDAR RESPUESTA EN CONTEXTO
        # ═══════════════════════════════════════════════════════════════
        
        # Guardar respuesta del asistente en el historial completo
        assistant_timestamp = time.time()
        full_context.append({
            "role": "assistant",
            "content": plain_response,
            "timestamp": assistant_timestamp
        })
        
        # Guardar TODO el historial sin límite (para UI completa)
        conversation_context_service.save_context(chat_id, full_context, max_messages=-1)
        
        _logger.debug(
            f"[WebChat] Historial guardado: {len(full_context)} mensajes totales "
            f"(LLM procesó últimos {len(llm_context)} mensajes)"
        )
        
        _logger.info(
            f"[WebChat] Respuesta enviada a sesión {message_data.session_id[:10]}... "
            f"({len(plain_response)} caracteres)"
        )
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 8: RETORNAR RESPUESTA
        # ═══════════════════════════════════════════════════════════════
        
        # Generar message_id único
        message_id = f"msg_{int(time.time() * 1000)}_{secrets.token_hex(4)}"
        
        # Retornar timestamp en zona horaria de Cuba
        havana_time = datetime.fromtimestamp(assistant_timestamp, tz=HAVANA_TZ)
        
        return ChatMessageResponse(
            response=plain_response,
            timestamp=havana_time,
            message_id=message_id,
            conversation_ended=False,
            messages=messages_to_send
        )
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"[WebChat] Error procesando mensaje: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al procesar tu mensaje. Por favor intenta de nuevo."
        )


@router.post("/api/v1/chat/stream")
async def stream_chat_message(
    message_data: ChatMessageRequest,
    db: Session = Depends(get_database)
):
    """
    Versión SSE de send_chat_message.
    Emite eventos de progreso en tiempo real durante la ejecución del pipeline.
    Usar con fetch + ReadableStream en el cliente (no EventSource — solo soporta GET).
    """
    try:
        ctx = await _prepare_chat_context(message_data, db)
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"[WebChat/SSE] Error preparando contexto: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al procesar tu mensaje. Por favor intenta de nuevo."
        )

    return StreamingResponse(
        _stream_event_generator(message_data, ctx, db),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        }
    )


@router.get("/api/v1/chat/history/{session_id}", response_model=ChatHistoryResponse)
async def get_chat_history(
    session_id: str,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Obtiene el historial de conversación de una sesión.
    Útil para recuperar mensajes al recargar la página.
    """
    try:
        # Verificar que el negocio existe
        business = db.query(Business).filter(Business.id == business_id).first()
        
        if not business:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Negocio con ID {business_id} no encontrado"
            )
        
        # Obtener contexto de Redis
        chat_id = f"webapp_{session_id}_{business_id}"
        context = conversation_context_service.get_context(chat_id, -1)  # Recuperar todos los mensajes
        
        # Convertir a formato ChatMessage con zona horaria de Cuba
        messages = []
        for msg in context:
            role = MessageRole.USER if msg["role"] == "user" else MessageRole.ASSISTANT
            # Convertir timestamp Unix a datetime con zona horaria de Cuba
            msg_timestamp = msg.get("timestamp", time.time())
            havana_time = datetime.fromtimestamp(msg_timestamp, tz=HAVANA_TZ)
            
            messages.append(ChatMessage(
                role=role,
                content=msg["content"],
                timestamp=havana_time,
                message_id=None
            ))
        
        _logger.info(
            f"[WebChat] Historial recuperado para sesión {session_id[:10]}... "
            f"({len(messages)} mensajes)"
        )
        
        return ChatHistoryResponse(
            session_id=session_id,
            business_id=business_id,
            messages=messages,
            total_messages=len(messages),
            created_at=messages[0].timestamp if messages else None,
            last_activity=messages[-1].timestamp if messages else None
        )
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"[WebChat] Error obteniendo historial: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al obtener el historial de conversación"
        )


@router.get("/api/v1/chat/poll")
async def poll_new_messages(
    session_id: str,
    business_id: int,
    since: int = 0,
    db: Session = Depends(get_database)
):
    """
    Polling ligero para el cliente cuando está en modo manual (human takeover).
    Devuelve los mensajes del contexto desde el índice `since` y si el modo manual sigue activo.
    Diseñado para ser consultado cada pocos segundos por chat.js.
    """
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Negocio no encontrado")

    chat_id = f"webapp_{session_id}_{business_id}"
    manual_mode = conversation_context_service.is_manual_mode(chat_id)
    full_context = conversation_context_service.get_context(chat_id, -1)

    new_messages = []
    for msg in full_context[since:]:
        if msg.get("role") == "assistant":
            msg_ts = msg.get("timestamp", time.time())
            havana_time = datetime.fromtimestamp(msg_ts, tz=HAVANA_TZ)
            new_messages.append({
                "role": "assistant",
                "content": msg.get("content", ""),
                "timestamp": havana_time.isoformat(),
            })

    return {
        "manual_mode": manual_mode,
        "total": len(full_context),
        "messages": new_messages,
    }
