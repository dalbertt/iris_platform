from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime
from ..models.business import BusinessStatus, BusinessType


class BusinessBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: Optional[str] = Field(None, min_length=3, max_length=100, pattern=r'^[a-z0-9]+$')
    description: Optional[str] = None
    business_type: BusinessType
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=20)
    address: Optional[str] = None
    telegram_bot_token: str = Field(..., min_length=1)
    telegram_bot_username: Optional[str] = None
    telegram_webhook_url: Optional[str] = None
    welcome_message: Optional[str] = "¡Bienvenido! ¿En qué puedo ayudarte?"
    chatbot_enabled: bool = True
    manychat_enabled: bool = True
    manychat_api_token: Optional[str] = None
    manychat_webhook_secret: Optional[str] = None
    sales_notification_chat_id: Optional[str] = None


class BusinessCreate(BusinessBase):
    pass


class BusinessUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    slug: Optional[str] = Field(None, min_length=3, max_length=100, pattern=r'^[a-z0-9]+$')
    description: Optional[str] = None
    business_type: Optional[BusinessType] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=20)
    address: Optional[str] = None
    telegram_bot_token: Optional[str] = None
    telegram_bot_username: Optional[str] = None
    telegram_webhook_url: Optional[str] = None
    welcome_message: Optional[str] = None
    chatbot_enabled: Optional[bool] = None
    status: Optional[BusinessStatus] = None
    manychat_enabled: Optional[bool] = None
    manychat_api_token: Optional[str] = None
    manychat_webhook_secret: Optional[str] = None
    sales_notification_enabled: Optional[bool] = None
    sales_notification_chat_id: Optional[str] = None
    sales_notification_channel: Optional[str] = None
    auto_order_detection: Optional[bool] = None
    # Branding fields
    logo_url: Optional[str] = Field(None, max_length=500)
    logo_small_url: Optional[str] = Field(None, max_length=500)
    banner_image_url: Optional[str] = Field(None, max_length=500)
    favicon_url: Optional[str] = Field(None, max_length=500)
    brand_color_primary: Optional[str] = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')
    brand_color_secondary: Optional[str] = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')
    brand_color_accent: Optional[str] = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')
    custom_css_url: Optional[str] = Field(None, max_length=500)


class BusinessInDB(BaseModel):
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    business_type: BusinessType
    status: BusinessStatus
    email: Optional[str] = None  # Cambiado a Optional porque el modelo DB permite NULL
    phone: Optional[str] = None
    address: Optional[str] = None
    telegram_bot_token: Optional[str] = None
    telegram_bot_username: Optional[str] = None
    telegram_webhook_url: Optional[str] = None
    welcome_message: Optional[str] = None
    chatbot_enabled: bool = True
    manychat_enabled: bool = True
    manychat_api_token: Optional[str] = None
    manychat_webhook_secret: Optional[str] = None
    sales_notification_enabled: Optional[bool] = None
    sales_notification_chat_id: Optional[str] = None
    sales_notification_channel: Optional[str] = None
    auto_order_detection: Optional[bool] = None
    # Branding fields
    logo_url: Optional[str] = None
    logo_small_url: Optional[str] = None
    banner_image_url: Optional[str] = None
    favicon_url: Optional[str] = None
    brand_color_primary: Optional[str] = None
    brand_color_secondary: Optional[str] = None
    brand_color_accent: Optional[str] = None
    custom_css_url: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class BusinessResponse(BusinessInDB):
    pass