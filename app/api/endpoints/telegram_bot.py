from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Dict, Any
from ...services.telegram_bot_manager import TelegramBotManager
from app.database import get_database
from app.models import Business
from app.services.conversation_context_service import conversation_context_service
import logging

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
        "active_bots": TelegramBotManager.get_active_bot_status(),
        "total_active": len(TelegramBotManager.get_active_bot_status())
    }


@router.post("/bots/reload")
async def reload_bot_configurations():
    """Recarga las configuraciones de bots desde la base de datos"""
    try:
        await TelegramBotManager.reload_bot_configs()
        return {"message": "Configuraciones de bots recargadas exitosamente"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al recargar configuraciones: {str(e)}"
        )
    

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
    
    try:
        # Limpiar contexto de conversación usando el servicio
        success = conversation_context_service.clear_context(chat_id)
        
        if not success:
            raise HTTPException(
                status_code=503, 
                detail="Redis no disponible, no se pudo limpiar el contexto"
            )
        
        # También limpiar modos especiales (pedido manual y orden pendiente)
        # conversation_context_service.set_manual_order_mode(chat_id, False)
        # conversation_context_service.clear_pending_order(chat_id)
        
        _logger.info(f"Contexto limpiado para chat {chat_id} en negocio {business_id}")
        
        return {
            "status": "✅ Contexto eliminado",
            "business_id": business_id,
            "business_name": business.name,
            "chat_id": chat_id,
            "message": f"El historial de conversación y estados del chat {chat_id} han sido reseteados"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error eliminando contexto de Telegram: {e}")
        raise HTTPException(status_code=500, detail=f"Error al eliminar contexto: {str(e)}")
    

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
    
    try:
        # Obtener contexto de conversación usando el servicio
        context_messages = conversation_context_service.get_context(chat_id)
        
        # Obtener estadísticas del chat
        stats = conversation_context_service.get_stats(chat_id)
        
        # Obtener TTL de las claves (si Redis está disponible)
        ttl_info = {}
        if conversation_context_service.redis_client:
            try:
                # TTL del contexto conversacional
                context_key = f"conversation_context:{chat_id}"
                context_ttl = conversation_context_service.redis_client.ttl(context_key)
                ttl_info["conversation_ttl_seconds"] = context_ttl if context_ttl > 0 else None
                ttl_info["conversation_ttl_hours"] = round(context_ttl / 3600, 2) if context_ttl > 0 else None
                
                # TTL del modo pedido manual
                # order_mode_key = f"manual_order_mode:{chat_id}"
                # order_mode_ttl = conversation_context_service.redis_client.ttl(order_mode_key)
                # ttl_info["order_mode_ttl_seconds"] = order_mode_ttl if order_mode_ttl > 0 else None
                
                # # TTL de orden pendiente
                # pending_order_key = f"pending_order:{chat_id}"
                # pending_order_ttl = conversation_context_service.redis_client.ttl(pending_order_key)
                # ttl_info["pending_order_ttl_seconds"] = pending_order_ttl if pending_order_ttl > 0 else None
            except Exception as e:
                _logger.warning(f"Error obteniendo TTL: {e}")
        
        # Construir respuesta estructurada
        context_data = {
            "conversation": {
                "messages": context_messages,
                "messages_count": len(context_messages),
                **ttl_info
            } if context_messages else None,
            # "order_mode": {
            #     "active": stats["is_manual_order_mode"],
            #     "ttl_seconds": ttl_info.get("order_mode_ttl_seconds")
            # },
            # "pending_order": {
            #     "order_id": stats["pending_order_id"],
            #     "has_pending": stats["has_pending_order"],
            #     "ttl_seconds": ttl_info.get("pending_order_ttl_seconds")
            # }
        }
        
        return {
            "status": "✅ Contexto obtenido",
            "business_id": business_id,
            "business_name": business.name,
            "chat_id": chat_id,
            "context": context_data,
            "has_active_conversation": bool(context_messages),
            # "is_in_order_mode": stats["is_manual_order_mode"],
            # "has_pending_order": stats["has_pending_order"]
        }
        
    except Exception as e:
        _logger.error(f"Error obteniendo contexto de Telegram: {e}")
        raise HTTPException(status_code=500, detail=f"Error al obtener contexto: {str(e)}")
    

@router.delete("/context/{business_id}")
async def clear_all_telegram_contexts(
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Limpia TODOS los contextos de conversación de un negocio específico.
    ⚠️ USAR CON PRECAUCIÓN: Esto eliminará todas las conversaciones activas.
    
    NOTA: Esta operación busca claves en Redis por patrón, lo cual requiere
    acceso directo al cliente Redis. El servicio conversation_context_service
    gestiona contextos individuales por chat_id.
    """
    # Verificar que el negocio existe
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        raise HTTPException(status_code=404, detail="Negocio no encontrado")
    
    if not conversation_context_service.redis_client:
        raise HTTPException(status_code=503, detail="Redis no disponible")
    
    try:
        redis_client = conversation_context_service.redis_client
        
        # Buscar todas las claves relacionadas con chats
        # NOTA: En una arquitectura multi-tenant más robusta, se debería
        # mantener un registro de chat_ids por business_id para evitar
        # escanear todas las claves de Redis
        patterns = [
            "conversation_context:*",
            "manual_order_mode:*",
            "pending_order:*"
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
        
        _logger.warning(
            f"⚠️ LIMPIEZA MASIVA: {total_deleted} claves eliminadas "
            f"(operación solicitada para negocio {business_id})"
        )
        
        return {
            "status": "⚠️ Limpieza masiva completada",
            "business_id": business_id,
            "business_name": business.name,
            "total_keys_deleted": total_deleted,
            "deleted_by_type": deleted_by_type,
            "warning": "Se eliminaron TODOS los contextos en Redis. Esta operación no es multi-tenant segura.",
            "message": f"Contextos globales eliminados (solicitado para '{business.name}')"
        }
    
    except Exception as e:
        _logger.error(f"Error en limpieza masiva de contextos: {e}")
        raise HTTPException(status_code=500, detail=f"Error al limpiar contextos: {str(e)}")


@router.get("/health")
async def telegram_service_health():
    """
    Health check del servicio de contexto conversacional
    """
    health_status = conversation_context_service.health_check()
    
    status_code = status.HTTP_200_OK if health_status["status"] == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE
    
    return {
        "service": "telegram_context",
        **health_status
    }