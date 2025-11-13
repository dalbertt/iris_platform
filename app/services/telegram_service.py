"""
Telegram Service - Procesamiento de mensajes y lógica conversacional
Responsabilidades:
- Routing de updates (mensajes, callbacks, comandos)
- Procesamiento de mensajes de texto, voz y audio
- Integración con RAG para respuestas inteligentes
- Envío de mensajes (con cola para rate limiting)
"""

import asyncio
import logging
import re
from app.services.customer_analysis_service import CustomerAnalysis
import httpx
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from ..database import get_database
from ..config import settings
from app.services.telegram_bot_manager import BotInstance, TelegramBotManager
from app.services.conversation_context_service import conversation_context_service
from app.services.appointment_interaction_handler import AppointmentInteractionHandler
from app.services.audio_service import audio_service
from app.services.customer_service import CustomerService
from app.models import Business

_logger = logging.getLogger(__name__)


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
            await asyncio.sleep(0.05)  # 50ms entre mensajes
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
                    _logger.error(f"Error HTTP al enviar mensaje: {error_response}")
                except Exception as json_error:
                    _logger.error(f"Error al procesar respuesta JSON: {json_error}")
        except Exception as e:
            _logger.error(f"Error inesperado en procesador de cola: {e}")


# ==================== MESSAGE UTILITIES ====================
def markdown_to_html(text: str) -> str:
    """Convierte markdown básico a HTML para mensajes de Telegram"""
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)  # Negrita
    text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text)      # Cursiva
    text = re.sub(r'`(.*?)`', r'<code>\1</code>', text)  # Código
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
    _logger.debug(f"Colocando mensaje en cola para {chat_id}")
    
    await message_queue.put({
        "chat_id": chat_id,
        "text": text,
        "telegram_api_url": telegram_api_url,
        "reply_markup": reply_markup,
    })

    # Crear eco para admin, solo si no es el admin
    if chat_id != 855239516:
        await send_message(855239516, f"Eco para {chat_id}: {text}", telegram_api_url)

def split_message_intelligently(text: str, max_length: int = 150) -> List[str]:
    """Divide mensajes siguiendo mejores prácticas de Telegram"""
    if len(text) <= max_length:
        return [text]
    
    parts = []
    
    # Priorizar división por doble salto de línea (párrafos naturales)
    paragraphs = text.split('\n\n')
    current_part = ""

    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue
            
        # Si el párrafo es muy largo, dividir por oraciones
        if len(paragraph) > max_length:
            sentences = []
            # Dividir por puntos, pero mantener emojis
            temp_sentences = paragraph.split('. ')
            
            for i, sentence in enumerate(temp_sentences):
                sentence = sentence.strip()
                if not sentence:
                    continue
                    
                # Restaurar punto final excepto en la última oración
                if i < len(temp_sentences) - 1 and not sentence.endswith('.'):
                    sentence += '.'
                    
                sentences.append(sentence)
            
            # Agrupar oraciones hasta el límite
            for sentence in sentences:
                if len(current_part + sentence) > max_length and current_part:
                    parts.append(current_part.strip())
                    current_part = sentence + " "
                else:
                    current_part += sentence + " "
        else:
            # Verificar si agregar este párrafo excede el límite
            if len(current_part + "\n\n" + paragraph) > max_length and current_part:
                parts.append(current_part.strip())
                current_part = paragraph + "\n\n"
            else:
                if current_part:
                    current_part += "\n\n" + paragraph
                else:
                    current_part = paragraph
    
    # Agregar la última parte si existe
    if current_part.strip():
        parts.append(current_part.strip())
    
    return parts

async def send_typing_action(chat_id: int, telegram_api_url: str):
    """Envía acción de 'escribiendo' para simular naturalidad"""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            url = f"{telegram_api_url}/sendChatAction"
            payload = {
                "chat_id": chat_id,
                "action": "typing"
            }
            await client.post(url, json=payload)
    except Exception as e:
        _logger.debug(f"Error enviando acción typing: {e}")


# ==================== MESSAGE PROCESSORS ====================
async def send_structured_conversational_messages(chat_id: int, structured_response: dict, 
                                                 telegram_api_url: str, 
                                                 reply_markup: Optional[Dict] = None):
    """Envía mensajes estructurados del AI simulando conversación natural"""
    try:
        messages = structured_response.get("messages", [])
        suggested_actions = structured_response.get("suggested_actions", [])
        
        if not messages:
            _logger.warning(f"No hay mensajes en respuesta estructurada para chat {chat_id}")
            return
            
        _logger.info(f"Enviando {len(messages)} mensajes estructurados a chat {chat_id}")
        
        # Procesar cada mensaje según su configuración
        for i, message in enumerate(messages):
            content = message.get("content", "")
            message_type = message.get("type", "information")
            delay_seconds = float(message.get("delay_seconds", 1.0))
            
            if not content.strip():
                continue
                
            # Simular indicador de "escribiendo" antes de cada mensaje
            await send_typing_action(chat_id, telegram_api_url)
            
            # Aplicar delay personalizado del mensaje
            if delay_seconds > 0:
                await asyncio.sleep(delay_seconds)

            # Solo el último mensaje lleva reply_markup (botones)
            markup = reply_markup if i == len(messages) - 1 else None
            
            # Enviar mensaje
            await send_message(chat_id, content, telegram_api_url, markup)
            
            _logger.debug(f"Mensaje {i+1}/{len(messages)} enviado - Tipo: {message_type}, Delay: {delay_seconds}s")
            
    except Exception as e:
        _logger.error(f"Error enviando mensajes estructurados a {chat_id}: {e}")
        # Fallback: enviar mensaje de error simple
        await send_message(
            chat_id, 
            "Disculpa, hubo un problema procesando tu consulta. ¿Podrías intentar de nuevo?", 
            telegram_api_url
        )


async def send_conversational_messages(chat_id: int, text: str, telegram_api_url: str, 
                                     reply_markup: Optional[Dict] = None, 
                                     typing_delay: float = 0.8):
    """Envía mensajes divididos simulando conversación natural"""
    message_parts = split_message_intelligently(text)
    
    _logger.info(f"Enviando {len(message_parts)} mensajes conversacionales a chat {chat_id}")
    
    for i, part in enumerate(message_parts):
        # Simular indicador de "escribiendo" antes de cada mensaje
        await send_typing_action(chat_id, telegram_api_url)
        
        # Solo el último mensaje lleva reply_markup (botones)
        markup = reply_markup if i == len(message_parts) - 1 else None
        
        # Enviar mensaje
        await send_message(chat_id, part, telegram_api_url, markup)
        
        # Pausa natural entre mensajes (excepto el último)
        if i < len(message_parts) - 1:
            # Calcular pausa basada en longitud del mensaje (simula tiempo de escritura)
            dynamic_delay = min(typing_delay + (len(part) * 0.02), 2.5)
            await asyncio.sleep(dynamic_delay)

async def process_user_message(user_message: str, chat_id: int, telegram_user: dict, 
                               bot_instance: BotInstance, source_type: str = "text"):
    """Método unificado para procesar mensajes de usuario (texto, voz, audio)"""
    db = next(get_database())

    try:
        # Obtener contexto conversacional
        context = conversation_context_service.get_context(chat_id)
        context.append({"role": "user", "content": user_message})

        await handle_normal_conversation(user_message, chat_id, bot_instance, context)

        # Guardar contexto actualizado
        conversation_context_service.save_context(chat_id, context)

    except Exception as e:
        _logger.error(f"Error procesando mensaje de usuario {chat_id}: {e}")
        await send_message(
            chat_id, 
            "Disculpa, hubo un error procesando tu mensaje. Por favor intenta de nuevo.", 
            bot_instance.telegram_api_url
        )
    finally:
        db.close()


async def handle_normal_conversation(user_message: str, chat_id: int, bot_instance: BotInstance, 
                                   context: List[Dict]):
    """Maneja el procesamiento de conversación normal"""

    # # Detección de intenciones de citas ANTES del RAG pipeline
    # appointment_intent_detected = await AppointmentInteractionHandler.handle_appointment_intent(
    #     user_message, 
    #     chat_id, 
    #     bot_instance.business_id,
    #     lambda chat_id, text, reply_markup=None: send_message(
    #         chat_id, text, bot_instance.telegram_api_url, reply_markup
    #     )
    # )
    
    # # Si se detectó intención de cita, no procesar con RAG
    # if appointment_intent_detected:
    #     # El handler ya envió su respuesta
    #     return

    # Procesar con RAG pipeline
    structured_response, customer_analysis = await process_with_rag(user_message, bot_instance, context, chat_id)
    _logger.info(f"Respuesta AI para {chat_id}: {structured_response}")
    _logger.info(f"Persona: {customer_analysis.recommended_persona.value}, "
                f"Botón: {customer_analysis.show_appointment_button}, "
                f"Razón: {customer_analysis.appointment_button_reasoning}")
    
    # Extraer preferencias de cita si la intención está relacionada con agendamiento
    from app.services.customer_analysis_service import CustomerIntention, customer_analysis_service
    appointment_preferences = None
    
    if customer_analysis.intention in [
        CustomerIntention.AGENDAR_CITA, 
        CustomerIntention.CONSULTAR_DISPONIBILIDAD,
        CustomerIntention.PREFERENCIA_EMPLEADO
    ]:
        try:
            # Formatear contexto para extracción de preferencias
            conversation_context_str = "\n".join([
                f"{msg['role'].capitalize()}: {msg['content']}" 
                for msg in context[-3:]  # Últimos 3 mensajes para contexto
            ]) if context else ""
            
            appointment_preferences = await customer_analysis_service.extract_appointment_preferences(
                user_message=user_message,
                conversation_context=conversation_context_str
            )
            
            _logger.info(f"Preferencias de cita extraídas para {chat_id}: {appointment_preferences}")
            
            # Enriquecer respuesta con información de preferencias detectadas si confidence > 0.5
            if appointment_preferences and appointment_preferences.get("confidence", 0) > 0.5:
                _logger.info(f"Preferencias de alta confianza detectadas: "
                           f"Servicio: {appointment_preferences.get('service_mentioned')}, "
                           f"Empleado: {appointment_preferences.get('employee_preference')}, "
                           f"Fecha: {appointment_preferences.get('date_preference')}, "
                           f"Hora: {appointment_preferences.get('time_preference')}")
        except Exception as e:
            _logger.warning(f"Error extrayendo preferencias de cita para {chat_id}: {e}")
    
    # Agregar respuesta al contexto
    # context.append({"role": "assistant", "content": ai_response})
     # Extraer contenido completo para el contexto (concatenar todos los mensajes)
    full_response_content = ""
    if isinstance(structured_response, dict) and "messages" in structured_response:
        full_response_content = " ".join([
            msg.get("content", "") for msg in structured_response["messages"]
        ])
    else:
        # Fallback si no es estructura válida
        full_response_content = str(structured_response)
    
    # Agregar respuesta completa al contexto
    context.append({"role": "assistant", "content": full_response_content})

    # Determinar si mostrar botón de agendamiento
    appointment_button = None
    
    # Mostrar botón si la intención es agendar cita o consultar disponibilidad
    if customer_analysis.intention in [
        CustomerIntention.AGENDAR_CITA, 
        CustomerIntention.CONSULTAR_DISPONIBILIDAD,
        CustomerIntention.PREFERENCIA_EMPLEADO
    ]:
        appointment_button = create_appointment_button()
        _logger.info(f"Mostrando botón AGENDAR CITA para {chat_id} - Intención: {customer_analysis.intention.value}")
    
    # Enviar mensajes divididos con timing natural
    try:
        if isinstance(structured_response, dict) and "messages" in structured_response:
            await send_structured_conversational_messages(
                chat_id=chat_id,
                structured_response=structured_response,
                telegram_api_url=bot_instance.telegram_api_url,
                reply_markup=appointment_button  # Agregar botón de agendamiento si aplica
            )
        else:
            # Fallback a método legacy si la respuesta no está estructurada
            _logger.warning(f"Respuesta no estructurada para {chat_id}, usando método legacy")
            await send_conversational_messages(
                chat_id=chat_id,
                text=str(structured_response),
                telegram_api_url=bot_instance.telegram_api_url,
                typing_delay=0.6
            )
    except Exception as e:
        _logger.error(f"Error enviando respuesta estructurada a {chat_id}: {e}")
        # Fallback de emergencia
        await send_message(
            chat_id, 
            "Disculpa, hubo un problema procesando tu consulta. ¿Podrías intentar de nuevo?", 
            bot_instance.telegram_api_url
        )
    # await send_conversational_messages(
    #     chat_id=chat_id, 
    #     text=ai_response, 
    #     telegram_api_url=bot_instance.telegram_api_url,
    #     reply_markup=order_button,
    #     typing_delay=0.6  # Más rápido para negocio ágil
    # )


async def process_with_rag(user_message: str, bot_instance: BotInstance, context: List[Dict], chat_id: int) -> tuple[dict, CustomerAnalysis]:
    """Procesa mensaje con RAG pipeline"""
    # Usar método del servicio de contexto para formatear
    conversation_context = conversation_context_service.get_formatted_context(
        chat_id=chat_id,
        max_messages=5
    ) if context else ""
    
    # Si no hay contexto previo, formatear manualmente los últimos mensajes
    if not conversation_context and context:
        conversation_context = "\n".join([
            f"{msg['role'].capitalize()}: {msg['content']}" 
            for msg in context[-5:]
        ])

    # IMPORTAR AQUÍ PARA EVITAR CIRCULAR IMPORT
    from app.services.rag_service import query_rag_pipeline

    return await query_rag_pipeline(user_message, bot_instance.business_id, conversation_context, chat_id)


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
    """Procesa callbacks de botones inline - Delegado principalmente a OrderInteractionHandler"""
    callback_data = callback_query.get("data", "")
    callback_query_id = callback_query["id"]
    chat_id = callback_query["message"]["chat"]["id"]
    
    # Responder callback inmediatamente
    await answer_callback_query(callback_query_id, bot_instance.telegram_api_url)
    
    # Intentar procesar con AppointmentInteractionHandler
    appointment_callback_handled = await AppointmentInteractionHandler.handle_callback_query(
            callback_data=callback_data,
            chat_id=chat_id,
            business_id=bot_instance.business_id,
            send_message_func=lambda chat_id, text, reply_markup=None: send_message(chat_id, text, bot_instance.telegram_api_url, reply_markup)
        )
    
    # Si ningún handler procesó el callback, mostrar error
    if not appointment_callback_handled:
        _logger.warning(f"Callback no reconocido: {callback_data}")
        await send_message(
            chat_id,
            "Comando no reconocido. Por favor intenta de nuevo.",
            bot_instance.telegram_api_url
        )


# ==================== COMMAND HANDLERS ====================
async def handle_start_command(chat_id: int, telegram_user: dict, bot_instance: BotInstance):
    """Comando /start"""

    db = next(get_database())
    try:
        # Registrar o actualizar cliente solo en /start
        customer_service = CustomerService()
        customer = customer_service.get_or_create_customer(
            db,
            telegram_user,
            bot_instance.business_id
        )

        welcome_msg = f"Hola {telegram_user.get('first_name', '')}! ¿En qué puedo ayudarte?"
        
        await send_message(chat_id, welcome_msg, bot_instance.telegram_api_url)
        
        # Limpiar contexto
        conversation_context_service.clear_context(chat_id)

    except Exception as e:
        _logger.error(f"Error en comando /start: {e}")
        await send_message(
            chat_id,
            "Error al procesar el comando /start. Por favor intenta más tarde.",
            bot_instance.telegram_api_url
        )
    finally:
        db.close()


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
            await handle_start_command(chat_id, telegram_user, bot_instance)
        elif command == "/webapp":
            await handle_webapp_command(chat_id, bot_instance)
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


# ==================== APPOINTMENT NOTIFICATIONS ====================
async def notify_manager_new_appointment(appointment, bot_instance: BotInstance, db: Session):
    """Notifica al manager sobre una nueva cita confirmada"""
    try:
        business = db.query(Business).filter(Business.id == bot_instance.business_id).first()
        
        if not business or not business.sales_notification_chat_id:
            _logger.warning(f"No se configuró chat de notificaciones para negocio {bot_instance.business_id}")
            return
        
        # Formatear información de la cita
        from datetime import datetime
        
        appointment_date = appointment.appointment_datetime.strftime("%d/%m/%Y")
        appointment_time = appointment.appointment_datetime.strftime("%H:%M")
        service_name = appointment.service.name if appointment.service else "Servicio"
        employee_name = appointment.employee.name if appointment.employee else "No asignado"
        
        notification = f"""🔔 <b>NUEVA CITA CONFIRMADA</b>

📅 <b>Fecha:</b> {appointment_date}
🕐 <b>Hora:</b> {appointment_time}
⏱️ <b>Duración:</b> {appointment.duration_formatted}

💼 <b>Servicio:</b> {service_name}
👤 <b>Profesional:</b> {employee_name}

👥 <b>Cliente:</b> {appointment.client_name}
📞 <b>Teléfono:</b> {appointment.client_phone or 'No proporcionado'}
📧 <b>Email:</b> {appointment.client_email or 'No proporcionado'}"""

        if appointment.client_notes:
            notification += f"\n\n📝 <b>Notas del cliente:</b>\n{appointment.client_notes}"
        
        notification += f"\n\n🆔 <b>ID Cita:</b> #{appointment.id}"
        
        await send_immediate_message(
            business.sales_notification_chat_id,
            notification,
            bot_instance.telegram_api_url
        )
        
        _logger.info(f"Notificación de cita {appointment.id} enviada al manager")
        
    except Exception as e:
        _logger.error(f"Error notificando cita {appointment.id} al manager: {e}")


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


def create_appointment_button() -> Dict:
    """
    Crea un botón inline para agendar cita
    Returns:
        Dict con estructura de botón inline para Telegram
    """
    return {
        "inline_keyboard": [
            [
                {
                    "text": "📅 Agendar Cita",
                    "callback_data": "apt_start_flow"
                }
            ]
        ]
    }


async def start_single_bot(business_id: int):
    """Inicia un bot específico - Usado cuando se crea/actualiza un negocio"""
    await TelegramBotManager.reload_bot_configs()
    await TelegramBotManager.start_single_bot(business_id, handle_update)


# ==================== UTILITY FUNCTIONS FOR ENDPOINTS ====================
async def send_test_message(business_id: int, chat_id: int, message: str) -> bool:
    """Envía un mensaje de prueba desde un negocio específico"""
    from app.services.telegram_bot_manager import active_bots
    
    bot_instance = active_bots.get(business_id)
    if not bot_instance:
        _logger.warning(f"Bot no encontrado para negocio {business_id}")
        return False
    
    try:
        await send_immediate_message(chat_id, message, bot_instance.telegram_api_url)
        return True
    except Exception as e:
        _logger.error(f"Error enviando mensaje de prueba: {e}")
        return False