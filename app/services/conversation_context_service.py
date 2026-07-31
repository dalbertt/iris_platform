"""
Conversation Context Service - Gestión de contexto conversacional en Redis
Responsabilidades:
- Almacenamiento y recuperación de historial de mensajes
- Gestión de TTL (30 días)
- Limitación de tamaño de contexto (últimos 10 mensajes)
- Gestión de modos especiales (pedido manual, órdenes pendientes)
"""

import json
import logging
import redis
from typing import List, Dict, Optional
from datetime import timedelta

from ..config import settings

_logger = logging.getLogger(__name__)


class ConversationContextService:
    """Servicio para gestionar contexto conversacional en Redis"""
    
    # Constantes de configuración
    MAX_CONTEXT_MESSAGES = 10
    CONTEXT_TTL_HOURS = 24 * 30  # 30 días
    
    def __init__(self):
        """Inicializa la conexión con Redis"""
        self.redis_client = self._get_redis_client()
    
    def _get_redis_client(self) -> Optional[redis.Redis]:
        """
        Establece conexión con Redis con manejo de errores
        Returns:
            Cliente Redis o None si falla la conexión
        """
        try:
            client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB,
                password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True,
            )
            client.ping()
            _logger.info(f"Conexión a Redis exitosa: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
            return client
        except redis.ConnectionError:
            _logger.warning(f"No se pudo conectar a Redis en {settings.REDIS_HOST}:{settings.REDIS_PORT}")
            return None
        except Exception as e:
            _logger.error(f"Error al conectar con Redis: {e}")
            return None
    
    # ==================== GESTIÓN DE CONTEXTO CONVERSACIONAL ====================
    
    def get_context(self, chat_id: int, messages_count: int = MAX_CONTEXT_MESSAGES) -> List[Dict]:
        """
        Obtiene el contexto conversacional de un chat
        Args:
            chat_id: ID del chat de Telegram
            messages_count: Número máximo de mensajes a recuperar. si es negativo, recupera todos.
        Returns:
            Lista de mensajes (dict con 'role' y 'content'), limitada a messages_count
        """
        if not self.redis_client:
            _logger.warning("Redis no disponible, retornando contexto vacío")
            return []
        
        try:
            key = f"conversation_context:{chat_id}"
            context_json = self.redis_client.get(key)
            
            if context_json:
                context = json.loads(context_json)
                if messages_count < 0:
                    _logger.debug(f"Contexto recuperado para {chat_id}: {len(context)} mensajes (sin límite)")
                    return context
                
                # Limitar a últimos N mensajes
                limited_context = context[-messages_count:] if len(context) > messages_count else context
                _logger.debug(f"Contexto recuperado para {chat_id}: {len(limited_context)} mensajes")
                return limited_context
            
            _logger.debug(f"No hay contexto previo para {chat_id}")
            return []
            
        except json.JSONDecodeError as e:
            _logger.error(f"Error decodificando JSON del contexto para {chat_id}: {e}")
            return []
        except Exception as e:
            _logger.error(f"Error obteniendo contexto para {chat_id}: {e}")
            return []
    
    def save_context(self, chat_id: int, context: List[Dict], max_messages: int = None) -> bool:
        """
        Guarda el contexto conversacional con TTL
        Args:
            chat_id: ID del chat de Telegram
            context: Lista de mensajes a guardar
            max_messages: Límite máximo de mensajes. Si es None, usa MAX_CONTEXT_MESSAGES.
                         Si es negativo, no aplica límite (guarda todos).
        Returns:
            True si se guardó exitosamente, False en caso contrario
        """
        if not self.redis_client:
            _logger.warning("Redis no disponible, no se guardó el contexto")
            return False
        
        try:
            # Determinar límite a aplicar
            if max_messages is None:
                max_messages = self.MAX_CONTEXT_MESSAGES
            
            # Limitar tamaño antes de guardar (si max_messages >= 0)
            if max_messages < 0:
                # Sin límite - guardar todos los mensajes
                limited_context = context
            else:
                limited_context = context[-max_messages:] if len(context) > max_messages else context
            
            key = f"conversation_context:{chat_id}"
            self.redis_client.set(
                key,
                json.dumps(limited_context, ensure_ascii=False),
                ex=timedelta(hours=self.CONTEXT_TTL_HOURS)
            )
            
            limit_info = "sin límite" if max_messages < 0 else f"límite: {max_messages}"
            _logger.debug(f"Contexto guardado para {chat_id}: {len(limited_context)} mensajes ({limit_info})")
            return True
            
        except Exception as e:
            _logger.error(f"Error guardando contexto para {chat_id}: {e}")
            return False
    
    def add_message(self, chat_id: int, role: str, content: str) -> bool:
        """
        Agrega un mensaje al contexto existente
        Args:
            chat_id: ID del chat de Telegram
            role: Rol del mensaje ('user' o 'assistant')
            content: Contenido del mensaje
        Returns:
            True si se agregó exitosamente
        """
        context = self.get_context(chat_id)
        context.append({"role": role, "content": content})
        return self.save_context(chat_id, context)
    
    def clear_context(self, chat_id: int) -> bool:
        """
        Limpia completamente el contexto conversacional de un chat
        Args:
            chat_id: ID del chat de Telegram
        Returns:
            True si se eliminó exitosamente
        """
        if not self.redis_client:
            _logger.warning("Redis no disponible, no se pudo limpiar contexto")
            return False
        
        try:
            key = f"conversation_context:{chat_id}"
            self.redis_client.delete(key)
            _logger.info(f"Contexto limpiado para {chat_id}")
            return True
            
        except Exception as e:
            _logger.error(f"Error limpiando contexto para {chat_id}: {e}")
            return False
    
    def get_formatted_context(self, chat_id: int, max_messages: int = 5) -> str:
        """
        Obtiene el contexto formateado como string para el LLM
        Args:
            chat_id: ID del chat de Telegram
            max_messages: Número máximo de mensajes a incluir
        Returns:
            String formateado con el historial de conversación
        """
        context = self.get_context(chat_id)
        
        if not context:
            return ""
        
        # Tomar solo los últimos N mensajes
        recent_context = context[-max_messages:]
        
        formatted = "\n".join([
            f"{msg['role'].capitalize()}: {msg['content']}"
            for msg in recent_context
        ])
        
        return formatted
    
    # ==================== UTILIDADES ====================
    
    def health_check(self) -> Dict[str, any]:
        """
        Verifica el estado de la conexión con Redis
        Returns:
            Dict con información del estado de salud
        """
        if not self.redis_client:
            return {
                "status": "unhealthy",
                "connected": False,
                "error": "No se pudo establecer conexión con Redis"
            }
        
        try:
            self.redis_client.ping()
            return {
                "status": "healthy",
                "connected": True,
                "host": settings.REDIS_HOST,
                "port": settings.REDIS_PORT
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "connected": False,
                "error": str(e)
            }
    
    def get_stats(self, chat_id: int) -> Dict[str, any]:
        """
        Obtiene estadísticas del contexto de un chat
        Args:
            chat_id: ID del chat de Telegram
        Returns:
            Dict con estadísticas
        """
        context = self.get_context(chat_id)
        
        return {
            "chat_id": chat_id,
            "message_count": len(context)
            # DEPRECATED: order_mode y pending_orders removidos (sistema pivotado a servicios)
        }

    # ==================== MODO MANUAL (HUMAN TAKEOVER) ====================

    def is_manual_mode(self, chat_id: str) -> bool:
        """
        Verifica si una conversación está en modo manual (bot pausado).
        Returns True si el agente humano tiene el control.
        """
        if not self.redis_client:
            return False
        try:
            return self.redis_client.exists(f"chat_manual:{chat_id}") == 1
        except Exception as e:
            _logger.error(f"Error verificando modo manual para {chat_id}: {e}")
            return False

    def set_manual_mode(self, chat_id: str, manual: bool) -> bool:
        """
        Activa o desactiva el modo manual para una conversación.
        Usa el mismo TTL que el contexto de conversación.
        """
        if not self.redis_client:
            _logger.warning("Redis no disponible, no se pudo cambiar modo manual")
            return False
        try:
            key = f"chat_manual:{chat_id}"
            if manual:
                self.redis_client.set(key, "1", ex=timedelta(hours=self.CONTEXT_TTL_HOURS))
                _logger.info(f"Modo manual ACTIVADO para {chat_id}")
            else:
                self.redis_client.delete(key)
                _logger.info(f"Modo manual DESACTIVADO para {chat_id}")
            return True
        except Exception as e:
            _logger.error(f"Error cambiando modo manual para {chat_id}: {e}")
            return False


# Instancia global del servicio
conversation_context_service = ConversationContextService()