import asyncio
import threading
from app.services.rag_service import remove_business_from_rag, sync_business_to_rag
from app.services.telegram_service import TelegramService
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status
from ..models.business import Business
from ..schemas.business import BusinessCreate, BusinessUpdate
from typing import Optional, List
import logging

_logger = logging.getLogger(__name__)


class BusinessService:
    @staticmethod
    def create_business(db: Session, business_data: BusinessCreate) -> Business:
        """Crear un nuevo negocio"""
        try:
            db_business = Business(**business_data.dict())
            db.add(db_business)
            db.commit()
            db.refresh(db_business)

            def reload_bots():
                try:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    loop.run_until_complete(TelegramService.reload_bot_configs())
                    loop.close()
                except Exception as e:
                    _logger.info(f"Error al recargar configuraciones de bots: {e}")

            threading.Thread(target=reload_bots, daemon=True).start()

            try:
                sync_business_to_rag(db_business)
            except Exception as e:
                _logger.info(f"Error al sincronizar negocio {db_business.id} al RAG: {e}")

            return db_business
        except IntegrityError as e:
            db.rollback()
            if "email" in str(e.orig):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Ya existe un negocio con este email"
                )
            elif "telegram_bot_token" in str(e.orig):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Ya existe un negocio con este token de bot"
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Error al crear el negocio"
                )
    
    @staticmethod
    def get_business_by_id(db: Session, business_id: int) -> Optional[Business]:
        """Obtener negocio por ID"""
        return db.query(Business).filter(Business.id == business_id).first()
    
    @staticmethod
    def get_business_by_email(db: Session, email: str) -> Optional[Business]:
        """Obtener negocio por email"""
        return db.query(Business).filter(Business.email == email).first()
    
    @staticmethod
    def get_businesses(db: Session, skip: int = 0, limit: int = 100) -> List[Business]:
        """Obtener lista de negocios"""
        return db.query(Business).offset(skip).limit(limit).all()
    
    @staticmethod
    def update_business(db: Session, business_id: int, business_data: BusinessUpdate) -> Optional[Business]:
        """Actualizar negocio"""
        db_business = BusinessService.get_business_by_id(db, business_id)
        if not db_business:
            return None
        
        update_data = business_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_business, field, value)
        
        try:
            db.commit()
            db.refresh(db_business)

            try:
                sync_business_to_rag(db_business)
            except Exception as e:
                _logger.info(f"Error al sincronizar negocio {db_business.id} al RAG: {e}")

            return db_business
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Error al actualizar el negocio"
            )
    
    @staticmethod
    def delete_business(db: Session, business_id: int) -> bool:
        """Eliminar negocio"""
        db_business = BusinessService.get_business_by_id(db, business_id)
        if not db_business:
            return False
        
        db.delete(db_business)
        db.commit()

        try:
            remove_business_from_rag(business_id)
        except Exception as e:
            _logger.info(f"Error al eliminar negocio {business_id} del RAG: {e}")

        return True