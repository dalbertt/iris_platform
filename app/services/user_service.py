from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status
from ..models.user import User, UserRole
from ..models.business import Business
from typing import Optional
import datetime

class UserService:
    @staticmethod
    def get_or_create_user(db: Session, telegram_user_data: dict, business_id: int) -> User:
        """Obtiene o crea un usuario basado en datos de Telegram"""
        telegram_user_id = telegram_user_data.get("id")
        
        # Buscar usuario existente
        user = db.query(User).filter(
            User.telegram_user_id == telegram_user_id,
            User.business_id == business_id
        ).first()
        
        if user:
            # Actualizar información si es necesario
            user.telegram_username = telegram_user_data.get("username")
            user.first_name = telegram_user_data.get("first_name")
            user.last_name = telegram_user_data.get("last_name")
            user.last_active = datetime.datetime.now()
            db.commit()
            return user
        
        # Crear nuevo usuario
        user = User(
            telegram_user_id=telegram_user_id,
            telegram_username=telegram_user_data.get("username"),
            first_name=telegram_user_data.get("first_name"),
            last_name=telegram_user_data.get("last_name"),
            business_id=business_id,
            role=UserRole.CUSTOMER  # Por defecto es customer
        )
        
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    
    @staticmethod
    def promote_user(db: Session, telegram_username: str, business_id: int, new_role: UserRole, permissions: list = None) -> Optional[User]:
        """Promociona un usuario a un rol específico"""
        user = db.query(User).filter(
            User.telegram_username == telegram_username,
            User.business_id == business_id
        ).first()
        
        if not user:
            return None
        
        user.role = new_role
        if permissions:
            user.permissions = permissions
        
        db.commit()
        db.refresh(user)
        return user
    
    @staticmethod
    def verify_admin_access(chat_id: int, business_id: int, db: Session) -> bool:
        """Verifica si un usuario tiene acceso de administrador"""
        user = db.query(User).filter(
            User.telegram_user_id == chat_id,
            User.business_id == business_id
        ).first()
        
        return user and user.can_manage_products() and not user.is_blocked