"""
Appointment Management Service - Gestión integral de citas
Responsabilidades:
- CRUD completo de appointments
- Validación de disponibilidad y conflictos
- Gestión de estados y transiciones
- Cálculo de slots disponibles
- Estadísticas y reportes
- Integración con RAG para sincronización
"""

import logging
from datetime import datetime, date, time, timedelta, timezone
from typing import List, Optional, Dict, Tuple
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func, text, desc

from ..database import get_database
from ..models.appointment import Appointment, AppointmentStatus
from ..models.service import Service, ServiceStatus
from ..models.business import Business
from ..models.business_schedule import BusinessSchedule, DayOfWeek
from ..models.service_schedule import ServiceSchedule
from ..models.customer import Customer
from ..models.employee import Employee, EmployeeStatus
from ..models.employee_service import EmployeeService
from ..models.employee_slot import EmployeeSlot
from ..schemas.appointment import (
    AppointmentCreate, AppointmentUpdate, AppointmentFilters, 
    AvailabilityRequest, TimeSlot, AvailabilityResponse,
    AppointmentStatsResponse
)
from .notification_service import NotificationService

_logger = logging.getLogger(__name__)


class AppointmentManagementService:
    """Servicio de gestión integral de citas"""
    
    @staticmethod
    def create_appointment(appointment_data: AppointmentCreate, db: Session) -> Appointment:
        """
        Crear nueva cita con validaciones completas de empleado, servicio y disponibilidad.
        
        Validaciones:
        1. Negocio, servicio y usuario existen
        2. Empleado especificado existe y está activo
        3. Empleado puede prestar el servicio solicitado
        4. Existe slot disponible del empleado para el horario
        5. Empleado no tiene otra cita en ese horario
        """
        
        # Validar que el negocio existe
        business = db.query(Business).filter(Business.id == appointment_data.business_id).first()
        if not business:
            raise ValueError(f"Negocio {appointment_data.business_id} no encontrado")
        
        # Validar que el servicio existe y pertenece al negocio
        service = db.query(Service).filter(
            and_(Service.id == appointment_data.service_id,
                 Service.business_id == appointment_data.business_id)
        ).first()
        if not service:
            raise ValueError(f"Servicio {appointment_data.service_id} no encontrado en negocio {appointment_data.business_id}")
        
        # Validar que el usuario existe
        user = db.query(Customer).filter(Customer.id == appointment_data.user_id).first()
        if not user:
            raise ValueError(f"Usuario {appointment_data.user_id} no encontrado")
        
        # 🆕 ASIGNACIÓN AUTOMÁTICA DE EMPLEADO si no se especifica
        if not appointment_data.employee_id:
            _logger.info(f"Asignación automática de empleado para servicio {appointment_data.service_id}")
            
            # Buscar empleado disponible para este servicio en el horario solicitado
            auto_assigned_employee = AppointmentManagementService._find_available_employee(
                business_id=appointment_data.business_id,
                service_id=appointment_data.service_id,
                appointment_datetime=appointment_data.appointment_datetime,
                db=db
            )
            
            if not auto_assigned_employee:
                raise ValueError(
                    "No hay empleados disponibles para este servicio en el horario solicitado. "
                    "Por favor, seleccione otro horario."
                )
            
            appointment_data.employee_id = auto_assigned_employee.id
            _logger.info(f"Empleado asignado automáticamente: {auto_assigned_employee.full_name} (ID: {auto_assigned_employee.id})")
        
        # 🆕 VALIDACIÓN CRÍTICA #1: Verificar que el empleado existe y está activo
        employee = db.query(Employee).filter(
            and_(
                Employee.id == appointment_data.employee_id,
                Employee.business_id == appointment_data.business_id,
                Employee.status == EmployeeStatus.ACTIVE
            )
        ).first()
        
        if not employee:
            raise ValueError(f"Empleado {appointment_data.employee_id} no encontrado o inactivo")
        
        # 🆕 VALIDACIÓN CRÍTICA #2: Verificar que el empleado puede prestar este servicio
        employee_service = db.query(EmployeeService).filter(
            and_(
                EmployeeService.employee_id == appointment_data.employee_id,
                EmployeeService.service_id == appointment_data.service_id,
                EmployeeService.is_active == True
            )
        ).first()
        
        if not employee_service:
            raise ValueError(
                f"{employee.full_name} no está habilitado para prestar el servicio '{service.name}'"
            )
        
        # Obtener duración efectiva del servicio para este empleado
        service_duration = employee_service.effective_duration
        
        # 🆕 VALIDACIÓN CRÍTICA #3: Verificar que existe un slot del empleado para este horario
        appointment_date = appointment_data.appointment_datetime.date()
        appointment_time = appointment_data.appointment_datetime.time()
        day_of_week = AppointmentManagementService._get_day_of_week_enum(appointment_date)
        
        matching_slot = db.query(EmployeeSlot).filter(
            and_(
                EmployeeSlot.employee_id == appointment_data.employee_id,
                EmployeeSlot.day_of_week == day_of_week,
                EmployeeSlot.slot_time == appointment_time,
                EmployeeSlot.is_active == True
            )
        ).first()
        
        if not matching_slot:
            raise ValueError(
                f"{employee.full_name} no tiene disponibilidad el {day_of_week.value} "
                f"a las {appointment_time.strftime('%H:%M')}"
            )
        
        # Verificar vigencia del slot para esta fecha
        if not matching_slot.is_available_for_date(appointment_date):
            raise ValueError(f"El slot no está activo para la fecha {appointment_date}")
        
        # Verificar que el servicio cabe en el slot
        if not matching_slot.can_accommodate_service(service_duration):
            raise ValueError(
                f"El servicio requiere {service_duration} minutos pero el slot "
                f"solo permite {matching_slot.max_duration_minutes} minutos"
            )
        
        # 🆕 VALIDACIÓN CRÍTICA #4: Verificar que el empleado no tiene otra cita en ese horario
        conflicting_appointment = db.query(Appointment).filter(
            and_(
                Appointment.employee_id == appointment_data.employee_id,
                Appointment.appointment_datetime == appointment_data.appointment_datetime,
                Appointment.status.in_([
                    AppointmentStatus.PENDING,
                    AppointmentStatus.CONFIRMED
                ])
            )
        ).first()
        
        if conflicting_appointment:
            conflict_service = conflicting_appointment.service.name if conflicting_appointment.service else 'N/A'
            raise ValueError(
                f"{employee.full_name} ya tiene una cita a las {appointment_time.strftime('%H:%M')}. "
                f"Cita existente: {conflict_service} para {conflicting_appointment.client_name}"
            )
        
        # ✅ TODAS LAS VALIDACIONES PASARON - Crear la cita
        appointment = Appointment(
            business_id=appointment_data.business_id,
            service_id=appointment_data.service_id,
            user_id=appointment_data.user_id,
            employee_id=appointment_data.employee_id,  # 🆕 Asignar empleado
            employee_slot_id=matching_slot.id,  # 🆕 Vincular al slot
            appointment_datetime=appointment_data.appointment_datetime,
            duration_minutes=service_duration,  # Usar duración del empleado-servicio
            status=AppointmentStatus.PENDING,
            client_notes=appointment_data.notes,
            client_name=appointment_data.client_name,
            client_phone=appointment_data.client_phone,
            client_email=appointment_data.client_email,
            price_snapshot=service.price,
            currency_snapshot=service.currency,
        )
        
        db.add(appointment)
        db.commit()
        db.refresh(appointment)
        
        _logger.info(
            f"Cita creada: ID {appointment.id} - {service.name} "
            f"con {employee.full_name} a las {appointment_time.strftime('%H:%M')}"
        )
        
        return appointment
    
    @staticmethod
    def get_appointment(appointment_id: int, business_id: Optional[int], db: Session) -> Optional[Appointment]:
        """Obtener cita por ID con validación multi-tenant"""
        query = db.query(Appointment).options(
            joinedload(Appointment.service),
            joinedload(Appointment.business),
            joinedload(Appointment.user),
            joinedload(Appointment.employee)  # 🆕 Incluir empleado
        ).filter(Appointment.id == appointment_id)
        
        if business_id:
            query = query.filter(Appointment.business_id == business_id)
        
        return query.first()
    
    @staticmethod
    def get_available_slots_for_service(
        business_id: int,
        service_id: int,
        target_date: date,
        preferred_employee_id: Optional[int] = None,
        db: Session = None
    ) -> Dict:
        """
        Obtener slots disponibles para un servicio en una fecha específica.
        
        Retorna slots agrupados por empleado que puede prestar el servicio.
        
        Args:
            business_id: ID del negocio
            service_id: ID del servicio solicitado
            target_date: Fecha para consultar disponibilidad
            preferred_employee_id: (Opcional) ID de empleado preferido por el cliente
            db: Sesión de base de datos
            
        Returns:
            Dict con estructura:
            {
                "service_name": str,
                "date": str,
                "day_of_week": str,
                "employees": [
                    {
                        "employee_id": int,
                        "employee_name": str,
                        "available_slots": [
                            {
                                "slot_id": int,
                                "time": str,
                                "duration_minutes": int,
                                "is_available": bool,
                                "occupied_by": dict | None
                            }
                        ]
                    }
                ],
                "total_available_slots": int
            }
        """
        
        # 1. Obtener el servicio
        service = db.query(Service).filter(
            and_(
                Service.id == service_id,
                Service.business_id == business_id
            )
        ).first()
        
        if not service:
            raise ValueError("Servicio no encontrado")
        
        # 2. Encontrar empleados que pueden prestar este servicio
        employee_services_query = db.query(EmployeeService).join(Employee).filter(
            and_(
                EmployeeService.service_id == service_id,
                EmployeeService.business_id == business_id,
                EmployeeService.is_active == True,
                Employee.status == EmployeeStatus.ACTIVE
            )
        )
        
        # Si hay preferencia de empleado, filtrar
        if preferred_employee_id:
            employee_services_query = employee_services_query.filter(
                EmployeeService.employee_id == preferred_employee_id
            )
        
        employee_services = employee_services_query.all()
        
        if not employee_services:
            return {
                "service_name": service.name,
                "date": target_date.isoformat(),
                "message": "No hay empleados disponibles para este servicio",
                "employees": [],
                "total_available_slots": 0
            }
        
        # 3. Para cada empleado, buscar sus slots disponibles
        day_of_week = AppointmentManagementService._get_day_of_week_enum(target_date)
        result_employees = []
        
        for emp_service in employee_services:
            employee = emp_service.employee
            service_duration = emp_service.effective_duration
            
            # Buscar slots del empleado para este día
            employee_slots = db.query(EmployeeSlot).filter(
                and_(
                    EmployeeSlot.employee_id == employee.id,
                    EmployeeSlot.day_of_week == day_of_week,
                    EmployeeSlot.is_active == True
                )
            ).order_by(EmployeeSlot.slot_time).all()
            
            available_slots = []
            
            for slot in employee_slots:
                # Verificar vigencia del slot para esta fecha
                if not slot.is_available_for_date(target_date):
                    continue
                
                # Verificar que el servicio cabe en el slot
                if not slot.can_accommodate_service(service_duration):
                    continue
                
                # Verificar que no haya cita ocupando este slot
                slot_datetime = datetime.combine(target_date, slot.slot_time)
                
                existing_appointment = db.query(Appointment).filter(
                    and_(
                        Appointment.employee_id == employee.id,
                        Appointment.appointment_datetime == slot_datetime,
                        Appointment.status.in_([
                            AppointmentStatus.PENDING,
                            AppointmentStatus.CONFIRMED
                        ])
                    )
                ).first()
                
                slot_info = {
                    "slot_id": slot.id,
                    "time": slot.slot_time.strftime("%H:%M"),
                    "duration_minutes": service_duration,
                    "is_available": existing_appointment is None,
                    "occupied_by": None
                }
                
                if existing_appointment:
                    slot_info["occupied_by"] = {
                        "appointment_id": existing_appointment.id,
                        "client_name": existing_appointment.client_name,
                        "service_name": existing_appointment.service.name if existing_appointment.service else "N/A"
                    }
                
                available_slots.append(slot_info)
            
            # Solo incluir empleados con al menos 1 slot
            if available_slots:
                result_employees.append({
                    "employee_id": employee.id,
                    "employee_name": employee.full_name,
                    "employee_role": employee.role.value,
                    "specialization": employee.specialization,
                    "avatar_url": employee.avatar_url,
                    "available_slots": available_slots,
                    "service_duration": service_duration,
                    "service_price": float(emp_service.effective_price)
                })
        
        total_available = sum(
            len([s for s in emp["available_slots"] if s["is_available"]]) 
            for emp in result_employees
        )
        
        return {
            "service_name": service.name,
            "date": target_date.isoformat(),
            "day_of_week": day_of_week.value,
            "employees": result_employees,
            "total_available_slots": total_available
        }
    
    @staticmethod
    def list_appointments(filters: AppointmentFilters, db: Session) -> Tuple[List[Appointment], int]:
        """Listar citas con filtros y paginación"""
        query = db.query(Appointment).options(
            joinedload(Appointment.service),
            joinedload(Appointment.business),
            joinedload(Appointment.user)
        )
        
        # Aplicar filtros
        if filters.business_id:
            query = query.filter(Appointment.business_id == filters.business_id)
        
        if filters.service_id:
            query = query.filter(Appointment.service_id == filters.service_id)
        
        if filters.user_id:
            query = query.filter(Appointment.user_id == filters.user_id)
        
        if filters.status:
            query = query.filter(Appointment.status == filters.status)
        
        if filters.date_from:
            query = query.filter(func.date(Appointment.appointment_datetime) >= filters.date_from)
        
        if filters.date_to:
            query = query.filter(func.date(Appointment.appointment_datetime) <= filters.date_to)
        
        if filters.client_name:
            query = query.filter(Appointment.client_name.ilike(f"%{filters.client_name}%"))
        
        # 🗄️ FILTRO DE ARCHIVADO: Por defecto, excluir citas archivadas
        if not filters.include_archived:
            query = query.filter(Appointment.is_archived == False)
        
        # Contar total antes de paginación
        total = query.count()
        
        # Aplicar ordenamiento y paginación
        query = query.order_by(desc(Appointment.appointment_datetime))
        offset = (filters.page - 1) * filters.per_page
        appointments = query.offset(offset).limit(filters.per_page).all()
        
        return appointments, total
    
    @staticmethod
    def update_appointment(appointment_id: int, appointment_data: AppointmentUpdate, business_id: Optional[int], db: Session) -> Optional[Appointment]:
        """Actualizar cita existente con validación completa usando get_available_slots_for_service"""
        appointment = AppointmentManagementService.get_appointment(appointment_id, business_id, db)
        if not appointment:
            return None
        
        # Validar cambios de horario si se especifican
        if appointment_data.appointment_datetime:
            new_datetime = appointment_data.appointment_datetime
            new_duration = appointment_data.duration_minutes or appointment.duration_minutes
            
            # Solo validar disponibilidad si el horario cambia
            if new_datetime != appointment.appointment_datetime or new_duration != appointment.duration_minutes:
                # 🆕 Usar get_available_slots_for_service (mismo método que create y chat)
                # Este método ya valida EmployeeSlot, EmployeeService y disponibilidad real
                target_date = new_datetime.date()
                target_time = new_datetime.time()
                
                availability_data = AppointmentManagementService.get_available_slots_for_service(
                    business_id=appointment.business_id,
                    service_id=appointment.service_id,
                    target_date=target_date,
                    preferred_employee_id=appointment.employee_id,  # Mantener mismo empleado si es posible
                    db=db
                )
                
                # Verificar si el horario específico está disponible
                slot_found = False
                for employee_data in availability_data.get("employees", []):
                    for slot in employee_data.get("available_slots", []):
                        if slot["time"] == target_time.strftime("%H:%M") and slot["is_available"]:
                            # Verificar que no es la misma cita (excluir self)
                            occupied_by = slot.get("occupied_by")
                            if not occupied_by or occupied_by.get("appointment_id") == appointment.id:
                                slot_found = True
                                break
                    if slot_found:
                        break
                
                if not slot_found:
                    raise ValueError(
                        f"El horario {target_time.strftime('%H:%M')} del {target_date.strftime('%Y-%m-%d')} "
                        f"no está disponible para este servicio. "
                        f"Total de slots disponibles ese día: {availability_data.get('total_available_slots', 0)}"
                    )
        
        # Aplicar cambios
        old_status = appointment.status
        update_data = appointment_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(appointment, field, value)
        
        appointment.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(appointment)
        
        # Notify customer on status change
        if appointment_data.status and appointment_data.status != old_status:
            AppointmentManagementService._notify_customer_status_change(
                appointment, appointment_data.status, db
            )
        
        _logger.info(f"Cita actualizada: ID {appointment.id}")
        return appointment
    
    @staticmethod
    def delete_appointment(appointment_id: int, business_id: Optional[int], db: Session) -> bool:
        """Eliminar cita (soft delete cambiando estado)"""
        appointment = AppointmentManagementService.get_appointment(appointment_id, business_id, db)
        if not appointment:
            return False
        
        old_status = appointment.status
        appointment.status = AppointmentStatus.CANCELLED
        appointment.updated_at = datetime.now(timezone.utc)
        db.commit()
        
        # Notify customer of cancellation
        if old_status != AppointmentStatus.CANCELLED:
            AppointmentManagementService._notify_customer_status_change(
                appointment, AppointmentStatus.CANCELLED, db
            )
        
        _logger.info(f"Cita cancelada: ID {appointment.id}")
        return True
    
    @staticmethod
    def archive_appointment(appointment_id: int, business_id: Optional[int], db: Session) -> bool:
        """
        Archivar cita para ocultarla de la vista principal.
        
        Las citas archivadas:
        - No se muestran por defecto en list_appointments()
        - Mantienen su estado (CANCELLED, COMPLETED, etc.)
        - Conservan todo su historial
        - Pueden mostrarse con include_archived=True
        
        Args:
            appointment_id: ID de la cita a archivar
            business_id: ID del negocio (multi-tenant validation)
            db: Sesión de base de datos
            
        Returns:
            True si se archivó exitosamente, False si no se encontró
        """
        appointment = AppointmentManagementService.get_appointment(appointment_id, business_id, db)
        if not appointment:
            return False
        
        if appointment.is_archived:
            _logger.info(f"Cita ya estaba archivada: ID {appointment.id}")
            return True  # Ya archivada, consideramos éxito
        
        appointment.is_archived = True
        appointment.archived_at = datetime.now(timezone.utc)
        appointment.updated_at = datetime.now(timezone.utc)
        db.commit()
        
        _logger.info(f"Cita archivada: ID {appointment.id} (estado: {appointment.status.value})")
        return True
    
    @staticmethod
    def unarchive_appointment(appointment_id: int, business_id: Optional[int], db: Session) -> bool:
        """
        Desarchivar cita para volverla visible en la vista principal.
        
        Args:
            appointment_id: ID de la cita a desarchivar
            business_id: ID del negocio (multi-tenant validation)
            db: Sesión de base de datos
            
        Returns:
            True si se desarchivó exitosamente, False si no se encontró
        """
        appointment = AppointmentManagementService.get_appointment(appointment_id, business_id, db)
        if not appointment:
            return False
        
        if not appointment.is_archived:
            _logger.info(f"Cita no estaba archivada: ID {appointment.id}")
            return True  # Ya visible, consideramos éxito
        
        appointment.is_archived = False
        appointment.archived_at = None
        appointment.updated_at = datetime.now(timezone.utc)
        db.commit()
        
        _logger.info(f"Cita desarchivada: ID {appointment.id}")
        return True
    
    @staticmethod
    def get_availability(request: AvailabilityRequest, db: Session) -> List[AvailabilityResponse]:
        """
        ⚠️ LEGACY - Pre-sistema de empleados
        
        Obtener disponibilidad de slots usando lógica antigua (BusinessSchedule/ServiceSchedule).
        NO considera EmployeeSlot ni asignación de empleados.
        
        TODO: DEPRECAR - Usar get_available_slots_for_service() en su lugar
        Este método solo se mantiene por compatibilidad con endpoint /availability
        """
        
        # Validar servicio
        service = db.query(Service).filter(
            and_(Service.id == request.service_id,
                 Service.business_id == request.business_id)
        ).first()
        if not service:
            raise ValueError("Servicio no encontrado")
        
        # Determinar rango de fechas
        end_date = request.date_to or request.date_from
        current_date = request.date_from
        
        results = []
        
        while current_date <= end_date:
            availability = AppointmentManagementService._get_day_availability(
                business_id=request.business_id,
                service_id=request.service_id,
                target_date=current_date,
                service=service,
                db=db
            )
            
            if availability:
                results.append(availability)
            
            current_date += timedelta(days=1)
        
        return results
    
    @staticmethod
    def get_appointment_stats(business_id: int, db: Session) -> AppointmentStatsResponse:
        """Obtener estadísticas de citas para un negocio"""
        
        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        month_start = today.replace(day=1)
        
        # Consultas base
        base_query = db.query(Appointment).filter(Appointment.business_id == business_id)
        
        stats = AppointmentStatsResponse(
            business_id=business_id,
            total_appointments=base_query.count(),
            pending_appointments=base_query.filter(Appointment.status == AppointmentStatus.PENDING).count(),
            confirmed_appointments=base_query.filter(Appointment.status == AppointmentStatus.CONFIRMED).count(),
            completed_appointments=base_query.filter(Appointment.status == AppointmentStatus.COMPLETED).count(),
            cancelled_appointments=base_query.filter(Appointment.status == AppointmentStatus.CANCELLED).count(),
            today_appointments=base_query.filter(func.date(Appointment.appointment_datetime) == today).count(),
            this_week_appointments=base_query.filter(func.date(Appointment.appointment_datetime) >= week_start).count(),
            this_month_appointments=base_query.filter(func.date(Appointment.appointment_datetime) >= month_start).count()
        )
        
        return stats
    
    @staticmethod
    def bulk_update_status(appointment_ids: List[int], new_status: AppointmentStatus, business_id: Optional[int], db: Session) -> int:
        """Actualización en lote del estado de citas"""
        query = db.query(Appointment).filter(Appointment.id.in_(appointment_ids))
        
        if business_id:
            query = query.filter(Appointment.business_id == business_id)
        
        # Fetch appointments before update to notify customers
        appointments_to_notify = query.options(
            joinedload(Appointment.user),
            joinedload(Appointment.service)
        ).all()
        
        updated_count = db.query(Appointment).filter(
            Appointment.id.in_(appointment_ids)
        )
        if business_id:
            updated_count = updated_count.filter(Appointment.business_id == business_id)
        updated_count = updated_count.update({
            'status': new_status,
            'updated_at': datetime.now(timezone.utc)
        }, synchronize_session=False)
        
        db.commit()
        
        # Notify customers of status change
        for apt in appointments_to_notify:
            if apt.status != new_status:
                AppointmentManagementService._notify_customer_status_change(
                    apt, new_status, db
                )
        
        _logger.info(f"Actualización en lote: {updated_count} citas actualizadas a estado {new_status.value}")
        return updated_count
    
    # ========================================================================
    # Customer notification helper
    # ========================================================================

    @staticmethod
    def _notify_customer_status_change(
        appointment: Appointment,
        new_status: AppointmentStatus,
        db: Session
    ) -> None:
        """Send push notification to the customer when appointment status changes."""
        if not appointment.user_id:
            return

        status_messages = {
            AppointmentStatus.CONFIRMED: {
                "title": "Cita confirmada ✅",
                "body": "Tu cita para {service} el {date} a las {time} ha sido confirmada."
            },
            AppointmentStatus.CANCELLED: {
                "title": "Cita cancelada",
                "body": "Tu cita para {service} el {date} a las {time} fue cancelada. Contáctanos para reagendar."
            },
            AppointmentStatus.RESCHEDULED: {
                "title": "Cita reprogramada",
                "body": "Tu cita para {service} ha sido reprogramada. Revisa los nuevos detalles."
            },
        }

        msg_template = status_messages.get(new_status)
        if not msg_template:
            _logger.info(f"[CustomerNotify] No template for status {new_status.value}, skipping")
            return

        try:
            service_name = appointment.service.name if appointment.service else "tu servicio"
            apt_dt = appointment.appointment_datetime
            date_str = apt_dt.strftime("%d/%m/%Y") if apt_dt else ""
            time_str = apt_dt.strftime("%H:%M") if apt_dt else ""

            title = msg_template["title"]
            body = msg_template["body"].format(
                service=service_name, date=date_str, time=time_str
            )

            # Build URL to the business catalog
            business = appointment.business
            catalog_url = f"/{business.slug}" if business and business.slug else "/"

            _logger.info(
                f"[CustomerNotify] Sending push: customer_id={appointment.user_id}, "
                f"status={new_status.value}, title='{title}'"
            )

            # Use business logo for notification icon
            icon_url = None
            if business:
                icon_url = business.logo_small_url or business.logo_url

            NotificationService.send_push_to_customer(
                customer_id=appointment.user_id,
                business_id=appointment.business_id,
                title=title,
                body=body,
                url=catalog_url,
                db=db,
                icon=icon_url
            )
        except Exception as e:
            _logger.warning(f"[CustomerNotify] Failed for appointment {appointment.id}: {e}", exc_info=True)

    # ============================================================================
    # MÉTODOS LEGACY - Pre-sistema de empleados
    # TODO: DEPRECAR Y ELIMINAR - Usar get_available_slots_for_service() en su lugar
    # ============================================================================
    
    @staticmethod
    def _is_slot_available(business_id: int, service_id: int, appointment_datetime: datetime, 
                          duration_minutes: int, db: Session, exclude_appointment_id: Optional[int] = None) -> bool:
        """
        ⚠️ LEGACY - Pre-sistema de empleados
        
        Verificar si un slot está disponible usando BusinessSchedule/ServiceSchedule.
        NO considera EmployeeSlot ni asignación de empleados.
        
        TODO: DEPRECAR - Usar get_available_slots_for_service() en su lugar
        """
        
        appointment_date = appointment_datetime.date()
        appointment_time = appointment_datetime.time()
        
        # 1. Verificar que está dentro de horarios de negocio
        # Mapear weekday de Python (0=Monday, 6=Sunday) a nuestro enum
        weekday_to_enum = {
            0: DayOfWeek.MONDAY,
            1: DayOfWeek.TUESDAY,
            2: DayOfWeek.WEDNESDAY,
            3: DayOfWeek.THURSDAY,
            4: DayOfWeek.FRIDAY,
            5: DayOfWeek.SATURDAY,
            6: DayOfWeek.SUNDAY
        }
        
        day_of_week = weekday_to_enum[appointment_date.weekday()]
        
        # Buscar horario específico del servicio primero
        service_schedule = db.query(ServiceSchedule).filter(
            and_(ServiceSchedule.service_id == service_id,
                 ServiceSchedule.day_of_week == day_of_week)
        ).first()
        
        if service_schedule:
            if not (service_schedule.opening_time <= appointment_time <= service_schedule.closing_time):
                return False
        else:
            # Usar horario del negocio
            business_schedule = db.query(BusinessSchedule).filter(
                and_(BusinessSchedule.business_id == business_id,
                     BusinessSchedule.day_of_week == day_of_week)
            ).first()
            
            if not business_schedule or not (business_schedule.opening_time <= appointment_time <= business_schedule.closing_time):
                return False
        
        # 2. Verificar que no hay conflictos con otras citas
        # Para simplificar, verificamos conflictos directos en el mismo horario
        # En una implementación más avanzada se podría verificar solapamientos
        conflict_query = db.query(Appointment).filter(
            and_(Appointment.business_id == business_id,
                 Appointment.service_id == service_id,
                 Appointment.appointment_datetime == appointment_datetime,
                 Appointment.status.in_([AppointmentStatus.PENDING, AppointmentStatus.CONFIRMED]))
        )
        
        if exclude_appointment_id:
            conflict_query = conflict_query.filter(Appointment.id != exclude_appointment_id)
        
        return conflict_query.first() is None
    
    @staticmethod
    def _get_day_availability(business_id: int, service_id: int, target_date: date, 
                             service: Service, db: Session) -> Optional[AvailabilityResponse]:
        """
        ⚠️ LEGACY - Pre-sistema de empleados
        
        Obtener disponibilidad generando slots artificiales cada 30 minutos.
        NO considera EmployeeSlot ni asignación de empleados.
        
        TODO: DEPRECAR - Usar get_available_slots_for_service() en su lugar
        """
        
        # Mapear weekday de Python a nuestro enum
        weekday_to_enum = {
            0: DayOfWeek.MONDAY,
            1: DayOfWeek.TUESDAY,
            2: DayOfWeek.WEDNESDAY,
            3: DayOfWeek.THURSDAY,
            4: DayOfWeek.FRIDAY,
            5: DayOfWeek.SATURDAY,
            6: DayOfWeek.SUNDAY
        }
        
        day_of_week = weekday_to_enum[target_date.weekday()]
        
        # Buscar horario específico del servicio
        service_schedule = db.query(ServiceSchedule).filter(
            and_(ServiceSchedule.service_id == service_id,
                 ServiceSchedule.day_of_week == day_of_week)
        ).first()
        
        if service_schedule:
            open_time = service_schedule.opening_time
            close_time = service_schedule.closing_time
        else:
            # Usar horario del negocio
            business_schedule = db.query(BusinessSchedule).filter(
                and_(BusinessSchedule.business_id == business_id,
                     BusinessSchedule.day_of_week == day_of_week)
            ).first()
            
            if not business_schedule:
                return None  # No hay horarios configurados para este día
            
            open_time = business_schedule.opening_time
            close_time = business_schedule.closing_time
        
        # Generar slots cada 30 minutos (personalizable)
        slot_duration = timedelta(minutes=30)
        service_duration = timedelta(minutes=service.duration_minutes or 60)
        
        slots = []
        current_time = datetime.combine(target_date, open_time)
        end_time = datetime.combine(target_date, close_time)
        
        while current_time + service_duration <= end_time:
            slot_time = current_time.time()
            
            # Verificar disponibilidad
            is_available = AppointmentManagementService._is_slot_available(
                business_id=business_id,
                service_id=service_id,
                appointment_date=target_date,
                appointment_time=slot_time,
                db=db
            )
            
            reason = None if is_available else "Ocupado"
            
            slots.append(TimeSlot(
                time=slot_time,
                available=is_available,
                reason=reason
            ))
            
            current_time += slot_duration
        
        return AvailabilityResponse(
            business_id=business_id,
            service_id=service_id,
            date=target_date,
            service_name=service.name,
            service_duration_minutes=service.duration_minutes or 60,
            available_slots=slots,
            business_hours=f"{open_time.strftime('%H:%M')} - {close_time.strftime('%H:%M')}"
        )
    
    @staticmethod
    def _get_day_of_week_enum(target_date: date) -> DayOfWeek:
        """
        Convierte un objeto date de Python a enum DayOfWeek.
        
        Args:
            target_date: Fecha para obtener el día de la semana
            
        Returns:
            DayOfWeek enum correspondiente
        """
        weekday_to_enum = {
            0: DayOfWeek.MONDAY,
            1: DayOfWeek.TUESDAY,
            2: DayOfWeek.WEDNESDAY,
            3: DayOfWeek.THURSDAY,
            4: DayOfWeek.FRIDAY,
            5: DayOfWeek.SATURDAY,
            6: DayOfWeek.SUNDAY
        }
        return weekday_to_enum[target_date.weekday()]
    
    @staticmethod
    def _find_available_employee(
        business_id: int,
        service_id: int,
        appointment_datetime: datetime,
        db: Session
    ) -> Optional[Employee]:
        """
        Encuentra automáticamente el mejor empleado disponible para un servicio en un horario específico.
        
        Criterios de selección (en orden de prioridad):
        1. Empleado puede prestar el servicio (EmployeeService activo)
        2. Empleado tiene slot disponible en el día/hora solicitado
        3. Empleado no tiene otra cita en ese horario
        4. Mayor prioridad en EmployeeService.priority
        5. Mayor expertise_level
        
        Args:
            business_id: ID del negocio
            service_id: ID del servicio
            appointment_datetime: Fecha y hora solicitada
            db: Sesión de base de datos
            
        Returns:
            Employee asignado o None si no hay disponibilidad
        """
        
        appointment_date = appointment_datetime.date()
        appointment_time = appointment_datetime.time()
        day_of_week = AppointmentManagementService._get_day_of_week_enum(appointment_date)
        
        # 1. Obtener empleados que pueden prestar este servicio, ordenados por prioridad
        employee_services = db.query(EmployeeService).join(Employee).filter(
            and_(
                EmployeeService.service_id == service_id,
                EmployeeService.business_id == business_id,
                EmployeeService.is_active == True,
                Employee.status == EmployeeStatus.ACTIVE
            )
        ).order_by(
            desc(EmployeeService.priority),  # Mayor prioridad primero
            EmployeeService.expertise_level  # Luego por expertise
        ).all()

        _logger.info(f"Detalles de empleados: {[emp_service.employee.first_name for emp_service in employee_services]}")
        
        if not employee_services:
            _logger.warning(f"No hay empleados activos que puedan prestar el servicio {service_id}")
            return None
        
        # 2. Para cada empleado, verificar disponibilidad
        for emp_service in employee_services:
            employee = emp_service.employee
            service_duration = emp_service.effective_duration
            
            # 2.1. Verificar que tiene slot para este día/hora
            matching_slot = db.query(EmployeeSlot).filter(
                and_(
                    EmployeeSlot.employee_id == employee.id,
                    EmployeeSlot.day_of_week == day_of_week,
                    EmployeeSlot.slot_time == appointment_time,
                    EmployeeSlot.is_active == True
                )
            ).first()
            
            if not matching_slot:
                _logger.debug(
                    f"Empleado {employee.first_name} no tiene slot para {day_of_week.value} "
                    f"a las {appointment_time.strftime('%H:%M')}"
                )
                continue
            
            # 2.2. Verificar vigencia del slot para esta fecha
            if not matching_slot.is_available_for_date(appointment_date):
                _logger.debug(f"Slot de {employee.first_name} no vigente para fecha {appointment_date}")
                continue
            
            # 2.3. Verificar que el servicio cabe en el slot
            if not matching_slot.can_accommodate_service(service_duration):
                _logger.debug(
                    f"Slot de {employee.first_name} no permite servicio de {service_duration} minutos"
                )
                continue
            
            # 2.4. Verificar que no tiene otra cita en ese horario
            conflicting_appointment = db.query(Appointment).filter(
                and_(
                    Appointment.employee_id == employee.id,
                    Appointment.appointment_datetime == appointment_datetime,
                    Appointment.status.in_([
                        AppointmentStatus.PENDING,
                        AppointmentStatus.CONFIRMED
                    ])
                )
            ).first()

            if conflicting_appointment:
                _logger.debug(
                    f"Empleado {employee.first_name} ya tiene cita a las "
                    f"{appointment_time.strftime('%H:%M')}"
                )
                continue
            
            # ✅ Este empleado cumple todos los criterios
            _logger.info(
                f"Empleado seleccionado automáticamente: {employee.full_name} "
                f"(Prioridad: {emp_service.priority}, Expertise: {emp_service.expertise_level})"
            )
            return employee
        
        # No se encontró ningún empleado disponible
        _logger.warning(
            f"No hay empleados disponibles para servicio {service_id} "
            f"el {appointment_date} a las {appointment_time.strftime('%H:%M')}"
        )
        return None
    
    @staticmethod
    def _generate_availability_summary(business_id: int, db: Session) -> Dict:
        """
        Genera resumen de disponibilidad semanal para todos los servicios del negocio.
        
        Este método consolida información de:
        - Servicios activos del negocio
        - Empleados que pueden prestar cada servicio
        - Disponibilidad semanal de cada empleado
        - Total de slots disponibles por servicio
        
        Retorna un diccionario con estructura optimizada para RAG:
        {
            "business_id": int,
            "business_name": str,
            "generated_at": str,
            "services": [
                {
                    "service_id": int,
                    "service_name": str,
                    "category": str,
                    "total_employees": int,
                    "employees_available": [
                        {
                            "employee_id": int,
                            "employee_name": str,
                            "expertise_level": str,
                            "weekly_availability": {
                                "Lunes": ["09:00", "14:00"],
                                "Martes": ["09:00", "11:00", "14:00"],
                                ...
                            },
                            "total_weekly_slots": int
                        }
                    ],
                    "best_days": ["Lunes", "Martes"],  # Días con más slots
                    "total_weekly_slots": int
                }
            ]
        }
        """
        
        # Obtener información del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            raise ValueError(f"Negocio {business_id} no encontrado")
        
        # Obtener todos los servicios activos que requieren cita
        services = db.query(Service).filter(
            and_(
                Service.business_id == business_id,
                Service.status == ServiceStatus.ACTIVE,
                Service.requires_appointment == True
            )
        ).all()
        
        summary = {
            "business_id": business_id,
            "business_name": business.name,
            "generated_at": datetime.now().isoformat(),
            "services": []
        }
        
        # Para cada servicio, obtener disponibilidad
        for service in services:
            # Obtener empleados que pueden prestar este servicio
            employee_services = db.query(EmployeeService).join(Employee).filter(
                and_(
                    EmployeeService.service_id == service.id,
                    EmployeeService.business_id == business_id,
                    EmployeeService.is_active == True,
                    Employee.status == EmployeeStatus.ACTIVE
                )
            ).options(joinedload(EmployeeService.employee)).all()
            
            if not employee_services:
                continue  # Sin empleados activos, skip este servicio
            
            service_summary = {
                "service_id": service.id,
                "service_name": service.name,
                "category": service.category.value if service.category else "N/A",
                "total_employees": len(employee_services),
                "employees_available": [],
                "total_weekly_slots": 0
            }
            
            # Contador de slots por día para determinar best_days
            slots_per_day = {
                "Lunes": 0, "Martes": 0, "Miércoles": 0, "Jueves": 0,
                "Viernes": 0, "Sábado": 0, "Domingo": 0
            }
            
            # Para cada empleado, obtener su disponibilidad semanal
            for emp_service in employee_services:
                employee = emp_service.employee
                
                # Obtener slots activos del empleado (solo recurrentes)
                employee_slots = db.query(EmployeeSlot).filter(
                    and_(
                        EmployeeSlot.employee_id == employee.id,
                        EmployeeSlot.is_active == True,
                        EmployeeSlot.is_recurring == True
                    )
                ).order_by(EmployeeSlot.day_of_week, EmployeeSlot.slot_time).all()
                
                if not employee_slots:
                    continue  # Sin slots, skip empleado
                
                # Agrupar slots por día
                weekly_availability = {}
                total_employee_slots = 0
                
                for slot in employee_slots:
                    day_name = AppointmentManagementService._get_day_name_spanish_from_enum(slot.day_of_week)
                    time_str = slot.slot_time.strftime("%H:%M")
                    
                    if day_name not in weekly_availability:
                        weekly_availability[day_name] = []
                    
                    weekly_availability[day_name].append(time_str)
                    total_employee_slots += 1
                    slots_per_day[day_name] += 1
                
                employee_summary = {
                    "employee_id": employee.id,
                    "employee_name": employee.full_name,
                    "expertise_level": emp_service.expertise_level if emp_service.expertise_level else "N/A",
                    "weekly_availability": weekly_availability,
                    "total_weekly_slots": total_employee_slots
                }
                
                service_summary["employees_available"].append(employee_summary)
                service_summary["total_weekly_slots"] += total_employee_slots
            
            # Determinar best_days (top 3 días con más slots)
            sorted_days = sorted(slots_per_day.items(), key=lambda x: x[1], reverse=True)
            service_summary["best_days"] = [day for day, count in sorted_days[:3] if count > 0]
            
            if service_summary["employees_available"]:  # Solo añadir si tiene empleados
                summary["services"].append(service_summary)
        
        return summary
    
    @staticmethod
    def _get_day_name_spanish_from_enum(day_of_week: DayOfWeek) -> str:
        """Convierte DayOfWeek enum a nombre en español"""
        day_map = {
            DayOfWeek.MONDAY: "Lunes",
            DayOfWeek.TUESDAY: "Martes",
            DayOfWeek.WEDNESDAY: "Miércoles",
            DayOfWeek.THURSDAY: "Jueves",
            DayOfWeek.FRIDAY: "Viernes",
            DayOfWeek.SATURDAY: "Sábado",
            DayOfWeek.SUNDAY: "Domingo"
        }
        return day_map.get(day_of_week, "N/A")


# Instancia global del servicio
appointment_service = AppointmentManagementService()