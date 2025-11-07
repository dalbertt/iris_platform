"""
Schemas Pydantic para EmployeeService (relación N:M entre Employee y Service)
"""

from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime


class EmployeeServiceBase(BaseModel):
    """Base schema para EmployeeService"""
    employee_id: int = Field(..., description="ID del empleado")
    service_id: int = Field(..., description="ID del servicio")
    business_id: int = Field(..., description="ID del negocio")
    duration_override: Optional[int] = Field(None, description="Duración personalizada en minutos (sobrescribe duración del servicio)")
    price_override: Optional[float] = Field(None, description="Precio personalizado (sobrescribe precio del servicio)")
    expertise_level: Optional[str] = Field(None, description="Nivel de expertise: beginner, intermediate, expert, master")
    priority: Optional[int] = Field(0, description="Prioridad de asignación (mayor = más prioridad)")

    @validator('expertise_level')
    def validate_expertise_level(cls, v):
        if v is not None:
            allowed = ['beginner', 'intermediate', 'expert', 'master', 
                      'BEGINNER', 'INTERMEDIATE', 'EXPERT', 'MASTER',
                      'ADVANCED']  # También agregando ADVANCED si se usa
            if v not in allowed:
                raise ValueError(f"expertise_level debe ser uno de: beginner, intermediate, advanced, expert, master")
        return v

    @validator('duration_override')
    def validate_duration(cls, v):
        if v is not None and v <= 0:
            raise ValueError("duration_override debe ser mayor a 0")
        return v

    @validator('price_override')
    def validate_price(cls, v):
        if v is not None and v < 0:
            raise ValueError("price_override no puede ser negativo")
        return v


class EmployeeServiceCreate(EmployeeServiceBase):
    """Schema para crear asignación empleado-servicio"""
    pass


class EmployeeServiceUpdate(BaseModel):
    """Schema para actualizar asignación empleado-servicio"""
    duration_override: Optional[int] = Field(None, description="Duración personalizada en minutos")
    price_override: Optional[float] = Field(None, description="Precio personalizado")
    expertise_level: Optional[str] = Field(None, description="Nivel de expertise")
    priority: Optional[int] = Field(None, description="Prioridad de asignación")
    is_active: Optional[bool] = Field(None, description="Estado activo/inactivo")

    @validator('expertise_level')
    def validate_expertise_level(cls, v):
        if v is not None:
            allowed = ['beginner', 'intermediate', 'expert', 'master', 
                      'BEGINNER', 'INTERMEDIATE', 'EXPERT', 'MASTER',
                      'ADVANCED']
            if v not in allowed:
                raise ValueError(f"expertise_level debe ser uno de: beginner, intermediate, advanced, expert, master")
        return v

    @validator('duration_override')
    def validate_duration(cls, v):
        if v is not None and v <= 0:
            raise ValueError("duration_override debe ser mayor a 0")
        return v

    @validator('price_override')
    def validate_price(cls, v):
        if v is not None and v < 0:
            raise ValueError("price_override no puede ser negativo")
        return v


class EmployeeServiceResponse(BaseModel):
    """Schema para respuesta de EmployeeService"""
    id: int
    employee_id: int
    service_id: int
    business_id: int
    duration_override: Optional[int]
    price_override: Optional[float]
    expertise_level: Optional[str]
    priority: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Propiedades calculadas (del modelo)
    effective_duration: int = Field(..., description="Duración efectiva (override o del servicio)")
    effective_price: float = Field(..., description="Precio efectivo (override o del servicio)")

    class Config:
        from_attributes = True


class EmployeeServiceListResponse(BaseModel):
    """Schema para lista paginada de asignaciones"""
    assignments: list[EmployeeServiceResponse]
    total: int
    page: int
    per_page: int
    total_pages: int
