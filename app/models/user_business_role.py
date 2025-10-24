from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Enum, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
from .user import BusinessRole
import logging

_logger = logging.getLogger(__name__)

class UserBusinessRole(Base):
    """
    Modelo para manejar permisos multi-tenant de usuarios OAuth.
    Un usuario puede tener diferentes roles en diferentes negocios.
    """
    __tablename__ = "user_business_roles"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Relaciones
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # Rol del usuario en este negocio específico
    role = Column(Enum(BusinessRole), nullable=False)
    
    # Estado del permiso
    is_active = Column(Boolean, default=True)
    
    # Metadatos de auditoría
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)  # Quien asignó el rol
    
    # Constraint de unicidad: un usuario solo puede tener un rol por negocio
    __table_args__ = (
        UniqueConstraint("user_id", "business_id", name="uq_user_business_role"),
    )
    
    # Relaciones
    user = relationship("User", back_populates="business_roles", foreign_keys=[user_id])
    business = relationship("Business", back_populates="user_roles")
    created_by_user = relationship("User", foreign_keys=[created_by], post_update=True)
    
    def can_manage_services(self) -> bool:
        """Verifica si puede gestionar servicios"""
        return self.role in [BusinessRole.OWNER, BusinessRole.ADMIN]
    
    def can_manage_appointments(self) -> bool:
        """Verifica si puede gestionar citas"""
        return self.role in [BusinessRole.OWNER, BusinessRole.ADMIN]
    
    def can_manage_users(self) -> bool:
        """Verifica si puede gestionar usuarios (solo OWNER)"""
        return self.role == BusinessRole.OWNER
    
    def can_view_analytics(self) -> bool:
        """Verifica si puede ver analytics"""
        return self.role in [BusinessRole.OWNER, BusinessRole.ADMIN]
    
    def __repr__(self):
        return f"<UserBusinessRole(user_id={self.user_id}, business_id={self.business_id}, role='{self.role}')>"