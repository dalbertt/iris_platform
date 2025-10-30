from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import enum

class BusinessRole(enum.Enum):
    """Roles para usuarios OAuth en la gestión de negocios específicos"""
    OWNER = "owner"        # Dueño del negocio - acceso total al negocio
    ADMIN = "admin"        # Administrador - gestión completa del negocio
    EMPLOYEE = "employee"  # Empleado - acceso limitado del negocio

class PlatformRole(enum.Enum):
    """Roles simplificados a nivel de plataforma Lab406"""
    PLATFORM_ADMIN = "platform_admin"    # Admin de Lab406 - acceso total a todos los negocios
    BUSINESS_USER = "business_user"       # Usuario normal - acceso limitado por business_roles

class BusinessUser(Base):
    """
    Usuarios OAuth que administran UN negocio específico via WebApp.
    Modelo simplificado para MVP: 1 usuario = 1 negocio = 1 rol.
    """
    __tablename__ = "business_users"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Información OAuth (Google únicamente)
    google_id = Column(String(255), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)  # Nombre completo desde Google
    avatar_url = Column(String(500), nullable=True)  # URL del avatar de Google
    
    # NEGOCIO ESPECÍFICO que administra (MVP: solo un negocio por usuario)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # ROL específico en ESE negocio (MVP: un rol por usuario)
    role = Column(Enum(BusinessRole), default=BusinessRole.OWNER)
    
    # Rol a nivel de plataforma (solo para admin de Lab406)
    platform_role = Column(Enum(PlatformRole), default=PlatformRole.BUSINESS_USER)
    
    # Estado del usuario
    is_blocked = Column(Boolean, default=False)
    is_verified = Column(Boolean, default=True)  # OAuth users son verificados por defecto
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_active = Column(DateTime(timezone=True), nullable=True)
    
    # Relación directa con Business (1 a 1)
    business = relationship("Business", back_populates="business_users")
    
    # Métodos simplificados para verificación de roles de plataforma
    def is_platform_admin(self) -> bool:
        """Verifica si es administrador de la plataforma Lab406 (acceso total)"""
        return self.platform_role == PlatformRole.PLATFORM_ADMIN
    
    # Métodos para verificación de roles en SU negocio específico
    def can_manage_services(self) -> bool:
        """Verifica si puede gestionar servicios en su negocio"""
        return self.role in [BusinessRole.OWNER, BusinessRole.ADMIN]
    
    def can_manage_appointments(self) -> bool:
        """Verifica si puede gestionar citas en su negocio"""
        return self.role in [BusinessRole.OWNER, BusinessRole.ADMIN]
    
    def can_manage_users(self) -> bool:
        """Verifica si puede gestionar usuarios (solo OWNER)"""
        return self.role == BusinessRole.OWNER
    
    def can_view_analytics(self) -> bool:
        """Verifica si puede ver analytics en su negocio"""
        return self.role in [BusinessRole.OWNER, BusinessRole.ADMIN]
    
    def __repr__(self):
        return f"<BusinessUser(id={self.id}, email='{self.email}', business_id={self.business_id}, role='{self.role}')>"