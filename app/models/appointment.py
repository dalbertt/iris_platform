from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum, Boolean, Numeric
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
from app.models.enums import Currency
import enum
from datetime import datetime

class AppointmentStatus(enum.Enum):
    PENDING = "PENDING"           # Cita solicitada, pendiente de confirmación
    CONFIRMED = "CONFIRMED"       # Cita confirmada por el negocio
    CANCELLED = "CANCELLED"       # Cita cancelada (por cliente o negocio)
    COMPLETED = "COMPLETED"       # Cita completada exitosamente
    NO_SHOW = "NO_SHOW"          # Cliente no se presentó
    RESCHEDULED = "RESCHEDULED"   # Cita reprogramada

class Appointment(Base):
    """
    Modelo para gestión de citas integrado con el sistema de servicios.
    Mantiene la arquitectura multi-tenant y se integra con BusinessSchedule.
    """
    __tablename__ = "appointments"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Relaciones principales (multi-tenant por business_id)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    
    # 🆕 NUEVO: Relación con empleado que presta el servicio
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=True, index=True)
    
    # 🆕 NUEVO: Relación con slot de tiempo usado
    employee_slot_id = Column(Integer, ForeignKey("employee_slots.id"), nullable=True, index=True)
    
    # Información de la cita
    appointment_datetime = Column(DateTime(timezone=True), nullable=False, index=True)
    duration_minutes = Column(Integer, nullable=False)  # Heredado del servicio, puede ser customizado
    status = Column(Enum(AppointmentStatus), default=AppointmentStatus.PENDING, index=True)
    
    # Información del cliente para la cita
    client_name = Column(String(255), nullable=False)
    client_phone = Column(String(50), nullable=True)
    client_email = Column(String(255), nullable=True)
    
    # Notas y detalles
    client_notes = Column(Text, nullable=True)  # Notas del cliente al solicitar
    admin_notes = Column(Text, nullable=True)   # Notas internas del admin
    
    # Información adicional (JSONB para flexibilidad)
    appointment_details = Column(JSONB, nullable=True)  # Detalles específicos del servicio
    
    # Confirmación y recordatorios
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    confirmed_by = Column(String(100), nullable=True)  # "system", "admin", "client"
    
    # Recordatorios automáticos
    reminder_sent_24h = Column(DateTime(timezone=True), nullable=True)
    reminder_sent_2h = Column(DateTime(timezone=True), nullable=True)
    
    # Cancelación y reprogramación
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    cancelled_by = Column(String(100), nullable=True)  # "client", "admin", "system"
    cancellation_reason = Column(Text, nullable=True)
    
    # Referencia a cita original si fue reprogramada
    original_appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=True)
    
    # 🗄️ Archivo (para ocultar citas canceladas sin eliminarlas)
    is_archived = Column(Boolean, default=False, nullable=False, index=True, 
                         comment="Si está archivada, no se muestra en vistas por defecto")
    archived_at = Column(DateTime(timezone=True), nullable=True, comment="Fecha de archivado")

    # Snapshot de precio al momento de la cita (para contabilidad)
    price_snapshot = Column(Numeric(10, 2), nullable=True)
    currency_snapshot = Column(Enum(Currency), nullable=True)

    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones SQLAlchemy
    business = relationship("Business", back_populates="appointments")
    service = relationship("Service", back_populates="appointments")
    user = relationship("Customer", back_populates="appointments")
    
    # 🆕 NUEVO: Relaciones con sistema de empleados
    employee = relationship("Employee", back_populates="appointments")
    assigned_slot = relationship("EmployeeSlot", back_populates="appointments")
    
    # Auto-referencia para citas reprogramadas
    original_appointment = relationship("Appointment", remote_side=[id], backref="rescheduled_appointments")
    
    def __repr__(self):
        return f"<Appointment {self.id}: {self.client_name} - {self.service.name if self.service else 'N/A'} at {self.appointment_datetime}>"
    
    @property
    def duration_formatted(self) -> str:
        """Retorna duración formateada para mostrar al usuario"""
        if self.duration_minutes < 60:
            return f"{self.duration_minutes} minutos"
        else:
            hours = self.duration_minutes // 60
            minutes = self.duration_minutes % 60
            if minutes == 0:
                return f"{hours} hora{'s' if hours > 1 else ''}"
            else:
                return f"{hours}h {minutes}min"
    
    @property
    def is_upcoming(self) -> bool:
        """Verifica si la cita es futura"""
        from datetime import timezone
        now = datetime.now(timezone.utc)
        return self.appointment_datetime > now
    
    @property
    def is_today(self) -> bool:
        """Verifica si la cita es hoy"""
        from datetime import timezone
        today = datetime.now(timezone.utc).date()
        return self.appointment_datetime.date() == today
    
    @property
    def can_be_cancelled(self) -> bool:
        """Verifica si la cita puede ser cancelada (no completada ni ya cancelada)"""
        return self.status in [AppointmentStatus.PENDING, AppointmentStatus.CONFIRMED]
    
    @property
    def can_be_rescheduled(self) -> bool:
        """Verifica si la cita puede ser reprogramada"""
        return self.status in [AppointmentStatus.PENDING, AppointmentStatus.CONFIRMED] and self.is_upcoming