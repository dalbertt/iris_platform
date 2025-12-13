from fastapi import APIRouter, Request, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database import get_database
from app.models.business import Business
from app.services.conversation_context_service import conversation_context_service
from app.services.rag_service import rag_service
from app.services.intent_analyzer import intent_analyzer
from app.services.retrieval_strategy import get_retrieval_config, enrich_config_with_entities
from app.services.unified_conversation_with_tools import unified_conversation_with_tools
from app.services.manychat_service import manychat_service
import logging
import json
import re
import time

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/manychat", tags=["Manychat"])


@router.post("/webhook/{business_id}")
async def manychat_webhook(
    business_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_database)
):
    """
    Webhook para recibir mensajes desde Manychat (Instagram).
    VERSIÓN ASYNC: Responde inmediatamente (200 OK) y procesa en background.
    
    Documentación: https://manychat.github.io/dynamic_block_docs/
    """
    try:
        # ═══════════════════════════════════════════════════════════════
        # PASO 1: VALIDACIÓN RÁPIDA (< 100ms)
        # ═══════════════════════════════════════════════════════════════
        
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            _logger.warning(f"Intento de acceso a negocio inexistente: {business_id}")
            return _simple_success_response()
        
        if not business.manychat_enabled:
            _logger.warning(f"Manychat no habilitado para negocio '{business.name}' (ID: {business_id})")
            return _simple_success_response()
        
        # Validar API token configurado
        if not business.manychat_api_token:
            _logger.error(f"[Manychat] Business '{business.name}' sin API token configurado")
            return _simple_success_response()
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 2: EXTRAER DATOS DEL PAYLOAD (< 50ms)
        # ═══════════════════════════════════════════════════════════════

        payload = await request.json()
        _logger.info(f"[Manychat] 📩 Payload recibido para business {business_id}")
        _logger.info(f"[Manychat] 🔍 PAYLOAD COMPLETO: {json.dumps(payload, indent=2)}")
        
        # Intentar múltiples campos posibles para subscriber_id
        subscriber_id = (
            payload.get("subscriber_id") or 
            payload.get("user_id") or 
            payload.get("psid") or 
            payload.get("id") or 
            "unknown"
        )
        
        user_message = payload.get("last_input_text", "").strip()
        first_name = payload.get("first_name", "Usuario")
        last_name = payload.get("last_name", "")
        full_name = f"{first_name} {last_name}".strip()
        
        _logger.info(f"[Manychat] 👤 Usuario: {full_name} (Subscriber: {subscriber_id[:10]}...)")
        _logger.info(f"[Manychat] 💬 Mensaje: '{user_message}'")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 3: ENCOLAR PROCESAMIENTO EN BACKGROUND
        # ═══════════════════════════════════════════════════════════════
        
        background_tasks.add_task(
            process_manychat_message_async,
            business_id=business_id,
            subscriber_id=subscriber_id,
            user_message=user_message,
            full_name=full_name,
            payload=payload
        )
        
        _logger.info(f"[Manychat] ⚡ Mensaje encolado para procesamiento async")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 4: RESPONDER INMEDIATAMENTE A MANYCHAT (< 500ms total)
        # ═══════════════════════════════════════════════════════════════
        
        return _simple_success_response()
        
    except json.JSONDecodeError as e:
        _logger.error(f"❌ Error decodificando JSON de Manychat: {e}")
        return _simple_success_response()
    
    except Exception as e:
        _logger.error(f"❌ Error procesando webhook: {e}", exc_info=True)
        return _simple_success_response()


async def process_manychat_message_async(
    business_id: int,
    subscriber_id: str,
    user_message: str,
    full_name: str,
    payload: dict
):
    """
    Background task que procesa mensaje sin restricción de timeout.
    Se ejecuta DESPUÉS de que el webhook ya respondió 200 OK.
    
    FLUJO:
    1. Obtener contexto conversacional
    2. Análisis de intención
    3. Recuperación RAG
    4. Procesamiento con OpenAI Tools
    5. Envío vía Manychat Send API
    """
    _logger.info(f"[Manychat Async] 🚀 Iniciando procesamiento para subscriber {subscriber_id[:10]}...")
    
    try:
        # Obtener sesión de DB (NO usar Depends en background task)
        db = next(get_database())
        
        try:
            # ═══════════════════════════════════════════════════════════════
            # PASO 1: CONTEXTO CONVERSACIONAL
            # ═══════════════════════════════════════════════════════════════
            
            chat_id = f"manychat_{subscriber_id}_{business_id}"
            context = conversation_context_service.get_context(chat_id)
            
            # Agregar mensaje actual
            context.append({
                "role": "user",
                "content": user_message,
                "timestamp": time.time(),
                "platform": "instagram",
                "user_id": subscriber_id,
                "user_name": full_name
            })
            
            context = context[-10:]  # Últimos 10 mensajes
            
            # Formatear contexto
            if len(context) > 1:
                conversation_context = f"Conversación continua de Instagram con {full_name}.\n\nHistorial reciente:\n"
                for msg in context[:-1]:
                    role = "Cliente" if msg["role"] == "user" else "Asistente"
                    conversation_context += f"{role}: {msg['content']}\n"
                conversation_context += f"\nNueva consulta del cliente: {user_message}"
            else:
                conversation_context = f"Nueva conversación de Instagram con {full_name}.\nPrimera consulta: {user_message}"
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 2: ANÁLISIS DE INTENCIÓN
            # ═══════════════════════════════════════════════════════════════
            
            intent_analysis = await intent_analyzer.analyze_light(
                user_message=user_message,
                conversation_context=context[-3:] if len(context) > 1 else []
            )
            
            _logger.info(f"[Manychat Async] Intención: {intent_analysis.intention}")
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 3: RECUPERACIÓN RAG
            # ═══════════════════════════════════════════════════════════════
            
            retrieval_config = get_retrieval_config(intent_analysis.intention)
            retrieval_config = enrich_config_with_entities(retrieval_config, intent_analysis.entities)
            
            retrieved_documents = []
            if not retrieval_config.skip_retrieval:
                retrieved_documents = await rag_service.retrieve_from_vector_db(
                    query=intent_analysis.expanded_query,
                    business_id=business_id,
                    k=retrieval_config.k,
                    doc_types=retrieval_config.doc_types,
                    metadata_filters=retrieval_config.metadata_filters,
                    k_distribution=retrieval_config.k_distribution
                )
                _logger.info(f"[Manychat Async] Documentos recuperados: {len(retrieved_documents)}")
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 4: PROCESAMIENTO CON OPENAI TOOLS
            # ═══════════════════════════════════════════════════════════════
            
            unified_response_data = await unified_conversation_with_tools.process_message_with_tools(
                user_message=user_message,
                conversation_context=conversation_context,
                business_id=business_id,
                chat_id=chat_id,
                db=db,
                retrieved_documents=retrieved_documents,
                intent_analysis=intent_analysis
            )
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 5: EXTRAER MENSAJES Y FORMATEAR PARA INSTAGRAM
            # ═══════════════════════════════════════════════════════════════
            
            messages_to_send = unified_response_data.get("messages", [])
            
            if not messages_to_send:
                _logger.error("[Manychat Async] No hay mensajes para enviar")
                messages_to_send = [{"content": "Disculpa, no pude procesar tu consulta."}]
            
            # Combinar mensajes (Instagram prefiere un solo mensaje)
            message_contents = [
                msg.get("content", "") 
                for msg in messages_to_send 
                if isinstance(msg, dict) and msg.get("content")
            ]
            
            combined_response = "\n\n".join(message_contents) if message_contents else \
                "Hola, soy Iris. ¿En qué puedo ayudarte?"
            
            # Limpiar Markdown para Instagram
            instagram_response = markdown_to_plain_text(combined_response)
            
            _logger.info(f"[Manychat Async] 📝 Respuesta preparada ({len(instagram_response)} chars)")
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 6: ENVIAR VÍA MANYCHAT SEND API
            # ═══════════════════════════════════════════════════════════════
            
            success = await manychat_service.send_text_message(
                subscriber_id=subscriber_id,
                message=instagram_response,
                business_id=business_id,
                db=db
            )
            
            if success:
                _logger.info(f"[Manychat Async] ✅ Respuesta enviada exitosamente")
                
                # Guardar respuesta en contexto
                context.append({
                    "role": "assistant",
                    "content": instagram_response,
                    "timestamp": time.time(),
                    "platform": "instagram"
                })
                
                conversation_context_service.save_context(chat_id, context)
            else:
                _logger.error(f"[Manychat Async] ❌ Falló envío a Manychat API")
        
        finally:
            # Cerrar sesión de DB
            db.close()
    
    except Exception as e:
        _logger.error(f"[Manychat Async] ❌ Error en procesamiento: {e}", exc_info=True)
        
        # Intentar enviar mensaje de error al usuario
        try:
            db = next(get_database())
            await manychat_service.send_text_message(
                subscriber_id=subscriber_id,
                message="⚠️ Ocurrió un error procesando tu mensaje. Por favor intenta nuevamente.",
                business_id=business_id,
                db=db
            )
            db.close()
        except:
            _logger.error("[Manychat Async] No se pudo enviar mensaje de error al usuario")


@router.get("/webhook/{business_id}")
async def manychat_webhook_verification(
    business_id: int,
    request: Request,
    db: Session = Depends(get_database)
):
    """
    Endpoint de verificación GET para Manychat.
    Algunos servicios requieren validar el webhook antes de usarlo.
    """
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        _logger.warning(f"Verificación fallida: negocio {business_id} no existe")
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    params = dict(request.query_params)
    _logger.info(f"✅ Verificación de webhook Manychat para '{business.name}' (ID: {business_id})")
    _logger.info(f"📋 Parámetros recibidos: {params}")
    
    return JSONResponse(
        content={
            "status": "ok",
            "business_id": business_id,
            "business_name": business.name,
            "message": "Webhook de Manychat verificado correctamente"
        },
        status_code=200
    )


@router.get("/test/{business_id}")
async def test_manychat_endpoint(
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Endpoint de prueba para verificar que el webhook está accesible.
    """
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    return {
        "status": "✅ Endpoint operativo",
        "business_id": business_id,
        "business_name": business.name,
        "webhook_url": f"/api/v1/manychat/webhook/{business_id}",
        "api_token_configured": bool(business.manychat_api_token),
        "instructions": [
            "1. Copia la URL completa del webhook",
            "2. Ve a Manychat → Automation → External Request",
            "3. Configura POST request a esta URL",
            "4. Mapea las variables de usuario",
            "5. Prueba enviando un mensaje en Instagram"
        ]
    }


@router.post("/test-send/{business_id}")
async def test_send_api(
    business_id: int,
    subscriber_id: str,
    message: str,
    db: Session = Depends(get_database)
):
    """
    Endpoint de testing para probar Manychat Send API sin webhook
    
    Ejemplo:
    POST /api/v1/manychat/test-send/1?subscriber_id=123456&message=Hola
    """
    success = await manychat_service.send_text_message(
        subscriber_id=subscriber_id,
        message=message,
        business_id=business_id,
        db=db
    )
    
    return {
        "success": success,
        "subscriber_id": subscriber_id,
        "message": message,
        "business_id": business_id,
        "timestamp": time.time()
    }


@router.delete("/context/{business_id}/{user_id}")
async def clear_user_context(
    business_id: int,
    user_id: str,
    db: Session = Depends(get_database)
):
    """
    Endpoint para limpiar el contexto de un usuario específico.
    Útil para testing o resetear conversaciones.
    """
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    if not conversation_context_service.redis_client:
        raise HTTPException(status_code=503, detail="Redis no disponible")
    
    try:
        # Construir chat_id de Manychat con business_id
        chat_id = f"manychat_{user_id}_{business_id}"
        
        # Limpiar usando el servicio
        deleted = conversation_context_service.clear_context(chat_id)
        
        if deleted:
            return {
                "status": "✅ Contexto eliminado",
                "business_id": business_id,
                "business_name": business.name,
                "user_id": user_id,
                "chat_id": chat_id,
                "message": "El historial de conversación ha sido reseteado"
            }
        else:
            return {
                "status": "No había contexto",
                "business_id": business_id,
                "user_id": user_id,
                "message": "No se encontró historial previo para este usuario"
            }
    
    except Exception as e:
        _logger.error(f"Error eliminando contexto: {e}")
        raise HTTPException(status_code=500, detail="Error al eliminar contexto")


@router.get("/context/{business_id}/{user_id}")
async def get_user_context(
    business_id: int,
    user_id: str,
    db: Session = Depends(get_database)
):
    """
    Endpoint para consultar el contexto actual de un usuario.
    Útil para debugging y monitoreo.
    """
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    if not conversation_context_service.redis_client:
        raise HTTPException(status_code=503, detail="Redis no disponible")
    
    try:
        # Construir chat_id de Manychat con business_id
        chat_id = f"manychat_{user_id}_{business_id}"
        
        # Obtener contexto usando el servicio
        context = conversation_context_service.get_context(chat_id)
        
        if context:
            # Obtener TTL del contexto
            ttl = None
            try:
                context_key = f"conversation_context:{chat_id}"
                ttl = conversation_context_service.redis_client.ttl(context_key)
            except Exception as e:
                _logger.warning(f"Error obteniendo TTL: {e}")
            
            return {
                "status": "✅ Contexto encontrado",
                "business_id": business_id,
                "business_name": business.name,
                "user_id": user_id,
                "chat_id": chat_id,
                "messages_count": len(context),
                "ttl_seconds": ttl if ttl and ttl > 0 else None,
                "ttl_hours": round(ttl / 3600, 2) if ttl and ttl > 0 else None,
                "context": context
            }
        else:
            return {
                "status": "Sin contexto",
                "business_id": business_id,
                "user_id": user_id,
                "chat_id": chat_id,
                "message": "No hay historial de conversación para este usuario"
            }
        
    except Exception as e:
        _logger.error(f"Error obteniendo contexto: {e}")
        raise HTTPException(status_code=500, detail="Error al obtener contexto")


def _simple_success_response() -> JSONResponse:
    """
    Respuesta 200 OK sin contenido.
    Manychat solo necesita un 200 para confirmar recepción.
    """
    return JSONResponse(
        content={"status": "received"},
        status_code=200
    )


def markdown_to_plain_text(text: str) -> str:
    """
    Convierte Markdown a texto plano para Instagram/Manychat.
    Instagram no soporta ningún tipo de formato de texto.
    """
    # Remover negritas **texto** -> texto
    text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
    
    # Remover itálicas *texto* -> texto  
    text = re.sub(r'\*(.*?)\*', r'\1', text)
    
    # Remover código `texto` -> texto
    text = re.sub(r'`(.*?)`', r'\1', text)
    
    # Remover encabezados ### texto -> texto
    text = re.sub(r'^#{1,6}\s*(.*?)$', r'\1', text, flags=re.MULTILINE)
    
    # Convertir listas con - o * a puntos simples
    text = re.sub(r'^[\*\-\+]\s+(.*)$', r'• \1', text, flags=re.MULTILINE)
    
    # Limpiar líneas vacías múltiples
    text = re.sub(r'\n\s*\n\s*\n', r'\n\n', text)
    
    return text.strip()
