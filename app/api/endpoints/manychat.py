from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database import get_database
from app.models.business import Business
from fastapi import Depends
import logging
import json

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
    FASE 1: Retorna eco del mensaje para pruebas iniciales.
    
    Documentación: https://manychat.github.io/dynamic_block_docs/
    """
    try:
        # Verificar que el negocio existe
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            _logger.warning(f"Intento de acceso a negocio inexistente: {business_id}")
            return JSONResponse(
                content={
                    "version": "v2",
                    "content": {
                        "messages": [
                            {
                                "type": "text",
                                "text": "⚠️ Configuración inválida. Contacta al administrador."
                            }
                        ]
                    }
                },
                status_code=200
            )
        
        # Obtener el payload de Manychat
        payload = await request.json()
        _logger.info(f"📩 Payload Manychat para negocio '{business.name}' (ID: {business_id}): {json.dumps(payload, indent=2)}")
        
        # Extraer información del usuario y mensaje
        # Estructura típica de Manychat:
        # {
        #   "user_id": "...",           # ID único del usuario en Manychat
        #   "page_id": "...",           # ID de la página de Instagram
        #   "last_input_text": "...",   # Último mensaje del usuario
        #   "first_name": "...",
        #   "last_name": "...",
        #   "profile_pic": "...",
        #   ...
        # }
        
        user_message = payload.get("last_input_text", "").strip()
        user_id = payload.get("user_id", "unknown")
        first_name = payload.get("first_name", "Usuario")
        last_name = payload.get("last_name", "")
        full_name = f"{first_name} {last_name}".strip()
        
        # Log detallado para debugging
        _logger.info(f"👤 Usuario: {full_name} (Manychat ID: {user_id})")
        _logger.info(f"💬 Mensaje: '{user_message}'")
        
        # FASE 1: RESPUESTA DE ECO - Solo para validar integración
        eco_message = f"🔄 ECO RECIBIDO\n\n" \
                     f"👤 Usuario: {full_name}\n" \
                     f"📝 Tu mensaje: {user_message}\n\n" \
                     f"✅ La integración con {business.name} funciona correctamente."
        
        response_data = {
            "version": "v2",
            "content": {
                "messages": [
                    {
                        "type": "text",
                        "text": eco_message
                    }
                ]
            }
        }
        
        _logger.info(f"📤 Respuesta enviada: {json.dumps(response_data, indent=2)}")
        return JSONResponse(content=response_data, status_code=200)
        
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