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
    current_user: User = Depends(get_current_user_webapp),
    db: Session = Depends(get_database)
):
    """
    Dashboard principal que muestra los negocios disponibles para el usuario
    """
    logger.info(f"Usuario {current_user.email} accediendo al dashboard principal")
    
    try:
        # Obtener todos los negocios donde el usuario tiene acceso
        from app.models.user_business_role import UserBusinessRole
        
        user_businesses = db.query(UserBusinessRole).filter(
            UserBusinessRole.user_id == current_user.id
        ).all()
        
        businesses_data = []
        for ubr in user_businesses:
            business = db.query(Business).filter(Business.id == ubr.business_id).first()
            if business:
                businesses_data.append({
                    'business': business,
                    'role': ubr.role,
                    'product_count': db.query(Product).filter(Product.business_id == business.id).count()
                })
        
        return templates.TemplateResponse("webapp/dashboard.html", {
            "request": request,
            "user": current_user,
            "businesses": businesses_data,
            "total_businesses": len(businesses_data)
        })
        
    except Exception as e:
        logger.error(f"Error en dashboard: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp", response_class=HTMLResponse)
async def get_webapp(
    request: Request,
    auth_data: tuple[User, int] = Depends(BusinessAccessDep.employee_access()),
    db: Session = Depends(get_database)
):
    """
    Sirve la pagina principal de bienvenida con productos destacados
    """
    user, business_id = auth_data
    logger.info(f"Usuario {user.email} accediendo a la webapp del negocio ID: {business_id}")
    try:
        # Obtener información del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            # Si no encuentra el negocio, usar datos de ejemplo
            business = type('Business', (), {
                'name': 'Mi Tienda',
                'description': 'Bienvenido a nuestra tienda',
                'id': business_id
            })()
        
        # Obtener productos destacados (máximo 6 para la página principal)
        featured_products = db.query(Product).filter(
            Product.business_id == business_id,
            Product.is_featured == True
        ).limit(6).all()

        # Si no hay productos destacados, tomar los primeros 6 productos activos
        if not featured_products:
            featured_products = db.query(Product).filter(
                Product.business_id == business_id,
                Product.status == "active"
            ).limit(6).all()
        
        return templates.TemplateResponse("webapp/index.html", {
            "request": request,
            "business": business,
            "featured_products": featured_products,
            "business_id": business_id,
            "user": user  # Agregar contexto de usuario
        })
    except Exception as e:
        logger.error(f"Error en webapp: {e}")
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


# @router.get("/webapp/{filename}", response_class=HTMLResponse)
# async def get_webapp_file(filename: str):
    """
    Sirve archivos específicos de la Telegram Web App
    """
    logger.info(f"Solicitando archivo webapp: {filename}")
    # Validar que el archivo tenga una extensión permitida
    allowed_extensions = ['.html', '.css', '.js']
    file_ext = os.path.splitext(filename)[1].lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(status_code=404, detail="Archivo no encontrado")
    
    webapp_path = os.path.join(STATIC_DIR, "webapp", filename)
    
    try:
        with open(webapp_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Determinar el content type basado en la extensión
        content_type = "text/html"
        if file_ext == ".css":
            content_type = "text/css"
        elif file_ext == ".js":
            content_type = "application/javascript"
        
        return HTMLResponse(content=content, media_type=content_type)
        
    except FileNotFoundError:
        logger.info(f"Archivo no encontrado: {webapp_path}")
        raise HTTPException(status_code=404, detail="Archivo no encontrado")
    except Exception as e:
        logger.error(f"Error leyendo archivo {filename}: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")

@router.get("/webapp/health")
async def webapp_health():
    """
    Endpoint de salud para la webapp
    """
    return {"status": "ok", "app": "Business Manager TWA"}

@router.get("/webapp/services", response_class=HTMLResponse)
async def get_services_webapp(
    request: Request,
    auth_data: tuple[User, int] = Depends(BusinessAccessDep.admin_access()),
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