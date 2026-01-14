"""
Schemas para gestión de assets de negocio (logos, banners, etc.)
Fase 3: Sistema de Imágenes - UI Redesign
"""
from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime


class AssetUploadResponse(BaseModel):
    """Respuesta tras subir un asset exitosamente"""
    success: bool
    message: str
    asset_type: Literal["logo", "logo_small", "banner", "favicon"]
    url: str
    thumbnail_url: Optional[str] = None
    file_size: int  # bytes
    dimensions: Optional[dict] = None  # {"width": 512, "height": 512}


class AssetDeleteResponse(BaseModel):
    """Respuesta tras eliminar un asset"""
    success: bool
    message: str
    asset_type: str


class BusinessBrandingUpdate(BaseModel):
    """Schema para actualizar colores de marca sin subir archivos"""
    brand_color_primary: Optional[str] = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')
    brand_color_secondary: Optional[str] = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')
    brand_color_accent: Optional[str] = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')


class BusinessAssetsResponse(BaseModel):
    """Respuesta con todos los assets de un negocio"""
    business_id: int
    business_name: str
    logo_url: Optional[str] = None
    logo_small_url: Optional[str] = None
    banner_image_url: Optional[str] = None
    favicon_url: Optional[str] = None
    brand_color_primary: Optional[str] = None
    brand_color_secondary: Optional[str] = None
    brand_color_accent: Optional[str] = None
    custom_css_url: Optional[str] = None
    
    class Config:
        from_attributes = True
