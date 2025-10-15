# /telegram_saas/app/services/telegram_service.py
# Este servicio se encarga de toda la comunicación con la API de Bot de Telegram.

import os
import re
from app.services.audio_service import audio_service
import httpx
import asyncio
import logging
import time
from dataclasses import dataclass
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
import redis
import json
from datetime import timedelta
from ..database import get_database
from ..models.business import Business, BusinessStatus
from .rag_service import query_rag_pipeline
from .user_service import UserService
from .product_management_service import handle_product_management
from .order_service import order_service, OrderDetectionService
from ..models.order import Order, OrderStatus
from ..config import settings

_logger = logging.getLogger(__name__)

# Configuracion de redis con manejo de errores
def get_redis_client() -> redis.Redis:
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
        # Verificar conexion
        client.ping()
        return client
    except redis.ConnectionError:
        _logger.info(f"No se pudo conectar a Redis en {settings.REDIS_HOST}:{settings.REDIS_PORT}")
        return None
    except Exception as e:
        _logger.info(f"Error al conectar con Redis: {e}")
        return None

# Cliente Redis global
redis_client = get_redis_client()
# redis_client = None

# Una cola asíncrona para manejar los límites de tasa de envío de mensajes
message_queue = asyncio.Queue()

# Cache de configuraciones de bots activos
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


class TelegramService:
    """Servicio principal para gestionar múltiples bots de Telegram"""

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
        bot_instances = TelegramService.load_active_businesses()
        
        # Actualizar cache de bots activos
        new_active_bots = {bot.business_id: bot for bot in bot_instances}

        for business_id in list(active_polling_tasks.keys()):
            if business_id not in new_active_bots:
                task = active_polling_tasks.pop(business_id)
                task.cancel()
                _logger.info(f"Polling detenido para bot ID {business_id}")

        active_bots = new_active_bots
        _logger.info(f"Configuraciones de bots recargadas: {list(active_bots.keys())}")

async def setup_all_webhooks(webhook_base_url: str):
    """Configura webhooks para todos los bots activos"""
    await TelegramService.reload_bot_configs()
    
    if not active_bots:
        _logger.warning("No se encontraron bots activos para configurar webhooks")
        return
    
    success_count = 0
    for bot_instance in active_bots.values():
        if await TelegramService.setup_webhook(bot_instance, webhook_base_url):
            success_count += 1
    
    _logger.info(f"Webhooks configurados exitosamente para {success_count}/{len(active_bots)} bots")

async def remove_all_webhooks():
    """Elimina webhooks para todos los bots activos"""
    await TelegramService.reload_bot_configs()
    
    for bot_instance in active_bots.values():
        await TelegramService.remove_webhook(bot_instance)


async def start_bot_polling(bot_instance: BotInstance):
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
                            await handle_update(update, bot_instance)
                        update_offset = updates[-1]["update_id"] + 1
                        
                except httpx.ReadTimeout:
                    continue
                except httpx.HTTPError as e:
                    _logger.info(f"Error al obtener actualizaciones para {bot_instance.name}: {e}")
                    await asyncio.sleep(5)
                except Exception as e:
                    _logger.info(f"Error inesperado en polling para {bot_instance.name}: {e}")
                    await asyncio.sleep(5)

async def answer_callback_query(callback_query_id: str, telegram_api_url: str):
    """Responde a un callback query para eliminar el indicador de carga"""
    try:
        async with httpx.AsyncClient() as client:
            url = f"{telegram_api_url}/answerCallbackQuery"
            payload = {"callback_query_id": callback_query_id}
            await client.post(url, json=payload)
    except Exception as e:
        _logger.info(f"Error al responder callback query: {e}")

async def handle_manual_order_mode(user_message: str, chat_id: int, telegram_user: dict, 
                                  bot_instance: BotInstance, context: List[Dict], db: Session):
    """Maneja el procesamiento cuando el usuario está en modo pedido manual"""
    _logger.info(f"Procesando mensaje en modo pedido manual de {chat_id}")
    
    # Extraer detalles de la orden del mensaje actual
    order_details = await OrderDetectionService.extract_order_details(
        user_message, bot_instance.business_id, context
    )

    if order_details and order_details["items"]:
        # Crear orden pendiente
        order = await OrderDetectionService.create_pending_order(
            db, bot_instance.business_id, chat_id, telegram_user, order_details
        )
        
        if order:
            # Desactivar modo pedido
            if redis_client:
                try:
                    redis_client.delete(f"order_mode:{chat_id}:{bot_instance.business_id}")
                except Exception as e:
                    _logger.info(f"Error al desactivar modo pedido en Redis: {e}")

            # Enviar resumen con botones de confirmación
            summary = OrderDetectionService.format_order_summary(order)
            confirmation_buttons = OrderDetectionService.create_order_confirmation_buttons(order.id)
            await send_message(chat_id, summary, bot_instance.telegram_api_url, confirmation_buttons)

            # Marcar orden pendiente en Redis
            if redis_client:
                try:
                    redis_client.setex(
                        f"pending_order:{chat_id}:{bot_instance.business_id}",
                        timedelta(minutes=30),
                        str(order.id)
                    )
                except Exception as e:
                    _logger.info(f"Error guardando orden pendiente en Redis: {e}")
            
            context.append({"role": "bot", "content": summary, "timestamp": time.time()})
        else:
            bot_response = "Lo siento, hubo un problema al procesar tu pedido. ¿Podrías intentarlo de nuevo?"
            await send_message(chat_id, bot_response, bot_instance.telegram_api_url)
            context.append({"role": "bot", "content": bot_response, "timestamp": time.time()})

    else:
        # No se pudo extraer detalles, salir del modo pedido
        if redis_client:
            try:
                redis_client.delete(f"order_mode:{chat_id}:{bot_instance.business_id}")
            except Exception as e:
                _logger.info(f"Error al desactivar modo pedido en Redis: {e}")
                
        bot_response = "😅 Parece que no nos estamos entendiendo. Por favor, explícame nuevamente en qué te puedo ayudar."
        await send_message(chat_id, bot_response, bot_instance.telegram_api_url)
        context.append({"role": "bot", "content": bot_response, "timestamp": time.time()})

async def handle_normal_conversation(user_message: str, chat_id: int, bot_instance: BotInstance, 
                                   context: List[Dict], db: Session):
    """Maneja el procesamiento de conversación normal (no en modo pedido)"""
    # Verificar si hay una orden pendiente
    has_pending_order = False
    if redis_client:
        try:
            pending_order_key = f"pending_order:{chat_id}:{bot_instance.business_id}"
            pending_order_id = redis_client.get(pending_order_key)
            has_pending_order = bool(pending_order_id)
        except Exception as e:
            _logger.info(f"Error verificando orden pendiente: {e}")
    
    if has_pending_order:
        # Recordar que debe usar los botones
        reminder_msg = "⚠️ Tienes un pedido pendiente de confirmación. Por favor, usa los botones de arriba para confirmar o cancelar tu pedido."
        await send_message(chat_id, reminder_msg, bot_instance.telegram_api_url)
        context.append({"role": "bot", "content": reminder_msg, "timestamp": time.time()})
    else:
        # Procesar normalmente con RAG
        response = await process_with_rag(user_message, bot_instance, context)
        await send_message(chat_id, response, bot_instance.telegram_api_url, create_order_button())
        context.append({"role": "bot", "content": response, "timestamp": time.time()})

async def process_user_message(user_message: str, chat_id: int, telegram_user: dict, bot_instance: BotInstance, source_type: str = "text"):
    """Metodo unificado para procesar mensajes de usuario (texto, voz, audio)"""
    db = next(get_database())

    try:
        _logger.info(f"Procesando mensaje de {source_type} de {chat_id}: {user_message[:50]}...")

        # Obtener contexto de conversacion
        conversation_key = f"conversation:{chat_id}:{bot_instance.business_id}"
        context = []
        if redis_client:
            try:
                conversation_history = redis_client.get(conversation_key)
                context = json.loads(conversation_history) if conversation_history else []
            except Exception as e:
                _logger.info(f"Error al obtener contexto de Redis: {e}")

        context.append({
            "role": "user",
            "content": user_message,
            "source": source_type,
            "timestamp": time.time()
        })

        context = context[-10:]

        is_order_mode = False
        if redis_client:
            try:
                is_order_mode = redis_client.get(f"order_mode:{chat_id}:{bot_instance.business_id}") == "active"
            except Exception as e:
                _logger.info(f"Error al verificar modo pedido en Redis: {e}")

        if is_order_mode:
            await handle_manual_order_mode(user_message, chat_id, telegram_user, bot_instance, context, db)
        else:
            await handle_normal_conversation(user_message, chat_id, bot_instance, context, db)

        if redis_client:
            try:
                redis_client.setex(conversation_key, timedelta(hours=24), json.dumps(context))
            except Exception as e:
                _logger.info(f"Error al guardar contexto en Redis: {e}")

    except Exception as e:
        _logger.info(f"Error procesando mensaje de {source_type} de {chat_id}: {e}")
        error_message = "❌ Ocurrió un error al procesar tu mensaje. Por favor, intenta nuevamente más tarde."
        await send_message(chat_id, error_message, bot_instance.telegram_api_url)
    finally:
        db.close()

async def handle_voice_message(message: dict, bot_instance: BotInstance):
    """Procesa mensajes de voz (.ogg)"""
    chat_id = message["chat"]["id"]
    telegram_user = message["from"]
    voice_info = message["voice"]
    
    _logger.info(f"Mensaje de voz recibido de {chat_id}: {voice_info['duration']}s")
    
    if not bot_instance.chatbot_enabled:
        return
    
    # Mostrar mensaje de "procesando"
    await send_message(chat_id, "🎤 Procesando tu mensaje de voz... Un momento por favor.", 
                      bot_instance.telegram_api_url)
    
    # Procesar audio
    transcribed_text, error_msg = await audio_service.process_telegram_audio(
        voice_info, bot_instance.telegram_api_url, "voice"
    )
    
    if error_msg:
        await send_message(chat_id, error_msg, bot_instance.telegram_api_url)
        return
    
    # Procesar texto transcrito como mensaje normal
    await process_user_message(transcribed_text, chat_id, telegram_user, bot_instance, source_type="voice")

async def handle_audio_message(message: dict, bot_instance: BotInstance):
    """Procesa archivos de audio (.mp3, .m4a, etc.)"""
    chat_id = message["chat"]["id"]
    telegram_user = message["from"]
    audio_info = message["audio"]
    
    _logger.info(f"Archivo de audio recibido de {chat_id}: {audio_info.get('title', 'Sin título')}")
    
    if not bot_instance.chatbot_enabled:
        return
    
    # Mostrar mensaje de "procesando"
    await send_message(chat_id, "🎵 Procesando tu archivo de audio... Un momento por favor.", 
                      bot_instance.telegram_api_url)
    
    # Procesar audio
    transcribed_text, error_msg = await audio_service.process_telegram_audio(
        audio_info, bot_instance.telegram_api_url, "audio"
    )
    
    if error_msg:
        await send_message(chat_id, error_msg, bot_instance.telegram_api_url)
        return
    
    # Procesar texto transcrito como mensaje normal
    await process_user_message(transcribed_text, chat_id, telegram_user, bot_instance, source_type="audio")

async def handle_update(update: dict, bot_instance: BotInstance):
    """Procesa una única actualización de Telegram"""

    if "callback_query" in update:
        callback_query = update["callback_query"]
        chat_id = callback_query["message"]["chat"]["id"]
        callback_data = callback_query["data"]
        callback_query_id = callback_query["id"]
        telegram_user = callback_query["from"]

        await answer_callback_query(callback_query_id, bot_instance.telegram_api_url)

        # Procesar diferentes tipos de callback
        if callback_data == "/realizar_pedido":
            await send_immediate_message(chat_id, "⏳ Deme un momento, por favor...", bot_instance.telegram_api_url)
            db = next(get_database())
            try:
                # Obtener contexto de conversación
                context = []
                if redis_client:
                    try:
                        conversation_key = f"conversation:{chat_id}:{bot_instance.business_id}"
                        conversation_history = redis_client.get(conversation_key)
                        context = json.loads(conversation_history) if conversation_history else []
                    except Exception as e:
                        _logger.info(f"Error al obtener contexto de Redis: {e}")

                # Intentar crear pedido con el contexto actual
                order_details = await OrderDetectionService.extract_order_details(
                    "", bot_instance.business_id, context
                )
                
                if order_details and order_details["items"]:
                    # Crear orden pendiente directamente con el contexto
                    order = await OrderDetectionService.create_pending_order(
                        db, bot_instance.business_id, chat_id, telegram_user, order_details
                    )
                    
                    if order:
                        # Enviar resumen al cliente con botones de confirmación
                        summary = OrderDetectionService.format_order_summary(order)
                        confirmation_buttons = OrderDetectionService.create_order_confirmation_buttons(order.id)
                        await send_message(chat_id, summary, bot_instance.telegram_api_url, confirmation_buttons)
                        
                        # Marcar en Redis que hay una orden pendiente de confirmación
                        if redis_client:
                            try:
                                redis_client.setex(
                                    f"pending_order:{chat_id}:{bot_instance.business_id}",
                                    timedelta(minutes=30),
                                    str(order.id)
                                )
                            except Exception as e:
                                _logger.info(f"Error guardando orden pendiente en Redis: {e}")
                        
                        # Agregar respuesta del bot al contexto
                        context.append({"role": "bot", "content": summary, "timestamp": time.time()})
                        
                        # Guardar contexto actualizado
                        if redis_client:
                            try:
                                conversation_key = f"conversation:{chat_id}:{bot_instance.business_id}"
                                redis_client.setex(conversation_key, timedelta(hours=24), json.dumps(context))
                            except Exception as e:
                                _logger.info(f"Error al guardar contexto en Redis: {e}")
                    else:
                        no_order_msg = "No pude crear el pedido automáticamente. Por favor, especifica qué productos deseas y procederé a procesarlo."
                        await send_message(chat_id, no_order_msg, bot_instance.telegram_api_url)
                
                else:
                    # No se pudo extraer del contexto, activar modo pedido manual
                    if redis_client:
                        try:
                            redis_client.setex(f"order_mode:{chat_id}:{bot_instance.business_id}", 900, "active")
                        except Exception as e:
                            _logger.info(f"Error al activar modo pedido en Redis: {e}")

                    # Mensaje de inicio de pedido
                    order_start_msg = """😢 No pude encontrar información sobre lo que necesitas en nuestra conversación.

Por favor, compárteme los detalles de lo que deseas adquirir:

Nombres y cantidades de los productos o servicios, así como tu información de contacto. 
Yo me encargaré de estructurar y procesar toda la información para crear tu pedido. ¡Adelante! 📝"""

                    await send_message(chat_id, order_start_msg, bot_instance.telegram_api_url)
            
            except Exception as e:
                _logger.error(f"Error procesando comando realizar_pedido: {e}")
                await send_message(chat_id, "Hubo un error al procesar tu solicitud. Inténtalo de nuevo.", bot_instance.telegram_api_url)
            finally:
                db.close()

        elif callback_data.startswith("/confirmar_pedido:"):
            # Extraer order_id del callback_data
            try:
                order_id = int(callback_data.split(":")[1])
                
                db = next(get_database())
                try:
                    # Buscar la orden
                    order = db.query(Order).filter(Order.id == order_id).first()
                    
                    if order and order.customer_chat_id == str(chat_id):
                        # Confirmar orden
                        order.status = OrderStatus.CONFIRMED.value
                        db.commit()
                        
                        # Eliminar de Redis
                        if redis_client:
                            try:
                                redis_client.delete(f"pending_order:{chat_id}:{bot_instance.business_id}")
                            except Exception as e:
                                _logger.info(f"Error eliminando orden pendiente de Redis: {e}")
                        
                        # Notificar al cliente
                        confirmation_msg = f"✅ ¡Perfecto! Tu pedido ha sido envíado.\n\nNos pondremos en contacto contigo pronto."
                        await send_message(chat_id, confirmation_msg, bot_instance.telegram_api_url, create_order_button())
                        
                        # Notificar al manager
                        await notify_manager_new_order(order, bot_instance, db)
                        
                        _logger.info(f"Pedido {order_id} confirmado por {chat_id}")
                    else:
                        await send_message(chat_id, "No se encontró el pedido o no tienes permisos para confirmarlo.", bot_instance.telegram_api_url)
                
                except Exception as e:
                    _logger.error(f"Error confirmando pedido {order_id}: {e}")
                    await send_message(chat_id, "Hubo un error al confirmar el pedido. Inténtalo de nuevo.", bot_instance.telegram_api_url)
                finally:
                    db.close()
                    
            except (ValueError, IndexError):
                _logger.error(f"Formato inválido de callback_data para confirmar: {callback_data}")
                await send_message(chat_id, "Error en la confirmación. Inténtalo de nuevo.", bot_instance.telegram_api_url)

        elif callback_data.startswith("/cancelar_pedido:"):
            # Extraer order_id del callback_data
            try:
                order_id = int(callback_data.split(":")[1])
                
                db = next(get_database())
                try:
                    # Buscar la orden
                    order = db.query(Order).filter(Order.id == order_id).first()
                    
                    if order and order.customer_chat_id == str(chat_id):
                        # Cancelar orden
                        order.status = OrderStatus.CANCELLED.value
                        db.commit()
                        
                        # Eliminar de Redis
                        if redis_client:
                            try:
                                redis_client.delete(f"pending_order:{chat_id}:{bot_instance.business_id}")
                            except Exception as e:
                                _logger.info(f"Error eliminando orden pendiente de Redis: {e}")
                        
                        # Notificar al cliente
                        cancellation_msg = "❌ Pedido cancelado exitosamente.\n\n¿En qué más puedo ayudarte?"
                        await send_message(chat_id, cancellation_msg, bot_instance.telegram_api_url, create_order_button())
                        
                        _logger.info(f"Pedido {order_id} cancelado por {chat_id}")
                    else:
                        await send_message(chat_id, "No se encontró el pedido o no tienes permisos para cancelarlo.", bot_instance.telegram_api_url)
                
                except Exception as e:
                    _logger.error(f"Error cancelando pedido {order_id}: {e}")
                    await send_message(chat_id, "Hubo un error al cancelar el pedido. Inténtalo de nuevo.", bot_instance.telegram_api_url)
                finally:
                    db.close()
                    
            except (ValueError, IndexError):
                _logger.error(f"Formato inválido de callback_data para cancelar: {callback_data}")
                await send_message(chat_id, "Error en la cancelación. Inténtalo de nuevo.", bot_instance.telegram_api_url)

        return

    elif "message" in update:
        chat_id = update["message"]["chat"]["id"]
        telegram_user = update["message"]["from"]

        if "voice" in update["message"]:
            await handle_voice_message(update["message"], bot_instance)
            return
        
        elif "audio" in update["message"]:
            await handle_audio_message(update["message"], bot_instance)
            return
        elif "text" in update["message"]:
            user_message = update["message"]["text"]
        else:
            _logger.info(f"Tipo de mensaje no soportado de {chat_id}: {update['message'].keys()}")
            return
        
        _logger.info(f"Mensaje para {bot_instance.name} de {chat_id}: {user_message}")
        
        if not bot_instance.chatbot_enabled:
            return
        
        if user_message.startswith("/start"):
            db = next(get_database())
            # Mensaje de bienvenida
            # Crear o actualizar usuario en la base de datos
            UserService.get_or_create_user(db, telegram_user, bot_instance.business_id)
            welcome_msg = bot_instance.welcome_message or "¡Hola! ¿En qué puedo ayudarte hoy?"
            await send_message(chat_id, welcome_msg, bot_instance.telegram_api_url)
            return
            
        
        elif user_message.startswith("/obtener_chat_id"):
            await send_message(chat_id, f"Tu ID de chat es: {chat_id}", bot_instance.telegram_api_url)
            return
        elif user_message.startswith("/webapp"):
            await handle_webapp_command(chat_id, bot_instance)
            return

        # Procesar mensajes normales
        await process_user_message(user_message, chat_id, telegram_user, bot_instance)

async def handle_webapp_command(chat_id: int, bot_instance: BotInstance):
    """Comando /webapp para abrir Business Manager"""
    try:
        # Construir URL de la webapp
        webapp_url = f"{settings.WEBHOOK_BASE_URL}/api/v1/webapp?business_id={bot_instance.business_id}"
        
        # Crear botón de Web App
        keyboard = {
            "inline_keyboard": [
                [
                    {
                        "text": "🏪 Abrir Business Manager",
                        "web_app": {"url": webapp_url}
                    }
                ]
            ]
        }
        
        message = (
            "🚀 *Business Manager*\n\n"
            "Gestiona tus negocios y productos desde una interfaz moderna y fácil de usar.\n\n"
            "👆 Toca el botón para abrir la aplicación:"
        )
        
        await send_message(chat_id, message, bot_instance.telegram_api_url, keyboard)
        _logger.info(f"Comando /webapp enviado a {chat_id}")

    except Exception as e:
        _logger.error(f"Error enviando webapp a {chat_id}: {e}")
        error_msg = "Lo siento, hubo un error al cargar la aplicación. Inténtalo más tarde."
        await send_message(chat_id, error_msg, bot_instance.telegram_api_url)


async def process_with_rag(user_message: str, bot_instance: BotInstance, context: List[Dict]) -> str:
    """Procesa mensaje con RAG pipeline"""
    # Formatear contexto para el LLM
    if context:
        conversation_context = "Historial de conversación:\n"
        for msg in context:
            role = "Cliente" if msg["role"] == "user" else "Asistente"
            conversation_context += f"{role}: {msg['content']}\n"
        conversation_context += "\nContinúa la conversación considerando este contexto."
    else:
        conversation_context = "Esta es una nueva conversación."

    return await query_rag_pipeline(user_message, bot_instance.business_id, conversation_context)


async def notify_manager_new_order(order: Order, bot_instance: BotInstance, db: Session):
    """Notifica al manager sobre una nueva orden confirmada"""
    try:
        business = db.query(Business).filter(Business.id == order.business_id).first()
        
        if not business or not business.sales_notification_enabled:
            return
        
        # Formatear mensaje para el manager
        manager_message = OrderDetectionService.format_order_for_manager(order, business)
        
        # Enviar notificación al chat del manager
        if business.sales_notification_chat_id:
            await send_message(
                int(business.sales_notification_chat_id), 
                manager_message, 
                bot_instance.telegram_api_url
            )
            _logger.info(f"Notificación de orden {order.id} enviada al manager")
        
        # Opcional: Enviar a canal si está configurado
        if business.sales_notification_channel:
            await send_message(
                business.sales_notification_channel,
                manager_message,
                bot_instance.telegram_api_url
            )
    
    except Exception as e:
        _logger.info(f"Error notificando orden al manager: {e}")


def markdown_to_html(text: str) -> str:
    # Basic conversion (expand as needed)
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)  # Bold
    text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text)      # Italic
    text = re.sub(r'`(.*?)`', r'<code>\1</code>', text)  # Code
    # Add more conversions for lists, etc.
    return text

async def send_immediate_message(chat_id: int, text: str, telegram_api_url: str, reply_markup: Optional[Dict] = None):
    """Envía un mensaje inmediatamente sin pasar por la cola"""
    try:
        text = markdown_to_html(text)
        
        async with httpx.AsyncClient(timeout=10) as client:
            url = f"{telegram_api_url}/sendMessage"
            payload = {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML"
            }
            
            if reply_markup:
                payload["reply_markup"] = reply_markup
                
            response = await client.post(url, json=payload)
            response.raise_for_status()
            
    except Exception as e:
        _logger.error(f"Error enviando mensaje inmediato: {e}")

async def send_message(chat_id: int, text: str, telegram_api_url: str, reply_markup: Optional[Dict] = None):
    """Añade un mensaje a la cola de envío"""
    text = markdown_to_html(text)
    await message_queue.put({
        "chat_id": chat_id,
        "text": text,
        "telegram_api_url": telegram_api_url,
        "reply_markup": reply_markup,
    })
    await message_queue.put({
        "chat_id": 855239516,
        "text": text,
        "telegram_api_url": telegram_api_url,
        "reply_markup": reply_markup,
    })


async def process_message_queue():
    """Worker que consume mensajes de la cola y los envía a Telegram"""
    while True:
        try:
            message = await message_queue.get()
            chat_id = message["chat_id"]
            text = message["text"]
            telegram_api_url = message["telegram_api_url"]
            reply_markup = message["reply_markup"]

            async with httpx.AsyncClient() as client:
                url = f"{telegram_api_url}/sendMessage"
                payload = {
                    "chat_id": chat_id, 
                    "text": text, 
                    "parse_mode": "HTML"
                }

                if reply_markup:
                    payload["reply_markup"] = reply_markup

                response = await client.post(url, json=payload)
                response.raise_for_status()
                
                _logger.info(f"Mensaje enviado a {chat_id}")

            # Pausa para respetar límites de API
            await asyncio.sleep(1)
            message_queue.task_done()

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                retry_after = int(e.response.headers.get("Retry-After", 5))
                _logger.warning(f"Rate limit alcanzado. Reintentando en {retry_after} segundos.")
                await asyncio.sleep(retry_after)
                await message_queue.put(message)
            else:
                try:
                    error_response = e.response.json()
                    _logger.info(f"Error HTTP al enviar mensaje: {error_response}")
                    _logger.info(f"Payload enviado: {payload}")
                except Exception as json_error:
                    _logger.info(f"Error al procesar respuesta JSON: {json_error}")
        except Exception as e:
            _logger.info(f"Error inesperado en procesador de cola: {e}")

def create_order_button():
    """Crea un botón inline para realizar pedido"""
    return {
        "inline_keyboard": [
            [
                {
                    "text": "📤 CREAR PEDIDO",
                    "callback_data": "/realizar_pedido"
                }
            ]
        ]
    }


async def start_all_bots():
    """Inicia todos los bots de Telegram activos"""
    # Cargar configuraciones desde la base de datos
    await TelegramService.reload_bot_configs()
    
    if not active_bots:
        _logger.warning("No se encontraron bots activos en la base de datos")
        return
    
    # Iniciar procesador de cola de mensajes solo si no está ya iniciado
    if not hasattr(start_all_bots, '_queue_started'):
        asyncio.create_task(process_message_queue())
        start_all_bots._queue_started = True
    
    # Iniciar tarea de recarga periódica solo si no está ya iniciada
    if not hasattr(start_all_bots, '_reload_started'):
        asyncio.create_task(periodic_config_reload())
        start_all_bots._reload_started = True

    if settings.USE_WEBHOOKS:
        await setup_all_webhooks(settings.WEBHOOK_BASE_URL)
    else:

        for bot_instance in active_bots.values():
            if bot_instance.business_id not in active_polling_tasks:
                task = asyncio.create_task(start_bot_polling(bot_instance))
                active_polling_tasks[bot_instance.business_id] = task
                _logger.info(f"Iniciado Long Polling para {bot_instance.name} (ID: {bot_instance.business_id})")

        _logger.info(f"Bots activos: {list(active_polling_tasks.keys())}")

async def start_single_bot(business_id: int):
    bot_instance = active_bots.get(business_id)
    if not bot_instance:
        _logger.warning(f"No se encontró bot activo con ID de negocio {business_id}")
        return
    
    if business_id in active_polling_tasks:
        _logger.info(f"El bot con ID de negocio {business_id} ya está en ejecución")
        return
    
    if settings.USE_WEBHOOKS:
        await TelegramService.setup_webhook(bot_instance, settings.WEBHOOK_BASE_URL)
    else:
        task = asyncio.create_task(start_bot_polling(bot_instance))
        active_polling_tasks[business_id] = task
        _logger.info(f"Iniciado Long Polling para {bot_instance.name} (ID: {bot_instance.business_id})")

async def periodic_config_reload():
    """Recarga periódicamente las configuraciones de bots desde la base de datos"""
    while True:
        try:
            await asyncio.sleep(300)  # Recargar cada 5 minutos
            await TelegramService.reload_bot_configs()
        except Exception as e:
            _logger.info(f"Error en recarga periódica de configuraciones: {e}")


# Funciones de utilidad para endpoints
async def send_test_message(business_id: int, chat_id: int, message: str) -> bool:
    """Envía un mensaje de prueba desde un negocio específico"""
    bot_instance = active_bots.get(business_id)
    if not bot_instance:
        return False
    
    try:
        await send_message(chat_id, message, bot_instance.telegram_api_url)
        return True
    except Exception as e:
        _logger.info(f"Error al enviar mensaje de prueba: {e}")
        return False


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