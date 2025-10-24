"""
Servicio para gestión de invitaciones de usuarios a negocios
"""
from typing import Optional, List
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.invitation import Invitation
from app.models.business import Business
from app.models.user import User, BusinessRole
from app.models.user_business_role import UserBusinessRole
from app.services.user_business_service import UserBusinessService
import logging

_logger = logging.getLogger(__name__)

class InvitationService:
    """Servicio para gestionar invitaciones de usuarios a negocios"""
    
    @staticmethod
    def create_invitation(
        db: Session,
        business_id: int,
        role: BusinessRole,
        email: Optional[str] = None,
        created_by_user_id: Optional[int] = None,
        expires_in_days: int = 7
    ) -> Optional[Invitation]:
        """
        Crea una nueva invitación para un negocio
        
        Args:
            db: Sesión de base de datos
            business_id: ID del negocio
            role: Rol a asignar (OWNER, ADMIN, EMPLOYEE)
            email: Email específico (opcional, si None cualquiera puede usar la invitación)
            created_by_user_id: ID del usuario que crea la invitación (opcional)
            expires_in_days: Días hasta que expire la invitación (default: 7)
            
        Returns:
            Optional[Invitation]: Invitación creada o None si hay error
        """
        try:
            # Verificar que el negocio existe
            business = db.query(Business).filter(Business.id == business_id).first()
            if not business:
                _logger.warning(f"Negocio no encontrado: {business_id}")
                return None
            
            # Calcular fecha de expiración
            expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)
            
            # Crear invitación
            invitation = Invitation(
                token=Invitation.generate_token(),
                business_id=business_id,
                role=role,
                email=email.lower() if email else None,
                expires_at=expires_at,
                created_by=created_by_user_id,
                is_active=True,
                is_used=False
            )
            
            db.add(invitation)
            db.commit()
            db.refresh(invitation)
            
            _logger.info(f"Invitación creada: {invitation.token[:8]}... para negocio {business.name} como {role.value}")
            return invitation
            
        except IntegrityError as e:
            db.rollback()
            _logger.error(f"Error de integridad creando invitación: {e}")
            return None
        except Exception as e:
            db.rollback()
            _logger.error(f"Error creando invitación: {e}")
            return None
    
    @staticmethod
    def get_invitation_by_token(db: Session, token: str) -> Optional[Invitation]:
        """
        Obtiene una invitación por su token
        
        Args:
            db: Sesión de base de datos
            token: Token de la invitación
            
        Returns:
            Optional[Invitation]: Invitación si existe
        """
        try:
            invitation = db.query(Invitation).filter(
                Invitation.token == token
            ).first()
            
            return invitation
            
        except Exception as e:
            _logger.error(f"Error obteniendo invitación por token: {e}")
            return None
    
    @staticmethod
    def validate_invitation(
        db: Session, 
        token: str, 
        user_email: Optional[str] = None
    ) -> tuple[bool, str, Optional[Invitation]]:
        """
        Valida si una invitación puede ser usada
        
        Args:
            db: Sesión de base de datos
            token: Token de la invitación
            user_email: Email del usuario que quiere usar la invitación (opcional)
            
        Returns:
            tuple: (es_valida, mensaje, invitacion)
        """
        try:
            invitation = InvitationService.get_invitation_by_token(db, token)
            
            if not invitation:
                return False, "Invitación no encontrada", None
            
            if not invitation.is_valid():
                if invitation.is_used:
                    return False, "Esta invitación ya ha sido utilizada", invitation
                elif not invitation.is_active:
                    return False, "Esta invitación ha sido desactivada", invitation
                else:
                    return False, "Esta invitación ha expirado", invitation
            
            # Verificar email específico si aplica
            if user_email and not invitation.can_be_used_by_email(user_email):
                return False, f"Esta invitación es solo para {invitation.email}", invitation
            
            # Verificar que el negocio aún existe
            business = db.query(Business).filter(Business.id == invitation.business_id).first()
            if not business:
                return False, "El negocio asociado a esta invitación ya no existe", invitation
            
            return True, "Invitación válida", invitation
            
        except Exception as e:
            _logger.error(f"Error validando invitación: {e}")
            return False, "Error validando invitación", None
    
    @staticmethod
    def accept_invitation(
        db: Session,
        token: str,
        user_id: int
    ) -> tuple[bool, str, Optional[UserBusinessRole]]:
        """
        Acepta una invitación y asigna el usuario al negocio
        
        Args:
            db: Sesión de base de datos
            token: Token de la invitación
            user_id: ID del usuario que acepta la invitación
            
        Returns:
            tuple: (exito, mensaje, user_business_role_creado)
        """
        try:
            # Obtener el usuario
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return False, "Usuario no encontrado", None
            
            # Validar invitación
            is_valid, message, invitation = InvitationService.validate_invitation(
                db, token, user.email
            )
            
            if not is_valid:
                return False, message, None
            
            # Verificar si el usuario ya tiene un rol en este negocio
            existing_role = db.query(UserBusinessRole).filter(
                UserBusinessRole.user_id == user_id,
                UserBusinessRole.business_id == invitation.business_id,
                UserBusinessRole.is_active == True
            ).first()
            
            if existing_role:
                # Actualizar el rol existente
                existing_role.role = invitation.role
                db.commit()
                db.refresh(existing_role)
                
                # Marcar invitación como usada
                invitation.mark_as_used(user_id)
                db.commit()
                
                _logger.info(f"Rol actualizado para usuario {user.email} en negocio {invitation.business_id}: {invitation.role.value}")
                return True, f"Rol actualizado a {invitation.role.value}", existing_role
            else:
                # Crear nueva asignación
                assignment = UserBusinessService.assign_user_to_business(
                    db=db,
                    user_email=user.email,
                    business_id=invitation.business_id,
                    role=invitation.role,
                    assigned_by_user_id=invitation.created_by
                )
                
                if not assignment:
                    return False, "Error asignando usuario al negocio", None
                
                # Marcar invitación como usada
                invitation.mark_as_used(user_id)
                db.commit()
                
                _logger.info(f"Invitación aceptada: usuario {user.email} asignado como {invitation.role.value} en negocio {invitation.business_id}")
                return True, f"Te has unido al negocio como {invitation.role.value}", assignment
                
        except Exception as e:
            db.rollback()
            _logger.error(f"Error aceptando invitación: {e}")
            return False, f"Error procesando invitación: {str(e)}", None
    
    @staticmethod
    def deactivate_invitation(db: Session, token: str) -> bool:
        """
        Desactiva una invitación (sin eliminarla)
        
        Args:
            db: Sesión de base de datos
            token: Token de la invitación
            
        Returns:
            bool: True si se desactivó exitosamente
        """
        try:
            invitation = InvitationService.get_invitation_by_token(db, token)
            if not invitation:
                return False
            
            invitation.is_active = False
            db.commit()
            
            _logger.info(f"Invitación desactivada: {token[:8]}...")
            return True
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error desactivando invitación: {e}")
            return False
    
    @staticmethod
    def get_business_invitations(
        db: Session, 
        business_id: int, 
        active_only: bool = True
    ) -> List[Invitation]:
        """
        Obtiene todas las invitaciones de un negocio
        
        Args:
            db: Sesión de base de datos
            business_id: ID del negocio
            active_only: Si solo obtener invitaciones activas
            
        Returns:
            List[Invitation]: Lista de invitaciones
        """
        try:
            query = db.query(Invitation).filter(
                Invitation.business_id == business_id
            )
            
            if active_only:
                query = query.filter(
                    Invitation.is_active == True,
                    Invitation.is_used == False
                )
            
            invitations = query.order_by(Invitation.created_at.desc()).all()
            return invitations
            
        except Exception as e:
            _logger.error(f"Error obteniendo invitaciones del negocio: {e}")
            return []
    
    @staticmethod
    def generate_invitation_link(
        invitation: Invitation, 
        base_url: str = "http://localhost:8000/api/v1"
    ) -> str:
        """
        Genera el enlace completo de invitación
        
        Args:
            invitation: Objeto invitación
            base_url: URL base de la aplicación
            
        Returns:
            str: Enlace completo de invitación
        """
        return f"{base_url}/auth/invite/accept?token={invitation.token}"
    
    @staticmethod
    def cleanup_expired_invitations(db: Session) -> int:
        """
        Limpia invitaciones expiradas (las marca como inactivas)
        
        Args:
            db: Sesión de base de datos
            
        Returns:
            int: Número de invitaciones limpiadas
        """
        try:
            now = datetime.now(timezone.utc)
            
            # Marcar como inactivas las invitaciones expiradas
            result = db.query(Invitation).filter(
                Invitation.expires_at < now,
                Invitation.is_active == True
            ).update({"is_active": False})
            
            db.commit()
            
            if result > 0:
                _logger.info(f"Limpiadas {result} invitaciones expiradas")
            
            return result
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error limpiando invitaciones expiradas: {e}")
            return 0