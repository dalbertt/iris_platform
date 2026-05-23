from pydantic import BaseModel, Field, model_validator, validator
from typing import Dict, List, Any, Optional, Union
from decimal import Decimal
from datetime import datetime
from enum import Enum
from app.models.enums import Currency

class ProductStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    OUT_OF_STOCK = "OUT_OF_STOCK"

class StockMoveType(str, Enum):
    INITIAL    = "INITIAL"
    INCOMING   = "INCOMING"
    OUTGOING   = "OUTGOING"
    RETURN     = "RETURN"
    CORRECTION = "CORRECTION"

class AttributeType(str, Enum):
    TEXT = "text"
    NUMBER = "number"
    BOOLEAN = "boolean"
    SELECT = "select"
    MULTISELECT = "multiselect"
    COLOR = "color"

class ProductAttribute(BaseModel):
    name: str
    value: Union[str, int, float, bool, List[str]]
    type: AttributeType
    unit: Optional[str] = None  # Para medidas como "cm", "kg", etc.

class ProductVariant(BaseModel):
    price: Optional[Decimal] = None
    stock_quantity: Optional[int] = None
    attributes: Dict[str, Any] = {}
    image_url: Optional[str] = None

class ProductBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    price: Decimal = Field(..., gt=0)
    currency: Currency = Field(default=Currency.USD, description="Moneda del precio")
    # category_id: Optional[int] = None
    image_url: Optional[str] = None
    attributes: Dict[str, Any] = {}
    variants: List[ProductVariant] = []
    tags: List[str] = []
    keywords: List[str] = []
    track_inventory: bool = False
    stock_quantity: int = 0
    cost_price: Optional[Decimal] = None
    is_featured: bool = False
    status: ProductStatus = ProductStatus.ACTIVE

class ProductCreate(ProductBase):
    business_id: int

class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    price: Optional[Decimal] = Field(None, gt=0)
    currency: Optional[Currency] = None
    # category_id: Optional[int] = None
    image_url: Optional[str] = None
    attributes: Optional[Dict[str, Any]] = None
    variants: Optional[List[ProductVariant]] = None
    tags: Optional[List[str]] = None
    keywords: Optional[List[str]] = None
    track_inventory: Optional[bool] = None
    stock_quantity: Optional[int] = None
    cost_price: Optional[Decimal] = None
    is_featured: Optional[bool] = None
    status: Optional[ProductStatus] = None

class ProductResponse(ProductBase):
    id: int
    business_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ===== SCHEMAS DE INVENTARIO =====

class StockAdjustment(BaseModel):
    move_type: StockMoveType
    quantity:  int = Field(..., ge=0, description="Para CORRECTION: conteo físico real (el sistema calcula la diferencia). Para el resto: cantidad absoluta positiva.")
    unit_cost: Optional[Decimal] = Field(None, description="Costo unitario del lote, solo para INCOMING")
    unit_price: Optional[Decimal] = Field(None, description="Precio de venta unitario, solo para OUTGOING que representen ventas")
    reason:    Optional[str] = None

    @model_validator(mode="after")
    def unit_cost_required_for_incoming(self) -> "StockAdjustment":
        if self.move_type == StockMoveType.INCOMING and self.unit_cost is None:
            raise ValueError("unit_cost is required for INCOMING stock moves")
        return self


class StockMoveLineResponse(BaseModel):
    id:         int
    product_id: int
    product_name: Optional[str] = None
    product_image_url: Optional[str] = None
    quantity:   int
    qty_before: int
    qty_after:  int
    unit_cost:  Optional[Decimal]
    unit_price: Optional[Decimal] = None

    class Config:
        from_attributes = True


class StockMoveResponse(BaseModel):
    id:         int
    move_type:  StockMoveType
    reason:     Optional[str]
    created_by: Optional[int]
    creator_name: Optional[str] = None
    created_at: datetime
    lines:      list[StockMoveLineResponse]

    class Config:
        from_attributes = True


class MovementsPageResponse(BaseModel):
    items: list[StockMoveResponse]
    total: int
    page: int
    per_page: int
    pages: int

    class Config:
        from_attributes = True


class InventorySummary(BaseModel):
    incoming_units: int
    outgoing_units: int
    inventory_value: Optional[Decimal]
    low_stock_count: int