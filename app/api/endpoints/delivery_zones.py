"""
Delivery Zones API - Administración de zonas de entrega por negocio
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List
import logging

from app.database import get_database
from app.schemas.delivery_zone import (
    DeliveryZoneCreate,
    DeliveryZoneUpdate,
    DeliveryZoneResponse,
    DeliveryZoneListResponse
)
from app.services.delivery_zone_service import DeliveryZoneService

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/delivery-zones", tags=["Delivery Zones"])


@router.post("/", response_model=DeliveryZoneResponse, status_code=status.HTTP_201_CREATED)
def create_delivery_zone(
    zone_in: DeliveryZoneCreate,
    db: Session = Depends(get_database)
):
    """
    Crear nueva zona de entrega para un negocio.
    
    - **business_id**: ID del negocio
    - **zone_name**: Nombre de la zona (ej: "Vedado", "Centro Habana")
    - **delivery_cost**: Costo fijo de entrega a esta zona
    - **description**: Descripción opcional de cobertura
    - **is_active**: Estado de la zona (default: True)
    """
    try:
        _logger.info(
            f"Creando zona de entrega '{zone_in.zone_name}' "
            f"para negocio {zone_in.business_id}"
        )
        
        delivery_zone = DeliveryZoneService.create_delivery_zone(zone_in, db)
        return delivery_zone
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        _logger.error(f"Error creando zona de entrega: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al crear zona de entrega: {str(e)}"
        )


@router.get("/business/{business_id}", response_model=DeliveryZoneListResponse)
def list_delivery_zones_by_business(
    business_id: int,
    only_active: bool = Query(False, description="Solo zonas activas"),
    db: Session = Depends(get_database)
):
    """
    Listar todas las zonas de entrega de un negocio.
    
    - **business_id**: ID del negocio
    - **only_active**: Si True, solo retorna zonas activas
    """
    try:
        zones = DeliveryZoneService.get_delivery_zones_by_business(
            business_id=business_id,
            only_active=only_active,
            db=db
        )
        
        return DeliveryZoneListResponse(
            zones=zones,
            total=len(zones)
        )
        
    except Exception as e:
        _logger.error(f"Error listando zonas de entrega: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al listar zonas de entrega: {str(e)}"
        )


@router.get("/{zone_id}", response_model=DeliveryZoneResponse)
def get_delivery_zone(
    zone_id: int,
    db: Session = Depends(get_database)
):
    """Obtener detalles de una zona de entrega específica"""
    
    delivery_zone = DeliveryZoneService.get_delivery_zone_by_id(zone_id, db)
    
    if not delivery_zone:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zona de entrega {zone_id} no encontrada"
        )
    
    return delivery_zone


@router.put("/{zone_id}", response_model=DeliveryZoneResponse)
def update_delivery_zone(
    zone_id: int,
    zone_update: DeliveryZoneUpdate,
    db: Session = Depends(get_database)
):
    """
    Actualizar una zona de entrega existente.
    
    Todos los campos son opcionales. Solo se actualizan los campos proporcionados.
    """
    try:
        delivery_zone = DeliveryZoneService.update_delivery_zone(
            zone_id, 
            zone_update, 
            db
        )
        return delivery_zone
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        _logger.error(f"Error actualizando zona de entrega: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al actualizar zona de entrega: {str(e)}"
        )


@router.delete("/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_delivery_zone(
    zone_id: int,
    db: Session = Depends(get_database)
):
    """
    Eliminar una zona de entrega.
    
    **Nota**: Si existen órdenes vinculadas a esta zona, la eliminación fallará.
    En ese caso, considere desactivar la zona en lugar de eliminarla.
    """
    try:
        DeliveryZoneService.delete_delivery_zone(zone_id, db)
        return None
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        _logger.error(f"Error eliminando zona de entrega: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al eliminar zona de entrega: {str(e)}"
        )


@router.patch("/{zone_id}/toggle-status", response_model=DeliveryZoneResponse)
def toggle_delivery_zone_status(
    zone_id: int,
    db: Session = Depends(get_database)
):
    """
    Activar/desactivar una zona de entrega.
    
    Método alternativo a eliminar para preservar el histórico de órdenes.
    """
    try:
        delivery_zone = DeliveryZoneService.toggle_zone_status(zone_id, db)
        return delivery_zone
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        _logger.error(f"Error cambiando estado de zona de entrega: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al cambiar estado: {str(e)}"
        )


@router.get("/{zone_id}/cost", response_model=dict)
def get_delivery_cost(
    zone_id: int,
    db: Session = Depends(get_database)
):
    """
    Obtener el costo de entrega para una zona específica.
    
    Útil para el LLM tool que necesita calcular el total del pedido.
    """
    try:
        cost = DeliveryZoneService.calculate_delivery_cost(zone_id, db)
        return {"zone_id": zone_id, "delivery_cost": cost}
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        _logger.error(f"Error obteniendo costo de entrega: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al obtener costo: {str(e)}"
        )
