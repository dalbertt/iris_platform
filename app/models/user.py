from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, BigInteger, Enum, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import enum
import logging
_logger = logging.getLogger(__name__)

class UserRole(enum.Enum):
    CUSTOMER = "customer"
    ADMIN = "admin"
    MANAGER = "manager"
    EMPLOYEE = "employee"

class PlatformRole(enum.Enum):
    """Roles a nivel de plataforma Lab406"""
    PLATFORM_OWNER = "platform_owner"    # Dueño de Lab406 - acceso total a todo
    PLATFORM_ADMIN = "platform_admin"    # Equipo técnico de Lab406 - soporte y gestión
    BUSINESS_USER = "business_user"      # Usuario normal que gestiona negocios

class BusinessRole(enum.Enum):
    """Roles para usuarios OAuth en la gestión de negocios específicos"""
    OWNER = "owner"        # Dueño del negocio - acceso total al negocio
    ADMIN = "admin"        # Administrador - gestión completa del negocio
    EMPLOYEE = "employee"  # Empleado - acceso limitado del negocio

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Información de Telegram (para usuarios del bot)
    telegram_user_id = Column(BigInteger, nullable=True, index=True)  # Ahora nullable para OAuth users
    telegram_username = Column(String(255))
    first_name = Column(String(255))
    last_name = Column(String(255))
    
    # Información OAuth (para administradores de webapp)
    google_id = Column(String(255), unique=True, nullable=True, index=True)
    email = Column(String(255), unique=True, nullable=True, index=True)
    name = Column(String(255))  # Nombre completo desde Google
    avatar_url = Column(String(500))  # URL del avatar de Google
    
    # Información del negocio al que pertenece (para usuarios Telegram)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=True)  # Nullable para OAuth users
    
    # Sistema de roles y permisos (para usuarios Telegram)
    role = Column(Enum(UserRole), default=UserRole.CUSTOMER)
    permissions = Column(JSONB, default=[])  # Array de permisos específicos
    
    # Rol a nivel de plataforma (para usuarios OAuth)
    platform_role = Column(Enum(PlatformRole), default=PlatformRole.BUSINESS_USER)
    
    # Estado del usuario
    is_blocked = Column(Boolean, default=False)
    is_premium = Column(Boolean, default=False)
    is_verified = Column(Boolean, default=False)  # Para validar identidad
    is_oauth_user = Column(Boolean, default=False)  # Distingue usuarios OAuth vs Telegram
    
    # Configuración de chat
    language_code = Column(String(10), default="es")
    last_message_id = Column(Integer)
    conversation_state = Column(String(100))
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_active = Column(DateTime(timezone=True))

    # Constraint de unicidad compuesta
    __table_args__ = (
        UniqueConstraint("telegram_user_id", "business_id", name="uq_user_business"),
    )

    # Relaciones
    business = relationship("Business", back_populates="users")
    appointments = relationship("Appointment", back_populates="user")
    
    # Relación con los roles de negocio (para usuarios OAuth)
    # Especificar foreign_keys explícitamente para evitar ambigüedad
    business_roles = relationship(
        "UserBusinessRole", 
        back_populates="user", 
        cascade="all, delete-orphan",
        foreign_keys="UserBusinessRole.user_id"
    )
    
    def has_permission(self, permission: str) -> bool:
        """Verifica si el usuario tiene un permiso específico"""
        _logger.info(f"Verificando permiso '{permission}' para usuario {self.telegram_user_id} con rol {self.role}")
        if self.role == UserRole.ADMIN:
            return True
        return permission in (self.permissions or [])
    
    def can_manage_products(self) -> bool:
        """Verifica si puede gestionar productos"""
        _logger.info(f"Verificando permisos de gestión de productos para usuario {self.telegram_user_id} con rol {self.role}")
        return self.role in [UserRole.ADMIN, UserRole.MANAGER] or self.has_permission("manage_products")
    
    def can_manage_appointments(self) -> bool:
        """Verifica si puede gestionar citas"""
        return self.role in [UserRole.ADMIN, UserRole.MANAGER] or self.has_permission("manage_appointments")
    
    # Métodos para verificación de roles de plataforma
    def is_platform_owner(self) -> bool:
        """Verifica si es el dueño de la plataforma Lab406"""
        return self.platform_role == PlatformRole.PLATFORM_OWNER
    
    def is_platform_admin(self) -> bool:
        """Verifica si es administrador de la plataforma Lab406"""
        return self.platform_role == PlatformRole.PLATFORM_ADMIN
    
    def has_platform_access(self) -> bool:
        """Verifica si tiene acceso especial a nivel plataforma"""
        return self.platform_role in [PlatformRole.PLATFORM_OWNER, PlatformRole.PLATFORM_ADMIN]
    
    def can_access_any_business(self) -> bool:
        """Verifica si puede acceder a cualquier negocio (super-admin)"""
        return self.is_platform_owner() or self.is_platform_admin()
    
    def can_create_businesses(self) -> bool:
        """Verifica si puede crear negocios para otros usuarios"""
        return self.is_platform_owner()
    
    def can_manage_platform_users(self) -> bool:
        """Verifica si puede gestionar usuarios a nivel plataforma"""
        return self.is_platform_owner()
    
    def __repr__(self):
        platform_info = f", platform_role='{self.platform_role}'" if self.is_oauth_user else ""
        return f"<User(id={self.id}, telegram_id={self.telegram_user_id}, business_id={self.business_id}, role='{self.role}'{platform_info})>"