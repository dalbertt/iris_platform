"""
Booking Details Schema - Estructura de datos para confirmación de citas
Utilizado por UnifiedConversationService para detección y extracción de citas
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
from enum import Enum


class BookingStatus(str, Enum):
    """Estados del proceso de confirmación de cita"""
    NONE = "none"                          # No hay intención de agendar
    PENDING_CONFIRMATION = "pending"        # Quiere agendar, falta confirmar detalles
    READY_TO_CREATE = "ready"              # ✅ Confirmación explícita, crear ahora
    CANCELLED = "cancelled"                 # Usuario cancela/rechaza


class BookingDetails(BaseModel):
    """Detalles estructurados de una cita a crear"""
    service_name: str
    employee_name: Optional[str] = None
    date: str  # YYYY-MM-DD
    time: str  # HH:MM (24h format)
    duration_minutes: Optional[int] = None
    client_notes: Optional[str] = None
    
    @validator('date')
    def validate_date_format(cls, v):
        """Validar formato de fecha"""
        try:
            datetime.strptime(v, '%Y-%m-%d')
            return v
        except ValueError:
            raise ValueError('Fecha debe estar en formato YYYY-MM-DD')
    
    @validator('time')
    def validate_time_format(cls, v):
        """Validar formato de hora"""
        try:
            datetime.strptime(v, '%H:%M')
            return v
        except ValueError:
            raise ValueError('Hora debe estar en formato HH:MM')


class BookingConfirmation(BaseModel):
    """Estado de confirmación de cita dentro de UnifiedResponse"""
    status: BookingStatus = BookingStatus.NONE
    confidence: float = 0.0
    details: Optional[BookingDetails] = None
    validation_errors: List[str] = Field(default_factory=list)
    reasoning: str = ""  # Por qué el LLM decidió este estado
