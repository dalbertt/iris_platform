from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database import get_database
from app.models.business import Business
from app.services.conversation_context_service import conversation_context_service
from app.services.rag_service import rag_service
from app.services.intent_analyzer import intent_analyzer
from app.services.retrieval_strategy import get_retrieval_config, enrich_config_with_entities
from app.services.unified_conversation_with_tools import unified_conversation_with_tools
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
    db: Session = Depends(get_database)
):
    """
    Webhook para recibir mensajes desde Manychat (Instagram).
    FASE 2: Integracion con sistema RAG para respuestas informativas.
    
    Documentación: https://manychat.github.io/dynamic_block_docs/
    """
    try:
        # Verificar que el negocio existe
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            _logger.warning(f"Intento de acceso a negocio inexistente: {business_id}")
            _logger.info(f"Intento de acceso a negocio inexistente: {business_id}")
            return _error_response("⚠️ Configuración inválida. Contacta al administrador.")
        
        if not business.manychat_enabled:
            _logger.warning(f"Manychat no habilitado para negocio '{business.name}' (ID: {business_id})")
            _logger.info(f"Manychat no habilitado para negocio '{business.name}' (ID: {business_id})")
            return _error_response("⚠️ Chatbot no habilitado para este negocio.")

        # Obtener el payload de Manychat
        payload = await request.json()
        _logger.info(f"📩 Payload Manychat para negocio '{business.name}' (ID: {business_id}): {json.dumps(payload, indent=2)}")
        
        user_message = payload.get("last_input_text", "").strip()
        user_id = payload.get("user_id", "unknown")
        first_name = payload.get("first_name", "Usuario")
        last_name = payload.get("last_name", "")
        full_name = f"{first_name} {last_name}".strip()
        
        # Log detallado para debugging
        _logger.info(f"👤 Usuario: {full_name} (Manychat ID: {user_id})")
        _logger.info(f"💬 Mensaje: '{user_message}'")

        # Construir chat_id único para Manychat (incluye business_id para aislamiento)
        chat_id = f"manychat_{user_id}_{business_id}"

        # Obtener contexto conversacional previo usando el servicio
        context = conversation_context_service.get_context(chat_id)
        _logger.info(f"📚 Contexto recuperado: {len(context)} mensajes previos")

        # Agregar mensaje del usuario al contexto con metadata adicional
        context.append({
            "role": "user",
            "content": user_message,
            "timestamp": time.time(),
            "platform": "instagram",
            "user_id": user_id,
            "user_name": full_name
        })

        # Mantener solo los últimos 10 mensajes
        context = context[-10:]

        # Formatear contexto para el RAG
        if len(context) > 1:  # Hay historial previo
            conversation_context = f"Conversación continua de Instagram con {full_name}.\n\nHistorial reciente:\n"
            for msg in context[:-1]:  # Todos excepto el mensaje actual
                role = "Cliente" if msg["role"] == "user" else "Asistente"
                conversation_context += f"{role}: {msg['content']}\n"
            conversation_context += f"\nNueva consulta del cliente: {user_message}"
        else:  # Primera interacción
            conversation_context = f"Nueva conversación de Instagram con {full_name}.\nPrimera consulta: {user_message}"

        _logger.info(f"🧠 Contexto para procesamiento:\n{conversation_context}")

        # ═══════════════════════════════════════════════════════════════
        # PASO 1: ANÁLISIS DE INTENCIÓN PRE-RETRIEVAL
        # ═══════════════════════════════════════════════════════════════
        
        _logger.info(f"[Manychat] Iniciando análisis pre-retrieval para usuario {user_id}")
        
        intent_analysis = await intent_analyzer.analyze_light(
            user_message=user_message,
            conversation_context=context[-3:] if len(context) > 1 else []
        )
        
        _logger.info(
            f"[Manychat] Intención detectada: {intent_analysis.intention} "
            f"(confianza: {intent_analysis.confidence:.2f})"
        )
        _logger.info(f"[Manychat] Entidades: {intent_analysis.entities}")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 2: CONFIGURAR ESTRATEGIA DE RECUPERACIÓN
        # ═══════════════════════════════════════════════════════════════
        
        retrieval_config = get_retrieval_config(intent_analysis.intention)
        retrieval_config = enrich_config_with_entities(retrieval_config, intent_analysis.entities)
        
        _logger.info(
            f"[Manychat] Estrategia RAG: doc_types={retrieval_config.doc_types}, "
            f"k={retrieval_config.k}, skip={retrieval_config.skip_retrieval}"
        )
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 3: RECUPERACIÓN DIRIGIDA
        # ═══════════════════════════════════════════════════════════════
        
        retrieved_documents = []
        
        if not retrieval_config.skip_retrieval:
            try:
                _logger.info(f"[Manychat] Recuperando documentos...")
                
                k_distribution = retrieval_config.k_distribution if retrieval_config.k_distribution else None
                
                retrieved_documents = await rag_service.retrieve_from_vector_db(
                    query=intent_analysis.expanded_query,
                    business_id=business_id,
                    k=retrieval_config.k,
                    doc_types=retrieval_config.doc_types,
                    metadata_filters=retrieval_config.metadata_filters,
                    k_distribution=k_distribution
                )
                
                _logger.info(f"[Manychat] ✅ Documentos recuperados: {len(retrieved_documents)}")
                
            except Exception as e:
                _logger.warning(f"[Manychat] Error recuperando documentos: {e}")
        else:
            _logger.info(f"[Manychat] Saltando recuperación (intención: {intent_analysis.intention})")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 4: PROCESAMIENTO UNIFICADO CON OPENAI TOOLS
        # ═══════════════════════════════════════════════════════════════
        
        try:
            unified_response_data = await unified_conversation_with_tools.process_message_with_tools(
                user_message=user_message,
                conversation_context=conversation_context,
                business_id=business_id,
                chat_id=chat_id,
                db=db,
                retrieved_documents=retrieved_documents,
                intent_analysis=intent_analysis
            )
            
            # 🔍 DEBUG: Log completo de la respuesta
            _logger.info(f"[Manychat] 🔍 DEBUG - Respuesta completa del servicio unificado:")
            _logger.info(f"[Manychat] unified_response_data type: {type(unified_response_data)}")
            _logger.info(f"[Manychat] unified_response_data keys: {unified_response_data.keys() if isinstance(unified_response_data, dict) else 'NO ES DICT'}")
            _logger.info(f"[Manychat] unified_response_data content: {json.dumps(unified_response_data, indent=2, ensure_ascii=False)}")
            
        except Exception as e:
            _logger.error(f"[Manychat] ❌ Error en procesamiento unificado: {e}", exc_info=True)
            return _error_response("⚠️ Error procesando tu mensaje. Por favor intenta de nuevo.")
        
        # Validar que se recibió respuesta válida
        if not unified_response_data or not isinstance(unified_response_data, dict):
            _logger.error(f"[Manychat] ❌ Respuesta inválida del servicio unificado: {unified_response_data}")
            return _error_response("⚠️ Error procesando tu mensaje. Por favor intenta de nuevo.")
        
        # Extraer mensajes y análisis
        customer_analysis = unified_response_data.get("customer_analysis", {})
        messages_to_send = unified_response_data.get("messages", [])
        tools_executed = unified_response_data.get("tools_executed", [])
        
        _logger.info(f"[Manychat] Respuesta unificada:")
        _logger.info(f"  • Etapa: {customer_analysis.get('stage')}")
        _logger.info(f"  • Intención: {customer_analysis.get('intention')}")
        _logger.info(f"  • Cantidad de mensajes: {len(messages_to_send) if messages_to_send else 0}")
        _logger.info(f"  • Tools ejecutados: {len(tools_executed)}")
        
        # 🔍 DEBUG: Log detallado de messages_to_send
        if messages_to_send:
            for idx, msg in enumerate(messages_to_send):
                _logger.info(f"[Manychat] Mensaje {idx}: type={type(msg)}, content={msg.get('content', 'NO CONTENT')[:100] if isinstance(msg, dict) else 'NO ES DICT'}...")
        else:
            _logger.warning(f"[Manychat] ⚠️ messages_to_send está vacío o es None")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 5: FORMATEAR RESPUESTA PARA INSTAGRAM (sin Markdown)
        # ═══════════════════════════════════════════════════════════════
        
        # Combinar todos los mensajes en uno (Instagram no soporta múltiples mensajes en una respuesta)
        if messages_to_send and isinstance(messages_to_send, list) and len(messages_to_send) > 0:
            # Extraer contenido de cada mensaje validando que sea dict
            message_contents = []
            for msg in messages_to_send:
                if isinstance(msg, dict):
                    content = msg.get("content", "")
                    if content and isinstance(content, str) and content.strip():
                        message_contents.append(content)
                    else:
                        _logger.warning(f"[Manychat] ⚠️ Mensaje sin contenido válido: {msg}")
                else:
                    _logger.warning(f"[Manychat] ⚠️ Mensaje no es dict: {type(msg)} - {msg}")
            
            if message_contents:
                combined_response = "\n\n".join(message_contents)
                _logger.info(f"[Manychat] ✅ Respuesta combinada ({len(message_contents)} mensajes): {combined_response[:200]}...")
            else:
                _logger.error(f"[Manychat] ❌ No se pudo extraer contenido de messages_to_send")
                combined_response = "Disculpa, no pude procesar tu consulta. ¿Podrías reformularla?"
        else:
            _logger.error(f"[Manychat] ❌ messages_to_send vacío, None o inválido: {messages_to_send}")
            combined_response = "Disculpa, no pude procesar tu consulta. ¿Podrías reformularla?"
        
        # Validar que combined_response no esté vacío
        if not combined_response or not combined_response.strip():
            _logger.error(f"[Manychat] ❌ combined_response vacío después de procesamiento")
            combined_response = "Hola, soy Iris. ¿En qué puedo ayudarte hoy?"
        
        # Limpiar Markdown para Instagram
        instagram_response = markdown_to_plain_text(combined_response)
        
        # Validación final antes de enviar
        if not instagram_response or not instagram_response.strip():
            _logger.error(f"[Manychat] ❌ instagram_response vacío después de limpiar Markdown")
            instagram_response = "Hola, soy Iris. ¿En qué puedo ayudarte hoy?"
        
        _logger.info(f"[Manychat] 🤖 Respuesta final para Instagram ({len(instagram_response)} chars): {instagram_response[:200]}...")

        # Agregar respuesta del asistente al contexto
        context.append({
            "role": "assistant",
            "content": instagram_response,
            "timestamp": time.time(),
            "platform": "instagram",
        })

        # Guardar contexto actualizado
        success = conversation_context_service.save_context(chat_id, context)
        if success:
            _logger.info(f"💾 Contexto guardado en Redis (TTL: 24 horas)")
        else:
            _logger.warning(f"❌ No se pudo guardar el contexto (Redis no disponible)")

        # ═══════════════════════════════════════════════════════════════
        # VALIDACIÓN FINAL ANTES DE ENVIAR A MANYCHAT
        # ═══════════════════════════════════════════════════════════════
        
        _logger.info(f"[Manychat] 📤 Preparando envío a Manychat...")
        _logger.info(f"[Manychat] instagram_response type: {type(instagram_response)}")
        _logger.info(f"[Manychat] instagram_response length: {len(instagram_response) if instagram_response else 0}")
        _logger.info(f"[Manychat] instagram_response content: '{instagram_response}'")
        
        # Última validación de seguridad
        if not instagram_response or not isinstance(instagram_response, str) or not instagram_response.strip():
            _logger.error(f"[Manychat] 🚨 CRÍTICO: instagram_response inválido antes de enviar a Manychat!")
            instagram_response = "Hola, soy Iris. ¿En qué puedo ayudarte hoy?"
        
        # Log de la respuesta estructurada que se enviará
        manychat_payload = {
            "version": "v2",
            "content": {
                "messages": [
                    {
                        "type": "text",
                        "text": instagram_response
                    }
                ]
            }
        }
        _logger.info(f"[Manychat] 📦 Payload final para Manychat: {json.dumps(manychat_payload, ensure_ascii=False, indent=2)}")

        return _success_response(instagram_response)
        
    except json.JSONDecodeError as e:
        _logger.error(f"❌ Error decodificando JSON de Manychat: {e}")
        return JSONResponse(
            content={
                "version": "v2",
                "content": {
                    "messages": [
                        {
                            "type": "text",
                            "text": "⚠️ Error en el formato del mensaje. Intenta nuevamente."
                        }
                    ]
                }
            },
            status_code=200
        )
    
    except Exception as e:
        _logger.error(f"❌ Error procesando webhook de Manychat: {e}", exc_info=True)
        # Manychat requiere siempre 200, incluso en errores
        return JSONResponse(
            content={
                "version": "v2",
                "content": {
                    "messages": [
                        {
                            "type": "text",
                            "text": "⚠️ Error temporal procesando tu mensaje. Por favor intenta en unos momentos."
                        }
                    ]
                }
            },
            status_code=200
        )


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
    Acceder desde navegador: https://tu-dominio.com/api/v1/manychat/test/{business_id}
    """
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    return {
        "status": "✅ Endpoint operativo",
        "business_id": business_id,
        "business_name": business.name,
        "webhook_url": f"/api/v1/manychat/webhook/{business_id}",
        "instructions": [
            "1. Copia la URL completa del webhook",
            "2. Ve a Manychat → Automation → External Request",
            "3. Configura POST request a esta URL",
            "4. Mapea las variables de usuario",
            "5. Prueba enviando un mensaje en Instagram"
        ]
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


def _success_response(message: str) -> JSONResponse:
    """Formato de respuesta exitosa para Manychat"""
    
    # Validación defensiva
    if not message or not isinstance(message, str):
        _logger.error(f"[Manychat] 🚨 _success_response recibió mensaje inválido: type={type(message)}, value={message}")
        message = "Hola, soy Iris. ¿En qué puedo ayudarte hoy?"
    
    _logger.info(f"[Manychat] 📨 _success_response enviando: '{message[:100]}...' ({len(message)} chars)")
    
    response_data = {
        "version": "v2",
        "content": {
            "messages": [
                {
                    "type": "text",
                    "text": message
                }
            ]
        }
    }
    
    _logger.info(f"[Manychat] 📬 JSONResponse status=200, body={json.dumps(response_data, ensure_ascii=False)}")
    
    return JSONResponse(
        content=response_data,
        status_code=200
    )


def _error_response(message: str) -> JSONResponse:
    """Formato de respuesta de error para Manychat"""
    return JSONResponse(
        content={
            "version": "v2",
            "content": {
                "messages": [
                    {
                        "type": "text",
                        "text": message
                    }
                ]
            }
        },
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