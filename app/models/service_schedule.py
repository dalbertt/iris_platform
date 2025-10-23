from sqlalchemy import Column, Integer, Time, Boolean, ForeignKey, Enum, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy import DateTime
from app.database import Base
from app.models.business_schedule import DayOfWeek

class ServiceSchedule(Base):
    """
    Modelo OPCIONAL para horarios específicos por servicio.
    Por defecto, los servicios heredan los horarios de BusinessSchedule.
    Solo se usa cuando un servicio necesita horarios diferentes al negocio.
    """
    __tablename__ = "service_schedules"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Relaciones
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False, index=True)
    
    # Día de la semana (usa el mismo enum que BusinessSchedule)
    day_of_week = Column(Enum(DayOfWeek), nullable=False)
    
    # Horarios específicos para este servicio
    opening_time = Column(Time, nullable=False)  # Hora de inicio para este servicio
    closing_time = Column(Time, nullable=False)  # Hora de fin para este servicio
    
    # Control de disponibilidad
    is_available = Column(Boolean, default=True)  # ¿Está disponible este día?
    
    # Horario de pausa específico (opcional)
    break_start = Column(Time, nullable=True)  # Inicio del break
    break_end = Column(Time, nullable=True)    # Final del break
    
    # Configuración de slots
    slot_duration_override = Column(Integer, nullable=True)  # Override de duración si es diferente al servicio base
    buffer_time_minutes = Column(Integer, default=0)  # Tiempo de buffer entre citas
    
    # Notas específicas para este día/servicio
    notes = Column(Text, nullable=True)  # Ej: "Solo servicios express", "Con cita previa"
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones SQLAlchemy
    business = relationship("Business")
    service = relationship("Service", back_populates="custom_schedules")
    
    def __repr__(self):
        return f"<ServiceSchedule {self.service.name if self.service else 'N/A'} - {self.day_of_week.value}: {self.opening_time}-{self.closing_time}>"
    
    @property
    def duration_hours(self) -> float:
        """Calcula las horas de disponibilidad para este día"""
        if not self.is_available:
            return 0.0
        
        # Convertir a minutos para cálculo
        start_minutes = self.opening_time.hour * 60 + self.opening_time.minute
        end_minutes = self.closing_time.hour * 60 + self.closing_time.minute
        
        total_minutes = end_minutes - start_minutes
        
        # Restar tiempo de break si existe
        if self.break_start and self.break_end:
            break_start_minutes = self.break_start.hour * 60 + self.break_start.minute
            break_end_minutes = self.break_end.hour * 60 + self.break_end.minute
            break_duration = break_end_minutes - break_start_minutes
            total_minutes -= break_duration
        
        return total_minutes / 60.0
    
    @property
    def available_slots_count(self) -> int:
        """Calcula cantidad aproximada de slots disponibles en este día"""
        if not self.is_available or not self.service:
            return 0
        
        # Usar duración del servicio base o override
        slot_duration = self.slot_duration_override or self.service.duration_minutes
        
        # Agregar buffer time
        total_slot_time = slot_duration + self.buffer_time_minutes
        
        # Calcular slots disponibles
        total_minutes = self.duration_hours * 60
        return int(total_minutes // total_slot_time)