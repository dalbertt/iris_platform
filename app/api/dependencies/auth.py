"""
Dependencies de autenticación para FastAPI
"""
from typing import Optional
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_database
from app.core.security import JWTManager
from app.models.user import User, BusinessRole
from app.services.auth_service import AuthService
from app.services.user_business_service import UserBusinessService
import logging

_logger = logging.getLogger(__name__)

# Esquema de seguridad Bearer Token
security = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_database)
) -> User:
    """
    Dependency para obtener el usuario actual autenticado
    
    Args:
        credentials: Token Bearer del header
        db: Sesión de base de datos
        
    Returns:
        User: Usuario autenticado
        
    Raises:
        HTTPException: Si el token es inválido o el usuario no existe
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        # Verificar token JWT
        payload = JWTManager.verify_token(credentials.credentials)
        if payload is None:
            _logger.warning("Token JWT inválido")
            raise credentials_exception
        
        user_id = payload.get("sub")
        if user_id is None:
            _logger.warning("Token JWT sin subject")
            raise credentials_exception
        
        # Buscar usuario en base de datos
        user = AuthService.get_user_by_id(db, int(user_id))
        if user is None:
            _logger.warning(f"Usuario no encontrado: {user_id}")
            raise credentials_exception
        
        return user
    
    except ValueError:
        _logger.warning("User ID inválido en token")
        raise credentials_exception
    except Exception as e:
        _logger.error(f"Error validando usuario: {str(e)}")
        raise credentials_exception

async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Dependency para obtener el usuario actual activo (no bloqueado)
    
    Args:
        current_user: Usuario del token
        
    Returns:
        User: Usuario activo
        
    Raises:
        HTTPException: Si el usuario está bloqueado
    """
    if current_user.is_blocked:
        _logger.warning(f"Usuario bloqueado intentó acceso: {current_user.email}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )
    return current_user

class BusinessAccessValidator:
    """Validador de acceso a negocios específicos"""
    
    def __init__(
        self, 
        required_roles: Optional[list[BusinessRole]] = None,
        allow_any_role: bool = True
    ):
        """
        Inicializa el validador de acceso a negocio
        
        Args:
            required_roles: Lista de roles requeridos
            allow_any_role: Si permite cualquier rol activo
        """
        self.required_roles = required_roles or []
        self.allow_any_role = allow_any_role
    
    def __call__(
        self,
        business_id: int,
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_database)
    ) -> User:
        """
        Valida que el usuario tenga acceso al negocio especificado
        
        Args:
            business_id: ID del negocio a validar
            current_user: Usuario autenticado
            db: Sesión de base de datos
            
        Returns:
            User: Usuario con acceso validado
            
        Raises:
            HTTPException: Si no tiene acceso al negocio
        """
        # Verificar acceso al negocio
        if self.required_roles:
            # Verificar roles específicos
            for required_role in self.required_roles:
                if UserBusinessService.user_has_role_in_business(
                    db, current_user.id, business_id, required_role
                ):
                    return current_user
            
            _logger.warning(
                f"Usuario {current_user.email} sin rol requerido en negocio {business_id}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this business"
            )
        
        elif self.allow_any_role:
            # Verificar cualquier rol activo
            if UserBusinessService.user_has_role_in_business(
                db, current_user.id, business_id
            ):
                return current_user
            
            _logger.warning(
                f"Usuario {current_user.email} sin acceso a negocio {business_id}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this business"
            )
        
        return current_user

# Dependencies pre-configuradas para roles específicos
def require_business_access(business_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_database)) -> User:
    """Requiere cualquier rol activo en el negocio"""
    validator = BusinessAccessValidator(allow_any_role=True)
    return validator(business_id, current_user, db)

def require_business_owner(business_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_database)) -> User:
    """Requiere rol OWNER en el negocio"""
    validator = BusinessAccessValidator(required_roles=[BusinessRole.OWNER])
    return validator(business_id, current_user, db)

def require_business_admin(business_id: int, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_database)) -> User:
    """Requiere rol OWNER o ADMIN en el negocio"""
    validator = BusinessAccessValidator(required_roles=[BusinessRole.OWNER, BusinessRole.ADMIN])
    return validator(business_id, current_user, db)

# Dependency opcional para rutas que pueden funcionar sin autenticación
async def get_optional_current_user(
    request: Request,
    db: Session = Depends(get_database)
) -> Optional[User]:
    """
    Dependency opcional que retorna el usuario si está autenticado
    
    Args:
        request: Request de FastAPI
        db: Sesión de base de datos
        
    Returns:
        Optional[User]: Usuario si está autenticado, None si no
    """
    try:
        authorization = request.headers.get("Authorization")
        if not authorization or not authorization.startswith("Bearer "):
            return None
        
        token = authorization.split(" ")[1]
        payload = JWTManager.verify_token(token)
        
        if payload is None:
            return None
        
        user_id = payload.get("sub")
        if user_id is None:
            return None
        
        user = AuthService.get_user_by_id(db, int(user_id))
        return user if user and not user.is_blocked else None
    
    except Exception:
        return None