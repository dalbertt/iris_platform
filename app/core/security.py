"""
Utilities de seguridad JWT y autenticación
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
import secrets
import logging

_logger = logging.getLogger(__name__)

class SecurityConfig:
    """Configuración de seguridad JWT"""
    
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'telegram-saas-jwt-secret-key-super-secure-32-chars-minimum-2024')
    JWT_ALGORITHM = os.getenv('JWT_ALGORITHM', 'HS256')
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv('JWT_ACCESS_TOKEN_EXPIRE_MINUTES', '30'))
    JWT_REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv('JWT_REFRESH_TOKEN_EXPIRE_DAYS', '7'))

# Context para hashing (no usado para OAuth pero útil para futuras extensiones)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class JWTManager:
    """Gestor de tokens JWT"""
    
    @staticmethod
    def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """
        Crea un access token JWT
        
        Args:
            data: Datos a incluir en el token (user_id, email, business_roles, etc.)
            expires_delta: Tiempo de expiración personalizado
            
        Returns:
            Token JWT como string
        """
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=SecurityConfig.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
        
        try:
            encoded_jwt = jwt.encode(
                to_encode, 
                SecurityConfig.JWT_SECRET_KEY, 
                algorithm=SecurityConfig.JWT_ALGORITHM
            )
            _logger.debug(f"Access token creado para usuario: {data.get('sub', 'unknown')}")
            return encoded_jwt
        except Exception as e:
            _logger.error(f"Error creando access token: {e}")
            raise
    
    @staticmethod
    def create_refresh_token(user_id: str) -> str:
        """
        Crea un refresh token JWT
        
        Args:
            user_id: ID del usuario
            
        Returns:
            Refresh token JWT como string
        """
        expire = datetime.now(timezone.utc) + timedelta(days=SecurityConfig.JWT_REFRESH_TOKEN_EXPIRE_DAYS)
        to_encode = {
            "sub": user_id,
            "type": "refresh",
            "exp": expire,
            "iat": datetime.now(timezone.utc),
            "jti": secrets.token_urlsafe(32)  # JWT ID único para invalidación
        }
        
        try:
            encoded_jwt = jwt.encode(
                to_encode,
                SecurityConfig.JWT_SECRET_KEY,
                algorithm=SecurityConfig.JWT_ALGORITHM
            )
            _logger.debug(f"Refresh token creado para usuario: {user_id}")
            return encoded_jwt
        except Exception as e:
            _logger.error(f"Error creando refresh token: {e}")
            raise
    
    @staticmethod
    def verify_token(token: str) -> Optional[Dict[str, Any]]:
        """
        Verifica y decodifica un token JWT
        
        Args:
            token: Token JWT a verificar
            
        Returns:
            Payload del token si es válido, None si es inválido
        """
        try:
            payload = jwt.decode(
                token,
                SecurityConfig.JWT_SECRET_KEY,
                algorithms=[SecurityConfig.JWT_ALGORITHM]
            )
            
            # Verificar que el token no haya expirado
            exp = payload.get("exp")
            if exp and datetime.fromtimestamp(exp, tz=timezone.utc) < datetime.now(timezone.utc):
                _logger.warning("Token expirado")
                return None
                
            return payload
            
        except JWTError as e:
            _logger.warning(f"Token JWT inválido: {e}")
            return None
        except Exception as e:
            _logger.error(f"Error verificando token: {e}")
            return None
    
    @staticmethod
    def extract_user_id(token: str) -> Optional[str]:
        """
        Extrae el user_id de un token JWT
        
        Args:
            token: Token JWT
            
        Returns:
            User ID si el token es válido, None si no
        """
        payload = JWTManager.verify_token(token)
        if payload:
            return payload.get("sub")
        return None
    
    @staticmethod
    def is_token_near_expiry(token: str, threshold_minutes: int = 5) -> bool:
        """
        Verifica si un token está próximo a expirar
        
        Args:
            token: Token JWT a verificar
            threshold_minutes: Minutos antes de expiración para considerar "próximo"
            
        Returns:
            True si el token expira en menos de threshold_minutes
        """
        try:
            payload = jwt.decode(
                token,
                SecurityConfig.JWT_SECRET_KEY,
                algorithms=[SecurityConfig.JWT_ALGORITHM],
                options={"verify_exp": False}  # No verificar expiración automáticamente
            )
            
            exp = payload.get("exp")
            if not exp:
                return True  # Si no tiene exp, considerar como próximo a expirar
            
            expiry_time = datetime.fromtimestamp(exp, tz=timezone.utc)
            threshold_time = datetime.now(timezone.utc) + timedelta(minutes=threshold_minutes)
            
            return expiry_time <= threshold_time
            
        except JWTError:
            return True  # Token inválido, considerar como expirado
        except Exception as e:
            _logger.error(f"Error verificando proximidad de expiración: {e}")
            return True

def generate_state_token() -> str:
    """
    Genera un token de estado para OAuth (prevenir CSRF)
    
    Returns:
        Token de estado aleatorio
    """
    return secrets.token_urlsafe(32)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica una contraseña plana contra su hash"""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Genera hash de una contraseña"""
    return pwd_context.hash(password)