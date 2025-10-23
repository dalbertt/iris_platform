from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from app.database import get_database
from app.models.service import Service
from app.models.business import Business
from app.schemas.service import ServiceCreate, ServiceResponse, ServiceListResponse, ServiceUpdate
from app.services.rag_service import sync_service_to_rag, remove_service_from_rag
import logging

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/services", tags=["Services"])

@router.post("/", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(
    service_in: ServiceCreate,
    db: Session = Depends(get_database)
):
    """
    Crear un nuevo servicio para un negocio.
    Incluye validación de business_id y multi-tenancy.
    """
    try:
        # Validar que el business_id existe
        business = db.query(Business).filter(Business.id == service_in.business_id).first()
        if not business:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Business con ID {service_in.business_id} no encontrado"
            )
        
        # Crear el servicio
        service = Service(
            name=service_in.name,
            description=service_in.description,
            duration_minutes=service_in.duration_minutes,
            price=service_in.price,
            category=service_in.category,
            service_type=service_in.service_type,
            status=service_in.status,
            is_available_online=service_in.is_available_online,
            requires_appointment=service_in.requires_appointment,
            max_participants=service_in.max_participants,
            business_id=service_in.business_id,
            image_url=service_in.image_url,
            requirements=service_in.requirements,
            preparation_instructions=service_in.preparation_instructions,
            attributes=service_in.attributes,
            variants=service_in.variants,
            tags=service_in.tags,
            keywords=service_in.keywords,
            is_featured=service_in.is_featured,
            has_variable_pricing=service_in.has_variable_pricing,
            price_range_min=service_in.price_range_min,
            price_range_max=service_in.price_range_max,
        )
        
        db.add(service)
        db.commit()
        db.refresh(service)
        
        _logger.info(f"Servicio creado exitosamente: ID={service.id}, Business={service.business_id}, Name='{service.name}'")
        
        # Auto-sync con RAG (Fase 2)
        try:
            sync_service_to_rag(service)
            _logger.info(f"Servicio {service.id} sincronizado con RAG exitosamente")
        except Exception as e:
            _logger.warning(f"Error sincronizando servicio {service.id} con RAG: {e}")
            # No fallar la creación por error de sincronización RAG
        
        return service
        
    except Exception as e:
        db.rollback()
        _logger.error(f"Error creando servicio: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}"
        )

@router.get("/", response_model=ServiceListResponse)
def list_services(
    business_id: int,
    page: int = 1,
    per_page: int = 10,
    db: Session = Depends(get_database)
):
    """
    Listar servicios de un negocio específico.
    Implementa paginación y aislamiento multi-tenant.
    """
    try:
        # Validar que el business_id existe
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Business con ID {business_id} no encontrado"
            )
        
        # Calcular offset para paginación
        offset = (page - 1) * per_page
        
        # Query con filtro por business_id (multi-tenancy)
        query = db.query(Service).filter(Service.business_id == business_id)
        
        # Obtener total de registros
        total = query.count()
        
        # Obtener servicios paginados
        services = query.offset(offset).limit(per_page).all()
        
        # Calcular páginas totales
        total_pages = (total + per_page - 1) // per_page
        
        _logger.info(f"Servicios listados: Business={business_id}, Total={total}, Page={page}")
        
        return ServiceListResponse(
            services=services,
            total=total,
            page=page,
            per_page=per_page,
            total_pages=total_pages
        )
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error listando servicios: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}"
        )

@router.get("/{service_id}", response_model=ServiceResponse)
def get_service(
    service_id: int,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Obtener un servicio específico.
    Incluye validación de multi-tenancy via business_id.
    """
    try:
        # Query con filtro por business_id para asegurar multi-tenancy
        service = db.query(Service).filter(
            Service.id == service_id,
            Service.business_id == business_id
        ).first()
        
        if not service:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Servicio con ID {service_id} no encontrado para el business {business_id}"
            )
        
        return service
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error obteniendo servicio: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}"
        )

@router.put("/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: int,
    service_update: ServiceUpdate,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Actualizar un servicio específico.
    Incluye auto-sync con RAG y validación de multi-tenancy.
    """
    try:
        # Buscar servicio con validación de multi-tenancy
        service = db.query(Service).filter(
            Service.id == service_id,
            Service.business_id == business_id
        ).first()
        
        if not service:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Servicio con ID {service_id} no encontrado para el business {business_id}"
            )
        
        # Actualizar campos proporcionados
        update_data = service_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(service, field, value)
        
        db.commit()
        db.refresh(service)
        
        _logger.info(f"Servicio actualizado exitosamente: ID={service.id}, Business={service.business_id}")
        
        # Auto-sync con RAG
        try:
            sync_service_to_rag(service)
            _logger.info(f"Servicio {service.id} re-sincronizado con RAG exitosamente")
        except Exception as e:
            _logger.warning(f"Error re-sincronizando servicio {service.id} con RAG: {e}")
        
        return service
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        _logger.error(f"Error actualizando servicio: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}"
        )

@router.delete("/{service_id}")
def delete_service(
    service_id: int,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Eliminar un servicio específico.
    Incluye remoción automática del RAG y validación de multi-tenancy.
    """
    try:
        # Buscar servicio con validación de multi-tenancy
        service = db.query(Service).filter(
            Service.id == service_id,
            Service.business_id == business_id
        ).first()
        
        if not service:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Servicio con ID {service_id} no encontrado para el business {business_id}"
            )
        
        # Eliminar de la base de datos
        db.delete(service)
        db.commit()
        
        _logger.info(f"Servicio eliminado exitosamente: ID={service_id}, Business={business_id}")
        
        # Remover del RAG
        try:
            remove_service_from_rag(service_id, business_id)
            _logger.info(f"Servicio {service_id} removido del RAG exitosamente")
        except Exception as e:
            _logger.warning(f"Error removiendo servicio {service_id} del RAG: {e}")
        
        return {"message": f"Servicio {service_id} eliminado exitosamente"}
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        _logger.error(f"Error eliminando servicio: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}"
        )