"""
Dependencies de autenticación para FastAPI
"""
from typing import Optional
from fastapi import Depends, HTTPException, status, Request, Query
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from app.database import get_database
from app.core.security import JWTManager
from app.models.business_user import BusinessUser, BusinessRole, PlatformRole
from app.services.auth_service import AuthService
import logging

_logger = logging.getLogger(__name__)

# Esquema de seguridad Bearer Token
security = HTTPBearer()

# Dependency unificada para autenticación
async def get_current_user(
    request: Request,
    db: Session = Depends(get_database),
    require_auth: bool = True
) -> Optional[BusinessUser]:
    """
    Dependency unificada para autenticación - funciona para webapp (cookies) y API (Bearer token).
    
    Args:
        request: Request de FastAPI
        db: Sesión de base de datos
        require_auth: Si True, lanza HTTPException cuando no hay auth. Si False, retorna None.
    
    Returns:
        BusinessUser si autenticado, None si no autenticado y require_auth=False
    """
    try:
        # Intentar obtener token - primero de cookies (webapp), luego de Authorization header (API)
        access_token = request.cookies.get("access_token")
        
        if not access_token:
            # Si no hay cookie, intentar Authorization header
            authorization = request.headers.get("Authorization")
            if authorization and authorization.startswith("Bearer "):
                access_token = authorization.split(" ")[1]
        
        if not access_token:
            if require_auth:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Missing access token",
                    headers={"WWW-Authenticate": "Bearer"}
                )
            else:
                _logger.info("🔒 No hay access token - será manejado por TokenManager frontend")
                return None
        
        # Verificar access token
        payload = JWTManager.verify_token(access_token)
        
        if payload is None:
            if require_auth:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired token",
                    headers={"WWW-Authenticate": "Bearer"}
                )
            else:
                _logger.info("🔒 Access token expirado/inválido - TokenManager frontend se activará")
                return None
        
        # Obtener usuario
        user_id = payload.get("sub")
        if user_id is None:
            if require_auth:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token payload",
                    headers={"WWW-Authenticate": "Bearer"}
                )
            else:
                _logger.warning("Token válido pero sin user ID")
                return None
        
        business_user = AuthService.get_user_by_id(db, int(user_id))
        if not business_user or business_user.is_blocked:
            if require_auth:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found or blocked",
                    headers={"WWW-Authenticate": "Bearer"}
                )
            else:
                return None
        
        return business_user
    
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error in get_current_user: {e}")
        if require_auth:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication failed",
                headers={"WWW-Authenticate": "Bearer"}
            )
        else:
            return None


# Aliases para compatibilidad
async def get_current_user_webapp(
    request: Request,
    db: Session = Depends(get_database)
) -> Optional[BusinessUser]:
    """Alias para webapp - retorna None si no autenticado (no lanza excepción)"""
    return await get_current_user(request, db, require_auth=False)


async def require_webapp_auth(
    request: Request,
    db: Session = Depends(get_database)
) -> BusinessUser:
    """Dependency que requiere autenticación para webapp - lanza HTTPException si no autenticado"""
    return await get_current_user(request, db, require_auth=True)


async def require_platform_admin(
    current_user: BusinessUser = Depends(require_webapp_auth)
) -> BusinessUser:
    """Dependency for platform-level API endpoints: 401 if not authenticated, 403 if not a platform admin"""
    if not current_user.is_platform_admin():
        _logger.warning(f"Platform admin endpoint denied to user {current_user.id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform admin only"
        )
    return current_user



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
            business_user: BusinessUser = Depends(require_webapp_auth),
            db: Session = Depends(get_database)
        ) -> tuple[BusinessUser, int]:
            """
            Retorna tupla (business_user, business_id) si el acceso es válido.
            """
            # Si es usuario de plataforma (PLATFORM_ADMIN), dar acceso automático
            if business_user.is_platform_admin():
                _logger.info(f"🔑 PLATFORM ACCESS: {business_user.email} ({business_user.platform_role.value}) → Business {business_id} [Required: {min_role.value}]")
                return business_user, business_id
            
            # Para usuarios regulares: verificar que sea SU negocio y tenga el rol adecuado
            if business_user.business_id != business_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied to business {business_id}. You can only access your assigned business."
                )
            
            # Verificar rol mínimo requerido en SU negocio
            role_hierarchy = {
                BusinessRole.EMPLOYEE: 1,
                BusinessRole.ADMIN: 2, 
                BusinessRole.OWNER: 3
            }
            
            if role_hierarchy.get(business_user.role, 0) < role_hierarchy.get(min_role, 0):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Insufficient permissions for business {business_id}. Required: {min_role.value}, Current: {business_user.role.value}"
                )
            
            return business_user, business_id
        
        return _dependency
    
    @staticmethod
    def _create_business_access_dependency_with_redirect(min_role: BusinessRole):
        """
        Crea dependency que redirige al login si no está autenticado.
        """
        def _dependency(
            request: Request,
            business_id: int = Query(..., description="ID del negocio"),
            business_user: Optional[BusinessUser] = Depends(get_current_user_webapp),
            db: Session = Depends(get_database)
        ) -> tuple[BusinessUser, int]:
            """
            Retorna tupla (business_user, business_id) si el acceso es válido.
            Redirige al login si no está autenticado.
            """
            # Si no hay usuario, redirigir al login
            if not business_user:
                current_path = request.url.path
                login_url = f"/api/v1/auth/login?next={current_path}"
                raise HTTPException(
                    status_code=status.HTTP_302_FOUND,
                    detail="Redirecting to login",
                    headers={"Location": login_url}
                )
            
            # Si es usuario de plataforma (PLATFORM_ADMIN), dar acceso automático
            if business_user.is_platform_admin():
                _logger.info(f"Usuario {business_user.email} accediendo como {business_user.platform_role.value} a negocio {business_id}")
                return business_user, business_id
            
            # Para usuarios regulares: verificar que sea SU negocio y tenga el rol adecuado
            if business_user.business_id != business_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied to business {business_id}. You can only access your assigned business."
                )
            
            # Verificar rol mínimo requerido
            role_hierarchy = {
                BusinessRole.EMPLOYEE: 1,
                BusinessRole.ADMIN: 2, 
                BusinessRole.OWNER: 3
            }
            
            if role_hierarchy.get(business_user.role, 0) < role_hierarchy.get(min_role, 0):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Insufficient permissions for business {business_id}. Required: {min_role.value}, Current: {business_user.role.value}"
                )
            
            return business_user, business_id
        
        return _dependency
    
def verify_business_access_or_raise(
    business_user: BusinessUser, 
    business_id: int, 
    db: Session, 
    min_role: BusinessRole = BusinessRole.EMPLOYEE
):
    """Verifica acceso a negocio y lanza HTTPException si no autorizado"""
    if business_user.is_platform_admin():
        _logger.info(f"Platform user {business_user.email} accessing business {business_id}")
        return
    
    # Para usuarios regulares: verificar que sea SU negocio y tenga el rol adecuado
    if business_user.business_id != business_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied to business {business_id}. You can only access your assigned business."
        )
    
    # Verificar rol mínimo requerido
    role_hierarchy = {
        BusinessRole.EMPLOYEE: 1,
        BusinessRole.ADMIN: 2, 
        BusinessRole.OWNER: 3
    }
    
    if role_hierarchy.get(business_user.role, 0) < role_hierarchy.get(min_role, 0):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient permissions for business {business_id}. Required: {min_role.value}, Current: {business_user.role.value}"
        )