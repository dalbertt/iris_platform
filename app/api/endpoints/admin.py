"""
Endpoints administrativos para gestión de usuarios y negocios
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, status, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr

from app.database import get_database
from app.services.business_user_service import BusinessUserService
from app.services.invitation_service import InvitationService
from app.models.business_user import BusinessRole, BusinessUser
from app.models.business import Business
from app.api.dependencies.auth import require_platform_admin
import logging

_logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin",
    tags=["admin"]
)

class AssignOwnerRequest(BaseModel):
    """Request para asignar owner a un negocio"""
    user_email: EmailStr
    business_id: int
    role: str = "OWNER"  # Default OWNER

class CreateInviteRequest(BaseModel):
    """Request para crear invitación"""
    business_id: int
    role: str = "OWNER"  # OWNER, ADMIN, EMPLOYEE
    email: Optional[str] = None  # Email específico o None para cualquiera
    expires_in_days: int = 7  # Días hasta expiración

class CreateInviteResponse(BaseModel):
    """Response de invitación creada"""
    success: bool
    message: str
    invitation_link: str
    token: str
    business_id: int
    business_name: str
    role: str
    expires_at: str
    email: Optional[str] = None

class AssignOwnerResponse(BaseModel):
    """Response de asignación exitosa"""
    success: bool
    message: str
    user_email: str
    business_id: int
    business_name: str
    role: str

@router.post("/assign-owner", response_model=AssignOwnerResponse)
async def assign_user_as_owner(
    request: Request,
    assign_request: AssignOwnerRequest,
    db: Session = Depends(get_database),
    current_user: BusinessUser = Depends(require_platform_admin)
):
    """
    ENDPOINT ADMINISTRATIVO: Asigna un usuario como OWNER de un negocio
    
    Solo platform admins. Permite asignar un usuario registrado como OWNER de cualquier negocio.
    
    Body:
        - user_email: Email del usuario a asignar (debe estar registrado con OAuth)
        - business_id: ID del negocio
        - role: Rol a asignar (default: OWNER)
    
    Returns:
        Confirmación de asignación exitosa
    """
    try:
        # Validar que el negocio existe
        business = db.query(Business).filter(Business.id == assign_request.business_id).first()
        if not business:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Negocio con ID {assign_request.business_id} no encontrado"
            )
        
        # Convertir string role a enum
        try:
            role_enum = BusinessRole(assign_request.role.lower())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Rol inválido: {assign_request.role}. Opciones: owner, admin, employee"
            )
        
        # Asignar usuario al negocio
        assignment = BusinessUserService.assign_user_to_business(
            db=db,
            user_email=assign_request.user_email,
            business_id=assign_request.business_id,
            role=role_enum,
            assigned_by_user_id=current_user.id
        )
        
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No se pudo asignar usuario {assign_request.user_email}. Verificar que esté registrado con OAuth."
        )
        
        _logger.info(f"ADMIN: Usuario {assign_request.user_email} asignado como {role_enum.value} en negocio {business.name} por {current_user.email}")
        
        return AssignOwnerResponse(
            success=True,
            message=f"Usuario {assign_request.user_email} asignado exitosamente como {role_enum.value}",
            user_email=assign_request.user_email,
            business_id=assign_request.business_id,
            business_name=business.name,
            role=role_enum.value
        )
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error en assign_user_as_owner: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}"
        )

@router.post("/create-invite", response_model=CreateInviteResponse)
async def create_invitation_link(
    invite_request: CreateInviteRequest,
    db: Session = Depends(get_database),
    current_user: BusinessUser = Depends(require_platform_admin)
):
    """
    ENDPOINT ADMINISTRATIVO: Crear enlace de invitación (solo platform admins)
    
    Este endpoint crea un enlace de invitación único para un negocio.
    El enlace puede ser usado una sola vez y tiene fecha de expiración.
    
    Body:
        - business_id: ID del negocio
        - role: Rol a asignar (OWNER, ADMIN, EMPLOYEE)
        - email: Email específico (opcional - si se omite, cualquiera puede usar el enlace)
        - expires_in_days: Días hasta que expire (default: 7)
    
    Returns:
        Enlace de invitación y detalles
    """
    try:
        # Validar que el negocio existe
        business = db.query(Business).filter(Business.id == invite_request.business_id).first()
        if not business:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Negocio con ID {invite_request.business_id} no encontrado"
            )
        
        # Convertir string role a enum
        try:
            role_enum = BusinessRole(invite_request.role.lower())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Rol inválido: {invite_request.role}. Opciones: owner, admin, employee"
            )
        
        # Crear invitación
        invitation = InvitationService.create_invitation(
            db=db,
            business_id=invite_request.business_id,
            role=role_enum,
            email=invite_request.email,
            expires_in_days=invite_request.expires_in_days
        )
        
        if not invitation:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error creando invitación"
            )
        
        # Generar enlace completo
        invitation_link = InvitationService.generate_invitation_link(invitation)
        
        _logger.info(f"ADMIN: Invitación creada para negocio {business.name} como {role_enum.value} por usuario {current_user.id}")
        
        return CreateInviteResponse(
            success=True,
            message=f"Enlace de invitación creado exitosamente para {business.name}",
            invitation_link=invitation_link,
            token=invitation.token,
            business_id=invite_request.business_id,
            business_name=business.name,
            role=role_enum.value,
            expires_at=invitation.expires_at.isoformat(),
            email=invite_request.email
        )
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error creando invitación: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}"
        )