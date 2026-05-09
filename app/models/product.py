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

class StockMoveType(enum.Enum):
    INITIAL    = "INITIAL"     # Carga inicial al activar inventario del producto
    INCOMING   = "INCOMING"    # Entrada: compra a proveedor, reposición
    OUTGOING   = "OUTGOING"    # Salida: venta (manual por admin/empleado o automática por asistente)
    RETURN     = "RETURN"      # Devolución de cliente
    CORRECTION = "CORRECTION"  # Corrección de conteo (inventario físico)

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
    cost_price = Column(Numeric(10, 2))   # precio de costo (nullable, opcional)
    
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
    stock_move_lines = relationship("StockMoveLine", back_populates="product", order_by="StockMoveLine.id.desc()")
    
    def __repr__(self):
        return f"<Product(id={self.id}, name='{self.name}', price={self.price})>"


class StockMove(Base):
    __tablename__ = "stock_moves"

    id          = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    move_type   = Column(Enum(StockMoveType), nullable=False)
    reason      = Column(String(500))
    created_by  = Column(Integer, ForeignKey("business_users.id"), nullable=True)  # null = sistema
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    business = relationship("Business")
    creator  = relationship("BusinessUser", foreign_keys=[created_by])
    lines    = relationship("StockMoveLine", back_populates="move", cascade="all, delete-orphan")

    @property
    def creator_name(self):
        return self.creator.name if self.creator else None


class StockMoveLine(Base):
    __tablename__ = "stock_move_lines"

    id         = Column(Integer, primary_key=True, index=True)
    move_id    = Column(Integer, ForeignKey("stock_moves.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity   = Column(Integer, nullable=False)  # con signo: positivo = entrada, negativo = salida
    qty_before = Column(Integer, nullable=False)
    qty_after  = Column(Integer, nullable=False)
    unit_cost  = Column(Numeric(10, 2))           # costo unitario del lote (solo para INCOMING)

    unit_price = Column(Numeric(10, 2), nullable=True)  # precio de venta unitario (solo OUTGOING que representen ventas)

    move    = relationship("StockMove", back_populates="lines")
    product = relationship("Product", back_populates="stock_move_lines")

    @property
    def product_name(self):
        return self.product.name if self.product else None

    @property
    def product_image_url(self):
        return self.product.image_url if self.product else None