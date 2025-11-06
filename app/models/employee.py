"""
Modelo Employee - Empleados/profesionales que prestan servicios
Independiente de BusinessUser (que es para OAuth/acceso webapp)
"""

from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Enum, Date
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import enum


class EmployeeStatus(enum.Enum):
    """Estados posibles de un empleado"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    ON_LEAVE = "on_leave"  # De vacaciones/licencia
    SUSPENDED = "suspended"


class EmployeeRole(enum.Enum):
    """Roles/especialidades de empleados"""
    LASHIST = "lashist"              # Lashista
    FACIALIST = "facialist"          # Facialista
    HAIRSTYLIST = "hairstylist"      # Estilista
    MANICURIST = "manicurist"        # Manicurista
    MASSAGE_THERAPIST = "massage_therapist"  # Masajista
    MAKEUP_ARTIST = "makeup_artist"  # Maquillador(a)
    COSMETOLOGIST = "cosmetologist"  # Cosmetólogo(a)
    PHYSIOTHERAPIST = "physiotherapist"  # Fisioterapeuta
    NUTRITIONIST = "nutritionist"    # Nutricionista
    PSYCHOLOGIST = "psychologist"    # Psicólogo(a)
    OTHER = "other"


class Employee(Base):
    """
    Empleados/profesionales que prestan servicios en el negocio.
    Independiente de BusinessUser (que es para OAuth/acceso webapp).
    
    Permite gestionar:
    - Múltiples empleados por negocio
    - Asignación de servicios por empleado
    - Horarios de disponibilidad por empleado
    - Tracking de citas por empleado
    """
    __tablename__ = "employees"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Multi-tenant
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)
    
    # Información personal
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=True, index=True)
    phone = Column(String(50), nullable=True)
    
    # Rol/especialidad principal
    role = Column(Enum(EmployeeRole), nullable=False, index=True)
    
    # Estado
    status = Column(Enum(EmployeeStatus), default=EmployeeStatus.ACTIVE, index=True)
    
    # Información profesional
    specialization = Column(String(255), nullable=True)  # Ej: "Especialista en pestañas volumen ruso"
    bio = Column(Text, nullable=True)  # Biografía corta para mostrar a clientes
    certifications = Column(JSONB, default=list)  # Lista de certificaciones
    
    # Avatar/foto
    avatar_url = Column(String(500), nullable=True)
    
    # Configuración de agenda
    buffer_time_minutes = Column(Integer, default=0)  # Tiempo entre citas (descanso)
    max_daily_appointments = Column(Integer, nullable=True)  # Límite de citas por día
    
    # Relación OPCIONAL con BusinessUser (si también tiene acceso a webapp)
    business_user_id = Column(Integer, ForeignKey("business_users.id"), nullable=True)
    
    # Metadatos
    hire_date = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    business = relationship("Business", back_populates="employees")
    business_user = relationship("BusinessUser")  # Opcional
    
    # Relaciones clave con otros modelos
    employee_services = relationship("EmployeeService", back_populates="employee", cascade="all, delete-orphan")
    available_slots = relationship("EmployeeSlot", back_populates="employee", cascade="all, delete-orphan")
    appointments = relationship("Appointment", back_populates="employee")
    
    def __repr__(self):
        return f"<Employee {self.first_name} {self.last_name} - {self.role.value}>"
    
    @property
    def full_name(self) -> str:
        """Retorna nombre completo del empleado"""
        return f"{self.first_name} {self.last_name}"
    
    @property
    def is_available(self) -> bool:
        """Verifica si el empleado está disponible para agendar"""
        return self.status == EmployeeStatus.ACTIVE
    
    @property
    def total_services(self) -> int:
        """Cantidad de servicios que puede prestar este empleado"""
        return len([es for es in self.employee_services if es.is_active])
    
    @property
    def total_slots(self) -> int:
        """Cantidad de slots configurados para este empleado"""
        return len([slot for slot in self.available_slots if slot.is_active])
