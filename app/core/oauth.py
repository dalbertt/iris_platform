"""
Configuración OAuth 2.0 con Google
"""
import os
from authlib.integrations.starlette_client import OAuth
from authlib.integrations.base_client import OAuthError
from starlette.config import Config
import logging

_logger = logging.getLogger(__name__)

# Configuración desde variables de entorno
config = Config('.env')

class OAuthConfig:
    """Configuración centralizada para OAuth con Google"""
    
    GOOGLE_CLIENT_ID = config('GOOGLE_CLIENT_ID', default='')
    GOOGLE_CLIENT_SECRET = config('GOOGLE_CLIENT_SECRET', default='')
    GOOGLE_REDIRECT_URI = config('GOOGLE_REDIRECT_URI', default='http://localhost:8000/api/v1/auth/callback/google')
    
    # Scopes de Google OAuth
    GOOGLE_SCOPES = ['openid', 'email', 'profile']
    
    @classmethod
    def validate_config(cls) -> bool:
        """Valida que todas las configuraciones necesarias estén presentes"""
        if not cls.GOOGLE_CLIENT_ID:
            _logger.error("GOOGLE_CLIENT_ID no está configurado")
            return False
        if not cls.GOOGLE_CLIENT_SECRET:
            _logger.error("GOOGLE_CLIENT_SECRET no está configurado")
            return False
        return True

# Configurar OAuth client
oauth = OAuth()

def configure_oauth():
    """Configura el cliente OAuth de Google"""
    if not OAuthConfig.validate_config():
        _logger.warning("OAuth no está completamente configurado. Funcionalidad de auth deshabilitada.")
        return False
    
    try:
        oauth.register(
            name='google',
            client_id=OAuthConfig.GOOGLE_CLIENT_ID,
            client_secret=OAuthConfig.GOOGLE_CLIENT_SECRET,
            # Usar URLs directas en lugar de server metadata
            authorize_url='https://accounts.google.com/o/oauth2/auth',
            access_token_url='https://oauth2.googleapis.com/token',
            userinfo_endpoint='https://openidconnect.googleapis.com/v1/userinfo',
            jwks_uri='https://www.googleapis.com/oauth2/v3/certs',
            client_kwargs={
                'scope': ' '.join(OAuthConfig.GOOGLE_SCOPES),
                # Remover redirect_uri de aquí para especificarlo dinámicamente
            }
        )
        _logger.info("OAuth Google configurado exitosamente")
        return True
    except Exception as e:
        _logger.error(f"Error configurando OAuth: {e}")
        return False

# Configurar OAuth al importar el módulo
_oauth_configured = configure_oauth()

def get_oauth_client():
    """Obtiene el cliente OAuth configurado"""
    if not _oauth_configured:
        raise RuntimeError("OAuth no está configurado correctamente")
    return oauth.google

async def get_authorization_url(request) -> tuple[str, str]:
    """
    Genera la URL de autorización de Google
    
    Args:
        request: Request de FastAPI
        
    Returns:
        tuple: (authorization_url, state)
    """
    try:
        google = get_oauth_client()
        redirect_uri = OAuthConfig.GOOGLE_REDIRECT_URI
        
        # Generar state manualmente para CSRF protection
        import secrets
        state = secrets.token_urlsafe(32)
        
        # Almacenar state en sesión para validación posterior
        if hasattr(request, 'session'):
            request.session['oauth_state'] = state
            _logger.info(f"Stored OAuth state in session: {state}")
        else:
            _logger.warning("Request has no session attribute - CSRF protection may fail")
        
        # Crear URL de autorización con parámetros específicos
        authorization_url = await google.create_authorization_url(
            redirect_uri=redirect_uri,
            access_type='offline',
            prompt='consent',  # Fuerza el consent para obtener refresh token
            state=state
        )
        
        # authlib puede devolver dict o string
        if isinstance(authorization_url, dict):
            authorization_url = authorization_url.get('url')
        
        _logger.info(f"Generated authorization URL with state: {state}")
        return authorization_url, state
    
    except Exception as e:
        _logger.error(f"Failed to generate authorization URL: {str(e)}")
        raise

async def exchange_code_for_token(request, code: str, received_state: str = None):
    """
    Intercambia el código de autorización por un token de acceso
    
    Args:
        request: Request de FastAPI
        code: Código de autorización de Google
        received_state: Estado recibido del callback para validación CSRF
        
    Returns:
        dict: Información del token y del usuario
    """
    try:
        # Validar estado CSRF si está disponible
        if received_state and hasattr(request, 'session'):
            stored_state = request.session.get('oauth_state')
            if not stored_state:
                raise ValueError("No stored OAuth state found in session")
            if stored_state != received_state:
                raise ValueError(f"CSRF Warning! State mismatch: stored={stored_state}, received={received_state}")
            
            # Limpiar estado de la sesión
            request.session.pop('oauth_state', None)
            _logger.info("OAuth state validated successfully")
        else:
            _logger.warning("OAuth state validation skipped - no state or session available")
        
        google = get_oauth_client()
        
        # Para evitar el error de authlib con state, vamos a intercambiar el token manualmente
        # usando httpx en lugar de authorize_access_token que hace validación interna de state
        import httpx
        
        token_data = {
            'grant_type': 'authorization_code',
            'code': code,
            'redirect_uri': OAuthConfig.GOOGLE_REDIRECT_URI,
            'client_id': OAuthConfig.GOOGLE_CLIENT_ID,
            'client_secret': OAuthConfig.GOOGLE_CLIENT_SECRET,
        }
        
        # Intercambiar código por token usando HTTP directo
        async with httpx.AsyncClient() as client:
            token_response = await client.post(
                'https://oauth2.googleapis.com/token',
                data=token_data,
                headers={'Content-Type': 'application/x-www-form-urlencoded'}
            )
            
            if token_response.status_code != 200:
                raise ValueError(f"Token exchange failed: {token_response.status_code} - {token_response.text}")
            
            token = token_response.json()
        
        # Obtener información del usuario usando el access token
        async with httpx.AsyncClient() as client:
            userinfo_response = await client.get(
                'https://openidconnect.googleapis.com/v1/userinfo',
                headers={'Authorization': f"Bearer {token['access_token']}"}
            )
            
            if userinfo_response.status_code != 200:
                raise ValueError(f"Userinfo request failed: {userinfo_response.status_code}")
            
            user_info = userinfo_response.json()
        
        _logger.info(f"Successfully exchanged code for token for user: {user_info.get('email', 'unknown')}")
        
        return {
            'access_token': token.get('access_token'),
            'refresh_token': token.get('refresh_token'),
            'expires_at': token.get('expires_in'),  # Google devuelve expires_in en segundos
            'user_info': {
                'google_id': user_info.get('sub'),
                'email': user_info.get('email'),
                'name': user_info.get('name'),
                'avatar_url': user_info.get('picture'),
                'email_verified': user_info.get('email_verified', False)
            }
        }
    
    except Exception as e:
        _logger.error(f"OAuth error during token exchange: {str(e)}")
        raise