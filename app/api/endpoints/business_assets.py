"""
Endpoints para gestión de assets de negocio (logos, banners, etc.)
Fase 3: Sistema de Imágenes - UI Redesign

Endpoints:
- POST /businesses/{business_id}/assets/logo - Subir logo principal
- POST /businesses/{business_id}/assets/logo-small - Subir logo pequeño
- POST /businesses/{business_id}/assets/banner - Subir banner
- POST /businesses/{business_id}/assets/favicon - Subir favicon
- DELETE /businesses/{business_id}/assets/{asset_type} - Eliminar asset
- GET /businesses/{business_id}/assets - Obtener todos los assets
- PATCH /businesses/{business_id}/branding - Actualizar colores de marca
"""
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from sqlalchemy.orm import Session
from typing import Literal
import logging

from app.database import get_database
from app.models.business import Business
from app.schemas.business_assets import (
    AssetUploadResponse,
    AssetDeleteResponse,
    BusinessBrandingUpdate,
    BusinessAssetsResponse
)
from app.services.asset_storage_service import AssetStorageService

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/businesses", tags=["Business Assets"])


def _get_business_or_404(db: Session, business_id: int) -> Business:
    """Helper para obtener negocio o lanzar 404"""
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Negocio con ID {business_id} no encontrado"
        )
    return business


@router.post(
    "/{business_id}/assets/logo",
    response_model=AssetUploadResponse,
    status_code=status.HTTP_201_CREATED
)
async def upload_logo(
    business_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_database)
):
    """
    Subir logo principal del negocio (512x512px recomendado)
    
    - **file**: Archivo de imagen (JPG, PNG, WebP, GIF)
    - Tamaño máximo: 5MB
    - Se redimensiona automáticamente si es muy grande
    - Se genera thumbnail de 128x128px
    """
    business = _get_business_or_404(db, business_id)
    
    # Eliminar logo anterior si existe
    if business.logo_url:
        try:
            AssetStorageService.delete_asset(business_id, business.logo_url)
        except Exception as e:
            _logger.warning(f"No se pudo eliminar logo anterior: {str(e)}")
    
    # Guardar nuevo logo
    result = await AssetStorageService.save_asset(business_id, file, "logo")
    
    # Actualizar base de datos
    business.logo_url = result["url"]
    db.commit()
    
    return AssetUploadResponse(
        success=True,
        message="Logo subido exitosamente",
        asset_type="logo",
        url=result["url"],
        thumbnail_url=result["thumbnail_url"],
        file_size=result["file_size"],
        dimensions=result["dimensions"]
    )


@router.post(
    "/{business_id}/assets/logo-small",
    response_model=AssetUploadResponse,
    status_code=status.HTTP_201_CREATED
)
async def upload_logo_small(
    business_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_database)
):
    """
    Subir logo pequeño del negocio (64x64px recomendado)
    Para uso en favicon y espacios reducidos
    """
    business = _get_business_or_404(db, business_id)
    
    if business.logo_small_url:
        try:
            AssetStorageService.delete_asset(business_id, business.logo_small_url)
        except Exception as e:
            _logger.warning(f"No se pudo eliminar logo pequeño anterior: {str(e)}")
    
    result = await AssetStorageService.save_asset(business_id, file, "logo_small")
    
    business.logo_small_url = result["url"]
    db.commit()
    
    return AssetUploadResponse(
        success=True,
        message="Logo pequeño subido exitosamente",
        asset_type="logo_small",
        url=result["url"],
        thumbnail_url=result["thumbnail_url"],
        file_size=result["file_size"],
        dimensions=result["dimensions"]
    )


@router.post(
    "/{business_id}/assets/banner",
    response_model=AssetUploadResponse,
    status_code=status.HTTP_201_CREATED
)
async def upload_banner(
    business_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_database)
):
    """
    Subir banner del negocio (1920x400px recomendado)
    Para headers de páginas principales
    """
    business = _get_business_or_404(db, business_id)
    
    if business.banner_image_url:
        try:
            AssetStorageService.delete_asset(business_id, business.banner_image_url)
        except Exception as e:
            _logger.warning(f"No se pudo eliminar banner anterior: {str(e)}")
    
    result = await AssetStorageService.save_asset(business_id, file, "banner")
    
    business.banner_image_url = result["url"]
    db.commit()
    
    return AssetUploadResponse(
        success=True,
        message="Banner subido exitosamente",
        asset_type="banner",
        url=result["url"],
        thumbnail_url=result["thumbnail_url"],
        file_size=result["file_size"],
        dimensions=result["dimensions"]
    )


@router.post(
    "/{business_id}/assets/favicon",
    response_model=AssetUploadResponse,
    status_code=status.HTTP_201_CREATED
)
async def upload_favicon(
    business_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_database)
):
    """
    Subir favicon del negocio (32x32px recomendado)
    Para icono en pestaña del navegador
    """
    business = _get_business_or_404(db, business_id)
    
    if business.favicon_url:
        try:
            AssetStorageService.delete_asset(business_id, business.favicon_url)
        except Exception as e:
            _logger.warning(f"No se pudo eliminar favicon anterior: {str(e)}")
    
    result = await AssetStorageService.save_asset(business_id, file, "favicon")
    
    business.favicon_url = result["url"]
    db.commit()
    
    return AssetUploadResponse(
        success=True,
        message="Favicon subido exitosamente",
        asset_type="favicon",
        url=result["url"],
        thumbnail_url=result["thumbnail_url"],
        file_size=result["file_size"],
        dimensions=result["dimensions"]
    )


@router.delete(
    "/{business_id}/assets/{asset_type}",
    response_model=AssetDeleteResponse
)
async def delete_asset(
    business_id: int,
    asset_type: Literal["logo", "logo_small", "banner", "favicon"],
    db: Session = Depends(get_database)
):
    """
    Eliminar un asset del negocio
    
    - **asset_type**: Tipo de asset a eliminar (logo, logo_small, banner, favicon)
    """
    business = _get_business_or_404(db, business_id)
    
    # Mapear tipo de asset a campo del modelo
    field_map = {
        "logo": "logo_url",
        "logo_small": "logo_small_url",
        "banner": "banner_image_url",
        "favicon": "favicon_url"
    }
    
    field_name = field_map[asset_type]
    asset_url = getattr(business, field_name)
    
    if not asset_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El negocio no tiene {asset_type} configurado"
        )
    
    # Eliminar archivo
    AssetStorageService.delete_asset(business_id, asset_url)
    
    # Actualizar base de datos
    setattr(business, field_name, None)
    db.commit()
    
    return AssetDeleteResponse(
        success=True,
        message=f"{asset_type} eliminado exitosamente",
        asset_type=asset_type
    )


@router.get(
    "/{business_id}/assets",
    response_model=BusinessAssetsResponse
)
async def get_business_assets(
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Obtener todos los assets y configuración de branding de un negocio
    """
    business = _get_business_or_404(db, business_id)
    
    return BusinessAssetsResponse(
        business_id=business.id,
        business_name=business.name,
        logo_url=business.logo_url,
        logo_small_url=business.logo_small_url,
        banner_image_url=business.banner_image_url,
        favicon_url=business.favicon_url,
        brand_color_primary=business.brand_color_primary,
        brand_color_secondary=business.brand_color_secondary,
        brand_color_accent=business.brand_color_accent,
        custom_css_url=business.custom_css_url
    )


@router.patch(
    "/{business_id}/branding",
    response_model=BusinessAssetsResponse
)
async def update_branding_colors(
    business_id: int,
    branding: BusinessBrandingUpdate,
    db: Session = Depends(get_database)
):
    """
    Actualizar colores de marca del negocio sin subir archivos
    
    - **brand_color_primary**: Color principal (formato #RRGGBB)
    - **brand_color_secondary**: Color secundario (formato #RRGGBB)
    - **brand_color_accent**: Color de acento (formato #RRGGBB)
    """
    business = _get_business_or_404(db, business_id)
    
    # Actualizar solo los campos proporcionados
    if branding.brand_color_primary is not None:
        business.brand_color_primary = branding.brand_color_primary
    if branding.brand_color_secondary is not None:
        business.brand_color_secondary = branding.brand_color_secondary
    if branding.brand_color_accent is not None:
        business.brand_color_accent = branding.brand_color_accent
    
    db.commit()
    db.refresh(business)
    
    return BusinessAssetsResponse(
        business_id=business.id,
        business_name=business.name,
        logo_url=business.logo_url,
        logo_small_url=business.logo_small_url,
        banner_image_url=business.banner_image_url,
        favicon_url=business.favicon_url,
        brand_color_primary=business.brand_color_primary,
        brand_color_secondary=business.brand_color_secondary,
        brand_color_accent=business.brand_color_accent,
        custom_css_url=business.custom_css_url
    )
