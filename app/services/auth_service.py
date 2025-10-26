"""
Servicio de autenticación OAuth y gestión de usuarios
"""
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models.user import User, BusinessRole
from app.models.user_business_role import UserBusinessRole
from app.models.business import Business
from app.core.security import JWTManager
from app.schemas.auth import UserOAuthCreate, TokenResponse, UserOAuthResponse, BusinessRoleInfo
import logging

_logger = logging.getLogger(__name__)

class AuthService:
    """Servicio para autenticación OAuth y gestión de sesiones"""
    
    @staticmethod
    def create_or_get_oauth_user(
        db: Session, 
        google_user_info: Dict[str, Any]
    ) -> User:
        """
        Crea o obtiene un usuario OAuth basado en la información de Google
        
        Args:
            db: Sesión de base de datos
            google_user_info: Información del usuario desde Google
            
        Returns:
            User: Usuario creado o existente
        """
        try:
            google_id = google_user_info["google_id"]
            email = google_user_info["email"]
            
            # Buscar usuario existente por google_id o email
            user = db.query(User).filter(
                (User.google_id == google_id) | (User.email == email)
            ).first()
            
            if user:
                # Actualizar información si el usuario ya existe
                user.google_id = google_id
                user.email = email
                user.name = google_user_info.get("name", user.name)
                user.avatar_url = google_user_info.get("avatar_url", user.avatar_url)
                user.is_oauth_user = True
                user.is_verified = google_user_info.get("email_verified", False)
                
                _logger.info(f"Usuario OAuth actualizado: {email}")
            else:
                # Crear nuevo usuario OAuth
                user = User(
                    google_id=google_id,
                    email=email,
                    name=google_user_info.get("name", ""),
                    avatar_url=google_user_info.get("avatar_url"),
                    is_oauth_user=True,
                    is_verified=google_user_info.get("email_verified", False)
                )
                db.add(user)
                _logger.info(f"Nuevo usuario OAuth creado: {email}")
            
            db.commit()
            db.refresh(user)
            return user
            
        except IntegrityError as e:
            db.rollback()
            _logger.error(f"Error de integridad creando usuario OAuth: {str(e)}")
            raise ValueError("Error creating user: email might already exist")
        except Exception as e:
            db.rollback()
            _logger.error(f"Error creando/obteniendo usuario OAuth: {str(e)}")
            raise
    
    @staticmethod
    def get_user_business_roles(db: Session, user_id: int) -> List[UserBusinessRole]:
        """
        Obtiene todos los roles de negocio de un usuario
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            
        Returns:
            List[UserBusinessRole]: Lista de roles de negocio
        """
        try:
            return db.query(UserBusinessRole).filter(
                UserBusinessRole.user_id == user_id,
                UserBusinessRole.is_active == True
            ).all()
        except Exception as e:
            _logger.error(f"Error obteniendo roles de negocio para usuario {user_id}: {str(e)}")
            return []
    
    @staticmethod
    def format_user_businesses_for_jwt(business_roles: List[UserBusinessRole]) -> List[Dict[str, Any]]:
        """
        Formatea los roles de negocio para incluir en el JWT
        
        Args:
            business_roles: Lista de roles de negocio del usuario
            
        Returns:
            List[Dict]: Lista de negocios con roles para JWT
        """
        return [
            {
                "business_id": role.business_id,
                "business_name": role.business.name if role.business else "",
                "role": role.role.value
            }
            for role in business_roles
            if role.is_active
        ]
    
    @staticmethod
    def create_tokens_for_user(
        db: Session, 
        user: User
    ) -> TokenResponse:
        """
        Crea tokens JWT para un usuario autenticado
        
        Args:
            db: Sesión de base de datos
            user: Usuario autenticado
            
        Returns:
            TokenResponse: Tokens y información del usuario
        """
        try:
            # Obtener roles de negocio del usuario
            business_roles = AuthService.get_user_business_roles(db, user.id)
            
            # Preparar datos para JWT
            jwt_data = {
                "sub": str(user.id),
                "email": user.email,
                "name": user.name,
                "businesses": AuthService.format_user_businesses_for_jwt(business_roles)
            }
            
            # Crear tokens
            access_token = JWTManager.create_access_token(jwt_data)
            refresh_token = JWTManager.create_refresh_token(str(user.id))
            
            # Formatear roles para respuesta
            business_roles_response = [
                BusinessRoleInfo(
                    business_id=role.business_id,
                    business_name=role.business.name if role.business else "",
                    role=role.role,
                    is_active=role.is_active,
                    created_at=role.created_at
                )
                for role in business_roles
            ]
            
            # Crear respuesta
            user_response = UserOAuthResponse(
                id=user.id,
                google_id=user.google_id,
                email=user.email,
                name=user.name,
                avatar_url=user.avatar_url,
                is_verified=user.is_verified,
                is_active=not user.is_blocked,
                created_at=user.created_at,
                last_active=user.last_active,
                business_roles=business_roles_response
            )
            
            return TokenResponse(
                access_token=access_token,
                refresh_token=refresh_token,
                token_type="bearer",
                expires_in=30 * 60,  # 30 minutos en segundos
                user=user_response
            )
            
        except Exception as e:
            _logger.error(f"Error creando tokens para usuario {user.id}: {str(e)}")
            raise
    
    @staticmethod
    def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
        """
        Obtiene un usuario por su ID
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            
        Returns:
            Optional[User]: Usuario si existe
        """
        try:
            return db.query(User).filter(
                User.id == user_id,
                User.is_oauth_user == True,
                User.is_blocked == False
            ).first()
        except Exception as e:
            _logger.error(f"Error obteniendo usuario {user_id}: {str(e)}")
            return None
    
    @staticmethod
    def refresh_user_token(
        db: Session, 
        refresh_token: str
    ) -> Optional[TokenResponse]:
        """
        Renueva un access token usando un refresh token
        
        Args:
            db: Sesión de base de datos
            refresh_token: Refresh token válido
            
        Returns:
            Optional[TokenResponse]: Nuevos tokens si el refresh token es válido
        """
        try:
            # Verificar refresh token
            payload = JWTManager.verify_token(refresh_token)
            if not payload or payload.get("type") != "refresh":
                _logger.warning("Refresh token inválido")
                return None
            
            user_id = int(payload.get("sub"))
            user = AuthService.get_user_by_id(db, user_id)
            
            if not user:
                _logger.warning(f"Usuario no encontrado para refresh token: {user_id}")
                return None
            
            # Crear nuevos tokens
            return AuthService.create_tokens_for_user(db, user)
            
        except Exception as e:
            _logger.error(f"Error renovando token: {str(e)}")
            return None
    
    @staticmethod
    def validate_user_business_access(
        db: Session, 
        user_id: int, 
        business_id: int,
        required_roles: Optional[List[BusinessRole]] = None
    ) -> bool:
        """
        Valida si un usuario tiene acceso a un negocio específico
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            business_id: ID del negocio
            required_roles: Roles requeridos (opcional)
            
        Returns:
            bool: True si tiene acceso, False si no
        """
        try:
            query = db.query(UserBusinessRole).filter(
                UserBusinessRole.user_id == user_id,
                UserBusinessRole.business_id == business_id,
                UserBusinessRole.is_active == True
            )
            
            if required_roles:
                query = query.filter(UserBusinessRole.role.in_(required_roles))
            
            role = query.first()
            return role is not None
            
        except Exception as e:
            _logger.error(f"Error validando acceso de usuario {user_id} a negocio {business_id}: {str(e)}")
            return False
    
