"""
Endpoints de autenticación OAuth con Google
"""
from typing import Optional
from fastapi import APIRouter, Request, HTTPException, Depends, status, Query, Header, Body
from fastapi.responses import RedirectResponse, JSONResponse, HTMLResponse
from sqlalchemy.orm import Session
from app.database import get_database
from app.core.oauth import get_authorization_url, exchange_code_for_token, get_oauth_client
from app.services.auth_service import AuthService
from app.services.invitation_service import InvitationService
from app.api.dependencies.auth import get_current_user
from app.models.business_user import BusinessUser
import logging

_logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/auth",
    tags=["authentication"]
)

@router.get("/login", response_class=HTMLResponse)
async def login_page(
    request: Request,
    next: Optional[str] = Query(None, description="URL de redirección después del login"),
    error: Optional[str] = Query(None, description="Tipo de error"),
    message: Optional[str] = Query(None, description="Mensaje de error")
):
    """
    Página de login con Google OAuth
    Maneja errores de OAuth y muestra mensajes user-friendly
    """
    from fastapi.templating import Jinja2Templates
    templates = Jinja2Templates(directory="app/templates")
    
    # Procesar mensaje de error si existe
    error_info = None
    if error and message:
        error_info = {
            "type": error,
            "message": message,
            "show_retry": True
        }
        
        # Personalizar según el tipo de error
        if error == "access_denied":
            error_info["title"] = "Acceso Cancelado"
            error_info["icon"] = "⚠️"
        elif error == "email_not_verified":
            error_info["title"] = "Email No Verificado"
            error_info["icon"] = "📧"
        elif error == "oauth_error":
            error_info["title"] = "Error de Autenticación"
            error_info["icon"] = "🔒"
        elif error == "server_error":
            error_info["title"] = "Error del Servidor"
            error_info["icon"] = "⚠️"
        else:
            error_info["title"] = "Error de Autenticación"
            error_info["icon"] = "⚠️"
    
    return templates.TemplateResponse(
        "auth/login.html",
        {
            "request": request,
            "next_url": next,
            "error_info": error_info
        }
    )

@router.get("/login/google")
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
    # Verificar si hay error en OAuth - redirigir en lugar de excepción
    if error:
        _logger.warning(f"Error en OAuth callback: {error}")
        error_message = "Error de autenticación con Google"
        if error == "access_denied":
            error_message = "Acceso denegado. Has cancelado el proceso de autenticación."
        elif error == "invalid_request":
            error_message = "Solicitud inválida. Por favor, intenta nuevamente."
        else:
            error_message = f"Error de OAuth: {error}"
        
        return RedirectResponse(
            url=f"/api/v1/auth/login?error=oauth_error&message={error_message}",
            status_code=302
        )
    
    if not code:
        _logger.warning("Callback OAuth sin código de autorización")
        return RedirectResponse(
            url="/api/v1/auth/login?error=missing_code&message=No se recibió código de autorización. Por favor, intenta iniciar sesión nuevamente.",
            status_code=302
        )
    
    try:
        # Intercambiar código por token y obtener info del usuario
        oauth_data = await exchange_code_for_token(request, code, state)
        user_info = oauth_data["user_info"]
        
        # Validar que el email esté verificado
        if not user_info.get("email_verified", False):
            _logger.warning(f"Email no verificado para usuario: {user_info.get('email')}")
            return RedirectResponse(
                url="/api/v1/auth/login?error=email_not_verified&message=Tu email no está verificado en Google. Por favor, verifica tu email en tu cuenta de Google e intenta nuevamente.",
                status_code=302
            )
        
        # Crear o actualizar usuario en la base de datos
        # Para MVP: Los nuevos usuarios deben venir por invitación o ser admin de plataforma
        business_id = None
        
        # Verificar si hay una invitación pendiente
        if hasattr(request, 'session'):
            pending_token = request.session.get('pending_invitation_token')
            if pending_token:
                try:
                    # Obtener business_id de la invitación
                    is_valid, message, invitation = InvitationService.validate_invitation(db, pending_token)
                    if is_valid and invitation:
                        business_id = invitation.business_id
                except Exception as e:
                    _logger.warning(f"Error obteniendo business_id de invitación: {str(e)}")
        
        # Si no hay invitación, verificar si es usuario existente
        existing_user = db.query(BusinessUser).filter(
            (BusinessUser.google_id == user_info["google_id"]) | 
            (BusinessUser.email == user_info["email"])
        ).first()
        
        if existing_user:
            # Usuario existente, actualizar sin cambiar business_id
            user = AuthService.create_or_get_oauth_user(db, user_info)
        elif business_id:
            # Nuevo usuario con invitación válida
            user = AuthService.create_or_get_oauth_user(db, user_info, business_id)
        else:
            # Nuevo usuario sin invitación - mostrar página de error directamente
            _logger.warning(f"Nuevo usuario sin invitación intentó registrarse: {user_info['email']}")
            
            # Importar templates para renderizar página de error
            from fastapi.templating import Jinja2Templates
            templates = Jinja2Templates(directory="app/templates")
            
            return templates.TemplateResponse(
                "error.html",
                {
                    "request": request,
                    "error": "Para acceder a la plataforma necesitas ser invitado por un administrador. Contacta con el equipo de Lab406 para obtener acceso.",
                    "error_code": 403
                },
                status_code=403
            )
        
        # Generar tokens JWT
        token_response = AuthService.create_tokens_for_user(db, user)
        
        _logger.info(f"Login OAuth exitoso para: {user.email}")
        
        # Procesar invitación pendiente si existe
        next_url = request.query_params.get("next", "/webapp/dashboard")
        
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
        # Redirigir al login con mensaje de error en lugar de excepción
        return RedirectResponse(
            url="/api/v1/auth/login?error=server_error&message=Ocurrió un error durante la autenticación. Por favor, intenta nuevamente.",
            status_code=302
        )

@router.get("/check-token")
async def check_token_status(
    request: Request,
    threshold_minutes: int = 10  # Threshold optimizado para tokens de 30 minutos (33% del lifetime)
):
    """
    Verifica el estado del access token sin requerir autenticación completa.
    Permite al frontend verificar proactivamente si necesita refrescar el token.
    
    Args:
        request: Request de FastAPI (para leer cookies)
        threshold_minutes: Minutos antes de expiración para marcar needs_refresh (default: 10 para tokens de 30 min)
        
    Returns:
        JSONResponse: Estado del token
    """
    try:
        from app.core.security import JWTManager, SecurityConfig
        from datetime import datetime, timezone
        
        # Obtener access token de cookies
        access_token = request.cookies.get("access_token")
        
        if not access_token:
            return JSONResponse({
                "valid": False,
                "needs_refresh": True,
                "expires_in_seconds": 0,
                "message": "No access token found"
            })
        
        # Verificar si el token es válido
        payload = JWTManager.verify_token(access_token)
        
        if payload is None:
            return JSONResponse({
                "valid": False,
                "needs_refresh": True,
                "expires_in_seconds": 0,
                "message": "Invalid or expired token"
            })
        
        # Calcular tiempo restante hasta expiración
        exp = payload.get("exp")
        if exp:
            expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
            now = datetime.now(timezone.utc)
            expires_in_seconds = int((expires_at - now).total_seconds())
            
            # Verificar si está próximo a expirar (5 minutos)
            needs_refresh = JWTManager.is_token_near_expiry(access_token, threshold_minutes=5)
            
            _logger.debug(f"Token check: válido, expira en {expires_in_seconds}s, needs_refresh={needs_refresh}")
            
            return JSONResponse({
                "valid": True,
                "needs_refresh": needs_refresh,
                "expires_in_seconds": expires_in_seconds,
                "message": "Token válido"
            })
        else:
            return JSONResponse({
                "valid": False,
                "needs_refresh": True,
                "expires_in_seconds": 0,
                "message": "Token sin información de expiración"
            })
    
    except Exception as e:
        _logger.error(f"Error verificando estado del token: {str(e)}")
        return JSONResponse({
            "valid": False,
            "needs_refresh": True,
            "expires_in_seconds": 0,
            "message": "Error verificando token"
        })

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
            _logger.warning("⚠️ Intento de refresh sin refresh token")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="No refresh token provided"
            )
        
        # Usar AuthService para refrescar el token
        token_response = AuthService.refresh_user_token(db, refresh_token)
        
        if not token_response:
            _logger.warning("⚠️ Refresh token inválido o expirado")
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
        
        _logger.info("✅ Access token refrescado exitosamente")
        return response
    
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error renovando token: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error refreshing token"
        )

@router.get("/me")
async def get_current_user_info(
    current_user: BusinessUser = Depends(get_current_user),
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
        # En MVP: 1 usuario = 1 negocio, información simplificada
        business_roles = [
            {
                "business_id": current_user.business_id,
                "business_name": current_user.business.name if current_user.business else "",
                "role": current_user.role.value,
                "is_active": True,  # Siempre activo en MVP
                "created_at": current_user.created_at
            }
        ]
        
        # Para platform admins, obtener lista de negocios accesibles
        accessible_businesses = AuthService.get_user_accessible_businesses(db, current_user)
        
        return {
            "user": {
                "id": current_user.id,
                "email": current_user.email,
                "name": current_user.name,
                "avatar_url": current_user.avatar_url,
                "is_verified": current_user.is_verified,
                "created_at": current_user.created_at,
                "last_active": current_user.last_active,
                "business_roles": business_roles,
                "platform_role": current_user.platform_role.value,
                "is_platform_admin": current_user.is_platform_admin(),
                "accessible_businesses": [
                    {
                        "id": biz.id,
                        "name": biz.name,
                        "is_active": biz.is_active
                    }
                    for biz in accessible_businesses
                ]
            }
        }
    
    except Exception as e:
        _logger.error(f"Error obteniendo información de usuario: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving user information"
        )

@router.get("/logout")
async def logout(request: Request):
    """
    Logout del usuario - elimina cookies y redirige a la página de bienvenida de Lab406
    """
    response = RedirectResponse(url="/welcome", status_code=302)
    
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
            url=f"/webapp/dashboard?business_id={business_id}&success={message}",
            status_code=302
        )
        
    except Exception as e:
        _logger.error(f"Error procesando invitación: {str(e)}")
        return RedirectResponse(
            url=f"/api/v1/auth/login?error=server_error&message=Error procesando invitación",
            status_code=302
        )

@router.post("/bootstrap/platform-admin")
async def bootstrap_first_platform_admin(
    request: Request,
    bootstrap_key: str = Header(..., alias="X-Bootstrap-Key"),
    admin_email: str = Body(...),
    admin_name: str = Body(...),
    business_name: str = Body(...),
    business_type: str = Body(default="OTHER"),
    db: Session = Depends(get_database)
):
    """
    🚨 ENDPOINT DE EMERGENCIA: Crea el primer platform admin
    
    ⚠️ SOLO PARA USO INICIAL O EMERGENCIAS ⚠️
    
    Requisitos:
    1. Variable ALLOW_BOOTSTRAP=true en ENV
    2. Header X-Bootstrap-Key con clave secreta correcta
    3. NO deben existir platform admins en el sistema
    
    Este endpoint se usa ÚNICAMENTE para:
    - Inicializar proyecto completamente nuevo
    - Recuperar acceso perdido en emergencias
    
    ⚠️ DESACTIVAR EN PRODUCCIÓN después del primer uso
    
    Args:
        bootstrap_key: Clave secreta en header X-Bootstrap-Key
        admin_email: Email del platform admin (debe ser válido para OAuth)
        admin_name: Nombre completo del administrador
        business_name: Nombre del negocio inicial
        business_type: Tipo de negocio (RESTAURANT, RETAIL, SERVICE, ECOMMERCE, OTHER)
        
    Returns:
        Dict con información del admin y negocio creados + instrucciones
        
    Examples:
        curl -X POST http://localhost:8000/api/v1/auth/bootstrap/platform-admin \\
          -H "X-Bootstrap-Key: your_secret_key" \\
          -H "Content-Type: application/json" \\
          -d '{
            "admin_email": "admin@lab406.com",
            "admin_name": "Admin Lab406", 
            "business_name": "Lab406 Platform",
            "business_type": "SERVICE"
          }'
    """
    try:
        from app.config import settings
        
        # 1. Verificar que bootstrap esté habilitado
        if not settings.ALLOW_BOOTSTRAP:
            _logger.warning("🚨 Bootstrap attempt blocked: ALLOW_BOOTSTRAP is false")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Bootstrap is disabled. Set ALLOW_BOOTSTRAP=true in environment to enable."
            )
        
        # 2. Verificar clave secreta
        if not settings.BOOTSTRAP_SECRET_KEY:
            _logger.error("🚨 Bootstrap blocked: BOOTSTRAP_SECRET_KEY not configured")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Bootstrap secret key not configured in environment"
            )
        
        if not bootstrap_key or bootstrap_key != settings.BOOTSTRAP_SECRET_KEY:
            _logger.warning(f"🚨 Bootstrap attempt with invalid key from IP: {request.client.host if request.client else 'unknown'}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or missing bootstrap key"
            )
        
        # 3. Validar formato de email básico
        import re
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, admin_email):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid email format"
            )
        
        # 4. Crear platform admin usando AuthService
        try:
            admin_user, business = AuthService.bootstrap_first_platform_admin(
                db=db,
                admin_email=admin_email,
                admin_name=admin_name,
                business_name=business_name,
                business_type=business_type
            )
        except ValueError as e:
            _logger.warning(f"🚨 Bootstrap blocked: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )
        
        # 5. Log crítico para auditoría
        _logger.critical(
            f"🚨 BOOTSTRAP SUCCESSFUL: Platform admin created | "
            f"Email: {admin_email} | Business: {business_name} | "
            f"Admin ID: {admin_user.id} | Business ID: {business.id} | "
            f"IP: {request.client.host if request.client else 'unknown'}"
        )
        
        # 6. Respuesta con instrucciones
        return {
            "success": True,
            "message": "Platform admin created successfully",
            "admin": {
                "id": admin_user.id,
                "email": admin_user.email,
                "name": admin_user.name,
                "platform_role": admin_user.platform_role.value,
                "is_verified": admin_user.is_verified
            },
            "business": {
                "id": business.id,
                "name": business.name,
                "type": business.business_type.value,
                "status": business.status.value
            },
            "next_steps": [
                "1. 🔐 Login with Google OAuth using the admin email",
                "2. ⚠️ Set ALLOW_BOOTSTRAP=false in environment variables",
                "3. 🗑️ Remove BOOTSTRAP_SECRET_KEY from environment (optional)",
                "4. ✅ Platform admin can now create invitations for other users",
                "5. 📊 Access dashboard at /api/v1/webapp/dashboard"
            ],
            "security_notes": [
                "⚠️ This endpoint should be disabled after first use",
                "🔒 Bootstrap key should be kept secret and removed after setup",
                "📝 All bootstrap attempts are logged for security auditing"
            ]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"🚨 Bootstrap error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Bootstrap failed: {str(e)}"
        )
