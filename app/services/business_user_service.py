"""
Servicio para gestión de usuarios OAuth que administran negocios
"""
from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status
from datetime import datetime

from app.models.business_user import BusinessUser, BusinessRole, PlatformRole
from app.models.business import Business
import logging

_logger = logging.getLogger(__name__)

class BusinessUserService:
    """Servicio para gestionar usuarios OAuth que administran negocios via WebApp"""
    
    @staticmethod
    def create_business_user(
        db: Session,
        google_id: str,
        email: str,
        name: str,
        business_id: int,
        role: BusinessRole = BusinessRole.OWNER,
        platform_role: PlatformRole = PlatformRole.BUSINESS_USER,
        avatar_url: Optional[str] = None
    ) -> BusinessUser:
        """
        Crea un nuevo usuario de negocio
        
        Args:
            db: Sesión de base de datos
            google_id: ID de Google OAuth
            email: Email del usuario
            name: Nombre completo
            business_id: ID del negocio que administrará
            role: Rol en el negocio (default: OWNER)
            platform_role: Rol a nivel plataforma (default: BUSINESS_USER)
            avatar_url: URL del avatar (opcional)
            
        Returns:
            BusinessUser: Usuario creado
            
        Raises:
            HTTPException: Si hay errores de validación o integridad
        """
        try:
            # Verificar que el negocio existe
            business = db.query(Business).filter(Business.id == business_id).first()
            if not business:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Negocio {business_id} no encontrado"
                )
            
            # Verificar si ya existe un usuario con este email o google_id
            existing_user = db.query(BusinessUser).filter(
                (BusinessUser.email == email) | (BusinessUser.google_id == google_id)
            ).first()
            
            if existing_user:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Usuario ya existe con este email o Google ID"
                )
            
            # Crear nuevo usuario
            business_user = BusinessUser(
                google_id=google_id,
                email=email,
                name=name,
                business_id=business_id,
                role=role,
                platform_role=platform_role,
                avatar_url=avatar_url
            )
            
            db.add(business_user)
            db.commit()
            db.refresh(business_user)
            
            _logger.info(f"BusinessUser creado: {email} para negocio {business_id} con rol {role.value}")
            return business_user
            
        except IntegrityError as e:
            db.rollback()
            _logger.error(f"Error de integridad creando BusinessUser: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Conflicto de datos - usuario o email ya existe"
            )
        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            _logger.error(f"Error creando BusinessUser: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error interno del servidor"
            )
    
    @staticmethod
    def get_business_user_by_email(db: Session, email: str) -> Optional[BusinessUser]:
        """
        Busca un usuario de negocio por email
        
        Args:
            db: Sesión de base de datos
            email: Email del usuario
            
        Returns:
            Optional[BusinessUser]: Usuario encontrado o None
        """
        try:
            return db.query(BusinessUser).filter(BusinessUser.email == email).first()
        except Exception as e:
            _logger.error(f"Error buscando BusinessUser por email {email}: {str(e)}")
            return None
    
    @staticmethod
    def get_business_user_by_google_id(db: Session, google_id: str) -> Optional[BusinessUser]:
        """
        Busca un usuario de negocio por Google ID
        
        Args:
            db: Sesión de base de datos  
            google_id: Google ID del usuario
            
        Returns:
            Optional[BusinessUser]: Usuario encontrado o None
        """
        try:
            return db.query(BusinessUser).filter(BusinessUser.google_id == google_id).first()
        except Exception as e:
            _logger.error(f"Error buscando BusinessUser por Google ID {google_id}: {str(e)}")
            return None
    
    @staticmethod
    def update_business_user_role(
        db: Session,
        user_id: int,
        new_role: BusinessRole,
        updated_by_user_id: Optional[int] = None
    ) -> Optional[BusinessUser]:
        """
        Actualiza el rol de un usuario en su negocio
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            new_role: Nuevo rol a asignar
            updated_by_user_id: ID del usuario que hace la actualización (para logs)
            
        Returns:
            Optional[BusinessUser]: Usuario actualizado o None si no existe
        """
        try:
            business_user = db.query(BusinessUser).filter(BusinessUser.id == user_id).first()
            if not business_user:
                _logger.warning(f"BusinessUser no encontrado: {user_id}")
                return None
            
            old_role = business_user.role
            business_user.role = new_role
            db.commit()
            db.refresh(business_user)
            
            _logger.info(f"Rol actualizado: BusinessUser {user_id} de {old_role.value} a {new_role.value} "
                        f"(por usuario {updated_by_user_id})")
            return business_user
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error actualizando rol de BusinessUser {user_id}: {str(e)}")
            return None
    
    @staticmethod
    def assign_user_to_business(
        db: Session,
        email: str,
        business_id: int,
        role: BusinessRole,
        google_id: Optional[str] = None,
        name: Optional[str] = None,
        assigned_by_user_id: Optional[int] = None
    ) -> Optional[BusinessUser]:
        """
        Asigna un usuario a un negocio. Si el usuario no existe, lo crea.
        
        Args:
            db: Sesión de base de datos
            email: Email del usuario
            business_id: ID del negocio
            role: Rol a asignar
            google_id: Google ID (si se conoce)
            name: Nombre completo (si se conoce)
            assigned_by_user_id: ID del usuario que hace la asignación
            
        Returns:
            Optional[BusinessUser]: Usuario asignado/creado o None si hay error
        """
        try:
            # Verificar que el negocio existe
            business = db.query(Business).filter(Business.id == business_id).first()
            if not business:
                _logger.warning(f"Negocio no encontrado: {business_id}")
                return None
            
            # Buscar usuario existente
            existing_user = db.query(BusinessUser).filter(BusinessUser.email == email).first()
            
            if existing_user:
                # Verificar si ya está asignado a un negocio
                if existing_user.business_id != business_id:
                    # En MVP, un usuario solo puede estar en un negocio
                    _logger.warning(f"Usuario {email} ya está asignado al negocio {existing_user.business_id}")
                    return None
                
                # Actualizar rol si es diferente
                if existing_user.role != role:
                    existing_user.role = role
                    db.commit()
                    db.refresh(existing_user)
                    _logger.info(f"Rol actualizado para {email}: {role.value}")
                
                return existing_user
            else:
                # Crear nuevo usuario (requerirá que se complete el registro OAuth después)
                if not google_id:
                    google_id = f"pending_{email}_{business_id}"  # Temporal hasta OAuth
                if not name:
                    name = email.split('@')[0]  # Usar parte del email como nombre temporal
                
                business_user = BusinessUser(
                    google_id=google_id,
                    email=email,
                    name=name,
                    business_id=business_id,
                    role=role,
                    is_verified=False  # No verificado hasta que complete OAuth
                )
                
                db.add(business_user)
                db.commit()
                db.refresh(business_user)
                
                _logger.info(f"BusinessUser pre-creado: {email} para negocio {business_id} con rol {role.value}")
                return business_user
                
        except IntegrityError as e:
            db.rollback()
            _logger.error(f"Error de integridad asignando usuario: {str(e)}")
            return None
        except Exception as e:
            db.rollback()
            _logger.error(f"Error asignando usuario a negocio: {str(e)}")
            return None
    
    @staticmethod
    def remove_user_from_business(
        db: Session,
        user_id: int,
        removed_by_user_id: Optional[int] = None
    ) -> bool:
        """
        Remueve un usuario de un negocio (lo bloquea para MVP)
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            removed_by_user_id: ID del usuario que hace la remoción
            
        Returns:
            bool: True si es exitoso
        """
        try:
            business_user = db.query(BusinessUser).filter(BusinessUser.id == user_id).first()
            if not business_user:
                _logger.warning(f"BusinessUser no encontrado: {user_id}")
                return False
            
            # En MVP, bloquear en lugar de eliminar (para auditoría)
            business_user.is_blocked = True
            db.commit()
            
            _logger.info(f"BusinessUser bloqueado: {user_id} (por usuario {removed_by_user_id})")
            return True
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error removiendo BusinessUser {user_id}: {str(e)}")
            return False
    
    @staticmethod
    def get_business_users(
        db: Session,
        business_id: int,
        include_blocked: bool = False
    ) -> List[BusinessUser]:
        """
        Obtiene todos los usuarios de un negocio
        
        Args:
            db: Sesión de base de datos
            business_id: ID del negocio
            include_blocked: Si incluir usuarios bloqueados
            
        Returns:
            List[BusinessUser]: Lista de usuarios del negocio
        """
        try:
            query = db.query(BusinessUser).filter(BusinessUser.business_id == business_id)
            
            if not include_blocked:
                query = query.filter(BusinessUser.is_blocked == False)
            
            return query.all()
            
        except Exception as e:
            _logger.error(f"Error obteniendo usuarios del negocio {business_id}: {str(e)}")
            return []
    
    @staticmethod
    def user_has_access_to_business(
        db: Session,
        user_id: int,
        business_id: int,
        min_role: Optional[BusinessRole] = None
    ) -> bool:
        """
        Verifica si un usuario tiene acceso a un negocio (y opcionalmente un rol mínimo)
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            business_id: ID del negocio
            min_role: Rol mínimo requerido (opcional)
            
        Returns:
            bool: True si tiene acceso
        """
        try:
            business_user = db.query(BusinessUser).filter(
                BusinessUser.id == user_id,
                BusinessUser.business_id == business_id,
                BusinessUser.is_blocked == False
            ).first()
            
            if not business_user:
                return False
            
            # Si es platform admin, tiene acceso automático
            if business_user.is_platform_admin():
                return True
            
            # Verificar rol mínimo si se especifica
            if min_role:
                role_hierarchy = {
                    BusinessRole.EMPLOYEE: 1,
                    BusinessRole.ADMIN: 2,
                    BusinessRole.OWNER: 3
                }
                
                user_level = role_hierarchy.get(business_user.role, 0)
                required_level = role_hierarchy.get(min_role, 0)
                
                return user_level >= required_level
            
            return True
            
        except Exception as e:
            _logger.error(f"Error verificando acceso de usuario {user_id} a negocio {business_id}: {str(e)}")
            return False
    
    @staticmethod
    def get_platform_admins(db: Session) -> List[BusinessUser]:
        """
        Obtiene todos los administradores de plataforma
        
        Args:
            db: Sesión de base de datos
            
        Returns:
            List[BusinessUser]: Lista de administradores de plataforma
        """
        try:
            return db.query(BusinessUser).filter(
                BusinessUser.platform_role == PlatformRole.PLATFORM_ADMIN,
                BusinessUser.is_blocked == False
            ).all()
        except Exception as e:
            _logger.error(f"Error obteniendo administradores de plataforma: {str(e)}")
            return []