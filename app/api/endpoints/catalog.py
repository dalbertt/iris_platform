"""
Public Catalog Endpoints - Catálogo público visual por negocio

Responsabilidades:
- Renderizar catálogo público de productos/servicios sin autenticación
- Página pública accesible en /{slug}
- Soporte para tipos SERVICE, PRODUCTS, y MIXED
"""

from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload
import logging
import os

from app.database import get_database
from app.models import Business
from app.models.business import BusinessType, BusinessStatus
from app.models.product import Product, ProductStatus
from app.models.service import Service, ServiceStatus

_logger = logging.getLogger(__name__)

router = APIRouter()

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(os.path.dirname(CURRENT_DIR))
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")

templates = Jinja2Templates(directory=TEMPLATES_DIR)

# Slugs reservados del sistema que no deben enrutar al catálogo público
RESERVED_SLUGS = {
    "webapp", "api", "static", "chat", "uploads", "health", "docs",
    "favicon.ico", "robots.txt", "sitemap.xml", "openapi.json",
}


@router.get("/{slug}/manifest.json", response_class=JSONResponse, include_in_schema=False)
async def catalog_manifest(
    slug: str,
    db: Session = Depends(get_database)
):
    """PWA manifest dinámico para el catálogo público de un negocio."""
    if slug.lower() in RESERVED_SLUGS:
        raise HTTPException(status_code=404, detail="Not found")

    business = db.query(Business).filter(
        Business.slug == slug,
        Business.status == BusinessStatus.ACTIVE
    ).first()

    if not business:
        raise HTTPException(status_code=404, detail="Not found")

    icon_url = business.logo_url or "/static/img/Lab406_icono_192.png"

    # Derivar URLs de variantes desde el logo_url (naming convention: logo_main_{id}.png)
    base = f"/uploads/business_{business.id}"
    logo_filename = icon_url.rsplit("/", 1)[-1] if "/" in icon_url else icon_url
    # Formato generado: logo_main_{unique_id}.png → variantes: logo_pwa192_{id}.png, logo_pwa512_{id}.png
    unique_id = logo_filename.replace("logo_main_", "").replace(".png", "") if logo_filename.startswith("logo_main_") else None

    if unique_id:
        icon_192 = f"{base}/logo_pwa192_{unique_id}.png"
        icon_512 = f"{base}/logo_pwa512_{unique_id}.png"
    else:
        icon_192 = icon_url
        icon_512 = icon_url

    manifest = {
        "name": business.name,
        "short_name": business.name[:12],
        "description": business.description or f"Catálogo de {business.name}",
        "start_url": f"/{business.slug}",
        "scope": f"/{business.slug}",
        "display": "standalone",
        "orientation": "portrait-primary",
        "background_color": "#ffffff",
        "theme_color": "#25D366",
        "lang": "es",
        "icons": [
            {"src": icon_192, "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": icon_512, "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": icon_512, "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
        "categories": ["shopping", "business"]
    }

    return JSONResponse(
        content=manifest,
        headers={"Cache-Control": "public, max-age=3600"}
    )


@router.get("/{slug}", response_class=HTMLResponse)
async def public_catalog(
    slug: str,
    request: Request,
    db: Session = Depends(get_database)
):
    """
    Catálogo público visual para un negocio.
    URL: /{slug}  (ej: /salon-odalis, /tienda-rosa)

    Muestra productos y/o servicios según el tipo de negocio,
    con chat flotante integrado que reutiliza el pipeline RAG existente.
    No requiere autenticación.
    """
    # Evitar colisión con rutas del sistema
    if slug.lower() in RESERVED_SLUGS:
        raise HTTPException(status_code=404, detail="Not found")

    try:
        business = db.query(Business).filter(
            Business.slug == slug,
            Business.status == BusinessStatus.ACTIVE
        ).first()

        if not business:
            _logger.warning(f"[Catalog] Negocio no encontrado o inactivo: {slug}")
            return templates.TemplateResponse(
                "error.html",
                {
                    "request": request,
                    "error_title": "Negocio no encontrado",
                    "error_message": f"El negocio '{slug}' no existe o no está disponible.",
                },
                status_code=404,
            )

        btype = business.business_type

        # ── Productos ──────────────────────────────────────────────────
        products = []
        product_categories = []
        if btype in (BusinessType.PRODUCTS, BusinessType.MIXED):
            products = (
                db.query(Product)
                .options(joinedload(Product.category))
                .filter(
                    Product.business_id == business.id,
                    Product.status == ProductStatus.ACTIVE,
                )
                .order_by(Product.is_featured.desc(), Product.name)
                .all()
            )
            # Categorías únicas, orden de aparición
            seen: set = set()
            for p in products:
                cat = p.category.name if p.category else None
                if cat and cat not in seen:
                    product_categories.append(cat)
                    seen.add(cat)

        # ── Servicios ──────────────────────────────────────────────────
        services = []
        service_categories = []
        if btype in (BusinessType.SERVICE, BusinessType.MIXED):
            services = (
                db.query(Service)
                .filter(
                    Service.business_id == business.id,
                    Service.status == ServiceStatus.ACTIVE,
                )
                .order_by(Service.is_featured.desc(), Service.name)
                .all()
            )
            seen = set()
            for s in services:
                cat = s.category_name
                if cat and cat not in seen:
                    service_categories.append(cat)
                    seen.add(cat)

        # OG image: cover (banner) del negocio, fallback a imagen por defecto de la plataforma
        # El logo se omite como fallback porque no tiene las proporciones correctas (1200x630)
        og_image_url = business.banner_image_url
        if og_image_url and not og_image_url.startswith("http"):
            og_image_url = str(request.base_url).rstrip("/") + og_image_url
        if not og_image_url:
            og_image_url = str(request.base_url).rstrip("/") + "/static/img/og-default-cover.png"

        context = {
            "request": request,
            "business": business,
            "business_id": business.id,
            "business_name": business.name,
            "business_slug": business.slug,
            "business_description": business.description or "",
            "business_type": btype.value,
            "products": products,
            "services": services,
            "product_categories": sorted(product_categories),
            "service_categories": sorted(service_categories),
            "chatbot_enabled": business.chatbot_enabled,
            "og_image_url": og_image_url,
        }

        _logger.info(
            f"[Catalog] '{business.name}' "
            f"(tipo={btype.value}, {len(products)} productos, {len(services)} servicios)"
        )
        return templates.TemplateResponse("catalog/catalog.html", context)

    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"[Catalog] Error en catálogo '{slug}': {e}", exc_info=True)
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error_title": "Error al cargar el catálogo",
                "error_message": "Ocurrió un error. Por favor intenta más tarde.",
            },
            status_code=500,
        )
