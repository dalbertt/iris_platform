from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime
from decimal import Decimal
from app.models.enums import Currency


class DeliveryZoneBase(BaseModel):
    """Schema base para zonas de entrega"""
    zone_name: str = Field(..., min_length=1, max_length=100, description="Nombre de la zona de entrega")
    description: Optional[str] = Field(None, max_length=255, description="Descripción opcional de la cobertura")
    delivery_cost: Decimal = Field(..., ge=0, description="Costo fijo de entrega a esta zona")
    currency: Currency = Field(default=Currency.CUP, description="Moneda del costo de entrega")
    is_active: bool = Field(default=True, description="Estado de la zona")

    @field_validator('zone_name')
    @classmethod
    def validate_zone_name(cls, v: str) -> str:
        """Normalizar nombre de zona"""
        return v.strip().title()


class DeliveryZoneCreate(DeliveryZoneBase):
    """Schema para crear una zona de entrega"""
    business_id: int = Field(..., gt=0, description="ID del negocio")


class DeliveryZoneUpdate(BaseModel):
    """Schema para actualizar una zona de entrega (todos los campos opcionales)"""
    zone_name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=255)
    delivery_cost: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[Currency] = None
    is_active: Optional[bool] = None

    @field_validator('zone_name')
    @classmethod
    def validate_zone_name(cls, v: Optional[str]) -> Optional[str]:
        """Normalizar nombre de zona si está presente"""
        return v.strip().title() if v else v


class DeliveryZoneResponse(DeliveryZoneBase):
    """Schema de respuesta para una zona de entrega"""
    id: int
    business_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True  # Pydantic v2


class DeliveryZoneListResponse(BaseModel):
    """Schema para listado de zonas de entrega"""
    zones: list[DeliveryZoneResponse]
    total: int
