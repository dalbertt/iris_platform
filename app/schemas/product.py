from pydantic import BaseModel, Field, validator
from typing import Dict, List, Any, Optional, Union
from decimal import Decimal
from datetime import datetime
from enum import Enum
from app.models.enums import Currency

class ProductStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    OUT_OF_STOCK = "OUT_OF_STOCK"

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
    # track_inventory: bool = False
    # stock_quantity: int = 0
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
    # track_inventory: Optional[bool] = None
    # stock_quantity: Optional[int] = None
    is_featured: Optional[bool] = None
    status: Optional[ProductStatus] = None

class ProductResponse(ProductBase):
    id: int
    business_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True