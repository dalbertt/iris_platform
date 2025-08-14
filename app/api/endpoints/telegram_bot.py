from fastapi import APIRouter, HTTPException, status
from typing import Dict, Any
from ...services.telegram_service import TelegramService, get_active_bot_status, send_test_message
from pydantic import BaseModel

router = APIRouter(prefix="/telegram", tags=["Telegram"])


class TestMessageRequest(BaseModel):
    business_id: int
    chat_id: int
    message: str


@router.get("/bots/status")
def get_bots_status() -> Dict[str, Any]:
    """Obtiene el estado de todos los bots activos"""
    return {
        "active_bots": get_active_bot_status(),
        "total_active": len(get_active_bot_status())
    }


@router.post("/bots/reload")
async def reload_bot_configurations():
    """Recarga las configuraciones de bots desde la base de datos"""
    try:
        await TelegramService.reload_bot_configs()
        return {"message": "Configuraciones de bots recargadas exitosamente"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al recargar configuraciones: {str(e)}"
        )


@router.post("/bots/test-message")
async def send_test_bot_message(request: TestMessageRequest):
    """Envía un mensaje de prueba desde un bot específico"""
    success = await send_test_message(
        request.business_id, 
        request.chat_id, 
        request.message
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bot no encontrado o inactivo"
        )
    
    return {"message": "Mensaje de prueba enviado exitosamente"}