"""
WebApp endpoints para la gestión de documentos de conocimiento
"""

from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_database
from app.models.business import Business
from app.models.business_user import BusinessUser
from app.models.knowledge import KnowledgeDocument
from app.api.dependencies.auth import verify_business_access_or_raise, require_webapp_auth, BusinessRole

router = APIRouter(
    prefix="/webapp/knowledge",
    tags=["webapp_knowledge"]
)

templates = Jinja2Templates(directory="app/templates")


@router.get("/dashboard/{business_id}", response_class=HTMLResponse)
async def knowledge_dashboard(
    request: Request,
    business_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Dashboard principal para la gestión de documentos de conocimiento de un negocio (requiere acceso ADMIN)
    """
    # Verificar acceso ADMIN al negocio
    verify_business_access_or_raise(user, business_id, db, BusinessRole.ADMIN)
    
    # Obtener información del negocio
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return templates.TemplateResponse(
        "knowledge/dashboard.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "business": business,
            "user": user
        }
    )


@router.get("/form/{business_id}", response_class=HTMLResponse)
async def knowledge_form_create(
    request: Request,
    business_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Formulario para crear un nuevo documento de conocimiento (requiere acceso ADMIN)
    """
    # Verificar acceso ADMIN al negocio
    verify_business_access_or_raise(user, business_id, db, BusinessRole.ADMIN)
    
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return templates.TemplateResponse(
        "knowledge/form.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "business": business,
            "user": user,
            "document": None,  # Modo crear
            "mode": "create"
        }
    )


@router.get("/form/{business_id}/{document_id}", response_class=HTMLResponse)
async def knowledge_form_edit(
    request: Request,
    business_id: int,
    document_id: int,
    user: BusinessUser = Depends(require_webapp_auth),
    db: Session = Depends(get_database)
):
    """
    Formulario para editar un documento de conocimiento existente (requiere acceso ADMIN)
    """
    # Verificar acceso ADMIN al negocio
    verify_business_access_or_raise(user, business_id, db, BusinessRole.ADMIN)
    
    # Verificar que el documento pertenece al negocio
    document = db.query(KnowledgeDocument).filter(
        KnowledgeDocument.id == document_id,
        KnowledgeDocument.business_id == business_id
    ).first()
    
    if not document:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return templates.TemplateResponse(
        "knowledge/form.html",
        {
            "request": request,
            "business_id": business_id,
            "business_name": business.name,
            "business": business,
            "user": user,
            "document": document,
            "mode": "edit"
        }
    )
