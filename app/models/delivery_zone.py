from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base

class DeliveryZone(Base):
    """
    Zonas de entrega configurables por negocio con precio fijo.
    
    Diseñado para el mercado cubano donde se usan zonas geográficas
    con tarifas fijas (ej: "Vedado $5", "Playa $8") en lugar de 
    cálculos por distancia exacta.
    """
    __tablename__ = "delivery_zones"
    
    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # Identificación de la zona
    zone_name = Column(String(100), nullable=False, index=True)  # ej: "Vedado", "Centro Habana"
    description = Column(String(255), nullable=True)  # Descripción opcional de cobertura
    
    # Costo de entrega
    delivery_cost = Column(Float, nullable=False)  # Precio fijo de entrega a esta zona
    
    # Estado
    is_active = Column(Boolean, default=True)  # Permite desactivar zonas sin eliminarlas
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    business = relationship("Business", back_populates="delivery_zones")
    orders = relationship("Order", back_populates="delivery_zone")
