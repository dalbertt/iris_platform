"""
Endpoints REST para obtener metadatos de ENUMs
Centraliza el acceso a valores y labels de enumeraciones del sistema

Este endpoint permite al frontend obtener dinámicamente todos los valores
posibles de ENUMs sin duplicar código ni mantener listas hardcodeadas.
"""

from fastapi import APIRouter
from typing import Dict, Any, List

from app.services.metadata_service import MetadataService

router = APIRouter(prefix="/metadata", tags=["Metadata"])


@router.get("/", response_model=Dict[str, Any])
def get_all_metadata():
    """
    Obtener todos los metadatos de ENUMs del sistema en una sola llamada.
    
    Retorna todos los valores posibles de enumeraciones organizados por categoría:
    - Employee: roles y estados
    - Service: categorías y tipos
    - Appointment: estados
    - Schedule: días de la semana
    
    Útil para cargar todos los catálogos necesarios en frontend con una sola request.
    
    **Response Example:**
    ```json
    {
        "employee": {
            "roles": [
                {"value": "lashist", "label": "Lashista", "name": "LASHIST"},
                {"value": "facialist", "label": "Facialista", "name": "FACIALIST"}
            ],
            "statuses": [...]
        },
        "service": {
            "categories": [...],
            "types": [...]
        }
    }
    ```
    """
    return MetadataService.get_all_metadata()


@router.get("/employee/roles", response_model=List[Dict[str, str]])
def get_employee_roles():
    """
    Obtener roles de empleados disponibles con labels en español.
    
    Retorna todos los roles definidos en EmployeeRole enum.
    
    **Use case:** Formularios de creación/edición de empleados
    
    **Response Example:**
    ```json
    [
        {"value": "lashist", "label": "Lashista", "name": "LASHIST"},
        {"value": "facialist", "label": "Facialista", "name": "FACIALIST"},
        {"value": "hairstylist", "label": "Estilista", "name": "HAIRSTYLIST"}
    ]
    ```
    """
    return MetadataService.get_employee_roles()


@router.get("/employee/statuses", response_model=List[Dict[str, str]])
def get_employee_statuses():
    """
    Obtener estados de empleados disponibles con labels en español.
    
    **Use case:** Filtros de búsqueda, cambios de estado
    """
    return MetadataService.get_employee_statuses()


@router.get("/service/categories", response_model=List[Dict[str, str]])
def get_service_categories():
    """
    Obtener categorías de servicios disponibles con labels en español.
    
    **Use case:** Formularios de creación/edición de servicios
    """
    return MetadataService.get_service_categories()


@router.get("/service/types", response_model=List[Dict[str, str]])
def get_service_types():
    """
    Obtener tipos de servicios disponibles con labels en español.
    
    **Use case:** Formularios de configuración de servicios
    """
    return MetadataService.get_service_types()


@router.get("/appointment/statuses", response_model=List[Dict[str, str]])
def get_appointment_statuses():
    """
    Obtener estados de citas disponibles con labels en español.
    
    **Use case:** Filtros de búsqueda, cambios de estado de citas
    """
    return MetadataService.get_appointment_statuses()


@router.get("/schedule/days", response_model=List[Dict[str, str]])
def get_days_of_week():
    """
    Obtener días de la semana con labels en español.
    
    **Use case:** Configuración de horarios de negocio y empleados
    """
    return MetadataService.get_days_of_week()
