"""
Appointment Booking Orchestrator - Orquestador de creación conversacional de citas
Responsabilidades:
- Validación de seguridad de datos de confirmación
- Resolución de IDs (service, employee, customer)
- Creación de cita usando AppointmentManagementService
- Generación de mensajes de éxito/error
"""

import logging
from datetime import datetime, timedelta
from typing import Tuple, Optional
from sqlalchemy.orm import Session

from app.schemas.booking_details import BookingConfirmation, BookingDetails, BookingStatus
from app.services.appointment_service import AppointmentManagementService
from app.models import Service, Employee, Customer, Appointment
from app.models.service import ServiceStatus
from app.models.employee import EmployeeStatus
from app.schemas.appointment import AppointmentCreate

_logger = logging.getLogger(__name__)


class AppointmentBookingOrchestrator:
    """
    Orquesta la creación conversacional de citas cuando el LLM
    detecta confirmación explícita del usuario
    """
    
    @staticmethod
    def validate_booking_safety(
        booking_confirmation: BookingConfirmation
    ) -> Tuple[bool, Optional[str]]:
        """
        Validaciones de seguridad críticas que NO deben depender del LLM
        
        Args:
            booking_confirmation: Confirmación desde UnifiedResponse
        
        Returns:
            (is_valid, error_message)
        """
        
        # 1. Estado debe ser READY_TO_CREATE
        if booking_confirmation.status != BookingStatus.READY_TO_CREATE:
            return False, f"Estado no es READY_TO_CREATE: {booking_confirmation.status.value}"
        
        # 2. Detalles deben existir
        if not booking_confirmation.details:
            return False, "Faltan detalles de la cita"
        
        details = booking_confirmation.details
        
        # 3. Campos obligatorios presentes
        if not details.service_name or not details.service_name.strip():
            return False, "Falta nombre del servicio"
        
        if not details.date or not details.date.strip():
            return False, "Falta fecha de la cita"
        
        if not details.time or not details.time.strip():
            return False, "Falta hora de la cita"
        
        # 4. Fecha no es pasado (validar con margen de 1 hora para evitar issues de timezone)
        try:
            booking_datetime = datetime.strptime(
                f"{details.date} {details.time}", 
                "%Y-%m-%d %H:%M"
            )
            
            now = datetime.now()
            
            # Permitir hasta 1 hora en el pasado (margen de error)
            if booking_datetime < now - timedelta(hours=1):
                return False, f"Fecha/hora es pasado: {booking_datetime.strftime('%Y-%m-%d %H:%M')}"
        
        except ValueError as e:
            return False, f"Formato de fecha/hora inválido: {e}"
        
        # 5. Confianza mínima del LLM (umbral configurable)
        MIN_CONFIDENCE = 0.80
        if booking_confirmation.confidence < MIN_CONFIDENCE:
            return False, f"Confianza muy baja: {booking_confirmation.confidence:.2f} < {MIN_CONFIDENCE}"
        
        # 6. No hay errores de validación del LLM
        if booking_confirmation.validation_errors:
            return False, f"Errores de validación: {', '.join(booking_confirmation.validation_errors)}"
        
        _logger.info(
            f"[BookingOrchestrator] Validación de seguridad PASÓ - "
            f"Servicio: {details.service_name}, Fecha: {details.date}, "
            f"Hora: {details.time}, Confianza: {booking_confirmation.confidence:.2f}"
        )
        
        return True, None
    
    @staticmethod
    async def create_appointment_from_conversation(
        booking_details: BookingDetails,
        chat_id: int,
        business_id: int,
        db: Session
    ) -> Tuple[Appointment, str]:
        """
        Crea cita en BD usando AppointmentManagementService existente
        
        Args:
            booking_details: Detalles extraídos por el LLM
            chat_id: Chat ID de Telegram del usuario
            business_id: ID del negocio
            db: Sesión de base de datos
        
        Returns:
            (appointment, success_message)
        
        Raises:
            ValueError: Si falla validación de servicio/empleado/customer
        """
        
        _logger.info(
            f"[BookingOrchestrator] Iniciando creación de cita - "
            f"Servicio: {booking_details.service_name}, "
            f"Fecha: {booking_details.date}, Hora: {booking_details.time}"
        )
        
        # 1. Resolver service_id desde service_name
        service = db.query(Service).filter(
            Service.business_id == business_id,
            Service.name.ilike(f"%{booking_details.service_name}%"),
            Service.status == ServiceStatus.ACTIVE
        ).first()
        
        if not service:
            # Intentar búsqueda más flexible sin %
            service = db.query(Service).filter(
                Service.business_id == business_id,
                Service.status == ServiceStatus.ACTIVE
            ).all()
            
            # Buscar coincidencia parcial
            service_name_lower = booking_details.service_name.lower()
            for s in service:
                if service_name_lower in s.name.lower() or s.name.lower() in service_name_lower:
                    service = s
                    break
            else:
                raise ValueError(
                    f"No encontré el servicio '{booking_details.service_name}'. "
                    f"Por favor verifica el nombre del servicio que deseas agendar."
                )
        
        _logger.info(f"[BookingOrchestrator] Servicio resuelto: {service.name} (ID: {service.id})")
        
        # 2. Obtener customer desde chat_id
        customer = db.query(Customer).filter(
            Customer.telegram_user_id == chat_id,
            Customer.business_id == business_id
        ).first()
        
        if not customer:
            raise ValueError(
                f"No encontré tu perfil de cliente. "
                f"Por favor usa el comando /start primero."
            )
        
        _logger.info(f"[BookingOrchestrator] Cliente encontrado: {customer.first_name} {customer.last_name} (ID: {customer.id})")
        
        # 3. Resolver employee_id (opcional, o auto-asignar)
        employee_id = None
        employee = None
        
        if booking_details.employee_name:
            employee = db.query(Employee).filter(
                Employee.business_id == business_id,
                Employee.first_name.ilike(f"%{booking_details.employee_name}%"),
                Employee.status == EmployeeStatus.ACTIVE
            ).first()
            
            if employee:
                employee_id = employee.id
                _logger.info(f"[BookingOrchestrator] Empleado resuelto: {employee.first_name} (ID: {employee.id})")
            else:
                _logger.warning(
                    f"[BookingOrchestrator] Empleado '{booking_details.employee_name}' no encontrado, "
                    f"se auto-asignará"
                )
        
        # 4. Construir datetime
        appointment_datetime = datetime.strptime(
            f"{booking_details.date} {booking_details.time}",
            "%Y-%m-%d %H:%M"
        )
        
        _logger.info(f"[BookingOrchestrator] Fecha/hora construida: {appointment_datetime}")
        
        # 5. Construir AppointmentCreate schema
        appointment_data = AppointmentCreate(
            business_id=business_id,
            user_id=customer.id,
            service_id=service.id,
            employee_id=employee_id,  # Puede ser None, se auto-asigna en el servicio
            appointment_datetime=appointment_datetime,
            duration_minutes=booking_details.duration_minutes or service.duration_minutes,
            client_name=f"{customer.first_name or ''} {customer.last_name or ''}".strip() or "Cliente Telegram",
            client_phone=customer.phone or "",
            client_email=customer.email or "",
            client_notes=booking_details.client_notes or f"Reserva conversacional vía Telegram (chat_id: {chat_id})",
            status="PENDING"  # Inicia como PENDING, el negocio confirma después
        )
        
        # 6. Crear cita con todas las validaciones
        appointment_service = AppointmentManagementService()
        appointment = appointment_service.create_appointment(appointment_data, db)
        
        _logger.info(
            f"[BookingOrchestrator] ✅ Cita creada exitosamente - "
            f"ID: {appointment.id}, Cliente: {customer.first_name} {customer.last_name}, "
            f"Servicio: {service.name}, Fecha: {appointment_datetime.strftime('%Y-%m-%d %H:%M')}"
        )
        
        # 7. Formatear mensaje de éxito
        success_message = AppointmentBookingOrchestrator._format_success_message(
            appointment, service, appointment_datetime, employee
        )
        
        return appointment, success_message
    
    @staticmethod
    def _format_success_message(
        appointment: Appointment,
        service: Service,
        appointment_datetime: datetime,
        employee: Optional[Employee]
    ) -> str:
        """Formatea mensaje de éxito con detalles de la cita"""
        
        day_names_es = {
            'Monday': 'Lunes', 'Tuesday': 'Martes', 'Wednesday': 'Miércoles',
            'Thursday': 'Jueves', 'Friday': 'Viernes', 'Saturday': 'Sábado', 'Sunday': 'Domingo'
        }
        
        month_names_es = {
            1: 'enero', 2: 'febrero', 3: 'marzo', 4: 'abril',
            5: 'mayo', 6: 'junio', 7: 'julio', 8: 'agosto',
            9: 'septiembre', 10: 'octubre', 11: 'noviembre', 12: 'diciembre'
        }
        
        selected_date = appointment_datetime.date()
        day_name_es = day_names_es.get(selected_date.strftime('%A'), selected_date.strftime('%A'))
        month_name_es = month_names_es.get(selected_date.month, str(selected_date.month))
        
        message = f"""🎉 **¡Tu cita ha sido agendada exitosamente!**

📋 **Número de reserva:** #{appointment.id}

**📌 Detalles de tu Cita:**
🎯 Servicio: {service.name}
📅 Fecha: {day_name_es} {selected_date.day} de {month_name_es}, {selected_date.year}
🕐 Hora: {appointment_datetime.strftime('%H:%M')}"""
        
        if appointment.duration_minutes:
            end_time = appointment_datetime + timedelta(minutes=appointment.duration_minutes)
            message += f"\n⏱️ Duración: {appointment.duration_minutes} min (hasta las {end_time.strftime('%H:%M')})"
        
        if employee:
            message += f"\n👨‍⚕️ Profesional: {employee.full_name}"
            if employee.specialization:
                message += f"\n🏅 Especialidad: {employee.specialization}"
        
        if service.price:
            message += f"\n💰 Inversión: ${service.price}"
        
        message += f"""

**📝 Recordatorios Importantes:**
✓ Por favor llega 5-10 minutos antes
✓ Si necesitas cancelar o reprogramar, avísanos con al menos 24h de anticipación
✓ Guarda este mensaje como comprobante

📲 **Estado:** Pendiente de confirmación del negocio
Te notificaremos cuando sea confirmada.

¿Necesitas ayuda con algo más? 😊"""
        
        return message
