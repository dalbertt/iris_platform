"""
Servicio para gestión de permisos de usuarios en negocios
"""
from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models.user import User, BusinessRole
from app.models.user_business_role import UserBusinessRole
from app.models.business import Business
from app.schemas.auth import BusinessRoleAssignment, BusinessRoleUpdate
import logging

_logger = logging.getLogger(__name__)

class UserBusinessService:
    """Servicio para gestionar roles de usuarios en negocios (multi-tenant)"""
    
    @staticmethod
    def assign_user_to_business(
        db: Session,
        user_email: str,
        business_id: int,
        role: BusinessRole,
        assigned_by_user_id: Optional[int] = None
    ) -> Optional[UserBusinessRole]:
        """
        Asigna un usuario a un negocio con un rol específico
        
        Args:
            db: Sesión de base de datos
            user_email: Email del usuario a asignar
            business_id: ID del negocio
            role: Rol a asignar
            assigned_by_user_id: ID del usuario que hace la asignación
            
        Returns:
            Optional[UserBusinessRole]: Rol asignado si es exitoso
        """
        try:
            # Buscar usuario por email
            user = db.query(User).filter(
                User.email == user_email,
                User.is_oauth_user == True
            ).first()
            
            if not user:
                _logger.warning(f"Usuario no encontrado: {user_email}")
                return None
            
            # Verificar que el negocio existe
            business = db.query(Business).filter(Business.id == business_id).first()
            if not business:
                _logger.warning(f"Negocio no encontrado: {business_id}")
                return None
            
            # Verificar si ya existe la relación
            existing_role = db.query(UserBusinessRole).filter(
                UserBusinessRole.user_id == user.id,
                UserBusinessRole.business_id == business_id
            ).first()
            
            if existing_role:
                # Actualizar rol existente
                existing_role.role = role
                existing_role.is_active = True
                existing_role.created_by = assigned_by_user_id
                db.commit()
                db.refresh(existing_role)
                
                _logger.info(f"Rol actualizado: {user_email} -> {business.name} como {role.value}")
                return existing_role
            else:
                # Crear nueva asignación
                new_role = UserBusinessRole(
                    user_id=user.id,
                    business_id=business_id,
                    role=role,
                    is_active=True,
                    created_by=assigned_by_user_id
                )
                db.add(new_role)
                db.commit()
                db.refresh(new_role)
                
                _logger.info(f"Usuario asignado: {user_email} -> {business.name} como {role.value}")
                return new_role
                
        except IntegrityError as e:
            db.rollback()
            _logger.error(f"Error de integridad asignando usuario: {str(e)}")
            return None
        except Exception as e:
            db.rollback()
            _logger.error(f"Error asignando usuario a negocio: {str(e)}")
            return None
    
    @staticmethod
    def update_user_role(
        db: Session,
        user_id: int,
        business_id: int,
        new_role: BusinessRole,
        updated_by_user_id: Optional[int] = None
    ) -> Optional[UserBusinessRole]:
        """
        Actualiza el rol de un usuario en un negocio
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            business_id: ID del negocio
            new_role: Nuevo rol a asignar
            updated_by_user_id: ID del usuario que hace la actualización
            
        Returns:
            Optional[UserBusinessRole]: Rol actualizado si es exitoso
        """
        try:
            role = db.query(UserBusinessRole).filter(
                UserBusinessRole.user_id == user_id,
                UserBusinessRole.business_id == business_id
            ).first()
            
            if not role:
                _logger.warning(f"Rol no encontrado para usuario {user_id} en negocio {business_id}")
                return None
            
            role.role = new_role
            role.created_by = updated_by_user_id
            db.commit()
            db.refresh(role)
            
            _logger.info(f"Rol actualizado: usuario {user_id} en negocio {business_id} -> {new_role.value}")
            return role
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error actualizando rol de usuario: {str(e)}")
            return None
    
    @staticmethod
    def remove_user_from_business(
        db: Session,
        user_id: int,
        business_id: int,
        removed_by_user_id: Optional[int] = None
    ) -> bool:
        """
        Remueve un usuario de un negocio (desactiva el rol)
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            business_id: ID del negocio
            removed_by_user_id: ID del usuario que hace la remoción
            
        Returns:
            bool: True si es exitoso
        """
        try:
            role = db.query(UserBusinessRole).filter(
                UserBusinessRole.user_id == user_id,
                UserBusinessRole.business_id == business_id
            ).first()
            
            if not role:
                _logger.warning(f"Rol no encontrado para usuario {user_id} en negocio {business_id}")
                return False
            
            # Desactivar en lugar de eliminar (para auditoría)
            role.is_active = False
            role.created_by = removed_by_user_id
            db.commit()
            
            _logger.info(f"Usuario removido: usuario {user_id} de negocio {business_id}")
            return True
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error removiendo usuario de negocio: {str(e)}")
            return False
    
    @staticmethod
    def get_business_users(
        db: Session,
        business_id: int,
        include_inactive: bool = False
    ) -> List[UserBusinessRole]:
        """
        Obtiene todos los usuarios de un negocio
        
        Args:
            db: Sesión de base de datos
            business_id: ID del negocio
            include_inactive: Si incluir usuarios inactivos
            
        Returns:
            List[UserBusinessRole]: Lista de usuarios con roles
        """
        try:
            query = db.query(UserBusinessRole).filter(
                UserBusinessRole.business_id == business_id
            )
            
            if not include_inactive:
                query = query.filter(UserBusinessRole.is_active == True)
            
            return query.all()
            
        except Exception as e:
            _logger.error(f"Error obteniendo usuarios de negocio {business_id}: {str(e)}")
            return []
    
    @staticmethod
    def get_user_businesses(
        db: Session,
        user_id: int,
        include_inactive: bool = False
    ) -> List[UserBusinessRole]:
        """
        Obtiene todos los negocios de un usuario
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            include_inactive: Si incluir roles inactivos
            
        Returns:
            List[UserBusinessRole]: Lista de negocios con roles
        """
        try:
            query = db.query(UserBusinessRole).filter(
                UserBusinessRole.user_id == user_id
            )
            
            if not include_inactive:
                query = query.filter(UserBusinessRole.is_active == True)
            
            return query.all()
            
        except Exception as e:
            _logger.error(f"Error obteniendo negocios de usuario {user_id}: {str(e)}")
            return []
    
    @staticmethod
    def user_has_role_in_business(
        db: Session,
        user_id: int,
        business_id: int,
        required_role: Optional[BusinessRole] = None
    ) -> bool:
        """
        Verifica si un usuario tiene acceso a un negocio (y opcionalmente un rol específico)
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            business_id: ID del negocio
            required_role: Rol específico requerido (opcional)
            
        Returns:
            bool: True si tiene acceso
        """
        try:
            query = db.query(UserBusinessRole).filter(
                UserBusinessRole.user_id == user_id,
                UserBusinessRole.business_id == business_id,
                UserBusinessRole.is_active == True
            )
            
            if required_role:
                query = query.filter(UserBusinessRole.role == required_role)
            
            return query.first() is not None
            
        except Exception as e:
            _logger.error(f"Error verificando rol de usuario: {str(e)}")
            return False
    
    @staticmethod
    def create_business_owner(
        db: Session,
        user_id: int,
        business_id: int
    ) -> Optional[UserBusinessRole]:
        """
        Asigna un usuario como OWNER de un negocio (para nuevos negocios)
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            business_id: ID del negocio
            
        Returns:
            Optional[UserBusinessRole]: Rol de owner creado
        """
        try:
            # Verificar que el negocio existe
            business = db.query(Business).filter(Business.id == business_id).first()
            if not business:
                return None
            
            # Crear rol de owner
            owner_role = UserBusinessRole(
                user_id=user_id,
                business_id=business_id,
                role=BusinessRole.OWNER,
                is_active=True,
                created_by=user_id  # Se asigna a sí mismo
            )
            
            db.add(owner_role)
            db.commit()
            db.refresh(owner_role)
            
            _logger.info(f"Owner creado: usuario {user_id} para negocio {business_id}")
            return owner_role
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error creando owner de negocio: {str(e)}")
            return None