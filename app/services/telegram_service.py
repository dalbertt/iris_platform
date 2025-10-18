# /telegram_saas/app/services/telegram_service.py
# Este servicio se encarga de toda la comunicación con la API de Bot de Telegram.

import asyncio
import json
import logging
import re
import redis
import httpx
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from datetime import timedelta

from ..database import get_database
from ..models.business import Business, BusinessStatus
from ..models.order import Order, OrderStatus
from ..config import settings
from app.services.telegram_bot_manager import BotInstance, TelegramBotManager, active_bots
from .rag_service import query_rag_pipeline
from .user_service import UserService
from .product_management_service import handle_product_management
from .order_service import order_service, OrderDetectionService
from app.services.audio_service import audio_service

_logger = logging.getLogger(__name__)

# ==================== REDIS CONNECTION ====================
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


redis_client = get_redis_client()

# ==================== MESSAGE QUEUE ====================
message_queue = asyncio.Queue()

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

# ==================== MESSAGE UTILITIES ====================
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
    _logger.info(f"Colocando mensaje en cola para {chat_id}")
    _logger.info(f"Mensaje: {text}")
    await message_queue.put({
        "chat_id": chat_id,
        "text": text,
        "telegram_api_url": telegram_api_url,
        "reply_markup": reply_markup,
    })

    if chat_id != 855239516:
        await message_queue.put({
            "chat_id": 855239516,
            "text": text,
            "telegram_api_url": telegram_api_url,
            "reply_markup": reply_markup,
        })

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


# ==================== CONTEXT MANAGEMENT ====================
def get_conversation_context(chat_id: int) -> List[Dict]:
    """Obtiene el contexto conversacional desde Redis"""
    if not redis_client:
        return []
    
    try:
        context_json = redis_client.get(f"conversation_context:{chat_id}")
        if context_json:
            context = json.loads(context_json)
            # Limitar a últimos 10 mensajes
            return context[-10:] if len(context) > 10 else context
        return []
    except Exception as e:
        _logger.error(f"Error obteniendo contexto para {chat_id}: {e}")
        return []
    
def save_conversation_context(chat_id: int, context: List[Dict]):
    """Guarda el contexto conversacional en Redis con TTL de 24h"""
    if not redis_client:
        return
    
    try:
        # Limitar tamaño antes de guardar
        context = context[-10:] if len(context) > 10 else context
        redis_client.set(
            f"conversation_context:{chat_id}",
            json.dumps(context),
            ex=timedelta(hours=24)
        )
    except Exception as e:
        _logger.error(f"Error guardando contexto para {chat_id}: {e}")

def clear_conversation_context(chat_id: int):
    """Limpia el contexto conversacional"""
    if not redis_client:
        return
    
    try:
        redis_client.delete(f"conversation_context:{chat_id}")
    except Exception as e:
        _logger.error(f"Error limpiando contexto para {chat_id}: {e}")


# ==================== ORDER MODE MANAGEMENT ====================
def set_manual_order_mode(chat_id: int, enabled: bool):
    """Activa/desactiva modo pedido manual"""
    if not redis_client:
        return
    
    try:
        if enabled:
            redis_client.set(f"manual_order_mode:{chat_id}", "1", ex=timedelta(hours=1))
        else:
            redis_client.delete(f"manual_order_mode:{chat_id}")
    except Exception as e:
        _logger.error(f"Error configurando modo pedido para {chat_id}: {e}")


def is_manual_order_mode(chat_id: int) -> bool:
    """Verifica si el usuario está en modo pedido manual"""
    if not redis_client:
        return False
    
    try:
        return redis_client.exists(f"manual_order_mode:{chat_id}") > 0
    except Exception as e:
        _logger.error(f"Error verificando modo pedido para {chat_id}: {e}")
        return False
    
def has_pending_order(chat_id: int) -> bool:
    """Verifica si hay una orden pendiente de confirmación"""
    if not redis_client:
        return False
    
    try:
        return redis_client.exists(f"pending_order:{chat_id}") > 0
    except Exception as e:
        _logger.error(f"Error verificando orden pendiente para {chat_id}: {e}")
        return False
    

# ==================== MESSAGE PROCESSORS ====================
async def process_user_message(user_message: str, chat_id: int, telegram_user: dict, 
                               bot_instance: BotInstance, source_type: str = "text"):
    """Método unificado para procesar mensajes de usuario (texto, voz, audio)"""
    db = next(get_database())

    try:

        # Obtener contexto conversacional
        context = get_conversation_context(chat_id)
        
        # Agregar mensaje del usuario al contexto
        context.append({"role": "user", "content": user_message})

        # Verificar modo pedido manual
        if is_manual_order_mode(chat_id):
            await handle_manual_order_mode(user_message, chat_id, telegram_user, bot_instance, context, db)
        else:
            await handle_normal_conversation(user_message, chat_id, bot_instance, context, db)

        # Guardar contexto actualizado
        save_conversation_context(chat_id, context)

    except Exception as e:
        _logger.error(f"Error procesando mensaje de usuario {chat_id}: {e}")
        await send_message(
            chat_id, 
            "Disculpa, hubo un error procesando tu mensaje. Por favor intenta de nuevo.", 
            bot_instance.telegram_api_url
        )
    finally:
        db.close()

async def handle_manual_order_mode(user_message: str, chat_id: int, telegram_user: dict, 
                                  bot_instance: BotInstance, context: List[Dict], db: Session):
    """Maneja el procesamiento cuando el usuario está en modo pedido manual"""
    _logger.info(f"Procesando mensaje en modo pedido manual de {chat_id}")
    
    # Extraer detalles de la orden del mensaje actual
    order_details = await OrderDetectionService.extract_order_details(
        user_message, bot_instance.business_id, context
    )

    if order_details and order_details["items"]:
        # Crear orden borrador
        order = await order_service.create_order_from_conversation(
            telegram_user_id=telegram_user["id"],
            business_id=bot_instance.business_id,
            order_details=order_details,
            db=db
        )

        if order:
            # Guardar orden pendiente en Redis
            if redis_client:
                redis_client.set(
                    f"pending_order:{chat_id}",
                    str(order.id),
                    ex=timedelta(hours=1)
                )

            # Mensaje con resumen y botones de confirmación
            summary = order_service.format_order_summary(order)
            buttons = {
                "inline_keyboard": [
                    [
                        {"text": "✅ Confirmar", "callback_data": f"/confirmar_pedido:{order.id}"},
                        {"text": "❌ Cancelar", "callback_data": f"/cancelar_pedido:{order.id}"}
                    ]
                ]
            }

            await send_message(chat_id, summary, bot_instance.telegram_api_url, buttons)
            context.append({"role": "assistant", "content": summary})
            
            # Salir del modo pedido manual
            set_manual_order_mode(chat_id, False)
        else:
            await send_message(
                chat_id,
                "No pude crear el pedido. Por favor verifica los productos y cantidades.",
                bot_instance.telegram_api_url
            )
    else:
        await send_message(
            chat_id,
            "No pude identificar productos en tu mensaje. Por favor especifica qué productos deseas ordenar.",
            bot_instance.telegram_api_url
        )


async def handle_normal_conversation(user_message: str, chat_id: int, bot_instance: BotInstance, 
                                   context: List[Dict], db: Session):
    """Maneja el procesamiento de conversación normal (no en modo pedido)"""
    # Verificar si hay una orden pendiente
    pending_order = has_pending_order(chat_id)
    
    if pending_order:
        response = "Tienes un pedido pendiente de confirmación. Por favor confirma o cancela antes de continuar."
        await send_message(chat_id, response, bot_instance.telegram_api_url)
        context.append({"role": "assistant", "content": response})
        return

    # Procesar con RAG pipeline
    ai_response = await process_with_rag(user_message, bot_instance, context)
    _logger.info(f"Respuesta AI para {chat_id}: {ai_response}")
    
    # Agregar respuesta al contexto
    context.append({"role": "assistant", "content": ai_response})

    # Enviar respuesta
    await send_message(chat_id, ai_response, bot_instance.telegram_api_url)


async def process_with_rag(user_message: str, bot_instance: BotInstance, context: List[Dict]) -> str:
    """Procesa mensaje con RAG pipeline"""
    # Formatear contexto para el LLM
    if context:
        conversation_context = "\n".join([
            f"{msg['role'].capitalize()}: {msg['content']}" 
            for msg in context[-5:]  # Últimos 5 mensajes
        ])
    else:
        conversation_context = ""

    return await query_rag_pipeline(user_message, bot_instance.business_id, conversation_context)


# ==================== MULTIMEDIA HANDLERS ====================
async def handle_voice_message(message: dict, bot_instance: BotInstance):
    """Procesa mensajes de voz (.oga)"""
    chat_id = message["chat"]["id"]
    telegram_user = message["from"]
    voice_info = message["voice"]
    
    _logger.info(f"Mensaje de voz recibido de {chat_id}: {voice_info['duration']}s")
    
    if not bot_instance.chatbot_enabled:
        await send_message(chat_id, "El chatbot está deshabilitado.", bot_instance.telegram_api_url)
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
        await send_message(chat_id, "El chatbot está deshabilitado.", bot_instance.telegram_api_url)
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


# ==================== CALLBACK HANDLERS ====================
async def answer_callback_query(callback_query_id: str, telegram_api_url: str):
    """Responde a un callback query para eliminar el indicador de carga"""
    try:
        async with httpx.AsyncClient() as client:
            url = f"{telegram_api_url}/answerCallbackQuery"
            await client.post(url, json={"callback_query_id": callback_query_id})
    except Exception as e:
        _logger.error(f"Error respondiendo callback query: {e}")


async def handle_callback_query(callback_query: dict, bot_instance: BotInstance):
    """Procesa callbacks de botones inline"""
    callback_data = callback_query.get("data", "")
    callback_query_id = callback_query["id"]
    chat_id = callback_query["message"]["chat"]["id"]
    telegram_user = callback_query["from"]
    
    # Responder callback inmediatamente
    await answer_callback_query(callback_query_id, bot_instance.telegram_api_url)
    
    db = next(get_database())
    try:
        # Callback: Realizar pedido manual
        if callback_data == "/realizar_pedido":
            set_manual_order_mode(chat_id, True)
            await send_message(
                chat_id,
                "📝 Modo pedido activado. Por favor escribe tu pedido (ejemplo: '2 pizzas margarita y 1 coca cola').",
                bot_instance.telegram_api_url
            )
        # Callback: Confirmar pedido
        elif callback_data.startswith("/confirmar_pedido:"):
            order_id = int(callback_data.split(":")[1])
            order = order_service.confirm_order(order_id, db)
            
            if order:
                # Limpiar orden pendiente de Redis
                if redis_client:
                    redis_client.delete(f"pending_order:{chat_id}")
                
                await send_message(
                    chat_id,
                    f"✅ ¡Pedido #{order.id} confirmado! Pronto nos pondremos en contacto contigo.",
                    bot_instance.telegram_api_url
                )
                
                # Notificar al manager
                await notify_manager_new_order(order, bot_instance, db)
            else:
                await send_message(
                    chat_id,
                    "❌ No se pudo confirmar el pedido. Por favor intenta de nuevo.",
                    bot_instance.telegram_api_url
                )
        # Callback: Cancelar pedido
        elif callback_data.startswith("/cancelar_pedido:"):
            order_id = int(callback_data.split(":")[1])
            
            # Limpiar orden pendiente de Redis
            if redis_client:
                redis_client.delete(f"pending_order:{chat_id}")
            
            # Eliminar orden de la base de datos
            order = db.query(Order).filter(Order.id == order_id).first()
            if order:
                db.delete(order)
                db.commit()
            
            await send_message(
                chat_id,
                "❌ Pedido cancelado. ¿En qué más puedo ayudarte?",
                bot_instance.telegram_api_url
            )
    except Exception as e:
        _logger.error(f"Error procesando callback {callback_data}: {e}")
        await send_message(
            chat_id,
            "Hubo un error procesando tu solicitud. Por favor intenta de nuevo.",
            bot_instance.telegram_api_url
        )
    finally:
        db.close()


# ==================== COMMAND HANDLERS ====================
async def handle_start_command(chat_id: int, bot_instance: BotInstance):
    """Comando /start"""
    welcome_msg = bot_instance.welcome_message or "¡Bienvenido! ¿En qué puedo ayudarte?"
    await send_message(chat_id, welcome_msg, bot_instance.telegram_api_url, create_order_button())
    clear_conversation_context(chat_id)


async def handle_webapp_command(chat_id: int, bot_instance: BotInstance):
    """Comando /webapp para abrir Business Manager"""
    try:
        webapp_url = f"{settings.WEBHOOK_BASE_URL}/webapp/{bot_instance.business_id}"
        
        buttons = {
            "inline_keyboard": [
                [
                    {
                        "text": "🛍️ Abrir Catálogo",
                        "web_app": {"url": webapp_url}
                    }
                ]
            ]
        }
        
        await send_message(
            chat_id,
            "Haz clic en el botón para ver nuestro catálogo de productos:",
            bot_instance.telegram_api_url,
            buttons
        )
        
    except Exception as e:
        _logger.error(f"Error en comando /webapp: {e}")
        await send_message(
            chat_id,
            "Error al abrir el catálogo. Por favor intenta más tarde.",
            bot_instance.telegram_api_url
        )


# ==================== MAIN UPDATE HANDLER ====================
async def handle_update(update: dict, bot_instance: BotInstance):
    """Procesa una única actualización de Telegram - PUNTO DE ENTRADA PRINCIPAL"""

    # Callback queries (botones inline)
    if "callback_query" in update:
        await handle_callback_query(update["callback_query"], bot_instance)
        return

    # Mensajes normales
    if "message" not in update:
        return
    
    message = update["message"]
    chat_id = message["chat"]["id"]
    telegram_user = message["from"]

    # Comandos
    if "text" in message and message["text"].startswith("/"):
        command = message["text"].split()[0].lower()
        
        if command == "/start":
            await handle_start_command(chat_id, bot_instance)
        elif command == "/webapp":
            await handle_webapp_command(chat_id, bot_instance)
        elif command in ["/producto_agregar", "/producto_listar", "/productos_web"]:
            await handle_product_management(message, bot_instance)
        else:
            await send_message(chat_id, "Comando no reconocido.", bot_instance.telegram_api_url)
        return
    
    # Mensajes de voz
    if "voice" in message:
        await handle_voice_message(message, bot_instance)
        return

    # Archivos de audio
    if "audio" in message:
        await handle_audio_message(message, bot_instance)
        return

    # Mensajes de texto normales
    if "text" in message:
        user_message = message["text"]
        await process_user_message(user_message, chat_id, telegram_user, bot_instance)


# ==================== ORDER NOTIFICATIONS ====================
async def notify_manager_new_order(order: Order, bot_instance: BotInstance, db: Session):
    """Notifica al manager sobre una nueva orden confirmada"""
    try:
        business = db.query(Business).filter(Business.id == bot_instance.business_id).first()
        
        if not business or not business.sales_notification_chat_id:
            _logger.warning(f"No se configuró chat de notificaciones para negocio {bot_instance.business_id}")
            return
        
        summary = order_service.format_order_summary(order)
        notification = f"🔔 <b>NUEVO PEDIDO CONFIRMADO</b>\n\n{summary}"
        
        await send_immediate_message(
            business.sales_notification_chat_id,
            notification,
            bot_instance.telegram_api_url
        )
        
        _logger.info(f"Notificación de orden {order.id} enviada al manager")
        
    except Exception as e:
        _logger.error(f"Error notificando orden {order.id} al manager: {e}")


# ==================== STARTUP FUNCTIONS ====================
async def start_all_bots():
    """Inicia todos los bots de Telegram activos - Llamado desde main.py"""
    # Iniciar procesador de cola de mensajes
    if not hasattr(start_all_bots, '_queue_started'):
        asyncio.create_task(process_message_queue())
        start_all_bots._queue_started = True
        _logger.info("Cola de mensajes iniciada")
    
    # Iniciar tarea de recarga periódica
    if not hasattr(start_all_bots, '_reload_started'):
        asyncio.create_task(TelegramBotManager.periodic_config_reload())
        start_all_bots._reload_started = True
        _logger.info("Recarga periódica de configuraciones iniciada")

    # Iniciar bots usando el manager
    await TelegramBotManager.start_all_bots(handle_update)


async def start_single_bot(business_id: int):
    """Inicia un bot específico - Usado cuando se crea/actualiza un negocio"""
    await TelegramBotManager.reload_bot_configs()
    await TelegramBotManager.start_single_bot(business_id, handle_update)