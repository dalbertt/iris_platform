"""
WebApp endpoints para la gestión de empleados
"""

from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_database
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.models.employee import Employee
from app.api.dependencies.auth import verify_business_access_or_raise, require_webapp_auth, BusinessRole

router = APIRouter(
    prefix="/webapp/employees",
    tags=["webapp_employees"]
)

templates = Jinja2Templates(directory="app/templates")


@router.get("/dashboard/{business_id}", response_class=HTMLResponse)
async def employees_dashboard(
    request: Request,
    business_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Dashboard principal para la gestión de empleados de un negocio (requiere acceso ADMIN)
    """
    # Verificar acceso ADMIN al negocio
    verify_business_access_or_raise(user, business_id, db, BusinessRole.ADMIN)
    
    # Obtener información del negocio
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return templates.TemplateResponse(
        "employees/dashboard.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "business": business,
            "user": user
        }
    )


@router.get("/form/{business_id}", response_class=HTMLResponse)
async def employee_form_create(
    request: Request,
    business_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Formulario para crear un nuevo empleado (requiere acceso ADMIN)
    """
    # Verificar acceso ADMIN al negocio
    verify_business_access_or_raise(user, business_id, db, BusinessRole.ADMIN)
    
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return templates.TemplateResponse(
        "employees/form.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "business": business,
            "user": user,
            "employee": None,  # Modo crear
            "mode": "create"
        }
    )


@router.get("/form/{business_id}/{employee_id}", response_class=HTMLResponse)
async def employee_form_edit(
    request: Request,
    business_id: int,
    employee_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Formulario para editar un empleado existente (requiere acceso ADMIN)
    """
    # Verificar acceso ADMIN al negocio
    verify_business_access_or_raise(user, business_id, db, BusinessRole.ADMIN)
    
    # Verificar que el empleado pertenece al negocio
    employee = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.business_id == business_id
    ).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return templates.TemplateResponse(
        "employees/form.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "business": business,
            "user": user,
            "employee": employee,
            "mode": "edit"
        }
    )


@router.get("/{employee_id}/services", response_class=HTMLResponse)
async def employee_services_management(
    request: Request,
    employee_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Gestión de servicios asignados a un empleado (requiere acceso ADMIN)
    """
    # Obtener empleado y verificar acceso
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    
    # Verificar acceso ADMIN al negocio del empleado
    verify_business_access_or_raise(user, employee.business_id, db, BusinessRole.ADMIN)
    
    business = db.query(Business).filter(Business.id == employee.business_id).first()
    
    return templates.TemplateResponse(
        "employees/services.html",
        {
            "request": request,
            "business_id": employee.business_id,
            "business_name": business.name,
            "business": business,
            "employee": employee,
            "user": user
        }
    )


@router.get("/{employee_id}/schedule", response_class=HTMLResponse)
async def employee_schedule_management(
    request: Request,
    employee_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Calendario de disponibilidad de un empleado (requiere acceso ADMIN)
    """
    # Obtener empleado y verificar acceso
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    
    # Verificar acceso ADMIN al negocio del empleado
    verify_business_access_or_raise(user, employee.business_id, db, BusinessRole.ADMIN)
    
    business = db.query(Business).filter(Business.id == employee.business_id).first()
    
    return templates.TemplateResponse(
        "employees/schedule.html",
        {
            "request": request,
            "business_id": employee.business_id,
            "business_name": business.name,
            "business": business,
            "employee": employee,
            "user": user
        }
    )
