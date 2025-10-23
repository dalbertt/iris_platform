"""
Appointment Interaction Handler - Manejo de flujo de reserva de citas
Responsabilidades:
- Detección de intención de reserva de citas
- Flujo de selección de servicios
- Selección de fecha y hora disponible
- Confirmación de cita
- Integración con análisis empático de customer journey
"""

import logging
from datetime import datetime, timedelta, time, timezone
from typing import Dict, List, Optional, Callable, Any
from sqlalchemy.orm import Session

from app.database import get_database
from app.models import Business, Service, User, Appointment
from app.services.appointment_service import appointment_service
from app.services.customer_analysis_service import CustomerAnalysisService
from app.schemas.appointment import AppointmentCreate

_logger = logging.getLogger(__name__)


class AppointmentInteractionHandler:
    """
    Handler para gestionar el flujo completo de reserva de citas via Telegram
    """
    
    @staticmethod
    async def handle_appointment_intent(
        message_text: str,
        chat_id: int,
        business_id: int,
        send_message_func: Callable,
        customer_analysis: Optional[Dict] = None
    ) -> bool:
        """
        Detecta si el mensaje contiene intención de reservar cita y maneja el flujo inicial
        
        Returns:
            bool: True si se detectó y manejó intención de cita, False si no
        """
        try:
            # Usar customer analysis service para detectar intención
            from ..services.customer_analysis_service import CustomerAnalysisService
            
            if not customer_analysis:
                # Analizar mensaje para detectar intención específica
                analysis_service = CustomerAnalysisService()
                customer_analysis_result = await analysis_service.analyze_customer_state(
                    message_text, [], business_id
                )
                
                # Verificar si hay intención de agendar cita
                appointment_intent_detected = (
                    customer_analysis_result.intention.value == "agendar_cita" or
                    customer_analysis_result.intention.value == "agendar_consulta"
                )
            else:
                # Usar análisis existente
                appointment_intent_detected = customer_analysis.get('customer_intent') == 'appointment'
            
            # También verificar palabras clave como fallback
            appointment_keywords = [
                'cita', 'turno', 'reserva', 'agendar', 'programar',
                'horario', 'disponibilidad', 'cuando', 'hora',
                'appointment', 'booking', 'schedule'
            ]
            
            message_lower = message_text.lower()
            has_keyword_intent = any(keyword in message_lower for keyword in appointment_keywords)
            
            if appointment_intent_detected or has_keyword_intent:
                # Convertir customer_analysis_result a dict si es necesario
                analysis_dict = None
                if not customer_analysis and 'customer_analysis_result' in locals():
                    analysis_dict = {
                        'customer_stage': customer_analysis_result.stage.value,
                        'customer_intention': customer_analysis_result.intention.value,
                        'recommended_persona': customer_analysis_result.recommended_persona.value
                    }
                else:
                    analysis_dict = customer_analysis
                
                await AppointmentInteractionHandler._start_appointment_flow(
                    chat_id, business_id, send_message_func, analysis_dict
                )
                return True
                
            return False
            
        except Exception as e:
            _logger.error(f"Error handling appointment intent: {e}")
            return False
    
    @staticmethod
    async def _start_appointment_flow(
        chat_id: int,
        business_id: int,
        send_message_func: Callable,
        customer_analysis: Optional[Dict] = None
    ):
        """Inicia el flujo de reserva mostrando servicios disponibles"""
        try:
            db_gen = get_database()
            db = next(db_gen)
            
            try:
                # Obtener servicios disponibles
                services = db.query(Service).filter(
                    Service.business_id == business_id,
                    Service.status == "ACTIVE"
                ).all()
                
                if not services:
                    # Mensaje empático si no hay servicios
                    message = "😊 Me encantaría ayudarte a agendar una cita, pero aún no tenemos servicios configurados. "
                    message += "Por favor contacta al administrador o intenta más tarde."
                    await send_message_func(chat_id, message)
                    return
                
                # Crear mensaje empático basado en customer analysis
                if customer_analysis:
                    stage = customer_analysis.get('customer_stage', 'unknown')
                    persona = customer_analysis.get('recommended_persona', 'CONSULTOR')
                    
                    if stage == 'conciencia':
                        intro = "👋 ¡Perfecto! Me emociona ayudarte a conocer nuestros servicios y agendar tu primera cita."
                    elif stage == 'educacion':
                        intro = "😊 ¡Excelente! Veo que ya conoces un poco sobre nosotros. Te ayudo a reservar tu cita."
                    elif stage == 'evaluacion':
                        intro = "🤔 ¡Genial! Estás evaluando opciones. Te muestro nuestros servicios para que puedas decidir."
                    elif stage == 'negociacion':
                        intro = "💼 ¡Perfecto timing! Te ayudo a agendar y coordinamos los detalles."
                    elif stage == 'accion':
                        intro = "🎉 ¡Fantástico! Estás listo para agendar. Te muestro nuestros servicios disponibles."
                    else:
                        # Fallback basado en persona recomendada
                        if persona == 'EXPERTO':
                            intro = "� Te ayudo a agendar tu cita. Aquí están nuestros servicios especializados:"
                        elif persona == 'CONSULTOR':
                            intro = "🤝 ¡Perfecto! Te guío para encontrar el servicio ideal para ti:"
                        elif persona == 'SOCIO':
                            intro = "💖 ¡Qué alegría! Te ayudo a agendar tu próxima cita:"
                        else:
                            intro = "😊 ¡Me encanta ayudarte! Te muestro nuestros servicios para que puedas agendar tu cita."
                else:
                    intro = "😊 ¡Perfecto! Te ayudo a agendar una cita. Primero, elige el servicio que te interesa:"
                
                # Crear botones inline para servicios
                keyboard = []
                for service in services[:10]:  # Límite de 10 servicios para no sobrecargar
                    duration_text = f" ({service.duration_minutes}min)" if service.duration_minutes else ""
                    price_text = f" - ${service.price}" if service.price else ""
                    button_text = f"{service.name}{duration_text}{price_text}"
                    
                    # Limitar longitud del texto del botón
                    if len(button_text) > 40:
                        button_text = button_text[:37] + "..."
                    
                    keyboard.append([{
                        "text": button_text,
                        "callback_data": f"apt_service_{service.id}"
                    }])
                
                # Botón para cancelar
                keyboard.append([{
                    "text": "❌ Cancelar",
                    "callback_data": "apt_cancel"
                }])
                
                reply_markup = {"inline_keyboard": keyboard}
                
                await send_message_func(
                    chat_id, 
                    intro,
                    reply_markup
                )
                
            finally:
                db.close()
                
        except Exception as e:
            _logger.error(f"Error starting appointment flow: {e}")
            await send_message_func(
                chat_id,
                "😅 Hubo un problema al cargar los servicios. Por favor intenta de nuevo en un momento."
            )
    
    @staticmethod
    async def handle_callback_query(
        callback_data: str,
        chat_id: int,
        business_id: int,
        send_message_func: Callable,
        edit_message_func: Optional[Callable] = None
    ) -> bool:
        """
        Maneja callbacks relacionados con citas
        
        Returns:
            bool: True si se manejó el callback, False si no es un callback de citas
        """
        try:
            # Solo procesar callbacks que empiecen con 'apt_'
            if not callback_data.startswith('apt_'):
                return False
            
            if callback_data == 'apt_cancel':
                await AppointmentInteractionHandler._handle_cancel(chat_id, send_message_func)
                
            elif callback_data.startswith('apt_service_'):
                service_id = int(callback_data.split('_')[2])
                await AppointmentInteractionHandler._handle_service_selection(
                    service_id, chat_id, business_id, send_message_func
                )
                
            elif callback_data.startswith('apt_date_'):
                # Format: apt_date_date_serviceId
                parts = callback_data.split('_')
                date_str = parts[2]
                service_id = int(parts[3])
                await AppointmentInteractionHandler._handle_date_selection(
                    date_str, service_id, chat_id, business_id, send_message_func
                )
                
            elif callback_data.startswith('apt_time_'):
                # Format: apt_time_serviceId_date_time
                parts = callback_data.split('_')
                service_id = int(parts[2])
                date_str = parts[3]
                time_str = parts[4]
                await AppointmentInteractionHandler._handle_time_selection(
                    service_id, date_str, time_str, chat_id, business_id, send_message_func
                )
                
            elif callback_data.startswith('apt_confirm_'):
                # Format: apt_confirm_serviceId_datetime
                parts = callback_data.split('_')
                service_id = int(parts[2])
                datetime_str = '_'.join(parts[3:])  # Reconstruir datetime
                await AppointmentInteractionHandler._handle_confirmation(
                    service_id, datetime_str, chat_id, business_id, send_message_func
                )
                
            elif callback_data == 'apt_back_services':
                # Volver a mostrar lista de servicios
                await AppointmentInteractionHandler._start_appointment_flow(
                    chat_id, business_id, send_message_func
                )
            
            return True
            
        except Exception as e:
            _logger.error(f"Error handling appointment callback {callback_data}: {e}")
            await send_message_func(
                chat_id,
                "😅 Hubo un problema procesando tu selección. Por favor intenta de nuevo."
            )
            return True  # Manejamos el error, así que retornamos True
    
    @staticmethod
    async def _handle_cancel(chat_id: int, send_message_func: Callable):
        """Maneja la cancelación del flujo de citas"""
        message = "👌 No hay problema. Si cambias de opinión y quieres agendar una cita, "
        message += "solo dímelo y te ayudo enseguida. ¿Hay algo más en lo que pueda ayudarte?"
        await send_message_func(chat_id, message)
    
    @staticmethod
    async def _handle_service_selection(
        service_id: int,
        chat_id: int,
        business_id: int,
        send_message_func: Callable
    ):
        """Maneja la selección de servicio y muestra fechas disponibles"""
        try:
            # Aquí implementaremos la lógica de fechas disponibles
            # Por ahora, mostrar las próximas 7 días como ejemplo
            
            message = "📅 ¡Perfecto! Ahora elige la fecha que más te convenga:"
            
            keyboard = []
            today = datetime.now(timezone.utc)
            
            for i in range(7):  # Próximos 7 días
                date = today + timedelta(days=i+1)  # Empezar desde mañana
                date_str = date.strftime('%Y-%m-%d')
                day_name = date.strftime('%A')
                day_names_es = {
                    'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                    'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                }
                day_name_es = day_names_es.get(day_name, day_name)
                
                button_text = f"{day_name_es} {date.strftime('%d/%m')}"
                keyboard.append([{
                    "text": button_text,
                    "callback_data": f"apt_date_{date_str}_{service_id}"
                }])
            
            # Botón para volver
            keyboard.append([{
                "text": "⬅️ Volver a servicios",
                "callback_data": "apt_back_services"
            }])
            
            reply_markup = {"inline_keyboard": keyboard}
            
            await send_message_func(chat_id, message, reply_markup)
            
        except Exception as e:
            _logger.error(f"Error handling service selection: {e}")
            await send_message_func(
                chat_id,
                "😅 Hubo un problema cargando las fechas. Por favor intenta de nuevo."
            )
    
    @staticmethod
    async def _handle_date_selection(
        date_str: str,
        service_id: int,
        chat_id: int,
        business_id: int,
        send_message_func: Callable
    ):
        """Maneja selección de fecha y muestra horarios disponibles"""
        try:
            from ..services.appointment_service import AppointmentManagementService
            
            db_gen = get_database()
            db = next(db_gen)
            
            try:
                # Obtener información del servicio
                service = db.query(Service).filter(Service.id == service_id).first()
                if not service:
                    await send_message_func(chat_id, "❌ Error: Servicio no encontrado.")
                    return
                
                # Obtener horarios disponibles para esa fecha
                from ..schemas.appointment import AvailabilityRequest
                appointment_service = AppointmentManagementService()
                selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                
                availability_request = AvailabilityRequest(
                    business_id=business_id,
                    service_id=service_id,
                    date_from=selected_date
                )
                
                available_slots = appointment_service.get_availability(
                    availability_request, db
                )
                
                if not available_slots or not available_slots[0].available_slots:
                    # No hay horarios disponibles
                    day_name = selected_date.strftime('%A')
                    day_names_es = {
                        'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                        'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                    }
                    day_name_es = day_names_es.get(day_name, day_name)
                    
                    message = f"😔 Lo siento, no hay horarios disponibles para {service.name} "
                    message += f"el {day_name_es} {selected_date.strftime('%d/%m/%Y')}.\n\n"
                    message += "Te sugiero elegir otra fecha:"
                    
                    # Mostrar botón para volver a fechas
                    keyboard = [[{
                        "text": "⬅️ Elegir otra fecha",
                        "callback_data": f"apt_service_{service_id}"
                    }]]
                    
                    reply_markup = {"inline_keyboard": keyboard}
                    await send_message_func(chat_id, message, reply_markup)
                    return
                
                # Procesar horarios disponibles
                availability_response = available_slots[0]  # Primer día
                available_time_slots = [slot for slot in availability_response.available_slots if slot.available]
                
                # Crear mensaje con horarios disponibles
                day_name = selected_date.strftime('%A')
                day_names_es = {
                    'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                    'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                }
                day_name_es = day_names_es.get(day_name, day_name)
                
                message = f"🕐 Horarios disponibles para {service.name}\n"
                message += f"📅 {day_name_es} {selected_date.strftime('%d/%m/%Y')}:\n\n"
                message += "Elige el horario que más te convenga:"
                
                # Crear botones para horarios disponibles
                keyboard = []
                for slot in available_time_slots[:12]:  # Máximo 12 horarios para no sobrecargar
                    time_str = slot.time.strftime('%H:%M')
                    keyboard.append([{
                        "text": time_str,
                        "callback_data": f"apt_time_{service_id}_{date_str}_{time_str}"
                    }])
                
                # Botones de navegación
                keyboard.append([{
                    "text": "⬅️ Elegir otra fecha",
                    "callback_data": f"apt_service_{service_id}"
                }])
                
                reply_markup = {"inline_keyboard": keyboard}
                await send_message_func(chat_id, message, reply_markup)
                
            finally:
                db.close()
                
        except Exception as e:
            _logger.error(f"Error handling date selection: {e}")
            await send_message_func(
                chat_id,
                "😅 Hubo un problema cargando los horarios. Por favor intenta de nuevo."
            )
    
    @staticmethod
    async def _handle_time_selection(
        service_id: int,
        date_str: str,
        time_str: str,
        chat_id: int,
        business_id: int,
        send_message_func: Callable
    ):
        """Maneja selección de horario y muestra confirmación"""
        try:
            db_gen = get_database()
            db = next(db_gen)
            
            try:
                # Obtener información del servicio
                service = db.query(Service).filter(Service.id == service_id).first()
                if not service:
                    await send_message_func(chat_id, "❌ Error: Servicio no encontrado.")
                    return
                
                # Parsear fecha y hora
                selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                selected_time = datetime.strptime(time_str, '%H:%M').time()
                
                # Combinar fecha y hora
                appointment_datetime = datetime.combine(selected_date, selected_time)
                appointment_datetime = appointment_datetime.replace(tzinfo=timezone.utc)
                
                # Obtener información del usuario
                from ..models.user import User
                user = db.query(User).filter(
                    User.telegram_user_id == chat_id,
                    User.business_id == business_id
                ).first()
                
                if not user:
                    await send_message_func(
                        chat_id, 
                        "❌ Error: No se encontró tu información de usuario. Por favor inicia una conversación con /start"
                    )
                    return
                
                # Formatear información para confirmación
                day_name = selected_date.strftime('%A')
                day_names_es = {
                    'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                    'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                }
                day_name_es = day_names_es.get(day_name, day_name)
                
                # Crear mensaje de confirmación
                message = "✅ **Confirmación de Cita**\n\n"
                message += f"👤 **Cliente:** {user.first_name or 'Usuario'}\n"
                message += f"🎯 **Servicio:** {service.name}\n"
                if service.duration_minutes:
                    message += f"⏱️ **Duración:** {service.duration_minutes} minutos\n"
                if service.price:
                    message += f"💰 **Precio:** ${service.price}\n"
                message += f"📅 **Fecha:** {day_name_es} {selected_date.strftime('%d/%m/%Y')}\n"
                message += f"🕐 **Hora:** {time_str}\n\n"
                message += "¿Confirmas esta cita?"
                
                # Crear botones de confirmación
                datetime_str = appointment_datetime.isoformat()
                keyboard = [
                    [{
                        "text": "✅ Sí, confirmar cita",
                        "callback_data": f"apt_confirm_{service_id}_{datetime_str}"
                    }],
                    [{
                        "text": "⬅️ Cambiar horario",
                        "callback_data": f"apt_date_{date_str}_{service_id}"
                    }],
                    [{
                        "text": "❌ Cancelar",
                        "callback_data": "apt_cancel"
                    }]
                ]
                
                reply_markup = {"inline_keyboard": keyboard}
                await send_message_func(chat_id, message, reply_markup)
                
            finally:
                db.close()
                
        except Exception as e:
            _logger.error(f"Error handling time selection: {e}")
            await send_message_func(
                chat_id,
                "😅 Hubo un problema procesando tu selección. Por favor intenta de nuevo."
            )
    
    @staticmethod
    async def _handle_confirmation(
        service_id: int,
        datetime_str: str,
        chat_id: int,
        business_id: int,
        send_message_func: Callable
    ):
        """Maneja la confirmación final de la cita"""
        try:
            from ..services.appointment_service import AppointmentManagementService
            from ..schemas.appointment import AppointmentCreate
            
            db_gen = get_database()
            db = next(db_gen)
            
            try:
                # Obtener información del usuario
                from ..models.user import User
                user = db.query(User).filter(
                    User.telegram_user_id == chat_id,
                    User.business_id == business_id
                ).first()
                
                if not user:
                    await send_message_func(
                        chat_id, 
                        "❌ Error: No se encontró tu información de usuario."
                    )
                    return
                
                # Obtener información del servicio
                service = db.query(Service).filter(Service.id == service_id).first()
                if not service:
                    await send_message_func(chat_id, "❌ Error: Servicio no encontrado.")
                    return
                
                # Parsear datetime
                appointment_datetime = datetime.fromisoformat(datetime_str)
                
                # Crear la cita usando el servicio
                appointment_service = AppointmentManagementService()
                appointment_data = AppointmentCreate(
                    user_id=user.id,
                    service_id=service_id,
                    appointment_datetime=appointment_datetime,
                    status="CONFIRMED",
                    notes=f"Cita agendada vía Telegram por {user.first_name or 'Usuario'}"
                )
                
                appointment = await appointment_service.create_appointment(
                    appointment_data, db
                )
                
                if appointment:
                    # Formatear información de la cita confirmada
                    day_name = appointment_datetime.strftime('%A')
                    day_names_es = {
                        'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                        'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                    }
                    day_name_es = day_names_es.get(day_name, day_name)
                    
                    # Mensaje de éxito
                    message = "🎉 **¡Cita confirmada exitosamente!**\n\n"
                    message += f"📋 **ID de cita:** #{appointment.id}\n"
                    message += f"🎯 **Servicio:** {service.name}\n"
                    message += f"📅 **Fecha:** {day_name_es} {appointment_datetime.strftime('%d/%m/%Y')}\n"
                    message += f"🕐 **Hora:** {appointment_datetime.strftime('%H:%M')}\n"
                    if service.duration_minutes:
                        message += f"⏱️ **Duración:** {service.duration_minutes} minutos\n"
                    if service.price:
                        message += f"💰 **Precio:** ${service.price}\n\n"
                    
                    message += "📝 **Importante:**\n"
                    message += "• Te recomendamos llegar 5-10 minutos antes\n"
                    message += "• Si necesitas cancelar o reprogramar, avísanos con anticipación\n"
                    message += "• Guarda este mensaje como recordatorio\n\n"
                    message += "¿Hay algo más en lo que pueda ayudarte? 😊"
                    
                    await send_message_func(chat_id, message)
                    
                    # Log para administración
                    _logger.info(
                        f"Nueva cita confirmada - ID: {appointment.id}, "
                        f"Usuario: {user.first_name} (Chat: {chat_id}), "
                        f"Servicio: {service.name}, "
                        f"Fecha: {appointment_datetime}"
                    )
                    
                else:
                    await send_message_func(
                        chat_id,
                        "❌ No se pudo crear la cita. Puede que el horario ya no esté disponible. "
                        "Por favor intenta con otro horario."
                    )
                
            finally:
                db.close()
                
        except Exception as e:
            _logger.error(f"Error confirming appointment: {e}")
            await send_message_func(
                chat_id,
                "😅 Hubo un problema confirmando tu cita. Por favor intenta de nuevo o "
                "contacta al administrador si el problema persiste."
            )