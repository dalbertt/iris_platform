from sqlalchemy import Column, Integer, BigInteger, String, Boolean, DateTime, ForeignKey, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base

class Customer(Base):
    """
    Modelo para clientes que usan la plataforma (Telegram o Web Chat).
    Soporta identificación por telegram_user_id O session_id (web).
    """
    __tablename__ = "customers"
    
    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # Identificadores por canal (al menos uno debe estar presente)
    telegram_user_id = Column(BigInteger, nullable=True, index=True)  # Para clientes de Telegram
    session_id = Column(String(100), nullable=True, index=True)  # Para clientes de Web Chat
    telegram_username = Column(String(255), nullable=True)
    
    # Información básica del cliente
    first_name = Column(String(255))
    last_name = Column(String(255), nullable=True)

    # Información adicional del cliente
    phone = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)

    # Origen del cliente
    source = Column(String(20), default="WEBCHAT")  # TELEGRAM | WEBCHAT
    
    # Estado y configuración
    is_blocked = Column(Boolean, default=False)
    language_code = Column(String(10), default="es")
    
    # Chat state para conversaciones
    last_message_id = Column(Integer, nullable=True)
    conversation_state = Column(String(100), nullable=True)

    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_active = Column(DateTime(timezone=True), nullable=True)

    # Constraints: Unicidad por canal y validación de identificador
    __table_args__ = (
        UniqueConstraint("business_id", "telegram_user_id", name="uq_telegram_customer"),
        UniqueConstraint("business_id", "session_id", name="uq_webchat_customer"),
        CheckConstraint(
            "telegram_user_id IS NOT NULL OR session_id IS NOT NULL",
            name="ck_customer_has_identifier"
        ),
    )
    
    # Relaciones
    business = relationship("Business", back_populates="customers")
    appointments = relationship("Appointment", back_populates="user")
    orders = relationship("Order", back_populates="customer")
    
    def __repr__(self):
        identifier = f"telegram={self.telegram_user_id}" if self.telegram_user_id else f"session={self.session_id}"
        return f"<Customer(id={self.id}, {identifier}, business_id={self.business_id}, name='{self.first_name} {self.last_name}', source={self.source})>"