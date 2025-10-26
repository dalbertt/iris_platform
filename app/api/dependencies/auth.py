"""
Dependencies de autenticación para FastAPI
"""
from typing import Optional, Callable
from fastapi import Depends, HTTPException, status, Request, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app.database import get_database
from app.core.security import JWTManager
from app.models.user import User, BusinessRole, PlatformRole
from app.services.auth_service import AuthService
from app.services.user_business_service import UserBusinessService
import logging

_logger = logging.getLogger(__name__)

# Esquema de seguridad Bearer Token
security = HTTPBearer()

async def get_current_user_from_session(
    request: Request,
    db: Session = Depends(get_database)
) -> Optional[User]:
    """
    Dependency alternativo para obtener usuario desde sesión OAuth (cookies)
    
    Args:
        request: Request con sesión
        db: Sesión de base de datos
        
    Returns:
        Optional[User]: Usuario autenticado o None
    """
    try:
        # Verificar si hay sesión OAuth
        if not hasattr(request, 'session'):
            return None
        
        # Buscar JWT en la sesión
        session_token = request.session.get('access_token')
        if not session_token:
            return None
        
        # Verificar token JWT
        payload = JWTManager.verify_token(session_token)
        if payload is None:
            return None
        
        user_id = payload.get("sub")
        if user_id is None:
            return None
        
        # Buscar usuario en base de datos
        user = AuthService.get_user_by_id(db, int(user_id))
        return user
    
    except Exception as e:
        _logger.error(f"Error obteniendo usuario desde sesión: {str(e)}")
        return None

async def get_current_user_flexible(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_database)
) -> User:
    """
    Dependency flexible que acepta tanto Bearer token como sesión OAuth
    
    Args:
        request: Request con posible sesión
        credentials: Token Bearer opcional
        db: Sesión de base de datos
        
    Returns:
        User: Usuario autenticado
        
    Raises:
        HTTPException: Si no está autenticado
    """
    user = None
    
    # Primero intentar con Bearer token
    if credentials:
        try:
            payload = JWTManager.verify_token(credentials.credentials)
            if payload:
                user_id = payload.get("sub")
                if user_id:
                    user = AuthService.get_user_by_id(db, int(user_id))
        except Exception:
            pass
    
    # Si no hay Bearer token, intentar con sesión
    if not user:
        user = await get_current_user_from_session(request, db)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return user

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


# Dependencies específicas para webapp
async def get_current_user_webapp(
    request: Request,
    db: Session = Depends(get_database)
) -> Optional[User]:
    """
    Dependency simplificada para webapp - solo valida tokens, NO refresca automáticamente.
    El TokenManager de frontend maneja todos los refreshes vía 401 responses.
    """
    try:
        # Primero intentar obtener token de cookie
        access_token = request.cookies.get("access_token")
        
        if not access_token:
            # Si no hay cookie, intentar Authorization header
            authorization = request.headers.get("Authorization")
            if authorization and authorization.startswith("Bearer "):
                access_token = authorization.split(" ")[1]
        
        if not access_token:
            # No hay access token - retornar None (causará 401 → TokenManager se activa)
            _logger.info("🔒 No hay access token - será manejado por TokenManager frontend")
            return None
        
        # Verificar access token directamente (sin refresh proactivo)
        payload = JWTManager.verify_token(access_token)
        
        if payload is None:
            # Token inválido/expirado - retornar None (causará 401 → TokenManager refresca)
            _logger.info("🔒 Access token expirado/inválido - TokenManager frontend se activará")
            return None
        
        # Token válido, obtener usuario
        user_id = payload.get("sub")
        if user_id is None:
            _logger.warning("Token válido pero sin user ID")
            return None
        
        user = AuthService.get_user_by_id(db, int(user_id))
        if user and not user.is_blocked:
            return user
        
        return None
    
    except Exception as e:
        _logger.error(f"Error obteniendo usuario webapp: {e}")
        return None

# NOTA: Función _try_refresh_token ya NO se usa en el enfoque Frontend Puro
# El TokenManager de JavaScript maneja todos los refreshes vía endpoint /auth/refresh
# Mantenemos la función comentada por si se necesita en el futuro

# async def _try_refresh_token(request: Request, db: Session, refresh_token: str) -> Optional[User]:
#     """
#     [DEPRECATED] Función de refresh automático movida al frontend (TokenManager)
#     El refresh ahora se maneja vía JavaScript interceptando respuestas 401
#     """
#     pass


def require_webapp_auth(
    user: Optional[User] = Depends(get_current_user_webapp)
) -> User:
    """
    Dependency que requiere autenticación para webapp.
    Lanza HTTPException si no está autenticado.
    """
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )
    return user

async def require_webapp_auth_or_redirect(
    request: Request,
    user: Optional[User] = Depends(get_current_user_webapp)
) -> User:
    """
    Dependency que requiere autenticación y redirige al login si no está autenticado
    """
    if user is None:
        # Construir URL de redirección
        current_url = str(request.url)
        login_url = f"/api/v1/auth/login?next={current_url}"
        raise HTTPException(
            status_code=status.HTTP_302_FOUND,
            detail="Redirecting to login",
            headers={"Location": login_url}
        )
    return user


def verify_business_access(
    business_id: int,
    min_role: BusinessRole = BusinessRole.EMPLOYEE
):
    """
    Factory function que retorna dependency para verificar acceso a negocio específico.
    """
    def _verify_access(
        user: User = Depends(require_webapp_auth),
        db: Session = Depends(get_database)
    ) -> User:
        """
        Verifica que el usuario tenga acceso al negocio con el rol mínimo requerido.
        """
        user_business_service = UserBusinessService()
        
        # Verificar si el usuario tiene acceso al negocio
        has_access = user_business_service.user_has_role_in_business(
            db, user.id, business_id
        )
        
        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied to business {business_id}"
            )
        
        # Verificar rol si se especifica
        if min_role != BusinessRole.EMPLOYEE:
            has_role = user_business_service.user_has_role_in_business(
                db, user.id, business_id, min_role
            )
            
            if not has_role:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Insufficient permissions for business {business_id}. Required: {min_role.value}"
                )
        
        return user
    
    return _verify_access


class BusinessAccessDep:
    """
    Clase helper para crear dependencies de acceso a negocio desde query params.
    """
    
    @staticmethod
    def employee_access():
        """Dependency para acceso nivel EMPLOYEE (lectura básica)"""
        return BusinessAccessDep._create_business_access_dependency(BusinessRole.EMPLOYEE)
    
    @staticmethod
    def admin_access():
        """Dependency para acceso nivel ADMIN (gestión operativa)"""
        return BusinessAccessDep._create_business_access_dependency(BusinessRole.ADMIN)
    
    @staticmethod
    def owner_access():
        """Dependency para acceso nivel OWNER (control total)"""
        return BusinessAccessDep._create_business_access_dependency(BusinessRole.OWNER)
    
    @staticmethod
    def employee_access_with_redirect():
        """Dependency para acceso nivel EMPLOYEE que redirige al login si no está autenticado"""
        return BusinessAccessDep._create_business_access_dependency_with_redirect(BusinessRole.EMPLOYEE)
    
    @staticmethod
    def admin_access_with_redirect():
        """Dependency para acceso nivel ADMIN que redirige al login si no está autenticado"""
        return BusinessAccessDep._create_business_access_dependency_with_redirect(BusinessRole.ADMIN)
    
    @staticmethod
    def owner_access_with_redirect():
        """Dependency para acceso nivel OWNER que redirige al login si no está autenticado"""
        return BusinessAccessDep._create_business_access_dependency_with_redirect(BusinessRole.OWNER)
    
    @staticmethod
    def _create_business_access_dependency(min_role: BusinessRole):
        """
        Crea dependency que extrae business_id de query params y verifica acceso.
        Considera roles de plataforma para acceso especial.
        """
        def _dependency(
            business_id: int = Query(..., description="ID del negocio"),
            user: User = Depends(require_webapp_auth),
            db: Session = Depends(get_database)
        ) -> tuple[User, int]:
            """
            Retorna tupla (user, business_id) si el acceso es válido.
            """
            # Si es usuario de plataforma (PLATFORM_OWNER/ADMIN), dar acceso automático
            if user.can_access_any_business():
                _logger.info(f"Usuario {user.email} accediendo como {user.platform_role.value} a negocio {business_id}")
                return user, business_id
            
            user_business_service = UserBusinessService()
            
            # Verificar rol mínimo requerido
            has_role = user_business_service.user_has_role_in_business(
                db, user.id, business_id, min_role
            )
            
            if not has_role:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Insufficient permissions for business {business_id}. Required: {min_role.value}"
                )
            
            return user, business_id
        
        return _dependency
    
    @staticmethod
    def _create_business_access_dependency_with_redirect(min_role: BusinessRole):
        """
        Crea dependency que redirige al login si no está autenticado.
        """
        def _dependency(
            request: Request,
            business_id: int = Query(..., description="ID del negocio"),
            user: Optional[User] = Depends(get_current_user_webapp),
            db: Session = Depends(get_database)
        ) -> tuple[User, int]:
            """
            Retorna tupla (user, business_id) si el acceso es válido.
            Redirige al login si no está autenticado.
            """
            # Si no hay usuario, redirigir al login
            if not user:
                current_url = str(request.url)
                login_url = f"/api/v1/auth/login?next={current_url}"
                raise HTTPException(
                    status_code=status.HTTP_302_FOUND,
                    detail="Redirecting to login",
                    headers={"Location": login_url}
                )
            
            # Si es usuario de plataforma (PLATFORM_OWNER/ADMIN), dar acceso automático
            if user.can_access_any_business():
                _logger.info(f"Usuario {user.email} accediendo como {user.platform_role.value} a negocio {business_id}")
                return user, business_id
            
            user_business_service = UserBusinessService()
            
            # Verificar rol mínimo requerido
            has_role = user_business_service.user_has_role_in_business(
                db, user.id, business_id, min_role
            )
            
            if not has_role:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Insufficient permissions for business {business_id}. Required: {min_role.value}"
                )
            
            return user, business_id
        
        return _dependency
    
def verify_business_access_or_raise(
    user: User, 
    business_id: int, 
    db: Session, 
    min_role: BusinessRole = BusinessRole.EMPLOYEE
):
    """Verifica acceso a negocio y lanza HTTPException si no autorizado"""
    if user.can_access_any_business():
        _logger.info(f"Platform user {user.email} accessing business {business_id}")
        return
    
    user_business_service = UserBusinessService()
    has_access = user_business_service.user_has_role_in_business(
        db, user.id, business_id, min_role
    )
    
    if not has_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient permissions for business {business_id}. Required: {min_role.value}"
        )