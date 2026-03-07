"""
Endpoints REST para gestión de citas (appointments)
Incluye CRUD completo, consulta de disponibilidad, estadísticas y operaciones en lote
"""

from datetime import date, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...database import get_database
from ...schemas.appointment import (
    AppointmentCreate, AppointmentUpdate, AppointmentResponse, 
    AppointmentListResponse, AppointmentFilters, AvailabilityRequest,
    AvailabilityResponse, AppointmentStatsResponse, BulkAppointmentUpdate
)
from ...services.appointment_service import appointment_service
from ...models.appointment import AppointmentStatus
import logging

_logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    appointment: AppointmentCreate,
    db: Session = Depends(get_database)
):
    """
    Crear nueva cita.
    
    Si no se especifica employee_id, el sistema asignará automáticamente 
    el mejor empleado disponible según:
    - Disponibilidad del empleado
    - Prioridad configurada
    - Nivel de expertise
    """
    try:
        created_appointment = appointment_service.create_appointment(appointment, db)
        
        # Construir respuesta con campos calculados
        response = AppointmentResponse(
            id=created_appointment.id,
            business_id=created_appointment.business_id,
            service_id=created_appointment.service_id,
            user_id=created_appointment.user_id,
            employee_id=created_appointment.employee_id,  # 🆕 Incluir employee_id asignado
            appointment_datetime=created_appointment.appointment_datetime,
            duration_minutes=created_appointment.duration_minutes,
            status=created_appointment.status,
            notes=created_appointment.client_notes,
            client_name=created_appointment.client_name,
            client_phone=created_appointment.client_phone,
            client_email=created_appointment.client_email,
            created_at=created_appointment.created_at,
            updated_at=created_appointment.updated_at,
            duration_formatted=created_appointment.duration_formatted,
            is_upcoming=created_appointment.is_upcoming,
            can_be_cancelled=created_appointment.can_be_cancelled,
            is_archived=created_appointment.is_archived,
            archived_at=created_appointment.archived_at,
            service_name=created_appointment.service.name if created_appointment.service else None,
            business_name=created_appointment.business.name if created_appointment.business else None,
            user_telegram_username=created_appointment.user.telegram_username if created_appointment.user else None,
            employee_name=created_appointment.employee.full_name if created_appointment.employee else None,  # 🆕 Nombre del empleado
            employee_role=created_appointment.employee.role.value if created_appointment.employee else None  # 🆕 Rol del empleado
        )
        
        return response
        
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error interno: {str(e)}")


@router.get("/availability-by-employee")
async def get_availability_by_employee(
    business_id: int = Query(..., description="ID del negocio"),
    service_id: int = Query(..., description="ID del servicio"),
    date: date = Query(..., description="Fecha para consultar (YYYY-MM-DD)"),
    preferred_employee_id: Optional[int] = Query(None, description="ID de empleado preferido (opcional)"),
    db: Session = Depends(get_database)
):
    """
    Consultar disponibilidad de slots por empleado para un servicio específico.
    
    Retorna información detallada de:
    - Empleados que pueden prestar el servicio
    - Slots disponibles por empleado
    - Información de ocupación de cada slot
    - Especialización y datos del empleado
    
    **Ejemplo de uso:**
    ```
    GET /appointments/availability-by-employee?business_id=1&service_id=1&date=2025-11-12
    ```
    
    **Respuesta:**
    ```json
    {
        "service_name": "Extensiones de Pestañas Volumen",
        "date": "2025-11-12",
        "day_of_week": "tuesday",
        "employees": [
            {
                "employee_id": 1,
                "employee_name": "María González",
                "employee_role": "lashist",
                "specialization": "Especialista en extensiones...",
                "available_slots": [
                    {
                        "slot_id": 1,
                        "time": "09:00",
                        "duration_minutes": 120,
                        "is_available": true,
                        "occupied_by": null
                    }
                ],
                "service_duration": 120,
                "service_price": 120.00
            }
        ],
        "total_available_slots": 3
    }
    ```
    """
    try:
        availability = appointment_service.get_available_slots_for_service(
            business_id=business_id,
            service_id=service_id,
            target_date=date,
            preferred_employee_id=preferred_employee_id,
            db=db
        )
        return availability
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        _logger.error(f"Error en get_availability_by_employee: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error interno: {str(e)}")


@router.get("/{appointment_id}", response_model=AppointmentResponse)
async def get_appointment(
    appointment_id: int,
    business_id: Optional[int] = Query(None, description="Filtrar por negocio (multi-tenant)"),
    db: Session = Depends(get_database)
):
    """Obtener cita por ID"""
    appointment = appointment_service.get_appointment(appointment_id, business_id, db)
    if not appointment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cita no encontrada")
    
    return AppointmentResponse(
        id=appointment.id,
        business_id=appointment.business_id,
        service_id=appointment.service_id,
        user_id=appointment.user_id,
        appointment_datetime=appointment.appointment_datetime,
        duration_minutes=appointment.duration_minutes,
        status=appointment.status,
        notes=appointment.client_notes,
        client_name=appointment.client_name,
        client_phone=appointment.client_phone,
        client_email=appointment.client_email,
        created_at=appointment.created_at,
        updated_at=appointment.updated_at,
        duration_formatted=appointment.duration_formatted,
        is_upcoming=appointment.is_upcoming,
        can_be_cancelled=appointment.can_be_cancelled,
        is_archived=appointment.is_archived,
        archived_at=appointment.archived_at,
        service_name=appointment.service.name if appointment.service else None,
        business_name=appointment.business.name if appointment.business else None,
        user_telegram_username=appointment.user.telegram_username if appointment.user else None
    )


@router.get("/", response_model=AppointmentListResponse)
async def list_appointments(
    business_id: Optional[int] = Query(None, description="Filtrar por negocio"),
    service_id: Optional[int] = Query(None, description="Filtrar por servicio"),
    user_id: Optional[int] = Query(None, description="Filtrar por usuario"),
    status: Optional[AppointmentStatus] = Query(None, description="Filtrar por estado"),
    date_from: Optional[date] = Query(None, description="Fecha desde (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Fecha hasta (YYYY-MM-DD)"),
    client_name: Optional[str] = Query(None, description="Buscar por nombre del cliente"),
    include_archived: bool = Query(False, description="Incluir citas archivadas en resultados"),
    page: int = Query(1, ge=1, description="Número de página"),
    per_page: int = Query(20, ge=1, le=100, description="Elementos por página"),
    db: Session = Depends(get_database)
):
    """
    Listar citas con filtros y paginación.
    
    Por defecto, las citas archivadas NO se muestran.
    Para verlas, pasar include_archived=true
    """
    
    filters = AppointmentFilters(
        business_id=business_id,
        service_id=service_id,
        user_id=user_id,
        status=status,
        date_from=date_from,
        date_to=date_to,
        client_name=client_name,
        include_archived=include_archived,
        page=page,
        per_page=per_page
    )
    
    appointments, total = appointment_service.list_appointments(filters, db)
    _logger.info(f"Citas cargadas: {appointments}")
    
    # Construir respuestas
    appointment_responses = []
    for appointment in appointments:
        appointment_responses.append(AppointmentResponse(
            id=appointment.id,
            business_id=appointment.business_id,
            service_id=appointment.service_id,
            user_id=appointment.user_id,
            appointment_datetime=appointment.appointment_datetime,
            duration_minutes=appointment.duration_minutes,
            status=appointment.status,
            notes=appointment.client_notes,
            client_name=appointment.client_name,
            client_phone=appointment.client_phone,
            client_email=appointment.client_email,
            created_at=appointment.created_at,
            updated_at=appointment.updated_at,
            duration_formatted=appointment.duration_formatted,
            is_upcoming=appointment.is_upcoming,
            can_be_cancelled=appointment.can_be_cancelled,
            is_archived=appointment.is_archived,
            archived_at=appointment.archived_at,
            service_name=appointment.service.name if appointment.service else None,
            business_name=appointment.business.name if appointment.business else None,
            user_telegram_username=appointment.user.telegram_username if appointment.user else None
        ))
    
    total_pages = (total + per_page - 1) // per_page
    
    return AppointmentListResponse(
        appointments=appointment_responses,
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages
    )


@router.put("/{appointment_id}", response_model=AppointmentResponse)
async def update_appointment(
    appointment_id: int,
    appointment_update: AppointmentUpdate,
    business_id: Optional[int] = Query(None, description="Filtrar por negocio (multi-tenant)"),
    db: Session = Depends(get_database)
):
    """Actualizar cita existente"""
    try:
        updated_appointment = appointment_service.update_appointment(appointment_id, appointment_update, business_id, db)
        if not updated_appointment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cita no encontrada")
        
        return AppointmentResponse(
            id=updated_appointment.id,
            business_id=updated_appointment.business_id,
            service_id=updated_appointment.service_id,
            user_id=updated_appointment.user_id,
            appointment_datetime=updated_appointment.appointment_datetime,
            duration_minutes=updated_appointment.duration_minutes,
            status=updated_appointment.status,
            notes=updated_appointment.client_notes,
            client_name=updated_appointment.client_name,
            client_phone=updated_appointment.client_phone,
            client_email=updated_appointment.client_email,
            created_at=updated_appointment.created_at,
            updated_at=updated_appointment.updated_at,
            duration_formatted=updated_appointment.duration_formatted,
            is_upcoming=updated_appointment.is_upcoming,
            can_be_cancelled=updated_appointment.can_be_cancelled,
            is_archived=updated_appointment.is_archived,
            archived_at=updated_appointment.archived_at,
            service_name=updated_appointment.service.name if updated_appointment.service else None,
            business_name=updated_appointment.business.name if updated_appointment.business else None,
            user_telegram_username=updated_appointment.user.telegram_username if updated_appointment.user else None
        )
        
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error interno: {str(e)}")


@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_appointment(
    appointment_id: int,
    business_id: Optional[int] = Query(None, description="Filtrar por negocio (multi-tenant)"),
    db: Session = Depends(get_database)
):
    """Cancelar cita (soft delete)"""
    success = appointment_service.delete_appointment(appointment_id, business_id, db)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cita no encontrada")


@router.post("/{appointment_id}/archive", status_code=status.HTTP_200_OK)
async def archive_appointment(
    appointment_id: int,
    business_id: Optional[int] = Query(None, description="Filtrar por negocio (multi-tenant)"),
    db: Session = Depends(get_database)
):
    """
    Archivar cita para ocultarla de la vista principal.
    
    Las citas archivadas:
    - No se muestran por defecto en las listas
    - Mantienen su estado y todo su historial
    - Pueden mostrarse usando el filtro include_archived=true
    
    Útil para limpiar la vista de citas canceladas sin perder información.
    """
    success = appointment_service.archive_appointment(appointment_id, business_id, db)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cita no encontrada")
    
    return {"message": "Cita archivada exitosamente", "appointment_id": appointment_id}


@router.post("/{appointment_id}/unarchive", status_code=status.HTTP_200_OK)
async def unarchive_appointment(
    appointment_id: int,
    business_id: Optional[int] = Query(None, description="Filtrar por negocio (multi-tenant)"),
    db: Session = Depends(get_database)
):
    """
    Desarchivar cita para volverla visible en la vista principal.
    """
    success = appointment_service.unarchive_appointment(appointment_id, business_id, db)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cita no encontrada")
    
    return {"message": "Cita desarchivada exitosamente", "appointment_id": appointment_id}


@router.post("/availability", response_model=List[AvailabilityResponse])
async def get_availability(
    request: AvailabilityRequest,
    db: Session = Depends(get_database)
):
    """
    Consultar disponibilidad de slots para un servicio (método legacy).
    
    NOTA: Este endpoint usa el método antiguo de disponibilidad.
    Para consultas con información de empleados, usar /availability-by-employee
    """
    try:
        availability = appointment_service.get_availability(request, db)
        return availability
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error interno: {str(e)}")


@router.get("/stats/{business_id}", response_model=AppointmentStatsResponse)
async def get_appointment_stats(
    business_id: int,
    db: Session = Depends(get_database)
):
    """Obtener estadísticas de citas para un negocio"""
    try:
        stats = appointment_service.get_appointment_stats(business_id, db)
        return stats
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error interno: {str(e)}")


@router.put("/bulk/status", status_code=status.HTTP_200_OK)
async def bulk_update_status(
    bulk_update: BulkAppointmentUpdate,
    business_id: Optional[int] = Query(None, description="Filtrar por negocio (multi-tenant)"),
    db: Session = Depends(get_database)
):
    """Actualización en lote del estado de citas"""
    try:
        updated_count = appointment_service.bulk_update_status(
            bulk_update.appointment_ids, 
            bulk_update.status, 
            business_id, 
            db
        )
        
        return {
            "message": f"{updated_count} citas actualizadas exitosamente",
            "updated_count": updated_count,
            "new_status": bulk_update.status.value
        }
        
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error interno: {str(e)}")


@router.get("/business/{business_id}/upcoming", response_model=List[AppointmentResponse])
async def get_upcoming_appointments(
    business_id: int,
    days_ahead: int = Query(7, ge=1, le=30, description="Días hacia adelante"),
    db: Session = Depends(get_database)
):
    """Obtener citas próximas para un negocio"""
    
    today = date.today()
    end_date = today + timedelta(days=days_ahead)
    
    filters = AppointmentFilters(
        business_id=business_id,
        date_from=today,
        date_to=end_date,
        status=None,  # Todas las citas activas
        page=1,
        per_page=100
    )
    
    appointments, _ = appointment_service.list_appointments(filters, db)
    
    # Filtrar solo citas activas
    active_statuses = [AppointmentStatus.PENDING, AppointmentStatus.CONFIRMED]
    upcoming_appointments = [
        apt for apt in appointments 
        if apt.status in active_statuses
    ]
    
    # Construir respuestas
    appointment_responses = []
    for appointment in upcoming_appointments:
        appointment_responses.append(AppointmentResponse(
            id=appointment.id,
            business_id=appointment.business_id,
            service_id=appointment.service_id,
            user_id=appointment.user_id,
            appointment_datetime=appointment.appointment_datetime,
            duration_minutes=appointment.duration_minutes,
            status=appointment.status,
            notes=appointment.client_notes,
            client_name=appointment.client_name,
            client_phone=appointment.client_phone,
            client_email=appointment.client_email,
            created_at=appointment.created_at,
            updated_at=appointment.updated_at,
            duration_formatted=appointment.duration_formatted,
            is_upcoming=appointment.is_upcoming,
            can_be_cancelled=appointment.can_be_cancelled,
            is_archived=appointment.is_archived,
            archived_at=appointment.archived_at,
            service_name=appointment.service.name if appointment.service else None,
            business_name=appointment.business.name if appointment.business else None,
            user_telegram_username=appointment.user.telegram_username if appointment.user else None
        ))
    
    return appointment_responses