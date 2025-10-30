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
from datetime import datetime, date, time, timedelta
from typing import List, Optional, Dict, Tuple
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func, text, desc

from ..database import get_database
from ..models.appointment import Appointment, AppointmentStatus
from ..models.service import Service
from ..models.business import Business
from ..models.business_schedule import BusinessSchedule, DayOfWeek
from ..models.service_schedule import ServiceSchedule
from ..models.customer import Customer
from ..schemas.appointment import (
    AppointmentCreate, AppointmentUpdate, AppointmentFilters, 
    AvailabilityRequest, TimeSlot, AvailabilityResponse,
    AppointmentStatsResponse
)

_logger = logging.getLogger(__name__)


class AppointmentManagementService:
    """Servicio de gestión integral de citas"""
    
    @staticmethod
    def create_appointment(appointment_data: AppointmentCreate, db: Session) -> Appointment:
        """Crear nueva cita con validaciones"""
        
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
        
        # Validar disponibilidad del slot
        if not AppointmentManagementService._is_slot_available(
            business_id=appointment_data.business_id,
            service_id=appointment_data.service_id,
            appointment_datetime=appointment_data.appointment_datetime,
            duration_minutes=appointment_data.duration_minutes or service.duration_minutes or 60,
            db=db
        ):
            raise ValueError("El horario solicitado no está disponible")
        
        # Crear la cita
        appointment = Appointment(
            business_id=appointment_data.business_id,
            service_id=appointment_data.service_id,
            user_id=appointment_data.user_id,
            appointment_datetime=appointment_data.appointment_datetime,
            duration_minutes=appointment_data.duration_minutes or service.duration_minutes or 60,
            status=AppointmentStatus.PENDING,
            client_notes=appointment_data.notes,
            client_name=appointment_data.client_name,
            client_phone=appointment_data.client_phone,
            client_email=appointment_data.client_email
        )
        
        db.add(appointment)
        db.commit()
        db.refresh(appointment)
        
        _logger.info(f"Cita creada: ID {appointment.id} para servicio {service.name}")
        
        # TODO: Sincronizar con RAG para actualizar disponibilidad
        # AppointmentManagementService._sync_availability_to_rag(business_id, db)
        
        return appointment
    
    @staticmethod
    def get_appointment(appointment_id: int, business_id: Optional[int], db: Session) -> Optional[Appointment]:
        """Obtener cita por ID con validación multi-tenant"""
        query = db.query(Appointment).options(
            joinedload(Appointment.service),
            joinedload(Appointment.business),
            joinedload(Appointment.user)
        ).filter(Appointment.id == appointment_id)
        
        if business_id:
            query = query.filter(Appointment.business_id == business_id)
        
        return query.first()
    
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
        
        # Contar total antes de paginación
        total = query.count()
        
        # Aplicar ordenamiento y paginación
        query = query.order_by(desc(Appointment.appointment_datetime))
        offset = (filters.page - 1) * filters.per_page
        appointments = query.offset(offset).limit(filters.per_page).all()
        
        return appointments, total
    
    @staticmethod
    def update_appointment(appointment_id: int, appointment_data: AppointmentUpdate, business_id: Optional[int], db: Session) -> Optional[Appointment]:
        """Actualizar cita existente"""
        appointment = AppointmentManagementService.get_appointment(appointment_id, business_id, db)
        if not appointment:
            return None
        
        # Validar cambios de horario si se especifican
        if appointment_data.appointment_datetime:
            new_datetime = appointment_data.appointment_datetime
            new_duration = appointment_data.duration_minutes or appointment.duration_minutes
            
            # Solo validar disponibilidad si el horario cambia
            if new_datetime != appointment.appointment_datetime or new_duration != appointment.duration_minutes:
                if not AppointmentManagementService._is_slot_available(
                    business_id=appointment.business_id,
                    service_id=appointment.service_id,
                    appointment_datetime=new_datetime,
                    duration_minutes=new_duration,
                    db=db,
                    exclude_appointment_id=appointment.id
                ):
                    raise ValueError("El nuevo horario no está disponible")
        
        # Aplicar cambios
        update_data = appointment_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(appointment, field, value)
        
        appointment.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(appointment)
        
        _logger.info(f"Cita actualizada: ID {appointment.id}")
        return appointment
    
    @staticmethod
    def delete_appointment(appointment_id: int, business_id: Optional[int], db: Session) -> bool:
        """Eliminar cita (soft delete cambiando estado)"""
        appointment = AppointmentManagementService.get_appointment(appointment_id, business_id, db)
        if not appointment:
            return False
        
        appointment.status = AppointmentStatus.CANCELLED
        appointment.updated_at = datetime.utcnow()
        db.commit()
        
        _logger.info(f"Cita cancelada: ID {appointment.id}")
        return True
    
    @staticmethod
    def get_availability(request: AvailabilityRequest, db: Session) -> List[AvailabilityResponse]:
        """Obtener disponibilidad de slots para un servicio"""
        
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
        
        updated_count = query.update({
            'status': new_status,
            'updated_at': datetime.utcnow()
        }, synchronize_session=False)
        
        db.commit()
        
        _logger.info(f"Actualización en lote: {updated_count} citas actualizadas a estado {new_status.value}")
        return updated_count
    
    # Métodos privados auxiliares
    
    @staticmethod
    def _is_slot_available(business_id: int, service_id: int, appointment_datetime: datetime, 
                          duration_minutes: int, db: Session, exclude_appointment_id: Optional[int] = None) -> bool:
        """Verificar si un slot está disponible"""
        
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
        """Obtener disponibilidad para un día específico"""
        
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


# Instancia global del servicio
appointment_service = AppointmentManagementService()