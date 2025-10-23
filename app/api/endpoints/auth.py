"""
Endpoints de autenticación OAuth con Google
"""
from fastapi import APIRouter, Request, HTTPException, Depends, status
from fastapi.responses import RedirectResponse, JSONResponse
from sqlalchemy.orm import Session
from app.database import get_database
from app.core.oauth import get_authorization_url, exchange_code_for_token, get_oauth_client
from app.services.auth_service import AuthService
from app.schemas.auth import TokenResponse, GoogleOAuthCallback
from app.api.dependencies.auth import get_current_user
from app.models.user import User
import logging

_logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/auth",
    tags=["authentication"]
)

@router.get("/login")
async def login_with_google(request: Request):
    """
    Inicia el flujo de autenticación OAuth con Google
    
    Returns:
        RedirectResponse: Redirección a Google OAuth
    """
    try:
        authorization_url, state = await get_authorization_url(request)
        
        # Guardar state en sesión (en producción, usar Redis o base de datos)
        # Por ahora, confiamos en el state que maneja authlib
        
        _logger.info("Iniciando flujo OAuth con Google")
        return RedirectResponse(url=authorization_url)
    
    except Exception as e:
        _logger.error(f"Error iniciando login OAuth: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error initiating OAuth login"
        )

@router.get("/google/callback")
async def google_oauth_callback(
    request: Request,
    code: str = None,
    state: str = None,
    error: str = None,
    db: Session = Depends(get_database)
):
    """
    Callback de Google OAuth - procesa la respuesta de autorización
    
    Args:
        request: Request de FastAPI
        code: Código de autorización de Google
        state: State token para validación CSRF
        error: Error de OAuth si existe
        db: Sesión de base de datos
        
    Returns:
        JSONResponse: Tokens JWT y información del usuario
    """
    # Verificar si hay error en OAuth
    if error:
        _logger.warning(f"Error en OAuth callback: {error}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"OAuth error: {error}"
        )
    
    if not code:
        _logger.warning("Callback OAuth sin código de autorización")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Authorization code not provided"
        )
    
    try:
        # Intercambiar código por token y obtener info del usuario
        oauth_data = await exchange_code_for_token(request, code)
        user_info = oauth_data["user_info"]
        
        # Validar que el email esté verificado
        if not user_info.get("email_verified", False):
            _logger.warning(f"Email no verificado para usuario: {user_info.get('email')}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email not verified with Google"
            )
        
        # Crear o actualizar usuario en la base de datos
        user = AuthService.create_or_get_oauth_user(db, user_info)
        
        # Generar tokens JWT
        token_response = AuthService.create_tokens_for_user(db, user)
        
        _logger.info(f"Login OAuth exitoso para: {user.email}")
        
        # En desarrollo, retornar JSON directo
        # En producción, considerar redireccionar a frontend con tokens
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "message": "Login successful",
                "access_token": token_response.access_token,
                "refresh_token": token_response.refresh_token,
                "token_type": token_response.token_type,
                "expires_in": token_response.expires_in,
                "user": {
                    "id": token_response.user.id,
                    "email": token_response.user.email,
                    "name": token_response.user.name,
                    "avatar_url": token_response.user.avatar_url,
                    "business_roles": [
                        {
                            "business_id": role.business_id,
                            "business_name": role.business_name,
                            "role": role.role.value
                        }
                        for role in token_response.user.business_roles
                    ]
                }
            }
        )
    
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error procesando callback OAuth: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error processing OAuth callback"
        )

@router.post("/refresh")
async def refresh_access_token(
    refresh_token: str,
    db: Session = Depends(get_database)
):
    """
    Renueva un access token usando un refresh token
    
    Args:
        refresh_token: Refresh token válido
        db: Sesión de base de datos
        
    Returns:
        TokenResponse: Nuevos tokens
    """
    try:
        token_response = AuthService.refresh_user_token(db, refresh_token)
        
        if not token_response:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        _logger.info("Token renovado exitosamente")
        return token_response
    
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error renovando token: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error refreshing token"
        )

@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_user)
):
    """
    Cierra la sesión del usuario actual
    
    Args:
        current_user: Usuario autenticado
        
    Returns:
        Dict: Confirmación de logout
    """
    try:
        # En una implementación completa, aquí se invalidarían los tokens
        # (agregar tokens a una blacklist en Redis)
        
        _logger.info(f"Logout para usuario: {current_user.email}")
        
        return {
            "message": "Logged out successfully",
            "logged_out_user": current_user.email
        }
    
    except Exception as e:
        _logger.error(f"Error en logout: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error during logout"
        )

@router.get("/me")
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    """
    Obtiene información del usuario autenticado
    
    Args:
        current_user: Usuario autenticado
        db: Sesión de base de datos
        
    Returns:
        Dict: Información del usuario y sus roles de negocio
    """
    try:
        # Obtener roles de negocio actualizados
        business_roles = AuthService.get_user_business_roles(db, current_user.id)
        
        return {
            "user": {
                "id": current_user.id,
                "email": current_user.email,
                "name": current_user.name,
                "avatar_url": current_user.avatar_url,
                "is_verified": current_user.is_verified,
                "created_at": current_user.created_at,
                "last_active": current_user.last_active,
                "business_roles": [
                    {
                        "business_id": role.business_id,
                        "business_name": role.business.name if role.business else "",
                        "role": role.role.value,
                        "is_active": role.is_active,
                        "created_at": role.created_at
                    }
                    for role in business_roles
                ]
            }
        }
    
    except Exception as e:
        _logger.error(f"Error obteniendo información de usuario: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving user information"
        )

@router.get("/check")
async def check_auth_status(
    current_user: User = Depends(get_current_user)
):
    """
    Endpoint simple para verificar si el usuario está autenticado
    
    Args:
        current_user: Usuario autenticado
        
    Returns:
        Dict: Estado de autenticación
    """
    return {
        "authenticated": True,
        "user_id": current_user.id,
        "email": current_user.email,
        "name": current_user.name
    }