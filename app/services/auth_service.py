"""
Servicio de autenticación OAuth simplificado para BusinessUser
Arquitectura MVP: 1 usuario = 1 negocio = 1 rol
"""
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models.business_user import BusinessUser, BusinessRole, PlatformRole
from app.models.business import Business
from app.core.security import JWTManager, SecurityConfig
from app.schemas.auth import TokenResponse, UserOAuthResponse, BusinessRoleInfo
import logging

_logger = logging.getLogger(__name__)

class AuthService:
    """Servicio simplificado para autenticación OAuth y gestión de BusinessUser"""
    
    @staticmethod
    def create_or_get_oauth_user(
        db: Session, 
        google_user_info: Dict[str, Any],
        business_id: Optional[int] = None
    ) -> BusinessUser:
        """
        Crea o obtiene un BusinessUser OAuth basado en la información de Google
        
        Args:
            db: Sesión de base de datos
            google_user_info: Información del usuario desde Google
            business_id: ID del negocio al que se asignará (obligatorio para nuevos usuarios)
            
        Returns:
            BusinessUser: Usuario creado o existente
        """
        try:
            google_id = google_user_info["google_id"]
            email = google_user_info["email"]
            
            # Buscar usuario existente por google_id o email
            user = db.query(BusinessUser).filter(
                (BusinessUser.google_id == google_id) | (BusinessUser.email == email)
            ).first()
            
            if user:
                # Actualizar información si el usuario ya existe
                user.google_id = google_id
                user.email = email
                user.name = google_user_info.get("name", user.name)
                user.avatar_url = google_user_info.get("avatar_url", user.avatar_url)
                user.is_verified = google_user_info.get("email_verified", False)
                
                _logger.info(f"BusinessUser OAuth actualizado: {email}")
            else:
                # Verificar que se proporcione business_id para nuevos usuarios
                if not business_id:
                    raise ValueError("business_id is required for new users")
                
                # Verificar que el negocio existe
                business = db.query(Business).filter(Business.id == business_id).first()
                if not business:
                    raise ValueError(f"Business with ID {business_id} not found")
                
                # Crear nuevo BusinessUser OAuth
                user = BusinessUser(
                    google_id=google_id,
                    email=email,
                    name=google_user_info.get("name", ""),
                    avatar_url=google_user_info.get("avatar_url"),
                    business_id=business_id,
                    role=BusinessRole.OWNER,  # Por defecto OWNER para MVP
                    platform_role=PlatformRole.BUSINESS_USER,
                    is_verified=google_user_info.get("email_verified", False)
                )
                db.add(user)
                _logger.info(f"Nuevo BusinessUser OAuth creado: {email} para negocio {business_id}")
            
            db.commit()
            db.refresh(user)
            return user
            
        except IntegrityError as e:
            db.rollback()
            _logger.error(f"Error de integridad creando BusinessUser OAuth: {str(e)}")
            raise ValueError("Error creating user: email might already exist")
        except Exception as e:
            db.rollback()
            _logger.error(f"Error creando/obteniendo BusinessUser OAuth: {str(e)}")
            raise
    
    @staticmethod
    def create_tokens_for_user(
        db: Session, 
        user: BusinessUser
    ) -> TokenResponse:
        """
        Crea tokens JWT para un BusinessUser autenticado
        
        Args:
            db: Sesión de base de datos
            user: BusinessUser autenticado
            
        Returns:
            TokenResponse: Tokens y información del usuario
        """
        try:
            # Preparar datos simplificados para JWT (MVP: 1 usuario = 1 negocio)
            jwt_data = {
                "sub": str(user.id),
                "email": user.email,
                "name": user.name,
                "business_id": user.business_id,
                "role": user.role.value,
                "platform_role": user.platform_role.value,
                "is_platform_admin": user.is_platform_admin()
            }
            
            # Crear tokens
            access_token = JWTManager.create_access_token(jwt_data)
            refresh_token = JWTManager.create_refresh_token(str(user.id))
            
            # Formatear rol de negocio para respuesta (compatibilidad)
            business_roles_response = [
                BusinessRoleInfo(
                    business_id=user.business_id,
                    business_name=user.business.name if user.business else "",
                    role=user.role,
                    is_active=True,  # Siempre activo en MVP
                    created_at=user.created_at
                )
            ]
            
            # Crear respuesta
            user_response = UserOAuthResponse(
                id=user.id,
                google_id=user.google_id,
                email=user.email,
                name=user.name,
                avatar_url=user.avatar_url,
                is_verified=user.is_verified,
                is_active=not user.is_blocked,
                created_at=user.created_at,
                last_active=user.last_active,
                business_roles=business_roles_response
            )
            
            return TokenResponse(
                access_token=access_token,
                refresh_token=refresh_token,
                token_type="bearer",
                expires_in=SecurityConfig.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # Leer dinámicamente desde .env
                user=user_response
            )
            
        except Exception as e:
            _logger.error(f"Error creando tokens para BusinessUser {user.id}: {str(e)}")
            raise
    
    @staticmethod
    def get_user_by_id(db: Session, user_id: int) -> Optional[BusinessUser]:
        """
        Obtiene un BusinessUser por su ID
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            
        Returns:
            Optional[BusinessUser]: Usuario si existe
        """
        try:
            return db.query(BusinessUser).filter(
                BusinessUser.id == user_id,
                BusinessUser.is_blocked == False
            ).first()
        except Exception as e:
            _logger.error(f"Error obteniendo BusinessUser {user_id}: {str(e)}")
            return None
    
    @staticmethod
    def refresh_user_token(
        db: Session, 
        refresh_token: str
    ) -> Optional[TokenResponse]:
        """
        Renueva un access token usando un refresh token
        
        Args:
            db: Sesión de base de datos
            refresh_token: Refresh token válido
            
        Returns:
            Optional[TokenResponse]: Nuevos tokens si el refresh token es válido
        """
        try:
            # Verificar refresh token
            payload = JWTManager.verify_token(refresh_token)
            if not payload or payload.get("type") != "refresh":
                _logger.warning("Refresh token inválido")
                return None
            
            user_id = int(payload.get("sub"))
            user = AuthService.get_user_by_id(db, user_id)
            
            if not user:
                _logger.warning(f"BusinessUser no encontrado para refresh token: {user_id}")
                return None
            
            # Crear nuevos tokens
            return AuthService.create_tokens_for_user(db, user)
            
        except Exception as e:
            _logger.error(f"Error renovando token: {str(e)}")
            return None
    
    @staticmethod
    def validate_user_business_access(
        db: Session, 
        user_id: int, 
        business_id: int,
        required_roles: Optional[list[BusinessRole]] = None
    ) -> bool:
        """
        Valida si un BusinessUser tiene acceso a un negocio específico
        
        Args:
            db: Sesión de base de datos
            user_id: ID del usuario
            business_id: ID del negocio
            required_roles: Roles requeridos (opcional)
            
        Returns:
            bool: True si tiene acceso, False si no
        """
        try:
            user = db.query(BusinessUser).filter(
                BusinessUser.id == user_id,
                BusinessUser.is_blocked == False
            ).first()
            
            if not user:
                return False
            
            # Platform admin tiene acceso a todos los negocios
            if user.is_platform_admin():
                return True
            
            # Usuario normal solo tiene acceso a su negocio asignado
            if user.business_id != business_id:
                return False
            
            # Verificar roles requeridos si se especifican
            if required_roles and user.role not in required_roles:
                return False
            
            return True
            
        except Exception as e:
            _logger.error(f"Error validando acceso de BusinessUser {user_id} a negocio {business_id}: {str(e)}")
            return False
    
    @staticmethod
    def get_user_accessible_businesses(db: Session, user: BusinessUser) -> list[Business]:
        """
        Obtiene los negocios a los que el usuario tiene acceso
        
        Args:
            db: Sesión de base de datos
            user: BusinessUser
            
        Returns:
            list[Business]: Lista de negocios accesibles
        """
        try:
            if user.is_platform_admin():
                # Platform admin ve todos los negocios activos
                return db.query(Business).filter(Business.is_active == True).all()
            else:
                # Usuario normal solo ve su negocio asignado
                if user.business:
                    return [user.business]
                return []
        except Exception as e:
            _logger.error(f"Error obteniendo negocios accesibles para usuario {user.id}: {str(e)}")
            return []
    
    @staticmethod
    def create_platform_admin(
        db: Session,
        google_user_info: Dict[str, Any],
        first_business_id: int
    ) -> BusinessUser:
        """
        Crea un administrador de plataforma
        
        Args:
            db: Sesión de base de datos
            google_user_info: Información del usuario desde Google
            first_business_id: ID del primer negocio a asignar
            
        Returns:
            BusinessUser: Administrador de plataforma creado
        """
        try:
            google_id = google_user_info["google_id"]
            email = google_user_info["email"]
            
            # Verificar que no exista ya
            existing_user = db.query(BusinessUser).filter(
                (BusinessUser.google_id == google_id) | (BusinessUser.email == email)
            ).first()
            
            if existing_user:
                raise ValueError(f"User with email {email} already exists")
            
            # Crear platform admin
            admin_user = BusinessUser(
                google_id=google_id,
                email=email,
                name=google_user_info.get("name", ""),
                avatar_url=google_user_info.get("avatar_url"),
                business_id=first_business_id,  # Asignar a primer negocio
                role=BusinessRole.OWNER,
                platform_role=PlatformRole.PLATFORM_ADMIN,  # Rol especial de plataforma
                is_verified=google_user_info.get("email_verified", False)
            )
            
            db.add(admin_user)
            db.commit()
            db.refresh(admin_user)
            
            _logger.info(f"Platform admin creado: {email}")
            return admin_user
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error creando platform admin: {str(e)}")
            raise
    
    @staticmethod
    def bootstrap_first_platform_admin(
        db: Session,
        admin_email: str,
        admin_name: str,
        business_name: str,
        business_type: str = "OTHER"
    ) -> tuple[BusinessUser, Business]:
        """
        🚨 MÉTODO DE EMERGENCIA: Crea el primer platform admin y negocio
        
        Solo debe usarse para:
        - Inicializar proyecto completamente nuevo
        - Recuperar acceso en emergencias
        
        Args:
            db: Sesión de base de datos
            admin_email: Email del platform admin
            admin_name: Nombre completo del admin
            business_name: Nombre del negocio inicial
            business_type: Tipo de negocio (default: OTHER)
            
        Returns:
            tuple: (BusinessUser, Business) creados
            
        Raises:
            ValueError: Si ya existen platform admins
        """
        try:
            from app.models.business import Business, BusinessType, BusinessStatus
            from app.services.business_user_service import BusinessUserService
            
            # Verificar que no hay platform admins existentes
            existing_admins = BusinessUserService.get_platform_admins(db)
            if existing_admins:
                raise ValueError("Platform admin already exists. Bootstrap not allowed.")
            
            # Crear negocio básico
            try:
                business_type_enum = BusinessType(business_type.upper())
            except ValueError:
                business_type_enum = BusinessType.OTHER
            
            business = Business(
                name=business_name,
                description=f"Negocio creado via bootstrap para {admin_name}",
                business_type=business_type_enum,
                status=BusinessStatus.ACTIVE
            )
            db.add(business)
            db.flush()  # Para obtener el ID
            
            # Crear platform admin (sin OAuth inicialmente)
            admin_user = BusinessUser(
                google_id=f"bootstrap_{admin_email}_{business.id}",  # Temporal hasta OAuth
                email=admin_email,
                name=admin_name,
                business_id=business.id,
                role=BusinessRole.OWNER,
                platform_role=PlatformRole.PLATFORM_ADMIN,
                is_verified=False  # Se verificará con OAuth real
            )
            db.add(admin_user)
            db.commit()
            db.refresh(admin_user)
            db.refresh(business)
            
            _logger.critical(f"🚨 BOOTSTRAP: Platform admin creado - {admin_email} -> Negocio: {business_name} (ID: {business.id})")
            
            return admin_user, business
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error en bootstrap platform admin: {str(e)}")
            raise
    
