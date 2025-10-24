"""
Modelo para invitaciones de usuarios a negocios
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
from app.models.user import BusinessRole
import secrets
import logging

_logger = logging.getLogger(__name__)

class Invitation(Base):
    """
    Modelo para invitaciones de usuarios a negocios con enlaces únicos
    """
    __tablename__ = "invitations"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Token único para la invitación (URL-safe)
    token = Column(String(64), unique=True, nullable=False, index=True)
    
    # Información de la invitación
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    role = Column(Enum(BusinessRole), nullable=False)
    email = Column(String(255), nullable=True)  # Email específico o None para cualquiera
    
    # Estado de la invitación
    is_active = Column(Boolean, default=True)
    is_used = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    
    # Quien creó la invitación (opcional para invitaciones administrativas)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    used_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Relaciones
    business = relationship("Business", back_populates="invitations")
    creator = relationship("User", foreign_keys=[created_by], post_update=True)
    user_who_used = relationship("User", foreign_keys=[used_by], post_update=True)
    
    @classmethod
    def generate_token(cls) -> str:
        """Genera un token único y seguro para la invitación"""
        return secrets.token_urlsafe(32)  # 32 bytes = 43 caracteres URL-safe
    
    def is_valid(self) -> bool:
        """Verifica si la invitación es válida (activa, no usada, no expirada)"""
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        
        return (
            self.is_active and 
            not self.is_used and 
            self.expires_at > now
        )
    
    def can_be_used_by_email(self, email: str) -> bool:
        """Verifica si la invitación puede ser usada por un email específico"""
        if not self.is_valid():
            return False
        
        # Si no hay email específico, cualquiera puede usar la invitación
        if not self.email:
            return True
            
        # Si hay email específico, debe coincidir
        return self.email.lower() == email.lower()
    
    def mark_as_used(self, user_id: int):
        """Marca la invitación como usada"""
        from datetime import datetime, timezone
        
        self.is_used = True
        self.used_at = datetime.now(timezone.utc)
        self.used_by = user_id
    
    def __repr__(self):
        return f"<Invitation(token={self.token[:8]}..., business_id={self.business_id}, role={self.role}, used={self.is_used})>"