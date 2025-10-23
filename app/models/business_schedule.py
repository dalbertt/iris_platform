from sqlalchemy import Column, Integer, String, Time, Boolean, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy import DateTime
from app.database import Base
import enum

class DayOfWeek(enum.Enum):
    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"

class BusinessSchedule(Base):
    """
    Modelo básico para horarios de atención de un negocio.
    Esta es una implementación simple - en fases futuras se puede expandir
    para manejar horarios más complejos, excepciones, etc.
    """
    __tablename__ = "business_schedules"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Relación con el negocio
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # Día de la semana
    day_of_week = Column(Enum(DayOfWeek), nullable=False)
    
    # Horarios
    opening_time = Column(Time, nullable=False)  # Hora de apertura
    closing_time = Column(Time, nullable=False)  # Hora de cierre
    
    # Control de disponibilidad
    is_open = Column(Boolean, default=True)  # ¿Está abierto este día?
    
    # Horario de almuerzo (opcional)
    lunch_break_start = Column(Time, nullable=True)  # Inicio del break
    lunch_break_end = Column(Time, nullable=True)    # Final del break
    
    # Notas adicionales para este día
    notes = Column(String(500), nullable=True)  # Ej: "Solo citas previa", "Horario especial"
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    business = relationship("Business", back_populates="schedules")
    
    def __repr__(self):
        status = "Abierto" if self.is_open else "Cerrado"
        return f"<BusinessSchedule(business_id={self.business_id}, {self.day_of_week.value}: {self.opening_time}-{self.closing_time}, {status})>"
    
    @property
    def formatted_hours(self):
        """Retorna las horas formateadas para mostrar"""
        if not self.is_open:
            return "Cerrado"
        
        opening = self.opening_time.strftime("%H:%M")
        closing = self.closing_time.strftime("%H:%M")
        
        if self.lunch_break_start and self.lunch_break_end:
            lunch_start = self.lunch_break_start.strftime("%H:%M")
            lunch_end = self.lunch_break_end.strftime("%H:%M")
            return f"{opening}-{lunch_start}, {lunch_end}-{closing}"
        else:
            return f"{opening}-{closing}"
    
    @property
    def day_name_spanish(self):
        """Retorna el nombre del día en español"""
        day_names = {
            DayOfWeek.MONDAY: "Lunes",
            DayOfWeek.TUESDAY: "Martes", 
            DayOfWeek.WEDNESDAY: "Miércoles",
            DayOfWeek.THURSDAY: "Jueves",
            DayOfWeek.FRIDAY: "Viernes",
            DayOfWeek.SATURDAY: "Sábado",
            DayOfWeek.SUNDAY: "Domingo"
        }
        return day_names.get(self.day_of_week, self.day_of_week.value)