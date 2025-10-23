"""
WebApp endpoints para la gestión de citas
"""

from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_database
from app.models.business import Business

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
    Dashboard principal para la gestión de citas de un negocio
    """
    # Obtener información del negocio
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error": "Negocio no encontrado",
                "error_code": 404
            }
        )
    
    return templates.TemplateResponse(
        "appointments/dashboard.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name
        }
    )

@router.get("/calendar/{business_id}", response_class=HTMLResponse)
async def appointments_calendar(
    request: Request,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Vista de calendario para gestión visual de citas
    """
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error": "Negocio no encontrado",
                "error_code": 404
            }
        )
    
    return templates.TemplateResponse(
        "appointments/calendar.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name
        }
    )

@router.get("/settings/{business_id}", response_class=HTMLResponse)
async def appointments_settings(
    request: Request,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Configuración de horarios y disponibilidad para citas
    """
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error": "Negocio no encontrado",
                "error_code": 404
            }
        )
    
    return templates.TemplateResponse(
        "appointments/settings.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name
        }
    )