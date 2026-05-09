from typing import Optional
from fastapi import APIRouter, Request, HTTPException, Depends, Query, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_database
from app.models import Business, Product
from app.models.business_user import BusinessUser, BusinessRole
from app.models.employee import Employee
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


def check_auth_or_redirect(request: Request, user: BusinessUser = None) -> RedirectResponse | None:
    """
    Helper para verificar autenticación y redirigir si es necesario
    """
    if user is None:
        # Usuario no autenticado, redirigir a login con next parameter
        current_path = request.url.path
        login_url = f"/api/v1/auth/login?next={current_path}"
        return RedirectResponse(url=login_url, status_code=302)
    return None


@router.get("/webapp/styleguide", response_class=HTMLResponse)
async def get_styleguide(request: Request):
    """
    Página de documentación del Design System Lab406
    Muestra todos los componentes visuales disponibles
    """
    return templates.TemplateResponse("styleguide.html", {
        "request": request
    })


@router.get("/webapp/dashboard", response_class=HTMLResponse)
async def get_dashboard(
    request: Request,
    current_user: Optional[BusinessUser] = Depends(get_current_user_webapp),
    db: Session = Depends(get_database)
):
    """
    Dashboard principal que muestra los negocios disponibles para el usuario.
    - Platform admins: Ven todos los negocios
    - Usuarios regulares: Solo ven su negocio asignado
    """
    # Verificar autenticación y redirigir si es necesario
    if current_user is None:
        current_path = request.url.path
        login_url = f"/api/v1/auth/login?next={current_path}"
        return RedirectResponse(url=login_url, status_code=302)
    
    logger.info(f"Usuario {current_user.email} accediendo al dashboard principal")
    
    try:
        # Importar modelos necesarios
        from app.models.service import Service
        from app.models.appointment import Appointment
        
        businesses_data = []
        
        # Verificar si es platform admin (puede ver todos los negocios)
        if current_user.is_platform_admin():
            logger.info(f"Platform admin {current_user.email} accediendo a todos los negocios")
            
            # Obtener todos los negocios para platform admins
            all_businesses = db.query(Business).filter(Business.status == 'ACTIVE').all()
            
            for business in all_businesses:
                # Obtener estadísticas adicionales
                product_count = db.query(Product).filter(Product.business_id == business.id).count()
                employee_count = db.query(Employee).filter(Employee.business_id == business.id).count()
                service_count = db.query(Service).filter(Service.business_id == business.id).count()
                appointment_count = db.query(Appointment).filter(Appointment.business_id == business.id).count()
                
                businesses_data.append({
                    'business': business,
                    'role': 'PLATFORM_ADMIN',  # Rol especial para platform admins
                    'product_count': product_count,
                    'service_count': service_count,
                    'appointment_count': appointment_count,
                    'employee_count': employee_count
                })
        else:
            # Usuario regular: solo su negocio asignado
            logger.info(f"Usuario regular {current_user.email} accediendo a su negocio {current_user.business_id}")
            
            business = db.query(Business).filter(Business.id == current_user.business_id).first()
            if business:
                # Obtener estadísticas adicionales
                product_count = db.query(Product).filter(Product.business_id == business.id).count()
                employee_count = db.query(Employee).filter(Employee.business_id == business.id).count()
                service_count = db.query(Service).filter(Service.business_id == business.id).count()
                appointment_count = db.query(Appointment).filter(Appointment.business_id == business.id).count()
                
                businesses_data.append({
                    'business': business,
                    'role': current_user.role.value,  # Su rol específico en el negocio
                    'product_count': product_count,
                    'employee_count': employee_count,
                    'service_count': service_count,
                    'appointment_count': appointment_count
                })
            else:
                logger.warning(f"Negocio {current_user.business_id} no encontrado para usuario {current_user.email}")
        
        return templates.TemplateResponse("webapp/business_selector.html", {
            "request": request,
            "user": current_user,
            "businesses": businesses_data,
            "total_businesses": len(businesses_data),
            "is_platform_admin": current_user.is_platform_admin()
        })
        
    except Exception as e:
        logger.error(f"Error en dashboard: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp", response_class=HTMLResponse)
async def get_webapp_redirect(
    request: Request,
    business_id: Optional[int] = Query(None, description="ID del negocio opcional"),
    current_user: Optional[BusinessUser] = Depends(get_current_user_webapp),
    db: Session = Depends(get_database)
):
    """
    Maneja el acceso a /webapp - redirige al dashboard o a la página específica del negocio
    """
    # Si no hay usuario autenticado, redirigir al login
    if current_user is None:
        current_path = request.url.path
        login_url = f"/api/v1/auth/login?next={current_path}"
        return RedirectResponse(url=login_url, status_code=302)
    
    # Si no hay business_id, redirigir al selector de negocios
    if business_id is None:
        return RedirectResponse(url="/webapp/dashboard", status_code=302)
    
    # Verificar acceso al negocio usando la arquitectura simplificada
    # Platform users tienen acceso automático, otros solo a su negocio asignado
    if not current_user.is_platform_admin():
        # Usuario regular: solo puede acceder a SU negocio
        if current_user.business_id != business_id:
            # Si no tiene acceso, redirigir al selector de negocios
            return RedirectResponse(url="/webapp/dashboard", status_code=302)
    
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
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access_with_redirect()),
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
        
        return templates.TemplateResponse("services/dashboard.html", {
            "request": request,
            "business": business,
            "business_id": business_id,
            "user": user  # Agregar contexto de usuario
        })
        
    except Exception as e:
        logger.error(f"Error sirviendo webapp de servicios: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp/products", response_class=HTMLResponse)
async def get_products_webapp(
    request: Request,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access_with_redirect()),
    db: Session = Depends(get_database)
):
    """
    Sirve la página de gestión de productos (requiere acceso ADMIN)
    """
    user, business_id = auth_data
    logger.info(f"Usuario {user.email} accediendo a gestión de productos del negocio ID: {business_id}")
    try:
        # Obtener información del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            # Si no encuentra el negocio, usar datos de ejemplo
            business = type('Business', (), {
                'name': 'Mi Negocio',
                'description': 'Gestión de productos',
                'id': business_id
            })()
        
        return templates.TemplateResponse("products/dashboard.html", {
            "request": request,
            "business": business,
            "business_id": business_id,
            "user": user
        })
        
    except Exception as e:
        logger.error(f"Error sirviendo webapp de productos: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp/inventory/movements", response_class=HTMLResponse)
async def get_inventory_movements(
    request: Request,
    product_id: Optional[int] = None,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access_with_redirect()),
    db: Session = Depends(get_database),
):
    """
    Sirve la página de movimientos de inventario (requiere acceso ADMIN).
    """
    user, business_id = auth_data
    logger.info(f"Usuario {user.email} accediendo a movimientos de inventario del negocio ID: {business_id}")

    try:
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            business = type('Business', (), {
                'name': 'Mi Negocio',
                'description': 'Movimientos de inventario',
                'id': business_id
            })()

        initial_product_id = None
        initial_product_name = None

        if product_id is not None:
            product = (
                db.query(Product)
                .filter(Product.id == product_id, Product.business_id == business_id)
                .first()
            )
            if product:
                initial_product_id = product.id
                initial_product_name = product.name

        return templates.TemplateResponse("inventory/movements.html", {
            "request": request,
            "business": business,
            "business_id": business_id,
            "user": user,
            "initial_product_id": initial_product_id,
            "initial_product_name": initial_product_name,
        })

    except Exception as e:
        logger.error(f"Error sirviendo webapp de inventario: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp/expenses", response_class=HTMLResponse)
async def get_expenses_webapp(
    request: Request,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access_with_redirect()),
    db: Session = Depends(get_database),
):
    user, business_id = auth_data
    logger.info(f"Usuario {user.email} accediendo a gastos del negocio ID: {business_id}")
    try:
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            business = type('Business', (), {'name': 'Mi Negocio', 'id': business_id})()
        return templates.TemplateResponse("expenses/list.html", {
            "request": request,
            "business": business,
            "business_id": business_id,
            "user": user,
        })
    except Exception as e:
        logger.error(f"Error sirviendo webapp de gastos: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp/cashflow", response_class=HTMLResponse)
async def get_cashflow_webapp(
    request: Request,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access_with_redirect()),
    db: Session = Depends(get_database),
):
    user, business_id = auth_data
    logger.info(f"Usuario {user.email} accediendo a flujo de caja del negocio ID: {business_id}")
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        business = type('Business', (), {'name': 'Mi Negocio', 'id': business_id})()
    return templates.TemplateResponse("cashflow/index.html", {
        "request": request,
        "business": business,
        "business_id": business_id,
        "user": user,
    })


@router.get("/webapp/delivery-zones", response_class=HTMLResponse)
async def get_delivery_zones_webapp(
    request: Request,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access_with_redirect()),
    db: Session = Depends(get_database)
):
    """
    Sirve la página de gestión de zonas de entrega (requiere acceso ADMIN)
    """
    user, business_id = auth_data
    logger.info(f"Usuario {user.email} accediendo a gestión de zonas de entrega del negocio ID: {business_id}")
    try:
        # Obtener información del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            # Si no encuentra el negocio, usar datos de ejemplo
            business = type('Business', (), {
                'name': 'Mi Negocio',
                'description': 'Gestión de zonas de entrega',
                'id': business_id
            })()
        
        return templates.TemplateResponse("delivery_zones/dashboard.html", {
            "request": request,
            "business": business,
            "business_id": business_id,
            "user": user
        })
        
    except Exception as e:
        logger.error(f"Error sirviendo webapp de zonas de entrega: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp/business/settings/{business_id}", response_class=HTMLResponse)
async def get_business_settings(
    request: Request,
    business_id: int,
    current_user: Optional[BusinessUser] = Depends(get_current_user_webapp),
    db: Session = Depends(get_database)
):
    """
    Sirve la página de configuración del negocio (requiere acceso ADMIN)
    Permite editar información básica, configuración de Telegram, chatbot y notificaciones
    """
    # Verificar autenticación
    if current_user is None:
        current_path = request.url.path
        login_url = f"/api/v1/auth/login?next={current_path}"
        return RedirectResponse(url=login_url, status_code=302)
    
    # Verificar acceso al negocio
    if not current_user.is_platform_admin():
        # Usuario regular: solo puede acceder a SU negocio
        if current_user.business_id != business_id:
            logger.warning(f"Usuario {current_user.email} intentó acceder a negocio {business_id} sin autorización")
            return RedirectResponse(url=f"/webapp/business/settings/{current_user.business_id}", status_code=302)
        
        # Verificar rol mínimo ADMIN
        if current_user.role not in [BusinessRole.ADMIN, BusinessRole.OWNER]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Se requiere rol ADMIN o OWNER para acceder a configuración del negocio"
            )
    
    logger.info(f"Usuario {current_user.email} accediendo a configuración del negocio ID: {business_id}")
    
    try:
        # Obtener información completa del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        
        if not business:
            logger.error(f"Negocio {business_id} no encontrado")
            raise HTTPException(status_code=404, detail="Negocio no encontrado")
        
        return templates.TemplateResponse("business/settings.html", {
            "request": request,
            "business": business,
            "business_id": business_id,
            "user": current_user
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sirviendo configuración de negocio: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp/business/{business_id}/branding", response_class=HTMLResponse)
async def get_business_branding(
    request: Request,
    business_id: int,
    current_user: Optional[BusinessUser] = Depends(get_current_user_webapp),
    db: Session = Depends(get_database)
):
    """
    Sirve la página de configuración de branding del negocio (logos, banners, colores)
    Fase 3: Sistema de Imágenes - UI Redesign
    Requiere acceso ADMIN o OWNER
    """
    # Verificar autenticación
    if current_user is None:
        current_path = request.url.path
        login_url = f"/api/v1/auth/login?next={current_path}"
        return RedirectResponse(url=login_url, status_code=302)
    
    # Verificar acceso al negocio
    if not current_user.is_platform_admin():
        # Usuario regular: solo puede acceder a SU negocio
        if current_user.business_id != business_id:
            logger.warning(f"Usuario {current_user.email} intentó acceder a branding de negocio {business_id} sin autorización")
            return RedirectResponse(url=f"/webapp/business/{current_user.business_id}/branding", status_code=302)
        
        # Verificar rol mínimo ADMIN
        if current_user.role not in [BusinessRole.ADMIN, BusinessRole.OWNER]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Se requiere rol ADMIN o OWNER para gestionar branding del negocio"
            )
    
    logger.info(f"Usuario {current_user.email} accediendo a branding del negocio ID: {business_id}")
    
    try:
        # Obtener información completa del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        
        if not business:
            logger.error(f"Negocio {business_id} no encontrado")
            raise HTTPException(status_code=404, detail="Negocio no encontrado")
        
        return templates.TemplateResponse("webapp/branding.html", {
            "request": request,
            "business": business,
            "user": current_user
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sirviendo configuración de branding: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")


@router.get("/webapp/delivery-zones", response_class=HTMLResponse)
async def get_delivery_zones_page(
    request: Request,
    business_id: int = Query(..., description="ID del negocio"),
    current_user: Optional[BusinessUser] = Depends(get_current_user_webapp),
    db: Session = Depends(get_database)
):
    """
    Sirve la página de gestión de zonas de entrega.
    Permite crear, editar, activar/desactivar y eliminar zonas de entrega.
    """
    # Verificar autenticación
    if current_user is None:
        current_path = request.url.path
        login_url = f"/api/v1/auth/login?next={current_path}?business_id={business_id}"
        return RedirectResponse(url=login_url, status_code=302)
    
    # Verificar acceso al negocio
    if not current_user.is_platform_admin():
        if current_user.business_id != business_id:
            logger.warning(f"Usuario {current_user.email} intentó acceder a negocio {business_id} sin autorización")
            return RedirectResponse(url=f"/webapp/delivery-zones?business_id={current_user.business_id}", status_code=302)
    
    try:
        # Obtener información del negocio
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            logger.error(f"Negocio {business_id} no encontrado")
            raise HTTPException(status_code=404, detail="Negocio no encontrado")
        
        return templates.TemplateResponse("delivery_zones/dashboard.html", {
            "request": request,
            "business": business,
            "business_id": business_id,
            "user": current_user
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sirviendo gestión de zonas de entrega: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor")