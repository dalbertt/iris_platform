from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum
import enum

from app.database import Base

class OrderStatus(enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PROCESSING = "processing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class Order(Base):
    __tablename__ = "orders"
    
    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # Relación con cliente (preferido para nuevas órdenes)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True, index=True)
    
    # Legacy: identificador de chat (mantener para compatibilidad)
    customer_chat_id = Column(String, nullable=True)
    customer_name = Column(String, nullable=True)
    customer_username = Column(String, nullable=True)
    
    # Detalles del pedido
    order_items = Column(JSON, nullable=False)  # Lista de productos y cantidades
    total_amount = Column(Float, nullable=False)
    notes = Column(Text, nullable=True)
    contact_phone = Column(String, nullable=True)
    
    # Gestión de entrega
    requires_delivery = Column(Boolean, default=True)  # False para pickup en tienda
    delivery_zone_id = Column(Integer, ForeignKey("delivery_zones.id"), nullable=True)
    delivery_cost = Column(Float, nullable=True)  # Snapshot del costo al momento del pedido
    delivery_address = Column(Text, nullable=True)  # Dirección exacta para el repartidor
    
    # Estado y timestamps
    status = Column(String, default=OrderStatus.PENDING.value)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    business = relationship("Business", back_populates="orders")
    delivery_zone = relationship("DeliveryZone", back_populates="orders")
    customer = relationship("Customer", back_populates="orders")