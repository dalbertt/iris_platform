from sqlalchemy import Column, Integer, String, Text, Numeric, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
from app.models.enums import Currency
import enum

class ProductStatus(enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    OUT_OF_STOCK = "OUT_OF_STOCK"

class ProductCategory(Base):
    __tablename__ = "product_categories"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    description = Column(Text)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)

    # Plantilla de atributos para productos de esta categoria
    attribute_template = Column(JSONB, default={})
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    business = relationship("Business")
    products = relationship("Product", back_populates="category")
    
    def __repr__(self):
        return f"<ProductCategory(id={self.id}, name='{self.name}')>"

class Product(Base):
    __tablename__ = "products"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    price = Column(Numeric(10, 2), nullable=False)
    currency = Column(Enum(Currency), nullable=False, default=Currency.USD)  # Moneda del precio
    status = Column(Enum(ProductStatus), default=ProductStatus.ACTIVE)
    
    # Inventario
    stock_quantity = Column(Integer, default=0)
    track_inventory = Column(Boolean, default=False)
    
    # Categorización
    category_id = Column(Integer, ForeignKey("product_categories.id"))
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # Información adicional
    image_url = Column(String(500))

    # Atributos variables del producto (JSONB)
    attributes = Column(JSONB, default={})

    # Variantes del producto (para manejar combinaciones de atributos)
    variants = Column(JSONB, default=[])
    
    # Tags para busqueda y categorizacion
    tags = Column(JSONB, default=[])

    # Configuración para chatbot
    keywords = Column(JSONB, default=[])  # Array de palabras clave
    is_featured = Column(Boolean, default=False)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    business = relationship("Business", back_populates="products")
    category = relationship("ProductCategory", back_populates="products")
    
    def __repr__(self):
        return f"<Product(id={self.id}, name='{self.name}', price={self.price})>"