"""
Delivery Zone Service - Gestión de zonas de entrega por negocio
Responsabilidades:
- CRUD completo de zonas de entrega
- Validación de zonascon duplicados de nombres por negocio
- Cálculo de costos de entrega
"""

import logging
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.delivery_zone import DeliveryZone
from app.models.business import Business
from app.schemas.delivery_zone import (
    DeliveryZoneCreate, 
    DeliveryZoneUpdate,
    DeliveryZoneResponse
)

_logger = logging.getLogger(__name__)


class DeliveryZoneService:
    """Servicio de gestión de zonas de entrega"""
    
    @staticmethod
    def create_delivery_zone(zone_data: DeliveryZoneCreate, db: Session) -> DeliveryZone:
        """
        Crear nueva zona de entrega con validaciones.
        
        Validaciones:
        1. Negocio existe
        2. No existe otra zona con el mismo nombre para este negocio (activa o inactiva)
        """
        
        # Validar que el negocio existe
        business = db.query(Business).filter(Business.id == zone_data.business_id).first()
        if not business:
            raise ValueError(f"Negocio {zone_data.business_id} no encontrado")
        
        # Validar que no existe otra zona con el mismo nombre en este negocio
        existing_zone = db.query(DeliveryZone).filter(
            and_(
                DeliveryZone.business_id == zone_data.business_id,
                DeliveryZone.zone_name == zone_data.zone_name
            )
        ).first()
        
        if existing_zone:
            raise ValueError(
                f"Ya existe una zona de entrega con el nombre '{zone_data.zone_name}' "
                f"para este negocio"
            )
        
        # Crear zona de entrega
        delivery_zone = DeliveryZone(
            business_id=zone_data.business_id,
            zone_name=zone_data.zone_name,
            description=zone_data.description,
            delivery_cost=zone_data.delivery_cost,
            is_active=zone_data.is_active
        )
        
        db.add(delivery_zone)
        db.commit()
        db.refresh(delivery_zone)
        
        _logger.info(
            f"✅ Zona de entrega creada: {delivery_zone.zone_name} "
            f"(${delivery_zone.delivery_cost}) para negocio {delivery_zone.business_id}"
        )
        
        return delivery_zone
    
    @staticmethod
    def get_delivery_zone_by_id(zone_id: int, db: Session) -> Optional[DeliveryZone]:
        """Obtener zona de entrega por ID"""
        return db.query(DeliveryZone).filter(DeliveryZone.id == zone_id).first()
    
    @staticmethod
    def get_delivery_zones_by_business(
        business_id: int, 
        only_active: bool = False,
        db: Session = None
    ) -> List[DeliveryZone]:
        """
        Obtener todas las zonas de entrega de un negocio.
        
        Args:
            business_id: ID del negocio
            only_active: Si True, solo retorna zonas activas
            db: Sesión de base de datos
        """
        query = db.query(DeliveryZone).filter(DeliveryZone.business_id == business_id)
        
        if only_active:
            query = query.filter(DeliveryZone.is_active == True)
        
        return query.order_by(DeliveryZone.zone_name).all()
    
    @staticmethod
    def update_delivery_zone(
        zone_id: int, 
        zone_data: DeliveryZoneUpdate, 
        db: Session
    ) -> DeliveryZone:
        """
        Actualizar zona de entrega existente con validaciones.
        
        Validaciones:
        1. Zona existe
        2. Si se cambia el nombre, no debe existir otra zona con ese nombre
        """
        
        # Buscar zona existente
        delivery_zone = db.query(DeliveryZone).filter(DeliveryZone.id == zone_id).first()
        if not delivery_zone:
            raise ValueError(f"Zona de entrega {zone_id} no encontrada")
        
        # Si se está cambiando el nombre, validar que no exista otra zona con ese nombre
        if zone_data.zone_name and zone_data.zone_name != delivery_zone.zone_name:
            existing_zone = db.query(DeliveryZone).filter(
                and_(
                    DeliveryZone.business_id == delivery_zone.business_id,
                    DeliveryZone.zone_name == zone_data.zone_name,
                    DeliveryZone.id != zone_id
                )
            ).first()
            
            if existing_zone:
                raise ValueError(
                    f"Ya existe otra zona de entrega con el nombre '{zone_data.zone_name}' "
                    f"para este negocio"
                )
        
        # Actualizar campos proporcionados
        update_data = zone_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(delivery_zone, field, value)
        
        db.commit()
        db.refresh(delivery_zone)
        
        _logger.info(f"✅ Zona de entrega actualizada: {delivery_zone.zone_name} (ID: {zone_id})")
        
        return delivery_zone
    
    @staticmethod
    def delete_delivery_zone(zone_id: int, db: Session) -> bool:
        """
        Eliminar zona de entrega.
        
        Nota: Esto hace un hard delete. Si hay órdenes vinculadas, fallará por FK constraint.
        Considera usar soft delete (is_active=False) en su lugar.
        """
        
        delivery_zone = db.query(DeliveryZone).filter(DeliveryZone.id == zone_id).first()
        if not delivery_zone:
            raise ValueError(f"Zona de entrega {zone_id} no encontrada")
        
        zone_name = delivery_zone.zone_name
        
        try:
            db.delete(delivery_zone)
            db.commit()
            _logger.info(f"✅ Zona de entrega eliminada: {zone_name} (ID: {zone_id})")
            return True
        except Exception as e:
            db.rollback()
            _logger.error(f"❌ Error al eliminar zona de entrega {zone_id}: {e}")
            raise ValueError(
                f"No se puede eliminar la zona '{zone_name}' porque tiene órdenes asociadas. "
                f"Considere desactivarla en su lugar."
            )
    
    @staticmethod
    def toggle_zone_status(zone_id: int, db: Session) -> DeliveryZone:
        """Activar/desactivar una zona de entrega"""
        
        delivery_zone = db.query(DeliveryZone).filter(DeliveryZone.id == zone_id).first()
        if not delivery_zone:
            raise ValueError(f"Zona de entrega {zone_id} no encontrada")
        
        delivery_zone.is_active = not delivery_zone.is_active
        db.commit()
        db.refresh(delivery_zone)
        
        status = "activada" if delivery_zone.is_active else "desactivada"
        _logger.info(f"✅ Zona de entrega {status}: {delivery_zone.zone_name} (ID: {zone_id})")
        
        return delivery_zone
    
    @staticmethod
    def calculate_delivery_cost(
        zone_id: int,
        db: Session
    ) -> float:
        """
        Obtener el costo de entrega para una zona específica.
        
        Retorna el costo si la zona existe y está activa, sino lanza error.
        """
        
        delivery_zone = db.query(DeliveryZone).filter(
            and_(
                DeliveryZone.id == zone_id,
                DeliveryZone.is_active == True
            )
        ).first()
        
        if not delivery_zone:
            raise ValueError(
                f"Zona de entrega {zone_id} no encontrada o está inactiva"
            )
        
        return delivery_zone.delivery_cost
    
    @staticmethod
    def find_zone_by_name(
        business_id: int,
        zone_name: str,
        db: Session
    ) -> Optional[DeliveryZone]:
        """
        Buscar zona de entrega por nombre (case-insensitive).
        
        Útil para el LLM tool que captura el nombre de zona del cliente.
        """
        
        return db.query(DeliveryZone).filter(
            and_(
                DeliveryZone.business_id == business_id,
                DeliveryZone.zone_name.ilike(zone_name),  # Case-insensitive
                DeliveryZone.is_active == True
            )
        ).first()
