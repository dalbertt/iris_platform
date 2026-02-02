"""
WebApp endpoints para la gestión de citas
"""

from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_database
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.api.dependencies.auth import verify_business_access_or_raise, require_webapp_auth, BusinessRole

router = APIRouter(
    prefix="/webapp/appointments",
    tags=["webapp_appointments"]
)

templates = Jinja2Templates(directory="app/templates")

@router.get("/dashboard/{business_id}", response_class=HTMLResponse)
async def appointments_dashboard(
    request: Request,
    business_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Dashboard principal para la gestión de citas de un negocio (requiere acceso EMPLOYEE)
    """
    # Verificar acceso al negocio
    verify_business_access_or_raise(user, business_id, db, BusinessRole.EMPLOYEE)
    
    # Obtener información del negocio
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return templates.TemplateResponse(
        "appointments/dashboard.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "business": business,
            "user": user
        }
    )

@router.get("/calendar/{business_id}", response_class=HTMLResponse)
async def appointments_calendar(
    request: Request,
    business_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Vista de calendario para gestión visual de citas (requiere acceso EMPLOYEE)
    """
    # Verificar acceso al negocio
    verify_business_access_or_raise(user, business_id, db, BusinessRole.EMPLOYEE)
    
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return templates.TemplateResponse(
        "appointments/calendar.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "business": business,
            "user": user
        }
    )

@router.get("/settings/{business_id}", response_class=HTMLResponse)
async def appointments_settings(
    request: Request,
    business_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Configuración de horarios y disponibilidad para citas (requiere acceso ADMIN)
    """
    # Verificar acceso ADMIN al negocio
    verify_business_access_or_raise(user, business_id, db, BusinessRole.ADMIN)
    
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return templates.TemplateResponse(
        "appointments/settings.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "user": user
        }
    )