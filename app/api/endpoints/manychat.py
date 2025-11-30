from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database import get_database
from app.models.business import Business

# TODO: MIGRACIÓN PENDIENTE A unified_conversation_with_tools
# Este endpoint todavía usa query_rag_pipeline (LEGACY) que fue eliminado
# Debe migrarse al mismo flujo que Telegram: intent_analyzer + unified_conversation_with_tools
# Ver: app/services/telegram_service.py -> handle_normal_conversation() para referencia
from app.services.rag_service import query_rag_pipeline

from app.services.conversation_context_service import conversation_context_service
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

        _logger.info(f"🧠 Contexto para RAG:\n{conversation_context}")

        # Procesar con RAG
        rag_response = await query_rag_pipeline(
            query=user_message,
            business_id=business_id,
            conversation_context=conversation_context,
        )
        
        rag_response = markdown_to_plain_text(rag_response)

        _logger.info(f"🤖 Respuesta RAG: {rag_response}")

        # Agregar respuesta del asistente al contexto
        context.append({
            "role": "assistant",
            "content": rag_response,
            "timestamp": time.time(),
            "platform": "instagram",
        })

        # Guardar contexto actualizado usando el servicio
        success = conversation_context_service.save_context(chat_id, context)
        if success:
            _logger.info(f"💾 Contexto guardado en Redis (TTL: 24 horas)")
        else:
            _logger.warning(f"❌ No se pudo guardar el contexto (Redis no disponible)")

        return _success_response(rag_response)
        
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