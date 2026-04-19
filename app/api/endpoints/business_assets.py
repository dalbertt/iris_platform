"""
Endpoints para gestión de assets de negocio (logos, banners, etc.)
Fase 3: Sistema de Imágenes - UI Redesign

Endpoints:
- POST /businesses/{business_id}/assets/logo - Subir logo (genera variantes automáticamente)
- POST /businesses/{business_id}/assets/cover - Subir imagen de portada (≥1200x630)
- DELETE /businesses/{business_id}/assets/{asset_type} - Eliminar asset (logo, cover)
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
    Subir logo del negocio (cuadrado, ≤10MB).

    Genera automáticamente todas las variantes: favicon, PWA icons (192, 512),
    Apple touch icon (180), logo pequeño (128) y favicon .ico multi-resolución.
    """
    business = _get_business_or_404(db, business_id)

    # Eliminar variantes del logo anterior si existen
    if business.logo_url:
        try:
            AssetStorageService.delete_logo_variants(business_id, business.logo_url)
        except Exception as e:
            _logger.warning(f"No se pudieron eliminar variantes de logo anterior: {str(e)}")

    # Generar logo y todas sus variantes
    urls = await AssetStorageService.generate_logo_with_variants(business_id, file)

    # Actualizar campos derivados en la base de datos
    business.logo_url = urls["logo"]
    business.logo_small_url = urls["small"]
    business.favicon_url = urls["favicon"]
    db.commit()

    return AssetUploadResponse(
        success=True,
        message="Logo subido exitosamente. Variantes generadas automáticamente.",
        asset_type="logo",
        url=urls["logo"],
        thumbnail_url=urls["small"],
        file_size=0,
        dimensions={"width": 512, "height": 512}
    )


@router.post(
    "/{business_id}/assets/cover",
    response_model=AssetUploadResponse,
    status_code=status.HTTP_201_CREATED
)
async def upload_cover(
    business_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_database)
):
    """
    Subir imagen de portada del negocio (mínimo 1200x630px, horizontal).

    Se usa como header del catálogo público y como og:image en redes sociales / WhatsApp.
    """
    business = _get_business_or_404(db, business_id)

    # Eliminar portada anterior si existe
    if business.banner_image_url:
        try:
            AssetStorageService.delete_asset(business_id, business.banner_image_url)
        except Exception as e:
            _logger.warning(f"No se pudo eliminar portada anterior: {str(e)}")

    result = await AssetStorageService.save_cover(business_id, file)

    business.banner_image_url = result["url"]
    db.commit()

    return AssetUploadResponse(
        success=True,
        message="Imagen de portada subida exitosamente",
        asset_type="cover",
        url=result["url"],
        thumbnail_url=None,
        file_size=result["file_size"],
        dimensions=result["dimensions"]
    )


@router.delete(
    "/{business_id}/assets/{asset_type}",
    response_model=AssetDeleteResponse
)
async def delete_asset(
    business_id: int,
    asset_type: Literal["logo", "cover"],
    db: Session = Depends(get_database)
):
    """
    Eliminar un asset del negocio.

    - **logo**: Elimina el logo y todas sus variantes generadas automáticamente.
    - **cover**: Elimina la imagen de portada.
    """
    business = _get_business_or_404(db, business_id)

    if asset_type == "logo":
        asset_url = business.logo_url
        if not asset_url:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El negocio no tiene logo configurado"
            )
        AssetStorageService.delete_logo_variants(business_id, asset_url)
        business.logo_url = None
        business.logo_small_url = None
        business.favicon_url = None

    elif asset_type == "cover":
        asset_url = business.banner_image_url
        if not asset_url:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El negocio no tiene imagen de portada configurada"
            )
        AssetStorageService.delete_asset(business_id, asset_url)
        business.banner_image_url = None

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
