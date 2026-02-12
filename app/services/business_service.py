import asyncio
from app.services.rag_service import remove_business_from_rag, sync_business_to_rag
from app.services.telegram_bot_manager import TelegramBotManager, active_polling_tasks, active_bots
from app.services.telegram_service import start_single_bot
from app.api.utils.slug_utils import generate_slug, ensure_unique_slug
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
    async def create_business(db: Session, business_data: BusinessCreate) -> Business:
        """Crear un nuevo negocio"""
        try:
            # Generar slug automáticamente si no se proporciona
            business_dict = business_data.dict()
            if 'slug' not in business_dict or not business_dict.get('slug'):
                base_slug = generate_slug(business_dict['name'])
                business_dict['slug'] = ensure_unique_slug(base_slug, None, db)
            
            db_business = Business(**business_dict)
            db.add(db_business)
            db.commit()
            db.refresh(db_business)

            # Manejar configuración de bot de forma asíncrona
            try:
                if db_business.telegram_bot_token and db_business.chatbot_enabled:
                    await start_single_bot(db_business.id)
                    _logger.info(f"Bot de Telegram configurado para negocio {db_business.id} - Canales: Chat Web + Telegram")
                else:
                    _logger.info(f"Negocio {db_business.id} creado sin bot de Telegram - Canales: Chat Web + Admin")
            except Exception as e:
                _logger.error(f"Error al configurar bot para negocio {db_business.id}: {e}")

            # Sincronizar con RAG
            try:
                sync_business_to_rag(db_business)
            except Exception as e:
                _logger.error(f"Error al sincronizar negocio {db_business.id} al RAG: {e}")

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
            elif "slug" in str(e.orig):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Ya existe un negocio con esta URL"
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
    def get_business_by_slug(db: Session, slug: str) -> Optional[Business]:
        """Obtener negocio por slug"""
        return db.query(Business).filter(Business.slug == slug).first()
    
    @staticmethod
    def get_business_by_email(db: Session, email: str) -> Optional[Business]:
        """Obtener negocio por email"""
        return db.query(Business).filter(Business.email == email).first()
    
    @staticmethod
    def get_businesses(db: Session, skip: int = 0, limit: int = 100) -> List[Business]:
        """Obtener lista de negocios"""
        return db.query(Business).offset(skip).limit(limit).all()
    
    @staticmethod
    async def update_business(db: Session, business_id: int, business_data: BusinessUpdate) -> Optional[Business]:
        """Actualizar negocio"""
        db_business = BusinessService.get_business_by_id(db, business_id)
        if not db_business:
            return None
        
        update_data = business_data.dict(exclude_unset=True)
        
        # Si se actualiza el nombre y no el slug, regenerar slug
        if 'name' in update_data and 'slug' not in update_data:
            base_slug = generate_slug(update_data['name'])
            update_data['slug'] = ensure_unique_slug(base_slug, business_id, db)
        
        # Guardar valores anteriores para comparación
        old_token = db_business.telegram_bot_token
        old_enabled = db_business.chatbot_enabled
        
        for field, value in update_data.items():
            setattr(db_business, field, value)
        
        try:
            db.commit()
            db.refresh(db_business)

            # Verificar si se cambió configuración del bot
            if any(key in update_data for key in ['telegram_bot_token', 'chatbot_enabled']):
                try:
                    # Detener polling anterior si es necesario
                    if (old_token != db_business.telegram_bot_token) or (old_enabled and not db_business.chatbot_enabled):
                        if business_id in active_polling_tasks:
                            task = active_polling_tasks.pop(business_id)
                            task.cancel()
                            try:
                                await task
                            except asyncio.CancelledError:
                                pass
                            _logger.info(f"Polling detenido para bot {business_id} durante actualización")

                    # Recargar configuraciones y reiniciar bot si está habilitado
                    if db_business.telegram_bot_token and db_business.chatbot_enabled:
                        await start_single_bot(db_business.id)

                except Exception as e:
                    _logger.error(f"Error al actualizar configuración de bot {business_id}: {e}")

            # Sincronizar con RAG
            try:
                sync_business_to_rag(db_business)
            except Exception as e:
                _logger.error(f"Error al sincronizar negocio {db_business.id} al RAG: {e}")

            return db_business
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Error al actualizar el negocio"
            )
    
    @staticmethod
    async def delete_business(db: Session, business_id: int) -> bool:
        """Eliminar negocio"""
        db_business = BusinessService.get_business_by_id(db, business_id)
        if not db_business:
            return False
        
        # Limpiar configuración de bot de forma asíncrona
        try:
            # Cancelar tarea de polling si existe
            if business_id in active_polling_tasks:
                task = active_polling_tasks.pop(business_id)
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                _logger.info(f"Tarea de polling cancelada para bot {business_id}")
            
            # Remover del cache
            active_bots.pop(business_id, None)
            _logger.info(f"Bot {business_id} removido del cache")
            
        except Exception as e:
            _logger.error(f"Error al limpiar bot {business_id}: {e}")
        
        # Eliminar de la base de datos
        db.delete(db_business)
        db.commit()

        # Remover del RAG
        try:
            remove_business_from_rag(business_id)
        except Exception as e:
            _logger.error(f"Error al eliminar negocio {business_id} del RAG: {e}")

        return True