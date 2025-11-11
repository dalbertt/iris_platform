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
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Callable, Any
from app.database import get_database
from app.models import Service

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
                            intro = "😊 Te ayudo a agendar tu cita. Aquí están nuestros servicios especializados:"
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
        Maneja callbacks relacionados con citas.
        
        Formatos de callbacks (NUEVO FLUJO CON EMPLEADOS):
        - apt_service_{service_id} - Selección de servicio → muestra empleados
        - apt_employee_{employee_id}_{service_id} - Selección de empleado → muestra fechas
        - apt_employee_any_{service_id} - Auto-asignación de empleado → muestra fechas
        - apt_date_{date}_{service_id}_{employee_id|any} - Selección de fecha → muestra horarios
        - apt_time_{date}_{service_id}_{employee_id}_{slot_id} - Selección de hora → confirmación
        - apt_confirm_{service_id}_{employee_id}_{slot_id}_{date} - Confirmación final
        - apt_cancel - Cancelar flujo
        - apt_back_services - Volver a lista de servicios
        - noop - No hacer nada (botones decorativos)
        
        Returns:
            bool: True si se manejó el callback, False si no es un callback de citas
        """
        try:
            # Solo procesar callbacks que empiecen con 'apt_'
            if not callback_data.startswith('apt_'):
                return False
            
            # Callbacks sin acción (decorativos)
            if callback_data == 'noop':
                return True
            
            # Iniciar flujo de agendamiento desde botón RAG
            if callback_data == 'apt_start_flow':
                await AppointmentInteractionHandler._start_appointment_flow(
                    chat_id, business_id, send_message_func
                )
                return True
            
            # Cancelar flujo
            if callback_data == 'apt_cancel':
                await AppointmentInteractionHandler._handle_cancel(chat_id, send_message_func)
                return True
            
            # Volver a lista de servicios
            if callback_data == 'apt_back_services':
                await AppointmentInteractionHandler._start_appointment_flow(
                    chat_id, business_id, send_message_func
                )
                return True
            
            # Selección de servicio → muestra empleados disponibles
            if callback_data.startswith('apt_service_'):
                parts = callback_data.split('_')
                service_id = int(parts[2])
                await AppointmentInteractionHandler._handle_service_selection(
                    service_id, chat_id, business_id, send_message_func
                )
                return True
            
            # Selección de empleado (específico o "any") → muestra fechas
            if callback_data.startswith('apt_employee_'):
                parts = callback_data.split('_')
                # Format: apt_employee_{id|any}_{service_id}
                employee_param = parts[2]
                service_id = int(parts[3])
                
                employee_id = None if employee_param == "any" else int(employee_param)
                
                await AppointmentInteractionHandler._handle_employee_selection(
                    employee_id, service_id, chat_id, business_id, send_message_func
                )
                return True
            
            # Selección de fecha → muestra horarios disponibles
            if callback_data.startswith('apt_date_'):
                parts = callback_data.split('_')
                # Format: apt_date_{date}_{service_id}_{employee_id|any}
                date_str = parts[2]
                service_id = int(parts[3])
                employee_param = parts[4] if len(parts) > 4 else "any"
                
                employee_id = None if employee_param == "any" else int(employee_param)
                
                await AppointmentInteractionHandler._handle_date_selection(
                    date_str, service_id, employee_id, chat_id, business_id, send_message_func
                )
                return True
            
            # Selección de hora → muestra confirmación
            if callback_data.startswith('apt_time_'):
                parts = callback_data.split('_')
                # Format: apt_time_{date}_{service_id}_{employee_id}_{slot_id}
                date_str = parts[2]
                service_id = int(parts[3])
                employee_id = int(parts[4])
                slot_id = int(parts[5])
                
                await AppointmentInteractionHandler._handle_time_selection(
                    date_str, service_id, employee_id, slot_id,
                    chat_id, business_id, send_message_func
                )
                return True
            
            # Confirmación final → crea la cita
            if callback_data.startswith('apt_confirm_'):
                parts = callback_data.split('_')
                # Format: apt_confirm_{service_id}_{employee_id}_{slot_id}_{date}
                service_id = int(parts[2])
                employee_id = int(parts[3])
                slot_id = int(parts[4])
                date_str = parts[5]
                
                await AppointmentInteractionHandler._handle_confirmation(
                    service_id, employee_id, slot_id, date_str,
                    chat_id, business_id, send_message_func
                )
                return True
            
            # Callback no reconocido (no debería llegar aquí)
            _logger.warning(f"Callback de cita no reconocido: {callback_data}")
            return True
            
        except IndexError as ie:
            _logger.error(f"Error parsing callback data {callback_data}: {ie}")
            await send_message_func(
                chat_id,
                "😅 Hubo un problema procesando tu selección. Por favor intenta de nuevo desde el inicio."
            )
            return True
            
        except Exception as e:
            _logger.error(f"Error handling appointment callback {callback_data}: {e}", exc_info=True)
            await send_message_func(
                chat_id,
                "😅 Hubo un problema procesando tu selección. Por favor intenta de nuevo."
            )
            return True
    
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
        """
        Maneja la selección de servicio y muestra empleados disponibles.
        
        Nuevo flujo: Servicio → Empleado → Fecha → Hora → Confirmación
        """
        try:
            from ..models import Service, EmployeeService, Employee
            from ..models.employee import EmployeeStatus
            from sqlalchemy.orm import joinedload
            
            db_gen = get_database()
            db = next(db_gen)
            
            try:
                # Obtener información del servicio
                service = db.query(Service).filter(Service.id == service_id).first()
                if not service:
                    await send_message_func(chat_id, "❌ Error: Servicio no encontrado.")
                    return
                
                # Obtener empleados que pueden prestar este servicio
                employee_services = db.query(EmployeeService).join(Employee).filter(
                    EmployeeService.service_id == service_id,
                    EmployeeService.business_id == business_id,
                    EmployeeService.is_active == True,
                    Employee.status == EmployeeStatus.ACTIVE
                ).options(joinedload(EmployeeService.employee)).all()
                
                if not employee_services:
                    await send_message_func(
                        chat_id,
                        f"😅 Lo siento, actualmente no tenemos profesionales disponibles para {service.name}.\n\n"
                        f"Por favor contáctanos directamente para más información."
                    )
                    return
                
                # Construir mensaje empático
                message = (
                    f"✨ ¡Excelente elección! **{service.name}**\n\n"
                    f"📋 {service.description or 'Servicio profesional de calidad'}\n"
                    f"⏱️ Duración: {service.duration_minutes} min\n"
                    f"💰 Desde: ${service.price}\n\n"
                    f"👥 Tenemos {len(employee_services)} {'profesional' if len(employee_services) == 1 else 'profesionales'} "
                    f"disponible{'s' if len(employee_services) > 1 else ''} para atenderte:\n\n"
                    f"¿Con quién prefieres agendar?"
                )
                
                keyboard = []
                
                # Botón para "Cualquier profesional disponible" (auto-asignación)
                if len(employee_services) > 1:
                    keyboard.append([{
                        "text": "✨ El primero disponible (más rápido)",
                        "callback_data": f"apt_employee_any_{service_id}"
                    }])
                
                # Botones para cada empleado
                for emp_service in employee_services:
                    employee = emp_service.employee
                    
                    # Construir texto del botón con expertise level
                    expertise_emoji = {
                        "JUNIOR": "🌱",
                        "INTERMEDIATE": "⭐",
                        "ADVANCED": "⭐⭐",
                        "EXPERT": "⭐⭐⭐",
                        "MASTER": "👑"
                    }
                    
                    expertise = expertise_emoji.get(emp_service.expertise_level, "⭐")
                    
                    button_text = f"{expertise} {employee.full_name}"
                    
                    # Añadir especialización si existe
                    if employee.specialization:
                        button_text += f" - {employee.specialization[:20]}"
                    
                    keyboard.append([{
                        "text": button_text,
                        "callback_data": f"apt_employee_{employee.id}_{service_id}"
                    }])
                
                # Botón para volver
                keyboard.append([{
                    "text": "⬅️ Volver a servicios",
                    "callback_data": "apt_back_services"
                }])
                
                reply_markup = {"inline_keyboard": keyboard}
                
                await send_message_func(chat_id, message, reply_markup)
                
            finally:
                db.close()
            
        except Exception as e:
            _logger.error(f"Error handling service selection: {e}", exc_info=True)
            await send_message_func(
                chat_id,
                "😅 Hubo un problema cargando los profesionales. Por favor intenta de nuevo."
            )
    
    @staticmethod
    async def _handle_employee_selection(
        employee_id: Optional[int],  # None = "any" (auto-asignación)
        service_id: int,
        chat_id: int,
        business_id: int,
        send_message_func: Callable
    ):
        """
        Maneja la selección de empleado y muestra fechas disponibles.
        
        Si employee_id es None, significa que el cliente eligió "cualquier profesional".
        En este caso, mostraremos fechas y el sistema auto-asignará al empleado
        con mayor disponibilidad.
        """
        try:
            from ..models import Service, Employee
            from ..services.appointment_service import AppointmentManagementService
            
            db_gen = get_database()
            db = next(db_gen)
            
            try:
                # Obtener información del servicio
                service = db.query(Service).filter(Service.id == service_id).first()
                if not service:
                    await send_message_func(chat_id, "❌ Error: Servicio no encontrado.")
                    return
                
                # Construir mensaje según si eligió empleado específico o "cualquiera"
                if employee_id:
                    employee = db.query(Employee).filter(Employee.id == employee_id).first()
                    if not employee:
                        await send_message_func(chat_id, "❌ Error: Profesional no encontrado.")
                        return
                    
                    message = (
                        f"👤 Has elegido a **{employee.full_name}**\n\n"
                        f"📅 Ahora elige la fecha que más te convenga:"
                    )
                else:
                    message = (
                        f"✨ Perfecto! Te asignaremos el profesional con mayor disponibilidad.\n\n"
                        f"📅 Elige la fecha que prefieras:"
                    )
                
                # Mostrar próximos 7 días como opciones
                keyboard = []
                today = datetime.now(timezone.utc)
                
                day_names_es = {
                    'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                    'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                }
                
                # Generar próximos 7 días
                for i in range(7):
                    date = today + timedelta(days=i+1)  # Empezar desde mañana
                    date_str = date.strftime('%Y-%m-%d')
                    day_name = date.strftime('%A')
                    day_name_es = day_names_es.get(day_name, day_name)
                    
                    # Verificar si hay disponibilidad para esta fecha
                    # (Opcional: podríamos filtrar días sin disponibilidad)
                    
                    button_text = f"{day_name_es} {date.strftime('%d/%m')}"
                    
                    # Callback data incluye employee_id (o "any")
                    emp_param = str(employee_id) if employee_id else "any"
                    callback_data = f"apt_date_{date_str}_{service_id}_{emp_param}"
                    
                    keyboard.append([{
                        "text": button_text,
                        "callback_data": callback_data
                    }])
                
                # Botón para volver a selección de empleado
                keyboard.append([{
                    "text": "⬅️ Cambiar profesional",
                    "callback_data": f"apt_service_{service_id}"
                }])
                
                reply_markup = {"inline_keyboard": keyboard}
                
                await send_message_func(chat_id, message, reply_markup)
                
            finally:
                db.close()
            
        except Exception as e:
            _logger.error(f"Error handling employee selection: {e}", exc_info=True)
            await send_message_func(
                chat_id,
                "😅 Hubo un problema cargando las fechas. Por favor intenta de nuevo."
            )
    
    @staticmethod
    async def _handle_date_selection(
        date_str: str,
        service_id: int,
        employee_id: Optional[int],  # None = "any" (auto-asignar)
        chat_id: int,
        business_id: int,
        send_message_func: Callable
    ):
        """
        Maneja selección de fecha y muestra horarios disponibles CON SLOTS REALES.
        
        Usa get_available_slots_for_service() para obtener slots reales del empleado.
        Agrupa horarios por turno (mañana/tarde/noche) para mejor UX.
        """
        try:
            from ..services.appointment_service import AppointmentManagementService
            from ..models import Service, Employee
            
            db_gen = get_database()
            db = next(db_gen)
            
            try:
                # Obtener información del servicio
                service = db.query(Service).filter(Service.id == service_id).first()
                if not service:
                    await send_message_func(chat_id, "❌ Error: Servicio no encontrado.")
                    return
                
                # Parsear fecha seleccionada
                selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                
                # Obtener slots disponibles para esta fecha
                appointment_service = AppointmentManagementService()
                
                slots_data = appointment_service.get_available_slots_for_service(
                    business_id=business_id,
                    service_id=service_id,
                    target_date=selected_date,
                    preferred_employee_id=employee_id,  # Filtrar por empleado si se eligió uno
                    db=db
                )
                
                # Verificar si hay empleados disponibles
                if not slots_data.get("employees") or slots_data["total_available_slots"] == 0:
                    # No hay horarios disponibles
                    day_names_es = {
                        'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                        'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                    }
                    day_name_es = day_names_es.get(slots_data.get("day_of_week", ""), selected_date.strftime('%A'))
                    
                    message = (
                        f"😔 Lo siento, no hay horarios disponibles para **{service.name}** "
                        f"el {day_name_es} {selected_date.strftime('%d/%m/%Y')}.\n\n"
                        f"💡 Te sugiero elegir otra fecha o cambiar de profesional."
                    )
                    
                    # Botones para volver
                    keyboard = [
                        [{
                            "text": "📅 Elegir otra fecha",
                            "callback_data": f"apt_employee_{employee_id if employee_id else 'any'}_{service_id}"
                        }],
                        [{
                            "text": "👥 Cambiar profesional",
                            "callback_data": f"apt_service_{service_id}"
                        }]
                    ]
                    
                    reply_markup = {"inline_keyboard": keyboard}
                    await send_message_func(chat_id, message, reply_markup)
                    return
                
                # Consolidar slots de todos los empleados disponibles
                all_slots = []
                for emp_data in slots_data["employees"]:
                    for slot in emp_data["available_slots"]:
                        if slot["is_available"]:
                            all_slots.append({
                                "employee_id": emp_data["employee_id"],
                                "employee_name": emp_data["employee_name"],
                                "slot_id": slot["slot_id"],
                                "time": slot["time"],
                                "duration_minutes": slot["duration_minutes"]
                            })
                
                if not all_slots:
                    # Todos los slots están ocupados
                    message = (
                        f"😔 Todos los horarios para {selected_date.strftime('%d/%m/%Y')} están ocupados.\n\n"
                        f"💡 Intenta con otra fecha."
                    )
                    keyboard = [[{
                        "text": "📅 Elegir otra fecha",
                        "callback_data": f"apt_employee_{employee_id if employee_id else 'any'}_{service_id}"
                    }]]
                    reply_markup = {"inline_keyboard": keyboard}
                    await send_message_func(chat_id, message, reply_markup)
                    return
                
                # Agrupar slots por turno (mañana/tarde/noche)
                def get_shift(time_str):
                    """Determina el turno basado en la hora"""
                    hour = int(time_str.split(':')[0])
                    if hour < 12:
                        return "mañana", 1
                    elif hour < 18:
                        return "tarde", 2
                    else:
                        return "noche", 3
                
                slots_by_shift = {}
                for slot in all_slots:
                    shift_name, shift_order = get_shift(slot["time"])
                    if shift_name not in slots_by_shift:
                        slots_by_shift[shift_name] = {"order": shift_order, "slots": []}
                    slots_by_shift[shift_name]["slots"].append(slot)
                
                # Ordenar slots dentro de cada turno
                for shift_data in slots_by_shift.values():
                    shift_data["slots"].sort(key=lambda x: x["time"])
                
                # Construir mensaje
                day_names_es = {
                    'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                    'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                }
                day_name_es = day_names_es.get(slots_data.get("day_of_week", ""), selected_date.strftime('%A'))
                
                message = (
                    f"⏰ Horarios disponibles para **{service.name}**\n"
                    f"📅 {day_name_es} {selected_date.strftime('%d/%m/%Y')}\n\n"
                    f"Elige el horario que prefieras:"
                )
                
                keyboard = []
                
                # Añadir slots agrupados por turno
                shift_emoji = {"mañana": "🌅", "tarde": "☀️", "noche": "🌙"}
                
                for shift_name in sorted(slots_by_shift.keys(), key=lambda x: slots_by_shift[x]["order"]):
                    shift_data = slots_by_shift[shift_name]
                    
                    # Header del turno (solo si hay múltiples turnos)
                    if len(slots_by_shift) > 1:
                        keyboard.append([{
                            "text": f"{shift_emoji.get(shift_name, '')} {shift_name.upper()}",
                            "callback_data": "noop"  # No hace nada, solo visual
                        }])
                    
                    # Botones de horarios (máximo 3 por fila)
                    row = []
                    for i, slot in enumerate(shift_data["slots"][:12]):  # Max 12 slots por turno
                        emp_param = str(slot["employee_id"])
                        slot_param = str(slot["slot_id"])
                        
                        button_text = f"🕒 {slot['time']}"
                        
                        # Si hay múltiples empleados, mostrar nombre
                        if len(slots_data["employees"]) > 1 and not employee_id:
                            button_text += f" ({slot['employee_name'].split()[0]})"
                        
                        callback_data = f"apt_time_{date_str}_{service_id}_{emp_param}_{slot_param}"
                        
                        row.append({
                            "text": button_text,
                            "callback_data": callback_data
                        })
                        
                        # Añadir fila cada 3 botones
                        if len(row) == 3 or i == len(shift_data["slots"]) - 1:
                            keyboard.append(row)
                            row = []
                
                # Botón para volver
                keyboard.append([{
                    "text": "⬅️ Cambiar fecha",
                    "callback_data": f"apt_employee_{employee_id if employee_id else 'any'}_{service_id}"
                }])
                
                reply_markup = {"inline_keyboard": keyboard}
                
                await send_message_func(chat_id, message, reply_markup)
                
            finally:
                db.close()
            
        except Exception as e:
            _logger.error(f"Error handling date selection: {e}", exc_info=True)
            await send_message_func(
                chat_id,
                "😅 Hubo un problema cargando los horarios. Por favor intenta de nuevo."
            )
    
    @staticmethod
    async def _handle_time_selection(
        date_str: str,
        service_id: int,
        employee_id: int,
        slot_id: int,
        chat_id: int,
        business_id: int,
        send_message_func: Callable
    ):
        """
        Maneja selección de horario y muestra confirmación CON EMPLEADO Y SLOT.
        
        Valida que el slot siga disponible antes de mostrar confirmación.
        """
        try:
            from ..models import Employee, EmployeeSlot
            from ..models.customer import Customer
            
            db_gen = get_database()
            db = next(db_gen)
            
            try:
                # Obtener información del servicio
                service = db.query(Service).filter(Service.id == service_id).first()
                if not service:
                    await send_message_func(chat_id, "❌ Error: Servicio no encontrado.")
                    return
                
                # Obtener información del empleado
                employee = db.query(Employee).filter(Employee.id == employee_id).first()
                if not employee:
                    await send_message_func(chat_id, "❌ Error: Profesional no encontrado.")
                    return
                
                # Obtener información del slot
                slot = db.query(EmployeeSlot).filter(EmployeeSlot.id == slot_id).first()
                if not slot:
                    await send_message_func(chat_id, "❌ Error: Horario no encontrado.")
                    return
                
                # Validar que el slot siga disponible
                selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                appointment_datetime = datetime.combine(selected_date, slot.slot_time)
                appointment_datetime = appointment_datetime.replace(tzinfo=timezone.utc)
                
                # Verificar si ya existe una cita en este horario
                from ..models.appointment import Appointment, AppointmentStatus
                existing_appointment = db.query(Appointment).filter(
                    Appointment.employee_id == employee_id,
                    Appointment.appointment_datetime == appointment_datetime,
                    Appointment.status.in_([
                        AppointmentStatus.PENDING,
                        AppointmentStatus.CONFIRMED
                    ])
                ).first()
                
                if existing_appointment:
                    # Horario ya fue tomado
                    message = (
                        f"😔 Lo siento, este horario acaba de ser tomado por otro cliente.\n\n"
                        f"💡 Te sugiero elegir otro horario."
                    )
                    keyboard = [[{
                        "text": "⬅️ Ver otros horarios",
                        "callback_data": f"apt_date_{date_str}_{service_id}_{employee_id}"
                    }]]
                    reply_markup = {"inline_keyboard": keyboard}
                    await send_message_func(chat_id, message, reply_markup)
                    return
                
                # Obtener información del cliente
                customer = db.query(Customer).filter(
                    Customer.telegram_user_id == chat_id,
                    Customer.business_id == business_id
                ).first()
                
                # Formatear información para confirmación
                day_names_es = {
                    'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                    'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                }
                day_name_es = day_names_es.get(selected_date.strftime('%A'), selected_date.strftime('%A'))
                
                # Crear mensaje de confirmación empático
                message = "✨ **Resumen de tu Cita**\n\n"
                
                if customer:
                    message += f"👤 **Cliente:** {customer.first_name or 'Usuario'}\n"
                
                message += f"🎯 **Servicio:** {service.name}\n"
                message += f"👨‍⚕️ **Profesional:** {employee.full_name}\n"
                
                if employee.specialization:
                    message += f"🏅 **Especialidad:** {employee.specialization}\n"
                
                if service.duration_minutes:
                    message += f"⏱️ **Duración:** {service.duration_minutes} minutos\n"
                
                if service.price:
                    message += f"💰 **Precio:** ${service.price}\n"
                
                message += f"📅 **Fecha:** {day_name_es} {selected_date.strftime('%d/%m/%Y')}\n"
                message += f"🕐 **Hora:** {slot.slot_time.strftime('%H:%M')}\n\n"
                message += "¿Todo listo para confirmar tu cita? 😊"
                
                # Crear botones de confirmación
                # Formato: apt_confirm_{service_id}_{employee_id}_{slot_id}_{date_str}
                keyboard = [
                    [{
                        "text": "✅ Sí, confirmar cita",
                        "callback_data": f"apt_confirm_{service_id}_{employee_id}_{slot_id}_{date_str}"
                    }],
                    [{
                        "text": "⬅️ Cambiar horario",
                        "callback_data": f"apt_date_{date_str}_{service_id}_{employee_id}"
                    }],
                    [{
                        "text": "👥 Cambiar profesional",
                        "callback_data": f"apt_service_{service_id}"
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
        employee_id: int,
        slot_id: int,
        date_str: str,
        chat_id: int,
        business_id: int,
        send_message_func: Callable
    ):
        """
        Maneja la confirmación final de la cita usando AppointmentManagementService.
        
        Usa el servicio de gestión completo que valida:
        - Empleado activo
        - Empleado puede prestar el servicio
        - Slot existe y está disponible
        - No hay conflictos de horario
        """
        try:
            from ..services.appointment_service import AppointmentManagementService
            from ..schemas.appointment import AppointmentCreate
            from ..models import Employee, EmployeeSlot
            from ..models.customer import Customer
            
            db_gen = get_database()
            db = next(db_gen)
            
            try:
                # Obtener información del cliente
                customer = db.query(Customer).filter(
                    Customer.telegram_user_id == chat_id,
                    Customer.business_id == business_id
                ).first()
                
                if not customer:
                    await send_message_func(
                        chat_id,
                        "❌ Error: No se encontró tu información de cliente.\n"
                        "Por favor inicia una conversación con /start"
                    )
                    return
                
                # Obtener información del servicio, empleado y slot
                service = db.query(Service).filter(Service.id == service_id).first()
                employee = db.query(Employee).filter(Employee.id == employee_id).first()
                slot = db.query(EmployeeSlot).filter(EmployeeSlot.id == slot_id).first()
                
                if not service or not employee or not slot:
                    await send_message_func(
                        chat_id,
                        "❌ Error: No se pudo encontrar la información de la cita.\n"
                        "Por favor intenta agendar nuevamente."
                    )
                    return
                
                # Construir datetime
                selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
                appointment_datetime = datetime.combine(selected_date, slot.slot_time)
                appointment_datetime = appointment_datetime.replace(tzinfo=timezone.utc)
                
                # Preparar datos para crear la cita
                appointment_data = AppointmentCreate(
                    business_id=business_id,
                    user_id=customer.id,
                    service_id=service_id,
                    employee_id=employee_id,
                    employee_slot_id=slot_id,
                    appointment_datetime=appointment_datetime,
                    duration_minutes=service.duration_minutes,
                    client_name=f"{customer.first_name or ''} {customer.last_name or ''}".strip() or "Cliente Telegram",
                    client_phone=customer.phone or "",
                    client_email=customer.email or "",
                    client_notes=f"Reserva realizada vía Telegram (chat_id: {chat_id})",
                    status="PENDING"  # Inicia como PENDING, el negocio puede confirmar
                )
                
                # Crear la cita usando AppointmentManagementService con todas las validaciones
                appointment_service = AppointmentManagementService()
                
                try:
                    appointment = appointment_service.create_appointment(
                        appointment_data, db
                    )
                    
                    # Formatear información de la cita confirmada
                    day_names_es = {
                        'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
                        'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
                    }
                    day_name_es = day_names_es.get(selected_date.strftime('%A'), selected_date.strftime('%A'))
                    
                    # Mensaje de éxito empático y completo
                    message = "🎉 **¡Tu cita ha sido agendada exitosamente!**\n\n"
                    message += f"📋 **Número de reserva:** #{appointment.id}\n\n"
                    message += "**📌 Detalles de tu Cita:**\n"
                    message += f"🎯 Servicio: {service.name}\n"
                    message += f"👨‍⚕️ Profesional: {employee.full_name}\n"
                    
                    if employee.specialization:
                        message += f"🏅 Especialidad: {employee.specialization}\n"
                    
                    message += f"📅 Fecha: {day_name_es} {selected_date.strftime('%d de %B, %Y')}\n"
                    message += f"🕐 Hora: {slot.slot_time.strftime('%H:%M')}\n"
                    
                    if service.duration_minutes:
                        end_time = (datetime.combine(selected_date, slot.slot_time) + 
                                   timedelta(minutes=service.duration_minutes)).time()
                        message += f"⏱️ Duración: {service.duration_minutes} min (hasta las {end_time.strftime('%H:%M')})\n"
                    
                    if service.price:
                        message += f"💰 Inversión: ${service.price}\n"
                    
                    message += "\n**📝 Recordatorios Importantes:**\n"
                    message += "✓ Por favor llega 5-10 minutos antes\n"
                    message += "✓ Si necesitas cancelar o reprogramar, avísanos con al menos 24h de anticipación\n"
                    message += "✓ Guarda este mensaje como comprobante\n\n"
                    
                    message += "📲 **Estado:** Pendiente de confirmación del negocio\n"
                    message += "Te notificaremos cuando sea confirmada.\n\n"
                    message += "¿Necesitas ayuda con algo más? 😊"
                    
                    await send_message_func(chat_id, message)
                    
                    # Notificar al manager sobre la nueva cita
                    try:
                        from ..services.telegram_service import notify_manager_new_appointment
                        from ..services.telegram_bot_manager import active_bots
                        
                        bot_instance = active_bots.get(business_id)
                        if bot_instance:
                            await notify_manager_new_appointment(appointment, bot_instance, db)
                        else:
                            _logger.warning(f"No se encontró bot activo para business_id {business_id}, notificación al manager omitida")
                    except Exception as notify_error:
                        _logger.error(f"Error notificando al manager sobre cita {appointment.id}: {notify_error}")
                        # No interrumpir el flujo si falla la notificación
                    
                    # Log detallado para administración
                    _logger.info(
                        f"✅ Nueva cita creada - ID: {appointment.id}, "
                        f"Cliente: {customer.first_name} {customer.last_name} (Chat: {chat_id}), "
                        f"Servicio: {service.name}, Empleado: {employee.full_name}, "
                        f"Fecha: {appointment_datetime.isoformat()}"
                    )
                    
                except ValueError as ve:
                    # Error de validación del AppointmentManagementService
                    error_msg = str(ve)
                    
                    _logger.warning(f"Error de validación al crear cita: {error_msg}")
                    
                    # Mensajes empáticos según el tipo de error
                    if "no está activo" in error_msg.lower():
                        user_message = (
                            "😔 Lo sentimos, el profesional seleccionado no está disponible en este momento.\n\n"
                            "💡 Por favor intenta con otro profesional o contáctanos directamente."
                        )
                    elif "no puede prestar" in error_msg.lower():
                        user_message = (
                            "😔 Lo sentimos, hubo un problema con la asignación del profesional.\n\n"
                            "💡 Por favor intenta seleccionar otro profesional."
                        )
                    elif "slot" in error_msg.lower() or "horario" in error_msg.lower():
                        user_message = (
                            "😔 Este horario acaba de ser tomado por otro cliente.\n\n"
                            "💡 Por favor elige otro horario disponible."
                        )
                    elif "conflicto" in error_msg.lower() or "cita" in error_msg.lower():
                        user_message = (
                            "😔 El profesional ya tiene una cita en este horario.\n\n"
                            "💡 Por favor elige otro horario."
                        )
                    else:
                        user_message = (
                            f"😅 No se pudo completar la reserva: {error_msg}\n\n"
                            f"💡 Por favor intenta con otro horario o contáctanos para ayudarte."
                        )
                    
                    # Botón para reintentar
                    keyboard = [[{
                        "text": "🔄 Intentar de nuevo",
                        "callback_data": f"apt_employee_{employee_id}_{service_id}"
                    }]]
                    reply_markup = {"inline_keyboard": keyboard}
                    
                    await send_message_func(chat_id, user_message, reply_markup)
                
            finally:
                db.close()
                
        except Exception as e:
            _logger.error(f"Error confirming appointment: {e}")
            await send_message_func(
                chat_id,
                "😅 Hubo un problema confirmando tu cita. Por favor intenta de nuevo o "
                "contacta al administrador si el problema persiste."
            )