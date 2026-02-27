"""
Order Schemas - Validación de datos para órdenes/pedidos
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict
from datetime import datetime
from decimal import Decimal
from enum import Enum
from app.models.enums import Currency


class OrderStatusEnum(str, Enum):
    """Estados de una orden"""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PROCESSING = "processing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class OrderItemCreate(BaseModel):
    """Item individual del pedido"""
    product_id: int = Field(..., description="ID del producto")
    quantity: int = Field(..., ge=1, description="Cantidad solicitada")
    variant_selection: Optional[Dict[str, str]] = Field(
        default={},
        description="Variantes seleccionadas (ej: {'talla': 'M', 'color': 'Rojo'})"
    )


class OrderCreate(BaseModel):
    """Schema para crear una nueva orden"""
    business_id: int = Field(..., description="ID del negocio")
    
    # Identificación del cliente (al menos uno debe estar presente)
    customer_id: Optional[int] = Field(None, description="ID del cliente (preferido)")
    customer_chat_id: Optional[str] = Field(None, description="Chat ID del cliente (legacy)")
    
    customer_name: str = Field(..., min_length=1, description="Nombre del cliente")
    customer_username: Optional[str] = Field(None, description="Username de Telegram")
    
    order_items: List[OrderItemCreate] = Field(
        ...,
        min_length=1,
        description="Lista de productos del pedido"
    )
    
    contact_phone: str = Field(..., description="Teléfono de contacto")
    notes: Optional[str] = Field(None, description="Notas adicionales del cliente")
    
    # Configuración de entrega
    requires_delivery: bool = Field(True, description="Si requiere entrega o es pickup")
    delivery_zone_name: Optional[str] = Field(
        None,
        description="Nombre de la zona de entrega (requerido si requires_delivery=True)"
    )
    delivery_address: Optional[str] = Field(
        None,
        description="Dirección exacta de entrega (requerido si requires_delivery=True)"
    )
    
    @field_validator('order_items')
    @classmethod
    def validate_order_items(cls, v):
        if not v or len(v) == 0:
            raise ValueError("El pedido debe contener al menos un producto")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "business_id": 1,
                "customer_id": 5,
                "customer_name": "María González",
                "customer_username": "mariag",
                "order_items": [
                    {
                        "product_id": 5,
                        "quantity": 2,
                        "variant_selection": {"talla": "M", "color": "Rojo"}
                    }
                ],
                "contact_phone": "+5355123456",
                "notes": "Entregar después de las 3pm",
                "requires_delivery": True,
                "delivery_zone_name": "Vedado",
                "delivery_address": "Calle 23 #456, entre 4 y 6"
            }
        }


class OrderUpdate(BaseModel):
    """Schema para actualizar una orden existente"""
    status: Optional[OrderStatusEnum] = None
    notes: Optional[str] = None
    
    class Config:
        from_attributes = True


class OrderItemResponse(BaseModel):
    """Item de orden en respuesta"""
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    variant_selection: Dict[str, str]
    subtotal: float


class OrderResponse(BaseModel):
    """Schema de respuesta para una orden"""
    id: int
    business_id: int
    customer_chat_id: str
    customer_name: str
    customer_username: Optional[str]
    
    order_items: List[Dict]  # JSON completo con todos los detalles
    total_amount: float
    notes: Optional[str]
    contact_phone: str
    
    requires_delivery: bool
    delivery_zone_id: Optional[int]
    delivery_cost: Optional[float]
    delivery_address: Optional[str]
    
    # Currency snapshots
    subtotal_currency: Optional[Currency] = None
    delivery_cost_currency: Optional[Currency] = None
    total_currency: Optional[Currency] = None
    exchange_rate_snapshot: Optional[Decimal] = None
    
    status: str
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class OrderListResponse(BaseModel):
    """Schema para lista de órdenes"""
    orders: List[OrderResponse]
    total: int
    
    class Config:
        from_attributes = True


class OrderSummaryResponse(BaseModel):
    """Resumen de orden para notificaciones y confirmaciones"""
    order_id: int
    items_count: int
    subtotal: float
    delivery_cost: float
    total: float
    status: str
    requires_delivery: bool
    delivery_zone: Optional[str]
    created_at: Optional[str]
    
    class Config:
        from_attributes = True
