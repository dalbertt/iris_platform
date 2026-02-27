from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from decimal import Decimal
from enum import Enum
from datetime import datetime
from app.models.enums import Currency

class ServiceCategory(str, Enum):
    BEAUTY = "BEAUTY"
    HAIR = "HAIR"
    CONSULTING = "CONSULTING"
    THERAPY = "THERAPY"
    EDUCATION = "EDUCATION"
    HEALTH = "HEALTH"
    MAINTENANCE = "MAINTENANCE"
    DESIGN = "DESIGN"
    TECHNOLOGY = "TECHNOLOGY"
    OTHER = "OTHER"

class ServiceType(str, Enum):
    INDIVIDUAL = "INDIVIDUAL"
    GROUP = "GROUP"
    PACKAGE = "PACKAGE"
    SUBSCRIPTION = "SUBSCRIPTION"

class ServiceStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"

class ServiceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    duration_minutes: int = Field(..., gt=0, description="Duración del servicio en minutos")
    price: Decimal = Field(..., ge=0, description="Precio del servicio")
    currency: Currency = Field(default=Currency.USD, description="Moneda del precio")
    category: Optional[ServiceCategory] = None  # 🆕 Opcional - se infiere automáticamente desde category_name
    service_type: ServiceType = ServiceType.INDIVIDUAL
    status: ServiceStatus = ServiceStatus.ACTIVE
    
    # Configuración de disponibilidad
    is_available_online: bool = False
    requires_appointment: bool = True
    max_participants: int = 1
    
    # Información adicional
    image_url: Optional[str] = None
    requirements: Optional[str] = None
    preparation_instructions: Optional[str] = None
    
    # Atributos dinámicos
    attributes: Optional[Dict[str, Any]] = {}
    variants: Optional[List[Dict[str, Any]]] = []
    tags: Optional[List[str]] = []
    keywords: Optional[List[str]] = []
    
    # 🆕 Categoría personalizada del negocio
    category_name: Optional[str] = Field(None, max_length=100, description="Categoría personalizada del negocio")
    
    # Configuración de precios
    is_featured: bool = False
    has_variable_pricing: bool = False
    price_range_min: Optional[Decimal] = None
    price_range_max: Optional[Decimal] = None

class ServiceCreate(ServiceBase):
    business_id: int = Field(..., description="ID del negocio al que pertenece el servicio")

class ServiceUpdate(ServiceBase):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    duration_minutes: Optional[int] = Field(None, gt=0)
    price: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[Currency] = None
    category: Optional[ServiceCategory] = None

class ServiceResponse(ServiceBase):
    id: int
    business_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Propiedades calculadas
    duration_formatted: str = Field(..., description="Duración formateada (ej: 1h 30min)")
    price_display: str = Field(..., description="Precio formateado para mostrar")
    
    class Config:
        from_attributes = True

class ServiceListResponse(BaseModel):
    services: List[ServiceResponse]
    total: int
    page: int
    per_page: int
    total_pages: int