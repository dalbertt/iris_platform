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
    GOOGLE_REDIRECT_URI = config('GOOGLE_REDIRECT_URI', default='http://localhost:8000/auth/google/callback')
    
    # Scopes de Google OAuth
    GOOGLE_SCOPES = ['openid', 'email', 'profile']
    
    # URLs de Google OAuth
    GOOGLE_SERVER_METADATA_URL = 'https://accounts.google.com/.well-known/openid_configuration'
    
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
            server_metadata_url=OAuthConfig.GOOGLE_SERVER_METADATA_URL,
            client_kwargs={
                'scope': ' '.join(OAuthConfig.GOOGLE_SCOPES),
                'redirect_uri': OAuthConfig.GOOGLE_REDIRECT_URI,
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
        
        authorization_url, state = google.create_authorization_url(
            redirect_uri=redirect_uri,
            access_type='offline',
            prompt='consent'  # Fuerza el consent para obtener refresh token
        )
        
        _logger.info(f"Generated authorization URL with state: {state}")
        return authorization_url, state
    
    except Exception as e:
        _logger.error(f"Failed to generate authorization URL: {str(e)}")
        raise

async def exchange_code_for_token(request, code: str):
    """
    Intercambia el código de autorización por un token de acceso
    
    Args:
        request: Request de FastAPI
        code: Código de autorización de Google
        
    Returns:
        dict: Información del token y del usuario
    """
    try:
        google = get_oauth_client()
        
        # Intercambiar código por token
        token = await google.authorize_access_token(request)
        
        # Obtener información del usuario
        user_info = token.get('userinfo')
        if not user_info:
            # Si no viene en el token, hacer una llamada adicional
            user_info = await google.parse_id_token(request, token)
        
        _logger.info(f"Successfully exchanged code for token for user: {user_info.get('email', 'unknown')}")
        
        return {
            'access_token': token.get('access_token'),
            'refresh_token': token.get('refresh_token'),
            'expires_at': token.get('expires_at'),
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