from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import List, Optional
from pathlib import Path
from app.database import get_database
from app.models.service import Service, ServiceStatus, ServiceCategory, ServiceType
from app.models.business import Business
from app.schemas.service import ServiceCreate, ServiceResponse, ServiceListResponse, ServiceUpdate
from app.schemas.service_bulk import BulkStatusUpdate, BulkServiceResponse, ServiceStatsResponse
from app.services.rag_service import sync_service_to_rag, remove_service_from_rag
from app.api.utils.service_validators import (
    validate_business_exists_and_active,
    validate_service_ownership,
    validate_service_business_constraints,
    validate_service_name_uniqueness,
    validate_bulk_operation_limits,
    normalize_category_name,
    infer_category_name_from_service_name,
    ServiceValidationError
)
import logging

_logger = logging.getLogger(__name__)

# Configuración para upload de imágenes de servicios
UPLOAD_DIR = Path("/app/uploads")
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

router = APIRouter(prefix="/services", tags=["Service Management"])

@router.post("/", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(
    service_in: ServiceCreate,
    db: Session = Depends(get_database)
):
    """
    Crear un nuevo servicio para un negocio con validaciones avanzadas.
    
    - Valida que el business existe y está activo
    - Valida que el nombre del servicio es único
    - Valida constraints de negocio
    - Sincroniza automáticamente con RAG
    """
    try:
        _logger.info(f"Creando servicio '{service_in.name}' para business {service_in.business_id}")
        
        # Validar business existe y está activo
        business = validate_business_exists_and_active(service_in.business_id, db)
        
        # Validar constraints específicos del negocio
        validate_service_business_constraints(service_in.dict(), business)
        
        # Validar unicidad del nombre
        validate_service_name_uniqueness(service_in.name, service_in.business_id, db)
        
        # 🆕 Normalizar categoría si está presente, sino inferir desde nombre
        normalized_category_name = normalize_category_name(service_in.category_name)
        if not normalized_category_name:
            normalized_category_name = infer_category_name_from_service_name(service_in.name)
            _logger.info(f"Categoría inferida desde nombre: '{normalized_category_name}'")
        
        # Crear el servicio
        service = Service(
            name=service_in.name,
            description=service_in.description,
            duration_minutes=service_in.duration_minutes,
            price=service_in.price,
            # category (enum) está DEPRECADO - solo se usa category_name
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
            category_name=normalized_category_name,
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
        
        # Auto-sync con RAG
        try:
            sync_service_to_rag(service)
            _logger.info(f"Servicio {service.id} sincronizado con RAG exitosamente")
            
            # 🆕 Sincronizar business para actualizar resumen de categorías
            from app.services.rag_service import sync_business_to_rag
            sync_business_to_rag(business, db_session=db)
            _logger.info(f"Business {business.id} re-sincronizado con categorias actualizadas")
        except Exception as e:
            _logger.warning(f"Error sincronizando con RAG: {e}")
            # No fallar la creación por error de sincronización RAG
        
        return service
        
    except ServiceValidationError as e:
        _logger.warning(f"Error de validación creando servicio: {e.message}")
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except Exception as e:
        db.rollback()
        _logger.error(f"Error inesperado creando servicio: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor al crear el servicio"
        )
    
@router.post("/{service_id}/upload-image", response_model=ServiceResponse)
async def upload_service_image(
    service_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_database)
):
    """
    Subir una imagen para un servicio específico.

    - **service_id**: ID del servicio al que se le asignará la imagen
    - **file**: Archivo de imagen a subir (jpg, jpeg, png, webp, máx 5MB)
    """

    # Validar que el servicio existe
    service = db.query(Service).filter(Service.id == service_id).first()

    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Servicio {service_id} no encontrado"
        )
    
    # Validar extensión del archivo
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato de archivo no permitido. Use: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # Crear directorio para el negocio si no existe
    business_dir = UPLOAD_DIR / f"business_{service.business_id}" / "services"
    business_dir.mkdir(parents=True, exist_ok=True)
    
    # Generar nombre de archivo: {service_id}_image{ext}
    filename = f"{service_id}_image{file_ext}"
    file_path = business_dir / filename

    try:
        # Leer contenido del archivo
        contents = await file.read()
        
        # Validar tamaño
        if len(contents) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Archivo muy grande. Máximo: {MAX_FILE_SIZE / (1024 * 1024):.1f}MB"
            )
        
        # Guardar archivo
        with open(file_path, "wb") as f:
            f.write(contents)
        
        # Actualizar URL de la imagen en base de datos
        image_url = f"/uploads/business_{service.business_id}/services/{filename}"
        service.image_url = image_url
        
        db.commit()
        db.refresh(service)
        
        _logger.info(f"✅ Imagen subida para servicio {service_id}: {image_url}")
        
        # Re-sincronizar servicio al RAG con nueva imagen
        try:
            sync_service_to_rag(service)
        except Exception as e:
            _logger.error(f"Error sincronizando servicio al RAG: {e}")
        
        return service
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error al subir imagen: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al procesar el archivo"
        )
    
@router.get("/", response_model=ServiceListResponse)
def list_services(
    business_id: int,
    page: int = Query(1, ge=1, description="Número de página"),
    per_page: int = Query(10, ge=1, le=100, description="Servicios por página"),
    status: Optional[ServiceStatus] = Query(None, description="Filtrar por estado"),
    category_name: Optional[str] = Query(None, description="Filtrar por nombre de categoría"),
    service_type: Optional[ServiceType] = Query(None, description="Filtrar por tipo"),
    search: Optional[str] = Query(None, description="Búsqueda en nombre y descripción"),
    featured_only: bool = Query(False, description="Solo servicios destacados"),
    available_online: Optional[bool] = Query(None, description="Filtrar por disponibilidad online"),
    db: Session = Depends(get_database)
):
    """
    Listar servicios de un negocio con filtros avanzados y paginación.
    
    - Valida que el business existe y está activo
    - Múltiples filtros: estado, categoría, tipo, búsqueda de texto
    - Paginación con límites razonables
    - Aislamiento multi-tenant garantizado
    """
    try:
        _logger.info(f"Listando servicios para business {business_id} con filtros")
        
        # Validar business existe y está activo
        business = validate_business_exists_and_active(business_id, db)
        
        # Calcular offset para paginación
        offset = (page - 1) * per_page
        
        # Query base con filtro por business_id (multi-tenancy)
        query = db.query(Service).filter(Service.business_id == business_id)
        
        # Aplicar filtros opcionales
        if status:
            query = query.filter(Service.status == status)
        
        if category_name:
            query = query.filter(Service.category_name.ilike(f"%{category_name}%"))
            
        if service_type:
            query = query.filter(Service.service_type == service_type)
            
        if featured_only:
            query = query.filter(Service.is_featured == True)
            
        if available_online is not None:
            query = query.filter(Service.is_available_online == available_online)
            
        if search:
            search_term = f"%{search}%"
            query = query.filter(
                or_(
                    Service.name.ilike(search_term),
                    Service.description.ilike(search_term)
                )
            )
        
        # Ordenar por featured primero, luego por nombre
        query = query.order_by(Service.is_featured.desc(), Service.name)
        
        # Obtener total de registros con filtros aplicados
        total = query.count()
        
        # Obtener servicios paginados
        services = query.offset(offset).limit(per_page).all()
        
        # Calcular páginas totales
        total_pages = (total + per_page - 1) // per_page
        
        _logger.info(f"Servicios listados exitosamente: Business={business_id}, Total={total}, Page={page}, Filters applied")
        
        return ServiceListResponse(
            services=services,
            total=total,
            page=page,
            per_page=per_page,
            total_pages=total_pages
        )
        
    except Exception as e:
        _logger.error(f"Error listando servicios para business {business_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor al listar servicios"
        )

@router.get("/{service_id}", response_model=ServiceResponse)
def get_service(
    service_id: int,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Obtener un servicio específico con validaciones avanzadas.
    
    - Valida que el business existe y está activo
    - Valida ownership del servicio (multi-tenancy)
    - Manejo de errores específico
    """
    try:
        _logger.info(f"Obteniendo servicio {service_id} para business {business_id}")
        
        # Validar business existe y está activo
        business = validate_business_exists_and_active(business_id, db)
        
        # Validar ownership del servicio
        service = validate_service_ownership(service_id, business_id, db)
        
        return service
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error inesperado obteniendo servicio {service_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor al obtener el servicio"
        )

@router.put("/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: int,
    service_update: ServiceUpdate,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Actualizar un servicio específico con validaciones avanzadas.
    
    - Valida que el business existe y está activo
    - Valida ownership del servicio (multi-tenancy)
    - Valida constraints de negocio para los nuevos datos
    - Valida unicidad de nombre si se actualiza
    - Sincroniza automáticamente con RAG
    """
    try:
        _logger.info(f"Actualizando servicio {service_id} para business {business_id}")
        
        # Validar business existe y está activo
        business = validate_business_exists_and_active(business_id, db)
        
        # Validar ownership del servicio
        service = validate_service_ownership(service_id, business_id, db)
        
        # Preparar datos de actualización
        update_data = service_update.dict(exclude_unset=True)
        
        # 🆕 Normalizar category_name si se está actualizando
        if "category_name" in update_data:
            normalized = normalize_category_name(update_data["category_name"])
            if not normalized and "name" in update_data:
                # Si se borró category_name, inferir desde el nuevo nombre
                normalized = infer_category_name_from_service_name(update_data["name"])
            elif not normalized:
                # Si se borró category_name, inferir desde el nombre actual
                normalized = infer_category_name_from_service_name(service.name)
            update_data["category_name"] = normalized
            # category (enum) está DEPRECADO - no se actualiza automáticamente
        
        # Validar constraints de negocio para los nuevos datos
        if update_data:
            # Combinar datos actuales con actualizaciones para validación completa
            full_data = {
                "duration_minutes": getattr(service, "duration_minutes", 0),
                "price": getattr(service, "price", 0),
                "has_variable_pricing": getattr(service, "has_variable_pricing", False),
                "price_range_min": getattr(service, "price_range_min", None),
                "price_range_max": getattr(service, "price_range_max", None),
                **update_data
            }
            validate_service_business_constraints(full_data, business)
        
        # Validar unicidad de nombre si se está actualizando
        if "name" in update_data:
            validate_service_name_uniqueness(
                update_data["name"], 
                business_id, 
                db, 
                exclude_service_id=service_id
            )
        
        # Aplicar actualizaciones
        for field, value in update_data.items():
            setattr(service, field, value)
        
        db.commit()
        db.refresh(service)
        
        _logger.info(f"Servicio actualizado exitosamente: ID={service.id}, Business={service.business_id}")
        
        # Auto-sync con RAG
        try:
            sync_service_to_rag(service)
            _logger.info(f"Servicio {service.id} re-sincronizado con RAG exitosamente")
            
            # 🆕 Sincronizar business si se actualizó category_name
            if "category_name" in update_data:
                from app.services.rag_service import sync_business_to_rag
                sync_business_to_rag(business, db_session=db)
                _logger.info(f"Business {business.id} re-sincronizado con categorias actualizadas")
        except Exception as e:
            _logger.warning(f"Error re-sincronizando con RAG: {e}")
            # No fallar la actualización por errores de RAG
        
        return service
        
    except ServiceValidationError as e:
        _logger.warning(f"Error de validación actualizando servicio {service_id}: {e.message}")
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        _logger.error(f"Error inesperado actualizando servicio {service_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor al actualizar el servicio"
        )

@router.delete("/{service_id}")
def delete_service(
    service_id: int,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Eliminar un servicio específico con validaciones avanzadas.
    
    - Valida que el business existe y está activo
    - Valida ownership del servicio (multi-tenancy)
    - Remueve automáticamente del RAG
    - Manejo de errores específico
    """
    try:
        _logger.info(f"Eliminando servicio {service_id} para business {business_id}")
        
        # Validar business existe y está activo
        business = validate_business_exists_and_active(business_id, db)
        
        # Validar ownership del servicio
        service = validate_service_ownership(service_id, business_id, db)
        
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
            # No fallar la eliminación por errores de RAG
        
        return {"message": f"Servicio {service_id} eliminado exitosamente"}
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        _logger.error(f"Error inesperado eliminando servicio {service_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor al eliminar el servicio"
        )

# ===============================
# ENDPOINTS DE OPERACIONES EN LOTE
# ===============================
# ===============================
# ENDPOINTS DE OPERACIONES EN LOTE
# ===============================

@router.put("/bulk/status", response_model=BulkServiceResponse)
def bulk_update_status(
    bulk_update: BulkStatusUpdate,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Actualizar el estado de múltiples servicios en lote.
    
    - Valida que el business existe y está activo
    - Valida ownership de todos los servicios
    - Límite de 50 servicios por operación
    - Sincroniza cambios con RAG automáticamente
    """
    try:
        _logger.info(f"Actualizando estado en lote para {len(bulk_update.service_ids)} servicios")
        
        # Validar business existe y está activo
        business = validate_business_exists_and_active(business_id, db)
        
        # Validar límites y ownership de los servicios
        services = validate_bulk_operation_limits(bulk_update.service_ids, business_id, db)
        
        success_ids = []
        failed_operations = []
        
        for service in services:
            try:
                old_status = service.status
                service.status = bulk_update.new_status
                
                # Sincronizar con RAG si hay cambios de estado significativos
                if old_status != bulk_update.new_status:
                    if bulk_update.new_status == ServiceStatus.SUSPENDED:
                        # Remover del RAG si se suspende
                        remove_service_from_rag(service.id, business_id)
                    else:
                        # Sincronizar/actualizar en RAG
                        sync_service_to_rag(service)
                
                success_ids.append(service.id)
                
            except Exception as e:
                failed_operations.append({
                    "service_id": service.id,
                    "error": str(e)
                })
                _logger.warning(f"Error actualizando servicio {service.id}: {e}")
        
        # Commit solo si hubo al menos un éxito
        if success_ids:
            db.commit()
            _logger.info(f"Actualización en lote exitosa: {len(success_ids)} servicios actualizados")
        else:
            db.rollback()
        
        return BulkServiceResponse(
            success=success_ids,
            failed=failed_operations,
            message=f"Operación completada. {len(success_ids)} exitosos, {len(failed_operations)} fallidos"
        )
        
    except Exception as e:
        db.rollback()
        _logger.error(f"Error en operación bulk: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor en operación en lote"
        )

@router.delete("/bulk", response_model=BulkServiceResponse)
def bulk_delete_services(
    service_ids: List[int],
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Eliminar múltiples servicios en lote.
    
    - Valida que el business existe y está activo
    - Valida ownership de todos los servicios
    - Límite de 50 servicios por operación
    - Remueve automáticamente del RAG
    """
    try:
        _logger.info(f"Eliminando en lote {len(service_ids)} servicios")
        
        # Validar business existe y está activo
        business = validate_business_exists_and_active(business_id, db)
        
        # Validar límites y ownership de los servicios
        services = validate_bulk_operation_limits(service_ids, business_id, db)
        
        success_ids = []
        failed_operations = []
        
        for service in services:
            try:
                # Eliminar de la base de datos
                db.delete(service)
                
                # Remover del RAG
                remove_service_from_rag(service.id, business_id)
                
                success_ids.append(service.id)
                
            except Exception as e:
                failed_operations.append({
                    "service_id": service.id,
                    "error": str(e)
                })
                _logger.warning(f"Error eliminando servicio {service.id}: {e}")
        
        # Commit solo si hubo al menos un éxito
        if success_ids:
            db.commit()
            _logger.info(f"Eliminación en lote exitosa: {len(success_ids)} servicios eliminados")
        else:
            db.rollback()
        
        return BulkServiceResponse(
            success=success_ids,
            failed=failed_operations,
            message=f"Eliminación completada. {len(success_ids)} exitosos, {len(failed_operations)} fallidos"
        )
        
    except Exception as e:
        db.rollback()
        _logger.error(f"Error en eliminación bulk: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor en eliminación en lote"
        )

# ===============================
# ENDPOINTS DE ESTADÍSTICAS
# ===============================

@router.get("/stats", response_model=ServiceStatsResponse)
def get_service_stats(
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Obtener estadísticas detalladas de servicios para un business.
    
    - Conteos por estado, categoría y tipo
    - Información de servicios destacados
    - Útil para dashboards y reportes
    """
    try:
        _logger.info(f"Obteniendo estadísticas de servicios para business {business_id}")
        
        # Validar business existe y está activo
        business = validate_business_exists_and_active(business_id, db)
        
        # Query base para servicios del business
        base_query = db.query(Service).filter(Service.business_id == business_id)
        
        # Conteos por estado
        total_services = base_query.count()
        active_services = base_query.filter(Service.status == ServiceStatus.ACTIVE).count()
        inactive_services = base_query.filter(Service.status == ServiceStatus.INACTIVE).count()
        suspended_services = base_query.filter(Service.status == ServiceStatus.SUSPENDED).count()
        
        # Conteos por categoría (usando category_name)
        category_counts = {}
        # Agrupar por category_name directamente desde la base de datos
        category_stats = (
            db.query(Service.category_name, func.count(Service.id))
            .filter(Service.business_id == business_id)
            .filter(Service.category_name.isnot(None))
            .group_by(Service.category_name)
            .all()
        )
        for category_name, count in category_stats:
            if count > 0:
                category_counts[category_name] = count
        
        # Conteos por tipo
        type_counts = {}
        for service_type in ServiceType:
            count = base_query.filter(Service.service_type == service_type).count()
            if count > 0:
                type_counts[service_type.value] = count
        
        # Servicios destacados
        featured_services = base_query.filter(Service.is_featured == True).count()
        
        return ServiceStatsResponse(
            total_services=total_services,
            active_services=active_services,
            inactive_services=inactive_services,
            suspended_services=suspended_services,
            by_category=category_counts,
            by_type=type_counts,
            featured_services=featured_services
        )
        
    except Exception as e:
        _logger.error(f"Error obteniendo estadísticas para business {business_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor al obtener estadísticas"
        )