"""
WebApp endpoints para la gestión de citas
"""

from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_database
from app.models.business import Business
from app.models.user import User
from app.api.dependencies.auth import verify_business_access, BusinessRole

router = APIRouter(
    prefix="/webapp/appointments",
    tags=["webapp_appointments"]
)

templates = Jinja2Templates(directory="app/templates")

@router.get("/dashboard/{business_id}", response_class=HTMLResponse)
async def appointments_dashboard(
    request: Request,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Dashboard principal para la gestión de citas de un negocio (requiere acceso EMPLOYEE)
    """
    # Verificar autenticación y acceso al negocio manualmente
    from app.api.dependencies.auth import get_current_user_webapp, require_webapp_auth
    from app.services.user_business_service import UserBusinessService
    
    user = await get_current_user_webapp(request, db)
    if not user:
        from fastapi.responses import RedirectResponse
        login_url = f"/api/v1/auth/login?next={request.url}"
        return RedirectResponse(url=login_url, status_code=302)
    
    # Verificar acceso al negocio
    user_business_service = UserBusinessService()
    has_access = user_business_service.user_has_access_to_business(
        db, user.id, business_id
    )
    
    if not has_access:
        return templates.TemplateResponse(
            "error_access.html",
            {
                "request": request,
                "error": "No tienes acceso a este negocio",
                "error_code": 403,
                "user": user
            }
        )
    
    # Obtener información del negocio
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        return templates.TemplateResponse(
            "error_access.html",
            {
                "request": request,
                "error": "Negocio no encontrado",
                "error_code": 404,
                "user": user
            }
        )
    
    return templates.TemplateResponse(
        "appointments/dashboard.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "user": user
        }
    )

@router.get("/calendar/{business_id}", response_class=HTMLResponse)
async def appointments_calendar(
    request: Request,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Vista de calendario para gestión visual de citas (requiere acceso EMPLOYEE)
    """
    # Verificar autenticación y acceso
    from app.api.dependencies.auth import get_current_user_webapp
    from app.services.user_business_service import UserBusinessService
    from fastapi.responses import RedirectResponse
    
    user = await get_current_user_webapp(request, db)
    if not user:
        login_url = f"/api/v1/auth/login?next={request.url}"
        return RedirectResponse(url=login_url, status_code=302)
    
    # Verificar acceso al negocio
    user_business_service = UserBusinessService()
    has_access = user_business_service.user_has_access_to_business(
        db, user.id, business_id
    )
    
    if not has_access:
        return templates.TemplateResponse(
            "error_access.html",
            {
                "request": request,
                "error": "No tienes acceso a este negocio",
                "error_code": 403,
                "user": user
            }
        )
    
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        return templates.TemplateResponse(
            "error_access.html",
            {
                "request": request,
                "error": "Negocio no encontrado",
                "error_code": 404,
                "user": user
            }
        )
    
    return templates.TemplateResponse(
        "appointments/calendar.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "user": user
        }
    )

@router.get("/settings/{business_id}", response_class=HTMLResponse)
async def appointments_settings(
    request: Request,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Configuración de horarios y disponibilidad para citas (requiere acceso ADMIN)
    """
    # Verificar autenticación y acceso ADMIN
    from app.api.dependencies.auth import get_current_user_webapp
    from app.services.user_business_service import UserBusinessService
    from app.models.user import BusinessRole
    from fastapi.responses import RedirectResponse
    
    user = await get_current_user_webapp(request, db)
    if not user:
        login_url = f"/api/v1/auth/login?next={request.url}"
        return RedirectResponse(url=login_url, status_code=302)
    
    # Verificar acceso ADMIN al negocio
    user_business_service = UserBusinessService()
    has_admin_access = user_business_service.user_has_role_in_business(
        db, user.id, business_id, BusinessRole.ADMIN
    )
    
    if not has_admin_access:
        return templates.TemplateResponse(
            "error_access.html",
            {
                "request": request,
                "error": "Necesitas permisos de administrador para acceder a configuración",
                "error_code": 403,
                "user": user
            }
        )
    
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        return templates.TemplateResponse(
            "error_access.html",
            {
                "request": request,
                "error": "Negocio no encontrado",
                "error_code": 404,
                "user": user
            }
        )
    
    return templates.TemplateResponse(
        "appointments/settings.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "user": user
        }
    )