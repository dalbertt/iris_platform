"""
Schemas Pydantic para EmployeeSlot (disponibilidad de empleados)
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Union
from datetime import datetime, date, time

from ..models.business_schedule import DayOfWeek


class EmployeeSlotBase(BaseModel):
    """Base schema para EmployeeSlot"""
    employee_id: int = Field(..., description="ID del empleado")
    business_id: int = Field(..., description="ID del negocio")
    day_of_week: DayOfWeek = Field(..., description="Día de la semana")
    slot_time: Union[time, str] = Field(..., description="Hora del slot (ej: 09:00:00 o 09:00)")
    is_recurring: Optional[bool] = Field(True, description="Si el slot se repite semanalmente")
    effective_date_from: Optional[date] = Field(None, description="Fecha de inicio de vigencia")
    effective_date_until: Optional[date] = Field(None, description="Fecha de fin de vigencia")
    max_duration_minutes: Optional[int] = Field(None, description="Duración máxima permitida para este slot")
    notes: Optional[str] = Field(None, description="Notas adicionales sobre el slot")

    @validator('slot_time', pre=True)
    def parse_time(cls, v):
        if isinstance(v, str):
            # Aceptar formatos: "09:00", "09:00:00"
            parts = v.split(':')
            if len(parts) == 2:
                return time(int(parts[0]), int(parts[1]))
            elif len(parts) == 3:
                return time(int(parts[0]), int(parts[1]), int(parts[2]))
            else:
                raise ValueError("Formato de hora inválido. Use HH:MM o HH:MM:SS")
        return v

    @validator('max_duration_minutes')
    def validate_max_duration(cls, v):
        if v is not None and v <= 0:
            raise ValueError("max_duration_minutes debe ser mayor a 0")
        return v

    @validator('effective_date_until')
    def validate_date_range(cls, v, values):
        if v is not None and 'effective_date_from' in values and values['effective_date_from'] is not None:
            if v < values['effective_date_from']:
                raise ValueError("effective_date_until debe ser posterior a effective_date_from")
        return v


class EmployeeSlotCreate(EmployeeSlotBase):
    """Schema para crear slot de disponibilidad"""
    pass


class EmployeeSlotUpdate(BaseModel):
    """Schema para actualizar slot de disponibilidad"""
    is_active: Optional[bool] = Field(None, description="Estado activo/inactivo")
    effective_date_from: Optional[date] = Field(None, description="Fecha de inicio de vigencia")
    effective_date_until: Optional[date] = Field(None, description="Fecha de fin de vigencia")
    max_duration_minutes: Optional[int] = Field(None, description="Duración máxima permitida")
    notes: Optional[str] = Field(None, description="Notas adicionales")

    @validator('max_duration_minutes')
    def validate_max_duration(cls, v):
        if v is not None and v <= 0:
            raise ValueError("max_duration_minutes debe ser mayor a 0")
        return v

    @validator('effective_date_until')
    def validate_date_range(cls, v, values):
        if v is not None and 'effective_date_from' in values and values['effective_date_from'] is not None:
            if v < values['effective_date_from']:
                raise ValueError("effective_date_until debe ser posterior a effective_date_from")
        return v


class EmployeeSlotResponse(BaseModel):
    """Schema para respuesta de EmployeeSlot"""
    id: int
    employee_id: int
    business_id: int
    day_of_week: DayOfWeek
    slot_time: time
    is_active: bool
    is_recurring: bool
    effective_date_from: Optional[date]
    effective_date_until: Optional[date]
    max_duration_minutes: Optional[int]
    notes: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    class Config:
        from_attributes = True


class EmployeeSlotListResponse(BaseModel):
    """Schema para lista paginada de slots"""
    slots: list[EmployeeSlotResponse]
    total: int
    page: int
    per_page: int
    total_pages: int


# Schema para creación en lote
class EmployeeSlotBulkItem(BaseModel):
    """Item individual para creación en lote"""
    day_of_week: DayOfWeek = Field(..., description="Día de la semana")
    slot_time: Union[time, str] = Field(..., description="Hora del slot")
    max_duration_minutes: Optional[int] = Field(None, description="Duración máxima")
    notes: Optional[str] = Field(None, description="Notas")

    @validator('slot_time', pre=True)
    def parse_time(cls, v):
        if isinstance(v, str):
            # Aceptar formatos: "09:00", "09:00:00"
            parts = v.split(':')
            if len(parts) == 2:
                return time(int(parts[0]), int(parts[1]))
            elif len(parts) == 3:
                return time(int(parts[0]), int(parts[1]), int(parts[2]))
            else:
                raise ValueError("Formato de hora inválido. Use HH:MM o HH:MM:SS")
        return v

    @validator('max_duration_minutes')
    def validate_max_duration(cls, v):
        if v is not None and v <= 0:
            raise ValueError("max_duration_minutes debe ser mayor a 0")
        return v


class EmployeeSlotBulkCreate(BaseModel):
    """Schema para crear múltiples slots de una vez"""
    business_id: int = Field(..., description="ID del negocio")
    employee_id: int = Field(..., description="ID del empleado")
    slots: List[EmployeeSlotBulkItem] = Field(..., description="Lista de slots a crear")

    @validator('slots')
    def validate_slots_not_empty(cls, v):
        if not v:
            raise ValueError("La lista de slots no puede estar vacía")
        return v
