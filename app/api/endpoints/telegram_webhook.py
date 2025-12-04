from fastapi import APIRouter, HTTPException, Request, Depends
from sqlalchemy.orm import Session
import logging
from typing import Dict, Any

from ...database import get_database
from ...services.telegram_service import handle_update
from ...services.telegram_bot_manager import TelegramBotManager
from ...config import settings

router = APIRouter()
_logger = logging.getLogger(__name__)

@router.post("/telegram/webhook/{business_id}")
async def telegram_webhook(
    business_id: int, 
    request: Request,
    db: Session = Depends(get_database)
):
    """
    Endpoint para recibir webhooks de Telegram para un negocio específico
    """
    try:
        # Obtener configuración del bot
        bot_instance = TelegramBotManager.get_business_config(business_id)
        if not bot_instance:
            _logger.warning(f"Webhook recibido para negocio no activo: {business_id}")
            raise HTTPException(status_code=404, detail="Bot no encontrado o inactivo")
        
        # Obtener el update de Telegram
        update_data = await request.json()
        
        # Procesar el update
        await handle_update(update_data, bot_instance)
        
        return {"status": "ok"}
        
    except Exception as e:
        _logger.error(f"Error procesando webhook para negocio {business_id}: {e}")
        # Telegram espera código 200 incluso si hay errores internos
        return {"status": "error", "message": str(e)}

@router.post("/telegram/setup-webhooks")
async def setup_webhooks_endpoint():
    """
    Endpoint para configurar webhooks manualmente (solo para administradores)
    """
    if not settings.USE_WEBHOOKS:
        raise HTTPException(
            status_code=400, 
            detail="Los webhooks no están habilitados en la configuración"
        )
    
    if not settings.WEBHOOK_BASE_URL:
        raise HTTPException(
            status_code=400, 
            detail="WEBHOOK_BASE_URL no está configurada"
        )
    
    try:
        await TelegramBotManager.setup_all_webhooks(settings.WEBHOOK_BASE_URL)
        return {"message": "Webhooks configurados exitosamente"}
        
    except Exception as e:
        _logger.error(f"Error configurando webhooks: {e}")
        raise HTTPException(status_code=500, detail=f"Error configurando webhooks: {e}")

@router.post("/telegram/remove-webhooks")
async def remove_webhooks_endpoint():
    """
    Endpoint para eliminar webhooks manualmente
    """
    try:
        await TelegramBotManager.remove_all_webhooks()
        return {"message": "Webhooks eliminados exitosamente"}
        
    except Exception as e:
        _logger.error(f"Error eliminando webhooks: {e}")
        raise HTTPException(status_code=500, detail=f"Error eliminando webhooks: {e}")

@router.get("/telegram/webhook-status")
async def get_webhook_status():
    """
    Obtiene el estado de los webhooks configurados
    """
    await TelegramBotManager.reload_bot_configs()
    
    status = {}
    active_bots = TelegramBotManager.get_active_bot_status()
    
    for business_id, bot_info in active_bots.items():
        bot_instance = TelegramBotManager.get_business_config(business_id)
        if bot_instance:
            webhook_info = await TelegramBotManager.get_webhook_info(bot_instance)
            status[business_id] = {
                "bot_name": bot_info["name"],
                "webhook_info": webhook_info
            }
    
    return {
        "use_webhooks": settings.USE_WEBHOOKS,
        "webhook_base_url": settings.WEBHOOK_BASE_URL,
        "bots": status
    }