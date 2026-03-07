"""
Servicio para gestión de clientes de Telegram
"""
from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status
from datetime import datetime, timezone

from app.models.customer import Customer
from app.models.business import Business
import logging

_logger = logging.getLogger(__name__)

class CustomerService:
    """Servicio para gestionar clientes que usan el bot de Telegram"""
    
    @staticmethod
    def get_or_create_customer(
        db: Session, 
        telegram_user_data: dict, 
        business_id: int
    ) -> Customer:
        """
        Obtiene o crea un cliente basado en datos de Telegram
        
        Args:
            db: Sesión de base de datos
            telegram_user_data: Datos del usuario de Telegram (from update["message"]["from"])
            business_id: ID del negocio al que pertenece el cliente
            
        Returns:
            Customer: Cliente existente o recién creado
            
        Raises:
            HTTPException: Si el negocio no existe o hay errores de integridad
        """
        telegram_user_id = telegram_user_data.get("id")
        
        if not telegram_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="telegram_user_id es requerido"
            )
        
        try:
            # Verificar que el negocio existe
            business = db.query(Business).filter(Business.id == business_id).first()
            if not business:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Negocio {business_id} no encontrado"
                )
            
            # Buscar cliente existente
            customer = db.query(Customer).filter(
                Customer.telegram_user_id == telegram_user_id,
                Customer.business_id == business_id
            ).first()
            
            if customer:
                # Actualizar información si es necesario
                customer.telegram_username = telegram_user_data.get("username")
                customer.first_name = telegram_user_data.get("first_name")
                customer.last_name = telegram_user_data.get("last_name")
                customer.last_active = datetime.now(timezone.utc)
                
                db.commit()
                db.refresh(customer)
                
                _logger.info(f"Cliente actualizado: {customer.telegram_user_id} en negocio {business_id}")
                return customer
            
            # Crear nuevo cliente
            customer = Customer(
                telegram_user_id=telegram_user_id,
                telegram_username=telegram_user_data.get("username"),
                first_name=telegram_user_data.get("first_name"),
                last_name=telegram_user_data.get("last_name"),
                business_id=business_id,
                source="TELEGRAM",
                language_code=telegram_user_data.get("language_code", "es"),
                last_active=datetime.now(timezone.utc)
            )
            
            db.add(customer)
            db.commit()
            db.refresh(customer)
            
            _logger.info(f"Cliente creado: {customer.telegram_user_id} en negocio {business_id}")
            return customer
            
        except IntegrityError as e:
            db.rollback()
            _logger.error(f"Error de integridad creando cliente: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cliente ya existe o conflicto de datos"
            )
        except Exception as e:
            db.rollback()
            _logger.error(f"Error creando cliente: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error interno del servidor"
            )
    
    @staticmethod
    def get_or_create_from_session(
        db: Session,
        session_id: str,
        business_id: int,
        first_name: Optional[str] = None,
        phone: Optional[str] = None,
        email: Optional[str] = None
    ) -> Customer:
        """
        Obtiene o crea un cliente desde web chat usando session_id.
        
        Args:
            db: Sesión de base de datos
            session_id: ID de sesión del navegador
            business_id: ID del negocio
            first_name: Nombre capturado en conversación (opcional)
            phone: Teléfono capturado (opcional)
            email: Email capturado (opcional)
            
        Returns:
            Customer: Cliente existente o nuevo
            
        Raises:
            HTTPException: Si el negocio no existe o hay errores de integridad
        """
        if not session_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="session_id es requerido"
            )
        
        try:
            # Verificar que el negocio existe
            business = db.query(Business).filter(Business.id == business_id).first()
            if not business:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Negocio {business_id} no encontrado"
                )
            
            # Buscar cliente existente por session_id
            customer = db.query(Customer).filter(
                Customer.session_id == session_id,
                Customer.business_id == business_id
            ).first()
            
            if customer:
                # Actualizar información si cambió
                updated = False
                
                if first_name and first_name != customer.first_name:
                    customer.first_name = first_name
                    updated = True
                
                if phone and phone != customer.phone:
                    customer.phone = phone
                    updated = True
                
                if email and email != customer.email:
                    customer.email = email
                    updated = True
                
                customer.last_active = datetime.now(timezone.utc)
                db.commit()
                db.refresh(customer)
                
                if updated:
                    _logger.info(f"Cliente web actualizado: session={session_id[:10]}... en negocio {business_id}")
                
                return customer
            
            # Crear nuevo cliente de web chat
            customer = Customer(
                business_id=business_id,
                session_id=session_id,
                first_name=first_name or "Cliente Web",
                phone=phone,
                email=email,
                source="WEBCHAT",
                language_code="es",
                last_active=datetime.now(timezone.utc)
            )
            
            db.add(customer)
            db.commit()
            db.refresh(customer)
            
            _logger.info(f"Cliente web creado: session={session_id[:10]}... en negocio {business_id}")
            return customer
            
        except IntegrityError as e:
            db.rollback()
            _logger.error(f"Error de integridad creando cliente web: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cliente ya existe o conflicto de datos"
            )
        except Exception as e:
            db.rollback()
            _logger.error(f"Error creando cliente web: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error interno del servidor"
            )
    
    @staticmethod
    def get_customer_by_telegram_id(
        db: Session, 
        telegram_user_id: int, 
        business_id: int
    ) -> Optional[Customer]:
        """
        Busca un cliente por su ID de Telegram en un negocio específico
        
        Args:
            db: Sesión de base de datos
            telegram_user_id: ID del usuario en Telegram
            business_id: ID del negocio
            
        Returns:
            Optional[Customer]: Cliente encontrado o None
        """
        try:
            return db.query(Customer).filter(
                Customer.telegram_user_id == telegram_user_id,
                Customer.business_id == business_id
            ).first()
        except Exception as e:
            _logger.error(f"Error buscando cliente {telegram_user_id}: {str(e)}")
            return None
    
    @staticmethod
    def update_customer_info(
        db: Session,
        customer_id: int,
        phone: Optional[str] = None,
        email: Optional[str] = None,
        **additional_fields
    ) -> Optional[Customer]:
        """
        Actualiza información adicional del cliente
        
        Args:
            db: Sesión de base de datos
            customer_id: ID del cliente
            phone: Teléfono del cliente (opcional)
            email: Email del cliente (opcional)
            **additional_fields: Campos adicionales
            
        Returns:
            Optional[Customer]: Cliente actualizado o None si no existe
        """
        try:
            customer = db.query(Customer).filter(Customer.id == customer_id).first()
            if not customer:
                return None
            
            if phone:
                customer.phone = phone
            if email:
                customer.email = email
            
            # Actualizar campos adicionales permitidos
            for field, value in additional_fields.items():
                if hasattr(customer, field) and field not in ['id', 'telegram_user_id', 'business_id']:
                    setattr(customer, field, value)
            
            db.commit()
            db.refresh(customer)
            
            _logger.info(f"Cliente {customer_id} actualizado")
            return customer
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error actualizando cliente {customer_id}: {str(e)}")
            return None
    
    @staticmethod
    def update_customer_info_from_conversation(
        db: Session,
        customer: Customer,
        client_name: Optional[str] = None,
        client_phone: Optional[str] = None,
        client_email: Optional[str] = None
    ) -> Customer:
        """
        Actualiza información del cliente capturada durante la conversación con el asistente.
        Útil para cuando el LLM extrae datos del cliente durante pedidos o citas.
        
        Args:
            db: Sesión de base de datos
            customer: Instancia del cliente a actualizar
            client_name: Nombre completo capturado (se asigna a first_name)
            client_phone: Teléfono capturado
            client_email: Email capturado
            
        Returns:
            Customer: Cliente actualizado
        """
        try:
            updated = False
            
            # Actualizar nombre si se capturó y es diferente
            if client_name and client_name != customer.first_name:
                # Para clientes web que tienen "Cliente Web" como nombre por defecto
                if customer.first_name == "Cliente Web" or not customer.first_name:
                    customer.first_name = client_name
                    updated = True
                    _logger.info(f"Nombre del cliente {customer.id} actualizado: '{client_name}'")
            
            # Actualizar teléfono si se capturó
            if client_phone and client_phone != customer.phone:
                customer.phone = client_phone
                updated = True
                _logger.info(f"Teléfono del cliente {customer.id} actualizado")
            
            # Actualizar email si se capturó
            if client_email and client_email != customer.email:
                customer.email = client_email
                updated = True
                _logger.info(f"Email del cliente {customer.id} actualizado")
            
            if updated:
                customer.last_active = datetime.now(timezone.utc)
                db.commit()
                db.refresh(customer)
            
            return customer
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error actualizando info conversacional del cliente {customer.id}: {str(e)}")
            # No fallar, solo retornar el customer sin cambios
            return customer
    
    @staticmethod
    def block_customer(
        db: Session,
        customer_id: int,
        blocked: bool = True
    ) -> bool:
        """
        Bloquea o desbloquea un cliente
        
        Args:
            db: Sesión de base de datos
            customer_id: ID del cliente
            blocked: True para bloquear, False para desbloquear
            
        Returns:
            bool: True si fue exitoso
        """
        try:
            customer = db.query(Customer).filter(Customer.id == customer_id).first()
            if not customer:
                return False
            
            customer.is_blocked = blocked
            db.commit()
            
            action = "bloqueado" if blocked else "desbloqueado"
            _logger.info(f"Cliente {customer_id} {action}")
            return True
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error {'bloqueando' if blocked else 'desbloqueando'} cliente {customer_id}: {str(e)}")
            return False
    
    @staticmethod
    def get_business_customers(
        db: Session,
        business_id: int,
        include_blocked: bool = False,
        limit: int = 100,
        offset: int = 0
    ) -> List[Customer]:
        """
        Obtiene todos los clientes de un negocio
        
        Args:
            db: Sesión de base de datos
            business_id: ID del negocio
            include_blocked: Si incluir clientes bloqueados
            limit: Límite de resultados
            offset: Desplazamiento para paginación
            
        Returns:
            List[Customer]: Lista de clientes
        """
        try:
            query = db.query(Customer).filter(Customer.business_id == business_id)
            
            if not include_blocked:
                query = query.filter(Customer.is_blocked == False)
            
            query = query.order_by(Customer.created_at.desc())
            query = query.offset(offset).limit(limit)
            
            return query.all()
            
        except Exception as e:
            _logger.error(f"Error obteniendo clientes del negocio {business_id}: {str(e)}")
            return []
    
    @staticmethod
    def update_conversation_state(
        db: Session,
        customer_id: int,
        conversation_state: Optional[str] = None,
        last_message_id: Optional[int] = None
    ) -> bool:
        """
        Actualiza el estado de conversación del cliente
        
        Args:
            db: Sesión de base de datos
            customer_id: ID del cliente
            conversation_state: Estado de la conversación
            last_message_id: ID del último mensaje
            
        Returns:
            bool: True si fue exitoso
        """
        try:
            customer = db.query(Customer).filter(Customer.id == customer_id).first()
            if not customer:
                return False
            
            if conversation_state is not None:
                customer.conversation_state = conversation_state
            if last_message_id is not None:
                customer.last_message_id = last_message_id
            
            customer.last_active = datetime.now(timezone.utc)
            db.commit()
            
            return True
            
        except Exception as e:
            db.rollback()
            _logger.error(f"Error actualizando estado conversacional del cliente {customer_id}: {str(e)}")
            return False