from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database import get_database
from app.models.business import Business
from app.services.rag_service import query_rag_pipeline
from fastapi import Depends
import logging
import json
import re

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
            return _error_response("⚠️ Manychat no está habilitado para este negocio.")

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

        # Procesar mensaje con RAG
        # Para Instagram no se maneja contexto por ahora
        conversation_context = f"Nueva consulta de Instagram de {full_name}."

        rag_response = await query_rag_pipeline(
            query=user_message,
            business_id=business_id,
            conversation_context=conversation_context,
        )
        
        rag_response = markdown_to_plain_text(rag_response)

        _logger.info(f"🤖 Respuesta RAG: {rag_response}")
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