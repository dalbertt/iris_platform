"""
Esquemas Pydantic para Appointments (Citas)
Validación de datos para endpoints REST de gestión de citas
"""

from datetime import datetime, date, time
from typing import Optional, List
from pydantic import BaseModel, Field, validator
from enum import Enum

from ..models.appointment import AppointmentStatus


class AppointmentBase(BaseModel):
    """Base para crear/actualizar citas"""
    business_id: int = Field(..., description="ID del negocio")
    service_id: int = Field(..., description="ID del servicio")
    user_id: int = Field(..., description="ID del usuario/cliente")
    employee_id: Optional[int] = Field(None, description="ID del empleado (opcional, se asigna automáticamente si no se especifica)")
    appointment_datetime: datetime = Field(..., description="Fecha y hora de la cita")
    duration_minutes: Optional[int] = Field(None, description="Duración en minutos (hereda del servicio si no se especifica)")
    notes: Optional[str] = Field(None, max_length=500, description="Notas adicionales")
    client_name: str = Field(..., max_length=255, description="Nombre del cliente")
    client_phone: Optional[str] = Field(None, max_length=50, description="Teléfono del cliente")
    client_email: Optional[str] = Field(None, max_length=255, description="Email del cliente")


class AppointmentCreate(AppointmentBase):
    """Esquema para crear nueva cita"""
    
    @validator('appointment_datetime')
    def validate_future_datetime(cls, v):
        """Validar que la fecha y hora sea futura"""
        from datetime import timezone
        
        # Si el datetime no tiene timezone, asumimos que es hora local del servidor
        if v.tzinfo is None:
            now = datetime.now()
        else:
            now = datetime.now(timezone.utc)
        
        if v < now:
            raise ValueError('La fecha y hora de la cita debe ser futura')
        return v


class AppointmentUpdate(BaseModel):
    """Esquema para actualizar cita existente"""
    appointment_datetime: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    status: Optional[AppointmentStatus] = None
    notes: Optional[str] = Field(None, max_length=500)
    client_name: Optional[str] = Field(None, max_length=255)
    client_phone: Optional[str] = Field(None, max_length=50)
    client_email: Optional[str] = Field(None, max_length=255)
    
    @validator('appointment_datetime')
    def validate_future_datetime(cls, v):
        from datetime import timezone
        if v:
            # Si el datetime no tiene timezone, asumimos que es hora local del servidor
            if v.tzinfo is None:
                now = datetime.now()
            else:
                now = datetime.now(timezone.utc)
            
            if v < now:
                raise ValueError('La fecha y hora de la cita debe ser futura')
        return v


class AppointmentResponse(AppointmentBase):
    """Respuesta completa de cita"""
    id: int
    status: AppointmentStatus
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Campos calculados
    duration_formatted: str
    is_upcoming: bool
    can_be_cancelled: bool
    is_archived: bool = False
    archived_at: Optional[datetime] = None
    
    # Información relacionada (opcional)
    service_name: Optional[str] = None
    business_name: Optional[str] = None
    user_telegram_username: Optional[str] = None
    employee_name: Optional[str] = None
    employee_role: Optional[str] = None
    
    class Config:
        from_attributes = True


class AppointmentListResponse(BaseModel):
    """Respuesta para lista paginada de citas"""
    appointments: List[AppointmentResponse]
    total: int
    page: int
    per_page: int
    total_pages: int


class AppointmentFilters(BaseModel):
    """Filtros para búsqueda de citas"""
    business_id: Optional[int] = None
    service_id: Optional[int] = None
    user_id: Optional[int] = None
    status: Optional[AppointmentStatus] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    client_name: Optional[str] = None
    include_archived: bool = Field(False, description="Incluir citas archivadas en resultados")
    page: int = Field(1, ge=1, description="Número de página")
    per_page: int = Field(20, ge=1, le=100, description="Elementos por página")


class AvailabilityRequest(BaseModel):
    """Solicitud de disponibilidad para un servicio"""
    business_id: int
    service_id: int
    date_from: date
    date_to: Optional[date] = None  # Si no se especifica, solo consultar date_from
    
    @validator('date_from')
    def validate_future_date(cls, v):
        if v < date.today():
            raise ValueError('La fecha debe ser actual o futura')
        return v
    
    @validator('date_to')
    def validate_date_range(cls, v, values):
        if v and 'date_from' in values and v < values['date_from']:
            raise ValueError('date_to debe ser mayor o igual a date_from')
        return v


class TimeSlot(BaseModel):
    """Slot de tiempo disponible"""
    time: time
    available: bool
    reason: Optional[str] = None  # Por qué no está disponible


class AvailabilityResponse(BaseModel):
    """Respuesta de disponibilidad"""
    business_id: int
    service_id: int
    date: date
    service_name: str
    service_duration_minutes: int
    available_slots: List[TimeSlot]
    business_hours: Optional[str] = None  # Ej: "09:00 - 18:00"


class AppointmentStatsResponse(BaseModel):
    """Estadísticas de citas para un negocio"""
    business_id: int
    total_appointments: int
    pending_appointments: int
    confirmed_appointments: int
    completed_appointments: int
    cancelled_appointments: int
    today_appointments: int
    this_week_appointments: int
    this_month_appointments: int


class BulkAppointmentUpdate(BaseModel):
    """Actualización en lote de citas"""
    appointment_ids: List[int] = Field(..., min_items=1, max_items=50)
    status: AppointmentStatus
    notes: Optional[str] = Field(None, max_length=500)


class AppointmentReminderConfig(BaseModel):
    """Configuración de recordatorios de citas"""
    business_id: int
    reminder_hours_before: List[int] = Field(default=[24, 2], description="Horas antes para enviar recordatorios")
    reminder_enabled: bool = True
    custom_message: Optional[str] = Field(None, max_length=200)