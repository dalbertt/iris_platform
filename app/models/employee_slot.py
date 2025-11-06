"""
Modelo EmployeeSlot - Slots de tiempo disponibles para un empleado
Define CUÁNDO está disponible un empleado, independiente de QUÉ servicio preste
"""

from sqlalchemy import Column, Integer, Time, Date, Boolean, ForeignKey, Enum, String, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy import DateTime
from app.database import Base
from app.models.business_schedule import DayOfWeek
from datetime import date as date_type


class EmployeeSlot(Base):
    """
    Slots de tiempo disponibles para un empleado específico.
    El empleado define CUÁNDO está disponible, independiente de QUÉ servicio preste.
    
    Ejemplo:
    - María define: Martes 9:00, 11:00, 15:00
    - Cualquier servicio de María (extensiones, micropigmentación, laminado) 
      puede agendarse en cualquiera de estos slots
    
    Características:
    - Recurrente (se repite semanalmente) o temporal (fechas específicas)
    - Con vigencia (efectivo desde/hasta)
    - Restricciones de duración máxima (último turno del día)
    """
    __tablename__ = "employee_slots"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Relaciones
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    
    # ⭐ Definición del slot temporal
    day_of_week = Column(Enum(DayOfWeek), nullable=False, index=True)
    slot_time = Column(Time, nullable=False, index=True)
    
    # Control de disponibilidad
    is_active = Column(Boolean, default=True, index=True)
    
    # Recurrencia
    is_recurring = Column(Boolean, default=True)  # Si se repite semanalmente
    effective_date_from = Column(Date, nullable=True)  # Inicio de vigencia
    effective_date_until = Column(Date, nullable=True)  # Fin de vigencia
    
    # Configuración específica del slot
    max_duration_minutes = Column(Integer, nullable=True)  # Duración máxima permitida para este slot
    notes = Column(String(500), nullable=True)  # Notas administrativas
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    business = relationship("Business")
    employee = relationship("Employee", back_populates="available_slots")
    appointments = relationship("Appointment", back_populates="assigned_slot")
    
    # Índices compuestos para búsquedas rápidas
    __table_args__ = (
        Index('ix_employee_slots_search', 'employee_id', 'day_of_week', 'slot_time', 'is_active'),
        Index('ix_employee_slots_dates', 'effective_date_from', 'effective_date_until'),
        Index('ix_employee_slots_recurring', 'is_recurring', 'is_active'),
    )
    
    def __repr__(self):
        emp_name = self.employee.full_name if self.employee else "N/A"
        return f"<EmployeeSlot {emp_name} - {self.day_of_week.value} {self.slot_time}>"
    
    def is_available_for_date(self, target_date: date_type) -> bool:
        """
        Verifica si el slot está disponible para una fecha específica.
        
        Args:
            target_date: Fecha a verificar
            
        Returns:
            True si el slot está disponible, False en caso contrario
        """
        if not self.is_active:
            return False
        
        # Verificar vigencia
        if self.effective_date_from and target_date < self.effective_date_from:
            return False
        
        if self.effective_date_until and target_date > self.effective_date_until:
            return False
        
        return True
    
    def can_accommodate_service(self, service_duration: int) -> bool:
        """
        Verifica si el slot puede acomodar un servicio de cierta duración.
        
        Args:
            service_duration: Duración del servicio en minutos
            
        Returns:
            True si el servicio cabe en el slot, False en caso contrario
        """
        if not self.max_duration_minutes:
            return True  # Sin límite de duración
        return service_duration <= self.max_duration_minutes
    
    @property
    def is_temporary(self) -> bool:
        """Verifica si es un slot temporal (no recurrente)"""
        return not self.is_recurring
    
    @property
    def has_expiration(self) -> bool:
        """Verifica si tiene fecha de expiración"""
        return self.effective_date_until is not None
    
    @property
    def formatted_time(self) -> str:
        """Retorna hora formateada para display"""
        return self.slot_time.strftime("%H:%M")
    
    @property
    def day_name_spanish(self) -> str:
        """Retorna nombre del día en español"""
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
