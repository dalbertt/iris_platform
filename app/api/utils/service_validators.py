"""
Utilidades de validación para la API de servicios.
Incluye validaciones de negocio, permisos y constraints.
"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.business import Business, BusinessStatus
from app.models.service import Service, ServiceStatus
from typing import Optional
import logging

_logger = logging.getLogger(__name__)


def normalize_category_name(category_name: Optional[str]) -> Optional[str]:
    """
    Normaliza el nombre de categoría de servicio para consistencia.
    
    Transformaciones:
    - Elimina espacios en blanco al inicio y final
    - Convierte a lowercase y luego capitaliza cada palabra
    - Ejemplo: "  extensiones de pestañas  " → "Extensiones De Pestañas"
    
    Args:
        category_name: Nombre de categoría a normalizar
        
    Returns:
        str normalizado o None si el input es None/vacío
    """
    if not category_name:
        return None
    
    # Strip y verificar si queda algo
    normalized = category_name.strip()
    if not normalized:
        return None
    
    # Capitalizar cada palabra (Title Case)
    normalized = normalized.title()
    
    return normalized

class ServiceValidationError(Exception):
    """Excepción personalizada para errores de validación de servicios"""
    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)

def validate_business_exists_and_active(business_id: int, db: Session) -> Business:
    """
    Valida que el business existe y está activo.
    
    Args:
        business_id: ID del negocio a validar
        db: Sesión de base de datos
        
    Returns:
        Business: El objeto Business validado
        
    Raises:
        HTTPException: Si el business no existe o no está activo
    """
    business = db.query(Business).filter(Business.id == business_id).first()
    
    if not business:
        _logger.warning(f"Intento de acceso a business inexistente: {business_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Business con ID {business_id} no encontrado"
        )
    
    if business.status != BusinessStatus.ACTIVE:
        _logger.warning(f"Intento de acceso a business inactivo: {business_id} (estado: {business.status})")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Business {business_id} no está activo (estado: {business.status.value})"
        )
    
    return business

def validate_service_ownership(service_id: int, business_id: int, db: Session) -> Service:
    """
    Valida que un servicio pertenece al business especificado.
    
    Args:
        service_id: ID del servicio
        business_id: ID del business que debe ser propietario
        db: Sesión de base de datos
        
    Returns:
        Service: El objeto Service validado
        
    Raises:
        HTTPException: Si el servicio no existe o no pertenece al business
    """
    service = db.query(Service).filter(
        Service.id == service_id,
        Service.business_id == business_id
    ).first()
    
    if not service:
        # Verificar si el servicio existe pero pertenece a otro business
        service_exists = db.query(Service).filter(Service.id == service_id).first()
        if service_exists:
            _logger.warning(f"Intento de acceso cross-business: service {service_id} no pertenece a business {business_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Servicio {service_id} no pertenece al business {business_id}"
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Servicio con ID {service_id} no encontrado"
            )
    
    return service

def validate_service_business_constraints(service_data: dict, business: Business) -> None:
    """
    Valida que los datos del servicio son compatibles con el tipo de negocio.
    
    Args:
        service_data: Datos del servicio a validar
        business: Objeto Business para verificar compatibilidad
        
    Raises:
        ServiceValidationError: Si hay incompatibilidades
    """
    # Validaciones específicas según tipo de negocio
    if business.business_type.value == "retail" and service_data.get("requires_appointment", True):
        _logger.info(f"Negocio retail {business.id} creando servicio que requiere cita")
    
    # Validar duración razonable
    duration = service_data.get("duration_minutes", 0)
    if duration < 5:
        raise ServiceValidationError("La duración mínima de un servicio es 5 minutos")
    if duration > 480:  # 8 horas
        raise ServiceValidationError("La duración máxima de un servicio es 8 horas (480 minutos)")
    
    # Validar precio razonable
    price = service_data.get("price", 0)
    if price < 0:
        raise ServiceValidationError("El precio no puede ser negativo")
    if price > 10000:  # $10,000 límite razonable
        raise ServiceValidationError("El precio no puede exceder $10,000")
    
    # Validar precios variables
    if service_data.get("has_variable_pricing", False):
        price_min = service_data.get("price_range_min")
        price_max = service_data.get("price_range_max")
        
        if price_min is not None and price_max is not None:
            if price_min >= price_max:
                raise ServiceValidationError("El precio mínimo debe ser menor al precio máximo")
            if price_min < 0:
                raise ServiceValidationError("El precio mínimo no puede ser negativo")

def validate_service_name_uniqueness(name: str, business_id: int, db: Session, exclude_service_id: Optional[int] = None) -> None:
    """
    Valida que el nombre del servicio es único dentro del business.
    
    Args:
        name: Nombre del servicio a validar
        business_id: ID del business
        db: Sesión de base de datos
        exclude_service_id: ID del servicio a excluir (para actualizaciones)
        
    Raises:
        ServiceValidationError: Si el nombre ya existe
    """
    query = db.query(Service).filter(
        Service.business_id == business_id,
        Service.name.ilike(name),  # Case insensitive
        Service.status != ServiceStatus.SUSPENDED  # Ignorar servicios suspendidos
    )
    
    if exclude_service_id:
        query = query.filter(Service.id != exclude_service_id)
    
    existing_service = query.first()
    
    if existing_service:
        raise ServiceValidationError(
            f"Ya existe un servicio con el nombre '{name}' en este negocio",
            status_code=status.HTTP_409_CONFLICT
        )

def validate_bulk_operation_limits(service_ids: list, business_id: int, db: Session) -> list:
    """
    Valida límites para operaciones en lote.
    
    Args:
        service_ids: Lista de IDs de servicios
        business_id: ID del business
        db: Sesión de base de datos
        
    Returns:
        list: Lista de servicios validados
        
    Raises:
        HTTPException: Si excede límites o hay servicios inválidos
    """
    if len(service_ids) > 50:  # Límite razonable para operaciones en lote
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Las operaciones en lote están limitadas a 50 servicios máximo"
        )
    
    if len(service_ids) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debe especificar al menos un servicio para la operación en lote"
        )
    
    # Validar que todos los servicios pertenecen al business
    services = db.query(Service).filter(
        Service.id.in_(service_ids),
        Service.business_id == business_id
    ).all()
    
    found_ids = {service.id for service in services}
    missing_ids = set(service_ids) - found_ids
    
    if missing_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Servicios no encontrados o no pertenecen al business: {list(missing_ids)}"
        )
    
    return services