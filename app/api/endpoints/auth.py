"""
Endpoints de autenticación OAuth con Google
"""
from typing import Optional
from fastapi import APIRouter, Request, HTTPException, Depends, status, Query
from fastapi.responses import RedirectResponse, JSONResponse, HTMLResponse
from sqlalchemy.orm import Session
from app.database import get_database
from app.core.oauth import get_authorization_url, exchange_code_for_token, get_oauth_client
from app.services.auth_service import AuthService
from app.services.invitation_service import InvitationService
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

@router.get("/callback/google")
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
        oauth_data = await exchange_code_for_token(request, code, state)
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
        
        # Procesar invitación pendiente si existe
        next_url = request.query_params.get("next", "/api/v1/webapp/dashboard")
        
        # Verificar si hay una invitación pendiente en la sesión
        if hasattr(request, 'session'):
            pending_token = request.session.get('pending_invitation_token')
            if pending_token:
                try:
                    # Procesar la invitación
                    success, message, assignment = InvitationService.accept_invitation(
                        db, pending_token, user.id
                    )
                    
                    if success:
                        _logger.info(f"Invitación procesada automáticamente tras OAuth: {message}")
                        # Redirigir al dashboard del negocio específico
                        business_id = assignment.business_id
                        next_url = f"/webapp/dashboard?business_id={business_id}&success={message}"
                        # Limpiar token de sesión
                        del request.session['pending_invitation_token']
                    else:
                        _logger.warning(f"Error procesando invitación tras OAuth: {message}")
                        next_url = f"/webapp/dashboard?error={message}"
                        # Limpiar token de sesión incluso si falla
                        del request.session['pending_invitation_token']
                        
                except Exception as e:
                    _logger.error(f"Error procesando invitación pendiente: {str(e)}")
                    next_url = "/webapp/dashboard?error=Error procesando invitación"
                    # Limpiar token de sesión
                    if 'pending_invitation_token' in request.session:
                        del request.session['pending_invitation_token']
        
        # Crear respuesta de redirección
        response = RedirectResponse(url=next_url, status_code=302)
        
        # Configurar cookies seguras para tokens
        response.set_cookie(
            key="access_token",
            value=token_response.access_token,
            max_age=token_response.expires_in,  # 30 minutos
            httponly=True,
            secure=False,  # True en producción con HTTPS
            samesite="lax"
        )
        
        response.set_cookie(
            key="refresh_token", 
            value=token_response.refresh_token,
            max_age=604800,  # 7 días
            httponly=True,
            secure=False,  # True en producción con HTTPS
            samesite="lax"
        )
        
        return response
    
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
    request: Request,
    db: Session = Depends(get_database),
    refresh_token: Optional[str] = None
):
    """
    Renueva un access token usando un refresh token
    
    Args:
        request: Request de FastAPI (para leer cookies)
        db: Sesión de base de datos
        refresh_token: Refresh token válido (opcional, se puede leer de cookies)
        
    Returns:
        JSONResponse: Nuevos tokens con cookies actualizadas
    """
    try:
        # Obtener refresh token - primero del parámetro, luego de cookies
        if not refresh_token:
            refresh_token = request.cookies.get("refresh_token")
        
        if not refresh_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="No refresh token provided"
            )
        
        # Usar AuthService para refrescar el token
        token_response = AuthService.refresh_user_token(db, refresh_token)
        
        if not token_response:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        # Crear respuesta JSON con los nuevos tokens
        response = JSONResponse({
            "access_token": token_response.access_token,
            "refresh_token": token_response.refresh_token,
            "token_type": "bearer",
            "expires_in": token_response.expires_in
        })
        
        # Actualizar cookies con los nuevos tokens
        response.set_cookie(
            key="access_token",
            value=token_response.access_token,
            max_age=token_response.expires_in,  # 30 minutos
            httponly=True,
            secure=False,  # True en producción con HTTPS
            samesite="lax"
        )
        
        response.set_cookie(
            key="refresh_token", 
            value=token_response.refresh_token,
            max_age=604800,  # 7 días
            httponly=True,
            secure=False,  # True en producción con HTTPS
            samesite="lax"
        )
        
        _logger.info("Access token refrescado exitosamente")
        return response
    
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


@router.get("/login", response_class=HTMLResponse)
async def login_page(
    request: Request,
    next: Optional[str] = Query(None, description="URL de redirección después del login")
):
    """
    Página de login con Google OAuth
    """
    from fastapi.templating import Jinja2Templates
    templates = Jinja2Templates(directory="app/templates")
    
    return templates.TemplateResponse(
        "auth/login.html",
        {
            "request": request,
            "next_url": next
        }
    )


@router.get("/logout")
async def logout(request: Request):
    """
    Logout del usuario - elimina cookies y redirige a la página de bienvenida de Lab406
    """
    response = RedirectResponse(url="/api/v1/welcome", status_code=302)
    
    # Eliminar cookies de autenticación
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")
    
    return response


@router.get("/invite/accept")
async def accept_invitation(
    request: Request,
    token: str = Query(..., description="Token de invitación"),
    db: Session = Depends(get_database)
):
    """
    Acepta una invitación a un negocio
    
    Flujo:
    1. Si el usuario no está autenticado → redirige a login con el token en sesión
    2. Si está autenticado → procesa la invitación y redirige al dashboard
    
    Args:
        request: Request con sesión
        token: Token de invitación (query parameter)
        db: Sesión de base de datos
    
    Returns:
        RedirectResponse: A login OAuth o al dashboard del negocio
    """
    try:
        # Validar que la invitación existe y es válida
        is_valid, message, invitation = InvitationService.validate_invitation(db, token)
        
        if not is_valid:
            # Redirigir a página de error o login con mensaje
            _logger.warning(f"Invitación inválida: {message}")
            return RedirectResponse(
                url=f"/api/v1/auth/login?error=invalid_invitation&message={message}",
                status_code=302
            )
        
        # Verificar si el usuario está autenticado mediante sesión
        user = None
        if hasattr(request, 'session'):
            # Intentar obtener JWT de sesión
            session_token = request.session.get('access_token')
            if session_token:
                try:
                    from app.core.security import JWTManager
                    payload = JWTManager.verify_token(session_token)
                    if payload:
                        user_id = payload.get("sub")
                        if user_id:
                            user = AuthService.get_user_by_id(db, int(user_id))
                except Exception:
                    pass
        
        if not user:
            # Usuario no autenticado - guardar token en sesión y redirigir a login
            if hasattr(request, 'session'):
                request.session['pending_invitation_token'] = token
                _logger.info(f"Invitación guardada en sesión para procesar después del login: {token[:8]}...")
            
            return RedirectResponse(
                url="/api/v1/auth/login",
                status_code=302
            )
        
        # Usuario autenticado - procesar invitación
        success, message, assignment = InvitationService.accept_invitation(
            db, token, user.id
        )
        
        if not success:
            _logger.warning(f"Error aceptando invitación: {message}")
            return RedirectResponse(
                url=f"/webapp/dashboard?error={message}",
                status_code=302
            )
        
        # Invitación aceptada exitosamente
        _logger.info(f"Invitación aceptada exitosamente por {user.email}: {message}")
        
        # Redirigir al dashboard del negocio específico
        business_id = invitation.business_id
        return RedirectResponse(
            url=f"/api/v1/webapp/dashboard?business_id={business_id}&success={message}",
            status_code=302
        )
        
    except Exception as e:
        _logger.error(f"Error procesando invitación: {str(e)}")
        return RedirectResponse(
            url=f"/api/v1/auth/login?error=server_error&message=Error procesando invitación",
            status_code=302
        )

