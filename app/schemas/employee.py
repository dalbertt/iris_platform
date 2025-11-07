"""
Esquemas Pydantic para Employee System
Validación de datos para endpoints REST de gestión de empleados
"""

from datetime import date, datetime
from typing import Optional, List
from decimal import Decimal
from pydantic import BaseModel, Field, EmailStr, validator
from enum import Enum

from ..models.employee import EmployeeStatus, EmployeeRole


# ============================================================================
# EMPLOYEE SCHEMAS
# ============================================================================

class EmployeeBase(BaseModel):
    """Base para crear/actualizar empleados"""
    business_id: int = Field(..., description="ID del negocio")
    first_name: str = Field(..., min_length=1, max_length=100, description="Nombre")
    last_name: str = Field(..., min_length=1, max_length=100, description="Apellido")
    email: Optional[EmailStr] = Field(None, description="Email del empleado")
    phone: Optional[str] = Field(None, max_length=50, description="Teléfono")
    role: EmployeeRole = Field(..., description="Rol/especialidad del empleado")
    specialization: Optional[str] = Field(None, max_length=255, description="Especialización profesional")
    bio: Optional[str] = Field(None, description="Biografía corta")
    avatar_url: Optional[str] = Field(None, max_length=500, description="URL del avatar")
    buffer_time_minutes: int = Field(0, ge=0, le=60, description="Tiempo de descanso entre citas")
    max_daily_appointments: Optional[int] = Field(None, ge=1, le=50, description="Máximo de citas por día")
    business_user_id: Optional[int] = Field(None, description="ID de BusinessUser si tiene acceso a webapp")


class EmployeeCreate(EmployeeBase):
    """Esquema para crear nuevo empleado"""
    hire_date: Optional[date] = Field(None, description="Fecha de contratación")
    
    @validator('email')
    def validate_email_format(cls, v):
        if v and not '@' in v:
            raise ValueError('Email inválido')
        return v


class EmployeeUpdate(BaseModel):
    """Esquema para actualizar empleado existente"""
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)
    role: Optional[EmployeeRole] = None
    status: Optional[EmployeeStatus] = None
    specialization: Optional[str] = Field(None, max_length=255)
    bio: Optional[str] = None
    avatar_url: Optional[str] = Field(None, max_length=500)
    buffer_time_minutes: Optional[int] = Field(None, ge=0, le=60)
    max_daily_appointments: Optional[int] = Field(None, ge=1, le=50)
    business_user_id: Optional[int] = None


class EmployeeResponse(EmployeeBase):
    """Respuesta completa de empleado"""
    id: int
    status: EmployeeStatus
    hire_date: Optional[date] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Campos calculados
    full_name: str
    is_available: bool
    
    # Estadísticas opcionales
    total_services: Optional[int] = Field(None, description="Cantidad de servicios que puede prestar")
    total_appointments: Optional[int] = Field(None, description="Cantidad de citas realizadas")
    
    class Config:
        from_attributes = True
    
    @validator('avatar_url', pre=True)
    def normalize_avatar_url(cls, v):
        """Asegurar que avatar_url sea None si está vacío o es 'None'"""
        if v is None or v == '' or str(v).lower() == 'none':
            return None
        return v
    
    @validator('email', pre=True)
    def normalize_email(cls, v):
        """Asegurar que email sea None si está vacío"""
        if v is None or (isinstance(v, str) and v.strip() == ''):
            return None
        return v


class EmployeeListResponse(BaseModel):
    """Respuesta para lista paginada de empleados"""
    employees: List[EmployeeResponse]
    total: int
    page: int
    per_page: int
    total_pages: int


class EmployeeFilters(BaseModel):
    """Filtros para búsqueda de empleados"""
    business_id: int = Field(..., description="ID del negocio (obligatorio por multi-tenancy)")
    role: Optional[EmployeeRole] = None
    status: Optional[EmployeeStatus] = None
    search: Optional[str] = Field(None, description="Buscar por nombre, email o especialización")
    page: int = Field(1, ge=1, description="Número de página")
    per_page: int = Field(20, ge=1, le=100, description="Elementos por página")


# ============================================================================
# EMPLOYEE SERVICE SCHEMAS (Relación Employee-Service)
# ============================================================================

class EmployeeServiceBase(BaseModel):
    """Base para asignar servicios a empleados"""
    employee_id: int = Field(..., description="ID del empleado")
    service_id: int = Field(..., description="ID del servicio")
    business_id: int = Field(..., description="ID del negocio")
    duration_override: Optional[int] = Field(None, ge=5, le=480, description="Override de duración en minutos")
    price_override: Optional[Decimal] = Field(None, ge=0, description="Override de precio")
    expertise_level: Optional[str] = Field(None, max_length=50, description="Nivel de expertise")
    priority: int = Field(0, ge=0, le=100, description="Prioridad para asignación automática")


class EmployeeServiceCreate(EmployeeServiceBase):
    """Esquema para asignar servicio a empleado"""
    pass


class EmployeeServiceUpdate(BaseModel):
    """Esquema para actualizar asignación de servicio"""
    duration_override: Optional[int] = Field(None, ge=5, le=480)
    price_override: Optional[Decimal] = Field(None, ge=0)
    expertise_level: Optional[str] = Field(None, max_length=50)
    priority: Optional[int] = Field(None, ge=0, le=100)
    is_active: Optional[bool] = None


class EmployeeServiceResponse(EmployeeServiceBase):
    """Respuesta completa de asignación empleado-servicio"""
    id: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Información expandida
    employee_name: Optional[str] = None
    service_name: Optional[str] = None
    effective_duration: int
    effective_price: Decimal
    
    class Config:
        from_attributes = True


class EmployeeServiceListResponse(BaseModel):
    """Lista de servicios asignados a un empleado (o empleados de un servicio)"""
    assignments: List[EmployeeServiceResponse]
    total: int


class EmployeeServiceBulkCreate(BaseModel):
    """Asignación en lote de servicios a un empleado"""
    employee_id: int
    business_id: int
    service_ids: List[int] = Field(..., min_items=1, description="IDs de servicios a asignar")


# ============================================================================
# EMPLOYEE SLOT SCHEMAS (Horarios de disponibilidad)
# ============================================================================

class EmployeeSlotBase(BaseModel):
    """Base para crear/actualizar slots de empleado"""
    business_id: int = Field(..., description="ID del negocio")
    employee_id: int = Field(..., description="ID del empleado")
    day_of_week: str = Field(..., description="Día de la semana (monday, tuesday, etc)")
    slot_time: str = Field(..., description="Hora del slot (HH:MM formato 24h)", pattern=r"^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$")
    is_recurring: bool = Field(True, description="Si se repite semanalmente")
    max_duration_minutes: Optional[int] = Field(None, ge=5, le=480, description="Duración máxima permitida")
    notes: Optional[str] = Field(None, max_length=500, description="Notas del slot")
    effective_date_from: Optional[date] = Field(None, description="Fecha de inicio de vigencia")
    effective_date_until: Optional[date] = Field(None, description="Fecha de fin de vigencia")
    
    @validator('effective_date_until')
    def validate_dates(cls, v, values):
        if v and 'effective_date_from' in values and values['effective_date_from']:
            if v < values['effective_date_from']:
                raise ValueError('effective_date_until debe ser posterior a effective_date_from')
        return v


class EmployeeSlotCreate(EmployeeSlotBase):
    """Esquema para crear nuevo slot de empleado"""
    pass


class EmployeeSlotUpdate(BaseModel):
    """Esquema para actualizar slot existente"""
    day_of_week: Optional[str] = Field(None, pattern=r"^(monday|tuesday|wednesday|thursday|friday|saturday|sunday)$")
    slot_time: Optional[str] = Field(None, pattern=r"^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$")
    is_active: Optional[bool] = None
    is_recurring: Optional[bool] = None
    max_duration_minutes: Optional[int] = Field(None, ge=5, le=480)
    notes: Optional[str] = Field(None, max_length=500)
    effective_date_from: Optional[date] = None
    effective_date_until: Optional[date] = None


class EmployeeSlotResponse(EmployeeSlotBase):
    """Respuesta completa de slot de empleado"""
    id: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Información expandida
    employee_name: Optional[str] = None
    
    class Config:
        from_attributes = True


class EmployeeSlotListResponse(BaseModel):
    """Lista de slots de un empleado"""
    slots: List[EmployeeSlotResponse]
    total: int
    employee_id: int
    employee_name: str


class EmployeeSlotBulkCreate(BaseModel):
    """Creación en lote de slots para un empleado"""
    employee_id: int
    business_id: int
    slots: List[dict] = Field(
        ..., 
        min_items=1,
        description="Lista de slots: [{'day_of_week': 'monday', 'slot_time': '09:00'}, ...]"
    )


# ============================================================================
# SCHEMAS PARA CONSULTA DE DISPONIBILIDAD
# ============================================================================

class AvailableSlotInfo(BaseModel):
    """Información de un slot disponible"""
    slot_id: int
    time: str
    duration_minutes: int
    is_available: bool
    occupied_by: Optional[dict] = None  # Si está ocupado, info de la cita


class EmployeeAvailability(BaseModel):
    """Disponibilidad de un empleado para un servicio"""
    employee_id: int
    employee_name: str
    employee_role: str
    specialization: Optional[str] = None
    avatar_url: Optional[str] = None
    available_slots: List[AvailableSlotInfo]
    service_duration: int
    service_price: float


class ServiceAvailabilityResponse(BaseModel):
    """Respuesta completa de disponibilidad para un servicio"""
    service_id: int
    service_name: str
    date: str  # ISO format
    day_of_week: str
    employees: List[EmployeeAvailability]
    total_available_slots: int


# ============================================================================
# SCHEMAS PARA ESTADÍSTICAS
# ============================================================================

class EmployeeStatsResponse(BaseModel):
    """Estadísticas de un empleado"""
    employee_id: int
    employee_name: str
    total_appointments: int
    completed_appointments: int
    cancelled_appointments: int
    no_show_appointments: int
    total_services_offered: int
    average_rating: Optional[float] = None  # Para futuro
    total_revenue: Optional[Decimal] = None  # Para futuro
    this_week_appointments: int
    this_month_appointments: int
    occupancy_rate: Optional[float] = Field(None, description="Porcentaje de ocupación de slots")
