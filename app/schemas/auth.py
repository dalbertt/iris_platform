from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from app.models.business_user import BusinessRole

class UserOAuthBase(BaseModel):
    """Base schema para usuarios OAuth"""
    email: EmailStr
    name: str
    avatar_url: Optional[str] = None

class UserOAuthCreate(UserOAuthBase):
    """Schema para crear usuario OAuth"""
    google_id: str

class UserOAuthUpdate(BaseModel):
    """Schema para actualizar usuario OAuth"""
    name: Optional[str] = None
    avatar_url: Optional[str] = None

class BusinessRoleInfo(BaseModel):
    """Información del rol de usuario en un negocio"""
    business_id: int
    business_name: str
    role: BusinessRole
    is_active: bool
    created_at: datetime

class UserOAuthResponse(UserOAuthBase):
    """Respuesta completa de usuario OAuth"""
    id: int
    google_id: str
    is_verified: bool
    is_active: bool
    created_at: datetime
    last_active: Optional[datetime] = None
    
    # Roles en diferentes negocios
    business_roles: List[BusinessRoleInfo] = []

    class Config:
        from_attributes = True

class TokenData(BaseModel):
    """Datos del token JWT"""
    sub: str  # user_id
    email: str
    name: str
    businesses: List[dict]  # [{"business_id": 1, "role": "OWNER"}, ...]
    exp: int
    iat: int

class TokenResponse(BaseModel):
    """Respuesta del token de autenticación"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # segundos
    user: UserOAuthResponse

class GoogleOAuthCallback(BaseModel):
    """Datos del callback de Google OAuth"""
    code: str
    state: Optional[str] = None

class BusinessRoleAssignment(BaseModel):
    """Schema para asignar rol a usuario en negocio"""
    user_email: EmailStr
    business_id: int
    role: BusinessRole

class BusinessRoleUpdate(BaseModel):
    """Schema para actualizar rol de usuario"""
    role: BusinessRole
    is_active: Optional[bool] = True