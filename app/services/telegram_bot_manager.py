from typing import Dict, Optional, List
from dataclasses import dataclass

from app.database import get_database
from app.models.business import Business, BusinessStatus
from app.config import settings

import asyncio
import httpx
import logging

_logger = logging.getLogger(__name__)

active_bots: Dict[int, 'BotInstance'] = {}

active_polling_tasks: Dict[int, asyncio.Task] = {}

@dataclass
class BotInstance:
    business_id: int
    name: str
    token: str
    webhook_url: Optional[str]
    welcome_message: str
    chatbot_enabled: bool
    telegram_api_url: str
    
    def __post_init__(self):
        self.telegram_api_url = f"https://api.telegram.org/bot{self.token}"

class TelegramBotManager:
    """Gestor centralizado para el ciclo de vida de bots en Telegram"""

    @staticmethod
    def load_active_businesses() -> List[BotInstance]:
        """Carga todos los negocios activos con bots configurados desde la base de datos"""
        db = next(get_database())
        try:
            businesses = db.query(Business).filter(
                Business.status == BusinessStatus.ACTIVE,
                Business.telegram_bot_token.isnot(None),
                Business.chatbot_enabled == True
            ).all()
            
            bot_instances = []
            for business in businesses:
                if business.telegram_bot_token:
                    bot_instance = BotInstance(
                        business_id=business.id,
                        name=business.name,
                        token=business.telegram_bot_token,
                        webhook_url=business.telegram_webhook_url,
                        welcome_message=business.welcome_message,
                        chatbot_enabled=business.chatbot_enabled,
                        telegram_api_url=""  # Se establece en __post_init__
                    )
                    bot_instances.append(bot_instance)
                    
            _logger.info(f"Cargados {len(bot_instances)} bots activos desde la base de datos")
            return bot_instances
            
        except Exception as e:
            _logger.info(f"Error al cargar negocios desde la base de datos: {e}")
            return []
        finally:
            db.close()

    @staticmethod
    def get_business_by_token(token: str) -> Optional[Business]:
        """Obtiene un negocio por su token de bot"""
        db = next(get_database())
        try:
            return db.query(Business).filter(
                Business.telegram_bot_token == token,
                Business.status == BusinessStatus.ACTIVE
            ).first()
        finally:
            db.close()

    @staticmethod
    def get_business_config(business_id: int) -> Optional[BotInstance]:
        """Obtiene la configuración de un bot específico"""
        return active_bots.get(business_id)
    
    @staticmethod
    async def reload_bot_configs():
        """Recarga las configuraciones de bots desde la base de datos"""
        global active_bots
        bot_instances = TelegramBotManager.load_active_businesses()
        
        # Actualizar cache de bots activos
        new_active_bots = {bot.business_id: bot for bot in bot_instances}

        # Detener polling de bots que ya no están activos
        for business_id in list(active_polling_tasks.keys()):
            if business_id not in new_active_bots:
                task = active_polling_tasks.pop(business_id)
                task.cancel()
                _logger.info(f"Polling detenido para bot ID {business_id}")

        # IMPORTANTE: Actualizar el diccionario existente en lugar de reasignar
        # Esto mantiene las referencias en otros módulos
        active_bots.clear()
        active_bots.update(new_active_bots)
        _logger.info(f"Configuraciones de bots recargadas: {list(active_bots.keys())}")
        _logger.info(f"[RELOAD DEBUG] active_bots id: {id(active_bots)}, contenido: {list(active_bots.keys())}")

    @staticmethod
    async def setup_webhook(bot_instance: BotInstance, webhook_base_url: str) -> bool:
        """Configura webhook para un bot específico"""
        webhook_url = f"{webhook_base_url}/api/v1/telegram/webhook/{bot_instance.business_id}"
        
        try:
            async with httpx.AsyncClient() as client:
                url = f"{bot_instance.telegram_api_url}/setWebhook"
                payload = {
                    "url": webhook_url,
                    "allowed_updates": ["message", "callback_query"],
                    "drop_pending_updates": True
                }
                
                response = await client.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
                
                if result.get("ok"):
                    _logger.info(f"Webhook configurado para {bot_instance.name}: {webhook_url}")
                    return True
                else:
                    _logger.error(f"Error configurando webhook para {bot_instance.name}: {result}")
                    return False
                    
        except Exception as e:
            _logger.error(f"Error al configurar webhook para {bot_instance.name}: {e}")
            return False
        
    @staticmethod
    async def remove_webhook(bot_instance: BotInstance) -> bool:
        """Elimina webhook para un bot específico"""
        try:
            async with httpx.AsyncClient() as client:
                url = f"{bot_instance.telegram_api_url}/deleteWebhook"
                payload = {"drop_pending_updates": True}
                
                response = await client.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
                
                if result.get("ok"):
                    _logger.info(f"Webhook eliminado para {bot_instance.name}")
                    return True
                else:
                    _logger.error(f"Error eliminando webhook para {bot_instance.name}: {result}")
                    return False
                    
        except Exception as e:
            _logger.error(f"Error al eliminar webhook para {bot_instance.name}: {e}")
            return False
        
    @staticmethod
    async def get_webhook_info(bot_instance: BotInstance) -> Optional[Dict]:
        """Obtiene información del webhook configurado"""
        try:
            async with httpx.AsyncClient() as client:
                url = f"{bot_instance.telegram_api_url}/getWebhookInfo"
                response = await client.get(url)
                response.raise_for_status()
                result = response.json()
                
                if result.get("ok"):
                    return result.get("result")
                    
        except Exception as e:
            _logger.error(f"Error obteniendo info de webhook para {bot_instance.name}: {e}")
            
        return None
    
    @staticmethod
    async def setup_all_webhooks(webhook_base_url: str):
        """Configura webhooks para todos los bots activos"""
        await TelegramBotManager.reload_bot_configs()
        
        if not active_bots:
            _logger.warning("No se encontraron bots activos para configurar webhooks")
            return
        
        success_count = 0
        for bot_instance in active_bots.values():
            if await TelegramBotManager.setup_webhook(bot_instance, webhook_base_url):
                success_count += 1
        
        _logger.info(f"Webhooks configurados exitosamente para {success_count}/{len(active_bots)} bots")

    @staticmethod
    async def remove_all_webhooks():
        """Elimina webhooks para todos los bots activos"""
        await TelegramBotManager.reload_bot_configs()

        for bot_instance in active_bots.values():
            await TelegramBotManager.remove_webhook(bot_instance)

    @staticmethod
    async def start_bot_polling(bot_instance: BotInstance, update_handler):
        """Inicia el proceso de Long Polling para un bot específico"""
        if not settings.USE_WEBHOOKS:
            _logger.info(f"Iniciando Long Polling para {bot_instance.name} (ID: {bot_instance.business_id})")
            
            update_offset = 0
            
            async with httpx.AsyncClient(timeout=40) as client:
                while True:
                    try:
                        # Verificar si el bot sigue activo en cada iteración
                        current_config = active_bots.get(bot_instance.business_id)
                        if not current_config:
                            _logger.info(f"Bot {bot_instance.name} ya no está activo. Deteniendo polling.")
                            break
                        
                        url = f"{bot_instance.telegram_api_url}/getUpdates"
                        params = {"offset": update_offset, "timeout": 30}
                        response = await client.get(url, params=params)
                        response.raise_for_status()
                        updates = response.json().get("result", [])

                        if updates:
                            for update in updates:
                                await update_handler(update, bot_instance)
                            update_offset = updates[-1]["update_id"] + 1
                            
                    except httpx.ReadTimeout:
                        continue
                    except httpx.HTTPError as e:
                        _logger.info(f"Error al obtener actualizaciones para {bot_instance.name}: {e}")
                        await asyncio.sleep(5)
                    except Exception as e:
                        _logger.info(f"Error inesperado en polling para {bot_instance.name}: {e}")
                        await asyncio.sleep(5)

    @staticmethod
    async def start_all_bots(update_handler):
        """Inicia todos los bots de Telegram activos"""
        # Cargar configuraciones desde la base de datos
        await TelegramBotManager.reload_bot_configs()
        
        if not active_bots:
            _logger.warning("No se encontraron bots activos en la base de datos")
            return

        if settings.USE_WEBHOOKS:
            await TelegramBotManager.setup_all_webhooks(settings.WEBHOOK_BASE_URL)
        else:

            for bot_instance in active_bots.values():
                if bot_instance.business_id not in active_polling_tasks:
                    task = asyncio.create_task(TelegramBotManager.start_bot_polling(bot_instance, update_handler))
                    active_polling_tasks[bot_instance.business_id] = task
                    _logger.info(f"Iniciado Long Polling para {bot_instance.name} (ID: {bot_instance.business_id})")

            _logger.info(f"Bots activos: {list(active_polling_tasks.keys())}")

    @staticmethod
    async def start_single_bot(business_id: int, update_handler):
        bot_instance = active_bots.get(business_id)
        if not bot_instance:
            _logger.warning(f"No se encontró bot activo con ID de negocio {business_id}")
            return
        
        if business_id in active_polling_tasks:
            _logger.info(f"El bot con ID de negocio {business_id} ya está en ejecución")
            return
        
        if settings.USE_WEBHOOKS:
            await TelegramBotManager.setup_webhook(bot_instance, settings.WEBHOOK_BASE_URL)
        else:
            task = asyncio.create_task(TelegramBotManager.start_bot_polling(bot_instance, update_handler))
            active_polling_tasks[business_id] = task
            _logger.info(f"Iniciado Long Polling para {bot_instance.name} (ID: {bot_instance.business_id})")

    @staticmethod
    async def periodic_config_reload():
        """Recarga periódicamente las configuraciones de bots desde la base de datos"""
        while True:
            try:
                await asyncio.sleep(300)  # Recargar cada 5 minutos
                await TelegramBotManager.reload_bot_configs()
            except Exception as e:
                _logger.info(f"Error en recarga periódica de configuraciones: {e}")

    @staticmethod
    def get_active_bot_status() -> Dict[int, Dict]:
        """Retorna el estado de todos los bots activos"""
        return {
            business_id: {
                "name": bot.name,
                "chatbot_enabled": bot.chatbot_enabled,
                "has_token": bool(bot.token)
            }
            for business_id, bot in active_bots.items()
        }