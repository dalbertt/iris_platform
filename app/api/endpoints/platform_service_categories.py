from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_database
from app.models.service_category import ServiceCategory
from app.schemas.service_category import ServiceCategoryResponse
import logging

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/platform/service-categories", tags=["Platform - Service Categories"])

@router.get("/", response_model=List[ServiceCategoryResponse])
def list_service_categories(
    include_inactive: bool = False,
    db: Session = Depends(get_database)
):
    """
    Obtener catálogo de categorías de servicios disponibles en la plataforma.
    
    Endpoint público usado por todos los negocios para:
    - Poblar dropdowns de formularios
    - Mantener consistencia entre negocios
    - Filtros de búsqueda
    
    Args:
        include_inactive: Si True, incluye categorías inactivas (default: False)
    
    Returns:
        List[ServiceCategoryResponse]: Lista de categorías ordenadas alfabéticamente
    """
    try:
        query = db.query(ServiceCategory)
        
        if not include_inactive:
            query = query.filter(ServiceCategory.is_active == True)
        
        categories = query.order_by(ServiceCategory.name).all()
        
        _logger.info(f"Listadas {len(categories)} categorías de servicios")
        return categories
        
    except Exception as e:
        _logger.error(f"Error listando categorías: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error interno del servidor"
        )

@router.get("/{category_id}", response_model=ServiceCategoryResponse)
def get_service_category(
    category_id: int,
    db: Session = Depends(get_database)
):
    """Obtener una categoría específica por ID"""
    category = db.query(ServiceCategory).filter(ServiceCategory.id == category_id).first()
    
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Categoría {category_id} no encontrada"
        )
    
    return category
