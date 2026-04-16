from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, Enum, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
from app.models.enums import Currency
import enum

class BusinessStatus(enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"

class BusinessType(enum.Enum):
    # Final types (Phase 2.3)
    SERVICE = "SERVICE"
    PRODUCTS = "PRODUCTS"
    MIXED = "MIXED"
    # Legacy types - to be removed once test businesses are migrated
    RESTAURANT = "RESTAURANT"
    RETAIL = "RETAIL"
    ECOMMERCE = "ECOMMERCE"
    OTHER = "OTHER"

class Business(Base):
    __tablename__ = "businesses"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    slug = Column(String(100), unique=True, nullable=False, index=True)  # URL-friendly identifier
    description = Column(Text)
    business_type = Column(Enum(BusinessType), nullable=False)
    status = Column(Enum(BusinessStatus), default=BusinessStatus.ACTIVE)
    
    # Información de contacto
    email = Column(String(255), unique=True, index=True)
    phone = Column(String(20))
    address = Column(Text)
    
    # Configuración de Telegram
    telegram_bot_token = Column(String(255), unique=True)
    telegram_bot_username = Column(String(255))
    telegram_webhook_url = Column(String(255))
    
    # Configuración del chatbot
    welcome_message = Column(Text, default="¡Bienvenido! ¿En qué puedo ayudarte?")
    chatbot_enabled = Column(Boolean, default=True)
    
    # Nuevos campos para notificaciones de ventas
    sales_notification_enabled = Column(Boolean, default=True)
    sales_notification_chat_id = Column(String, nullable=True)  # Chat ID del manager o grupo
    sales_notification_channel = Column(String, nullable=True)  # Canal de Telegram opcional
    auto_order_detection = Column(Boolean, default=True)  # Detectar órdenes automáticamente
    
    # 🎨 Campos de Branding e Identidad Visual (UI Redesign - Fase 1)
    logo_url = Column(String(500), nullable=True)  # URL del logo principal (512x512px)
    logo_small_url = Column(String(500), nullable=True)  # Logo pequeño para favicon/badges (64x64px)
    banner_image_url = Column(String(500), nullable=True)  # Banner para headers (1920x400px desktop)
    favicon_url = Column(String(500), nullable=True)  # Favicon personalizado
    
    # Colores de marca (formato HEX: #RRGGBB)
    brand_color_primary = Column(String(7), nullable=True)  # Color principal del negocio
    brand_color_secondary = Column(String(7), nullable=True)  # Color secundario
    brand_color_accent = Column(String(7), nullable=True)  # Color de acento
    
    # Personalización avanzada
    custom_css_url = Column(String(500), nullable=True)  # URL a CSS personalizado (opcional)
    
    # 💱 Configuración de Moneda (Dualidad CUP/USD)
    default_currency = Column(Enum(Currency), nullable=False, default=Currency.USD)  # Moneda preferida para mostrar totales
    exchange_rate_cup_per_usd = Column(Numeric(10, 2), nullable=False, default=120.00)  # Tasa de cambio CUP/USD
    exchange_rate_updated_at = Column(DateTime(timezone=True), server_default=func.now())  # Timestamp última actualización de tasa

    # Configuración de citas
    post_booking_message = Column(Text, nullable=True)  # Mensaje adicional post-agendamiento (instrucciones de pago, etc.)
    payment_account_number = Column(String(50), nullable=True)  # Número de cuenta para pagos (Transfermóvil/EnZona)
    
    # Metadatos
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relaciones
    products = relationship("Product", back_populates="business", cascade="all, delete-orphan")
    services = relationship("Service", back_populates="business", cascade="all, delete-orphan")
    schedules = relationship("BusinessSchedule", back_populates="business", cascade="all, delete-orphan")
    business_users = relationship("BusinessUser", back_populates="business", cascade="all, delete-orphan")
    customers = relationship("Customer", back_populates="business", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="business", cascade="all, delete-orphan")
    delivery_zones = relationship("DeliveryZone", back_populates="business", cascade="all, delete-orphan")
    knowledge_documents = relationship("KnowledgeDocument", back_populates="business", cascade="all, delete-orphan")
    appointments = relationship("Appointment", back_populates="business", cascade="all, delete-orphan")
    invitations = relationship("Invitation", back_populates="business", cascade="all, delete-orphan")
    
    # 🆕 NUEVO: Relación con empleados
    employees = relationship("Employee", back_populates="business", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Business(id={self.id}, name='{self.name}', type='{self.business_type}')>"