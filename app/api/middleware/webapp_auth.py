"""
Middleware y helpers para autenticación de webapp
"""
from functools import wraps
from typing import Callable, Any
from fastapi import Request, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
import logging

from app.api.dependencies.auth import get_current_user_webapp
from app.services.user_business_service import UserBusinessService
from app.models.user import User, BusinessRole

_logger = logging.getLogger(__name__)


def require_webapp_auth_redirect(func: Callable) -> Callable:
    """
    Decorator para rutas webapp que redirige usuarios no autenticados al login
    """
    @wraps(func)
    async def wrapper(*args, **kwargs):
        # Buscar request y db en los argumentos
        request = None
        db = None
        
        for arg in args:
            if isinstance(arg, Request):
                request = arg
                break
        
        # Si no se encuentra request en args, buscar en kwargs
        if not request and 'request' in kwargs:
            request = kwargs['request']
            
        for key, value in kwargs.items():
            if key == 'db' or (hasattr(value, 'bind') and hasattr(value, 'query')):
                db = value
                break
        
        if not request or not db:
            _logger.error("No se pudo encontrar request o db en los parámetros")
            return await func(*args, **kwargs)
        
        # Verificar autenticación
        user = await get_current_user_webapp(request, db)
        if not user:
            # Usuario no autenticado, redirigir a login
            current_url = str(request.url)
            login_url = f"/api/v1/auth/login?next={current_url}"
            return RedirectResponse(url=login_url, status_code=302)
        
        # Agregar usuario a kwargs para que esté disponible en la función
        kwargs['current_user'] = user
        
        return await func(*args, **kwargs)
    
    return wrapper


def require_business_access(min_role: BusinessRole = BusinessRole.EMPLOYEE):
    """
    Decorator factory para verificar acceso a negocio específico
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Buscar parámetros necesarios
            request = kwargs.get('request')
            db = kwargs.get('db') 
            business_id = kwargs.get('business_id')
            current_user = kwargs.get('current_user')
            
            if not all([request, db, business_id, current_user]):
                _logger.error("Parámetros faltantes para verificación de acceso a negocio")
                return await func(*args, **kwargs)
            
            # Verificar acceso al negocio
            user_business_service = UserBusinessService()
            
            # Verificar acceso básico
            has_access = user_business_service.user_has_access_to_business(
                db, current_user.id, business_id
            )
            
            if not has_access:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"No tienes acceso al negocio {business_id}"
                )
            
            # Verificar rol mínimo
            has_role = user_business_service.user_has_role_in_business(
                db, current_user.id, business_id, min_role
            )
            
            if not has_role:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Permisos insuficientes para el negocio {business_id}. Se requiere: {min_role.value}"
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator


class WebAppAuthHelper:
    """
    Helper class para manejar autenticación en endpoints webapp
    """
    
    @staticmethod
    async def check_user_and_business_access(
        request: Request,
        db: Session,
        business_id: int,
        min_role: BusinessRole = BusinessRole.EMPLOYEE
    ) -> tuple[User, dict | None]:
        """
        Verifica autenticación y acceso a negocio.
        
        Returns:
            tuple: (User, error_response) donde error_response es None si todo está OK
        """
        # Verificar autenticación
        user = await get_current_user_webapp(request, db)
        if not user:
            login_url = f"/api/v1/auth/login?next={request.url}"
            error_response = RedirectResponse(url=login_url, status_code=302)
            return None, error_response
        
        # Verificar acceso al negocio
        user_business_service = UserBusinessService()
        has_access = user_business_service.user_has_access_to_business(
            db, user.id, business_id
        )
        
        if not has_access:
            error_response = {
                "template": "error_access.html",
                "context": {
                    "request": request,
                    "error": "No tienes acceso a este negocio",
                    "error_code": 403,
                    "user": user
                }
            }
            return user, error_response
        
        # Verificar rol mínimo
        if min_role != BusinessRole.EMPLOYEE:
            has_role = user_business_service.user_has_role_in_business(
                db, user.id, business_id, min_role
            )
            
            if not has_role:
                error_response = {
                    "template": "error_access.html",
                    "context": {
                        "request": request,
                        "error": f"Necesitas permisos de {min_role.value} para acceder a este recurso",
                        "error_code": 403,
                        "user": user
                    }
                }
                return user, error_response
        
        return user, None