"""
Schemas Pydantic - Exportaciones centralizadas
"""

# Employee System
from .employee import (
    EmployeeCreate, EmployeeUpdate, EmployeeResponse,
    EmployeeListResponse, EmployeeFilters
)
from .employee_service import (
    EmployeeServiceCreate, EmployeeServiceUpdate, EmployeeServiceResponse,
    EmployeeServiceListResponse
)
from .employee_slot import (
    EmployeeSlotCreate, EmployeeSlotUpdate, EmployeeSlotResponse,
    EmployeeSlotListResponse, EmployeeSlotBulkCreate, EmployeeSlotBulkItem
)

# Appointment
from .appointment import (
    AppointmentCreate, AppointmentUpdate, AppointmentResponse,
    AppointmentListResponse
)

# Business
from .business import (
    BusinessCreate, BusinessUpdate, BusinessResponse
)

# Product
from .product import (
    ProductCreate, ProductUpdate, ProductResponse
)

# Delivery Zone
from .delivery_zone import (
    DeliveryZoneCreate, DeliveryZoneUpdate, DeliveryZoneResponse,
    DeliveryZoneListResponse
)

# Service
from .service import (
    ServiceCreate, ServiceUpdate, ServiceResponse
)

# Knowledge Document
from .knowledge_document import (
    KnowledgeDocumentCreate, KnowledgeDocumentUpdate, KnowledgeDocumentResponse
)

# Auth
from .auth import (
    TokenData
)


__all__ = [
    # Employee System
    "EmployeeCreate", "EmployeeUpdate", "EmployeeResponse",
    "EmployeeListResponse", "EmployeeFilters",
    "EmployeeServiceCreate", "EmployeeServiceUpdate", "EmployeeServiceResponse",
    "EmployeeServiceListResponse",
    "EmployeeSlotCreate", "EmployeeSlotUpdate", "EmployeeSlotResponse",
    "EmployeeSlotListResponse", "EmployeeSlotBulkCreate", "EmployeeSlotBulkItem",
    # Appointment
    "AppointmentCreate", "AppointmentUpdate", "AppointmentResponse",
    "AppointmentListResponse",
    # Business
    "BusinessCreate", "BusinessUpdate", "BusinessResponse",
    # Product
    "ProductCreate", "ProductUpdate", "ProductResponse",
    # Delivery Zone
    "DeliveryZoneCreate", "DeliveryZoneUpdate", "DeliveryZoneResponse",
    "DeliveryZoneListResponse",
    # Service
    "ServiceCreate", "ServiceUpdate", "ServiceResponse",
    # Knowledge Document
    "KnowledgeDocumentCreate", "KnowledgeDocumentUpdate", "KnowledgeDocumentResponse",
    # Auth
    "TokenData",
]
