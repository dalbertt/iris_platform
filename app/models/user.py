from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, BigInteger
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .base import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Información de Telegram
    telegram_user_id = Column(BigInteger, unique=True, nullable=False, index=True)
    telegram_username = Column(String(255))
    first_name = Column(String(255))
    last_name = Column(String(255))
    
    # Información del negocio al que pertenece
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # Estado del usuario
    is_blocked = Column(Boolean, default=False)
    is_premium = Column(Boolean, default=False)
    
    # Configuración de chat
    language_code = Column(String(10), default="es")
    last_message_id = Column(Integer)
    conversation_state = Column(String(100))  # Para manejar estados de conversación
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_active = Column(DateTime(timezone=True))
    
    # Relaciones
    business = relationship("Business", back_populates="users")
    
    def __repr__(self):
        return f"<User(id={self.id}, telegram_id={self.telegram_user_id}, business_id={self.business_id})>"