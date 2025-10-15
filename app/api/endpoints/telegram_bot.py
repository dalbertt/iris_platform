from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Dict, Any
from ...services.telegram_service import TelegramService, get_active_bot_status, send_test_message
from app.database import get_database
from app.models import Business
from app.services.telegram_service import redis_client
import logging
import json

router = APIRouter(prefix="/telegram", tags=["Telegram"])

_logger = logging.getLogger(__name__)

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

@router.delete("/context/{business_id}/{chat_id}")
async def clear_telegram_context(
    business_id: int,
    chat_id: int,
    db: Session = Depends(get_database)
):
    """
    Limpia el contexto de conversación de un chat específico en Telegram.
    Útil para testing, debugging o resetear conversaciones problemáticas.
    """
    # Verificar que el negocio existe
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    if not redis_client:
        raise HTTPException(status_code=503, detail="Redis no disponible")
    
    try:
        # Limpiar contexto de conversación
        conversation_key = f"conversation:{chat_id}:{business_id}"
        conversation_deleted = redis_client.delete(conversation_key)
        
        # Limpiar modo pedido si existe
        order_mode_key = f"order_mode:{chat_id}:{business_id}"
        order_mode_deleted = redis_client.delete(order_mode_key)
        
        # Limpiar orden pendiente si existe
        pending_order_key = f"pending_order:{chat_id}:{business_id}"
        pending_order_deleted = redis_client.delete(pending_order_key)
        
        keys_deleted = conversation_deleted + order_mode_deleted + pending_order_deleted
        
        _logger.info(f"Contexto limpiado para chat {chat_id} en negocio {business_id}")
        
        return {
            "status": "✅ Contexto eliminado",
            "business_id": business_id,
            "business_name": business.name,
            "chat_id": chat_id,
            "keys_deleted": keys_deleted,
            "message": f"El historial de conversación y estados del chat {chat_id} han sido reseteados"
        }
    
    except Exception as e:
        _logger.error(f"Error eliminando contexto de Telegram: {e}")
        raise HTTPException(status_code=500, detail="Error al eliminar contexto")
    
@router.get("/context/{business_id}/{chat_id}")
async def get_telegram_context(
    business_id: int,
    chat_id: int,
    db: Session = Depends(get_database)
):
    """
    Consulta el contexto actual de un chat en Telegram.
    Útil para debugging y monitoreo de conversaciones.
    """
    # Verificar que el negocio existe
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    if not redis_client:
        raise HTTPException(status_code=503, detail="Redis no disponible")
    
    try:
        # Obtener contexto de conversación
        conversation_key = f"conversation:{chat_id}:{business_id}"
        conversation_history = redis_client.get(conversation_key)
        conversation_ttl = redis_client.ttl(conversation_key)
        
        # Verificar modo pedido
        order_mode_key = f"order_mode:{chat_id}:{business_id}"
        order_mode = redis_client.get(order_mode_key)
        order_mode_ttl = redis_client.ttl(order_mode_key) if order_mode else -2
        
        # Verificar orden pendiente
        pending_order_key = f"pending_order:{chat_id}:{business_id}"
        pending_order = redis_client.get(pending_order_key)
        pending_order_ttl = redis_client.ttl(pending_order_key) if pending_order else -2
        
        context_data = {}
        
        if conversation_history:
            context_data["conversation"] = {
                "messages": json.loads(conversation_history),
                "messages_count": len(json.loads(conversation_history)),
                "ttl_seconds": conversation_ttl,
                "ttl_hours": round(conversation_ttl / 3600, 2) if conversation_ttl > 0 else 0
            }
        else:
            context_data["conversation"] = None
        
        context_data["order_mode"] = {
            "active": bool(order_mode),
            "ttl_seconds": order_mode_ttl if order_mode_ttl > 0 else None
        }
        
        context_data["pending_order"] = {
            "order_id": pending_order,
            "ttl_seconds": pending_order_ttl if pending_order_ttl > 0 else None
        }
        
        return {
            "status": "✅ Contexto obtenido",
            "business_id": business_id,
            "business_name": business.name,
            "chat_id": chat_id,
            "context": context_data,
            "has_active_conversation": bool(conversation_history),
            "is_in_order_mode": bool(order_mode),
            "has_pending_order": bool(pending_order)
        }
        
    except Exception as e:
        _logger.error(f"Error obteniendo contexto de Telegram: {e}")
        raise HTTPException(status_code=500, detail="Error al obtener contexto")
    
@router.delete("/context/{business_id}")
async def clear_all_telegram_contexts(
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Limpia TODOS los contextos de conversación de un negocio específico.
    ⚠️ USAR CON PRECAUCIÓN: Esto eliminará todas las conversaciones activas.
    """
    # Verificar que el negocio existe
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    if not redis_client:
        raise HTTPException(status_code=503, detail="Redis no disponible")
    
    try:
        # Buscar todas las claves relacionadas con este negocio
        patterns = [
            f"conversation:*:{business_id}",
            f"order_mode:*:{business_id}",
            f"pending_order:*:{business_id}"
        ]
        
        total_deleted = 0
        deleted_by_type = {}
        
        for pattern in patterns:
            keys = redis_client.keys(pattern)
            if keys:
                deleted_count = redis_client.delete(*keys)
                total_deleted += deleted_count
                key_type = pattern.split(':')[0]
                deleted_by_type[key_type] = deleted_count
                _logger.info(f"Eliminadas {deleted_count} claves de tipo '{key_type}'")
        
        _logger.warning(f"LIMPIEZA MASIVA: {total_deleted} claves eliminadas para negocio {business_id}")
        
        return {
            "status": "⚠️ Limpieza masiva completada",
            "business_id": business_id,
            "business_name": business.name,
            "total_keys_deleted": total_deleted,
            "deleted_by_type": deleted_by_type,
            "message": f"Todos los contextos del negocio '{business.name}' han sido eliminados"
        }
    
    except Exception as e:
        _logger.error(f"Error en limpieza masiva de contextos: {e}")
        raise HTTPException(status_code=500, detail="Error al limpiar contextos")