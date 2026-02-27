from sqlalchemy import Column, Integer, String, Text, Numeric, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
from app.models.enums import Currency
import enum

class ServiceStatus(enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"

class ServiceCategory(enum.Enum):
    BEAUTY = "BEAUTY"  # Belleza (lashista, cejas, etc.)
    HAIR = "HAIR"  # Peluquería
    CONSULTING = "CONSULTING"  # Asesorías
    THERAPY = "THERAPY"  # Terapias
    EDUCATION = "EDUCATION"  # Educación/Cursos
    HEALTH = "HEALTH"  # Salud
    MAINTENANCE = "MAINTENANCE"  # Mantenimiento
    DESIGN = "DESIGN"  # Diseño
    TECHNOLOGY = "TECHNOLOGY"  # Tecnología
    OTHER = "OTHER"

class ServiceType(enum.Enum):
    INDIVIDUAL = "INDIVIDUAL"  # Servicio individual
    GROUP = "GROUP"  # Servicio grupal
    PACKAGE = "PACKAGE"  # Paquete de servicios
    SUBSCRIPTION = "SUBSCRIPTION"  # Suscripción

class Service(Base):
    __tablename__ = "services"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    
    # Información del servicio
    duration_minutes = Column(Integer, nullable=False)  # Duración en minutos
    price = Column(Numeric(10, 2), nullable=False)
    currency = Column(Enum(Currency), nullable=False, default=Currency.USD)  # Moneda del precio
    # ⚠️ DEPRECADO: Usar category_name en su lugar
    category = Column(Enum(ServiceCategory), nullable=True, default=None)
    service_type = Column(Enum(ServiceType), default=ServiceType.INDIVIDUAL)
    status = Column(Enum(ServiceStatus), default=ServiceStatus.ACTIVE)
    
    # Configuración de disponibilidad
    is_available_online = Column(Boolean, default=False)  # ¿Se puede ofrecer online?
    requires_appointment = Column(Boolean, default=True)  # ¿Requiere cita previa?
    max_participants = Column(Integer, default=1)  # Máximo de participantes (para servicios grupales)
    
    # Relación con el negocio
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # Información adicional
    image_url = Column(String(500))
    
    # Requisitos o preparación previa
    requirements = Column(Text)  # Qué necesita traer el cliente
    preparation_instructions = Column(Text)  # Instrucciones previas al servicio
    
    # Atributos variables del servicio (JSONB)
    # Ejemplos: {"equipment_needed": "Laptop", "location": "Office", "materials_included": true}
    attributes = Column(JSONB, default={})
    
    # Variantes del servicio (diferentes precios/duraciones)
    # Ejemplos: [{"name": "Básico", "duration": 60, "price": 50}, {"name": "Premium", "duration": 90, "price": 80}]
    variants = Column(JSONB, default=[])
    
    # Tags para búsqueda y categorización
    tags = Column(JSONB, default=[])
    
    # 🆕 Categoría personalizada del negocio (texto libre)
    category_name = Column(String(100), nullable=True, index=True)  # Ej: "Extensiones de Pestañas", "Depilaciones"
    
    # Configuración para chatbot
    keywords = Column(JSONB, default=[])  # Array de palabras clave para RAG
    is_featured = Column(Boolean, default=False)  # Servicio destacado
    
    # Configuración de precios
    has_variable_pricing = Column(Boolean, default=False)  # ¿El precio puede variar?
    price_range_min = Column(Numeric(10, 2))  # Precio mínimo (si tiene precio variable)
    price_range_max = Column(Numeric(10, 2))  # Precio máximo (si tiene precio variable)
    
    # Configuración de horarios (nuevo)
    use_business_schedule = Column(Boolean, default=True)  # True = hereda horarios del negocio, False = horarios custom
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    business = relationship("Business", back_populates="services")
    appointments = relationship("Appointment", back_populates="service")
    custom_schedules = relationship("ServiceSchedule", back_populates="service")
    
    # 🆕 NUEVO: Relación con sistema de empleados
    employee_services = relationship("EmployeeService", back_populates="service", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Service(id={self.id}, name='{self.name}', duration={self.duration_minutes}min, price={self.price})>"
    
    @property
    def duration_formatted(self):
        """Retorna la duración formateada en horas y minutos"""
        hours = self.duration_minutes // 60
        minutes = self.duration_minutes % 60
        
        if hours > 0 and minutes > 0:
            return f"{hours}h {minutes}min"
        elif hours > 0:
            return f"{hours}h"
        else:
            return f"{minutes}min"
    
    @property
    def price_display(self):
        """Retorna el precio formateado para mostrar"""
        if self.has_variable_pricing and self.price_range_min and self.price_range_max:
            return f"${self.price_range_min} - ${self.price_range_max}"
        else:
            return f"${self.price}"