"""
Modelo EmployeeService - Relación muchos-a-muchos entre Employee y Service
Permite que múltiples empleados puedan prestar múltiples servicios
"""

from sqlalchemy import Column, Integer, Boolean, DateTime, ForeignKey, Numeric, String, Index, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
from decimal import Decimal


class EmployeeService(Base):
    """
    Relación muchos-a-muchos entre Employee y Service.
    Define QUÉ servicios puede prestar CADA empleado.
    
    Permite:
    - Un empleado puede prestar múltiples servicios (María: extensiones, micropigmentación, laminado)
    - Un servicio puede ser prestado por múltiples empleados (Extensiones: María, Ana, Carla)
    - Configuración específica por empleado-servicio (duración, precio, expertise)
    """
    __tablename__ = "employee_services"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Relaciones principales
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)  # Multi-tenancy
    
    # ⭐ Configuración específica del empleado para este servicio
    duration_override = Column(Integer, nullable=True)  # Si este empleado tarda diferente (minutos)
    price_override = Column(Numeric(10, 2), nullable=True)  # Si cobra precio diferente
    
    # Nivel de expertise (opcional)
    expertise_level = Column(String(50), nullable=True)  # "junior", "senior", "expert"
    
    # Estado
    is_active = Column(Boolean, default=True, index=True)
    
    # Prioridad (para asignación automática)
    priority = Column(Integer, default=0)  # Mayor = mayor prioridad
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    employee = relationship("Employee", back_populates="employee_services")
    service = relationship("Service", back_populates="employee_services")
    business = relationship("Business")
    
    # Constraint único: un empleado no puede tener el mismo servicio duplicado
    __table_args__ = (
        UniqueConstraint('employee_id', 'service_id', name='uq_employee_service'),
        Index('ix_employee_services_active', 'is_active'),
        Index('ix_employee_services_priority', 'priority'),
    )
    
    def __repr__(self):
        emp_name = self.employee.full_name if self.employee else "N/A"
        svc_name = self.service.name if self.service else "N/A"
        return f"<EmployeeService {emp_name} → {svc_name}>"
    
    @property
    def effective_duration(self) -> int:
        """Duración efectiva del servicio para este empleado"""
        if self.duration_override:
            return self.duration_override
        return self.service.duration_minutes if self.service else 60
    
    @property
    def effective_price(self) -> Decimal:
        """Precio efectivo del servicio para este empleado"""
        if self.price_override:
            return self.price_override
        return self.service.price if self.service else Decimal("0.00")
    
    @property
    def has_overrides(self) -> bool:
        """Verifica si tiene configuración personalizada"""
        return self.duration_override is not None or self.price_override is not None
