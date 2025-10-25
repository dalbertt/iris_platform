from typing import Optional
from fastapi import APIRouter, Request, HTTPException, Depends, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_database
from app.models import Business, Product, User
from app.api.dependencies.auth import get_current_user_webapp, BusinessAccessDep
import os
import logging

router = APIRouter()

# Configurar logging
logger = logging.getLogger(__name__)

# Obtener la ruta del directorio static de forma más robusta
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(os.path.dirname(CURRENT_DIR))
STATIC_DIR = os.path.join(APP_DIR, "static")
TEMPLATES_DIR = os.path.join(APP_DIR, "templates")

templates = Jinja2Templates(directory=TEMPLATES_DIR)


def check_auth_or_redirect(request: Request, user: User = None) -> RedirectResponse | None:
    """
    Helper para verificar autenticación y redirigir si es necesario
    """
    if user is None:
        # Usuario no autenticado, redirigir a login con next parameter
        current_url = str(request.url)
        login_url = f"/api/v1/auth/login?next={current_url}"
        return RedirectResponse(url=login_url, status_code=302)
    return None


@router.get("/webapp/dashboard", response_class=HTMLResponse)
async def get_dashboard(
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_webapp),
    db: Session = Depends(get_database)
):
    """
    Dashboard principal que muestra los negocios disponibles para el usuario
    """
    # Verificar autenticación y redirigir si es necesario
    if current_user is None:
        current_url = str(request.url)
        login_url = f"/api/v1/auth/login?next={current_url}"
        return RedirectResponse(url=login_url, status_code=302)
    
    logger.info(f"Usuario {current_user.email} accediendo al dashboard principal")
    
    try:
        # Obtener todos los negocios donde el usuario tiene acceso
        from app.models.user_business_role import UserBusinessRole
        from app.models.service import Service
        from app.models.appointment import Appointment
        
        user_businesses = db.query(UserBusinessRole).filter(
            UserBusinessRole.user_id == current_user.id
        ).all()
        
        businesses_data = []
        for ubr in user_businesses:
            business = db.query(Business).filter(Business.id == ubr.business_id).first()
            if business:
                # Obtener estadísticas adicionales
                product_count = db.query(Product).filter(Product.business_id == business.id).count()
                service_count = db.query(Service).filter(Service.business_id == business.id).count()
                appointment_count = db.query(Appointment).filter(Appointment.business_id == business.id).count()
                
                businesses_data.append({
                    'business': business,
                    'role': ubr.role,
                    'product_count': product_count,
                    'service_count': service_count,
                    'appointment_count': appointment_count
                })
        
        return templates.TemplateResponse("webapp/business_selector.html", {
            "request": request,
            "user": current_user,
            "businesses": businesses_data,
            "total_businesses": len(businesses_data)
        })
        
    except Exception as e:
        logger.error(f"Error en dashboard: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp", response_class=HTMLResponse)
async def get_webapp_redirect(
    request: Request,
    business_id: Optional[int] = Query(None, description="ID del negocio opcional"),
    current_user: Optional[User] = Depends(get_current_user_webapp),
    db: Session = Depends(get_database)
):
    """
    Maneja el acceso a /webapp - redirige al dashboard o a la página específica del negocio
    """
    # Si no hay usuario autenticado, redirigir al login
    if current_user is None:
        current_url = str(request.url)
        login_url = f"/api/v1/auth/login?next={current_url}"
        return RedirectResponse(url=login_url, status_code=302)
    
    # Si no hay business_id, redirigir al selector de negocios
    if business_id is None:
        return RedirectResponse(url="/api/v1/webapp/dashboard", status_code=302)
    
    # Si hay business_id, verificar acceso y mostrar la página administrativa
    from app.services.user_business_service import UserBusinessService
    user_business_service = UserBusinessService()
    
    has_access = user_business_service.user_has_role_in_business(
        db, current_user.id, business_id
    )
    
    if not has_access:
        # Si no tiene acceso, redirigir al selector de negocios
        return RedirectResponse(url="/api/v1/webapp/dashboard", status_code=302)
    
    logger.info(f"Usuario {current_user.email} accediendo a la webapp administrativa del negocio ID: {business_id}")
    try:
        # Obtener información del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            business = type('Business', (), {
                'name': 'Lab406',
                'description': 'Plataforma de administración para negocios de servicios',
                'id': business_id
            })()
        
        return templates.TemplateResponse("webapp/index.html", {
            "request": request,
            "business": business,
            "business_id": business_id,
            "user": current_user
        })
    except Exception as e:
        logger.error(f"Error en webapp administrativa: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")

@router.get("/products", response_class=HTMLResponse)
async def get_products(
    request: Request,
    auth_data: tuple[User, int] = Depends(BusinessAccessDep.employee_access()),
    db: Session = Depends(get_database)
):
    """
    Sirve la página de catalogo completo de productos
    """
    user, business_id = auth_data
    logger.info(f"Usuario {user.email} accediendo al catálogo del negocio ID: {business_id}")
    try:
        # Obtener información del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            business = type('Business', (), {
                'name': 'Mi Tienda',
                'description': 'Catálogo de productos',
                'id': business_id
            })()
        
        # Obtener todos los productos activos
        products = db.query(Product).filter(
            Product.business_id == business_id,
            Product.status == "active"
        ).all()

        # Obtener todos los tags únicos para los filtros
        all_tags = set()
        for product in products:
            if product.tags:
                all_tags.update(product.tags)
        
        return templates.TemplateResponse("products/index.html", {
            "request": request,
            "business": business,
            "products": products,
            "all_tags": sorted(list(all_tags)),
            "business_id": business_id,
            "user": user  # Agregar contexto de usuario
        })
    except Exception as e:
        logger.error(f"Error en products: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")

@router.get("/webapp/health")
async def webapp_health():
    """
    Endpoint de salud para la webapp
    """
    return {"status": "ok", "app": "Lab406 Business Manager"}

@router.get("/welcome", response_class=HTMLResponse)
async def get_welcome_page(request: Request):
    """
    Página de bienvenida pública de Lab406 (sin autenticación requerida)
    Se usa como página de destino después del logout
    """
    logger.info("Acceso a página de bienvenida pública")
    
    # Crear un business mock para Lab406
    lab406_business = type('Business', (), {
        'name': 'Lab406',
        'description': 'Plataforma de administración para negocios de servicios',
        'id': None
    })()
    
    return templates.TemplateResponse("webapp/index.html", {
        "request": request,
        "business": lab406_business,
        "business_id": None,
        "user": None  # Sin usuario autenticado
    })

@router.get("/webapp/services", response_class=HTMLResponse)
async def get_services_webapp(
    request: Request,
    auth_data: tuple[User, int] = Depends(BusinessAccessDep.admin_access_with_redirect()),
    db: Session = Depends(get_database)
):
    """
    Sirve la página de gestión de servicios (requiere acceso ADMIN)
    """
    user, business_id = auth_data
    logger.info(f"Usuario {user.email} accediendo a gestión de servicios del negocio ID: {business_id}")
    try:
        # Obtener información del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            # Si no encuentra el negocio, usar datos de ejemplo
            business = type('Business', (), {
                'name': 'Mi Negocio',
                'description': 'Gestión de servicios',
                'id': business_id
            })()
        
        return templates.TemplateResponse("services/manage.html", {
            "request": request,
            "business": business,
            "business_id": business_id,
            "user": user  # Agregar contexto de usuario
        })
        
    except Exception as e:
        logger.error(f"Error sirviendo webapp de servicios: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")