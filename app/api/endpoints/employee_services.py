"""
Endpoints REST para gestión de EmployeeService
Asignación de servicios a empleados (relación muchos-a-muchos)
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List, Optional
import logging

from ...database import get_database
from ...models.employee import Employee, EmployeeStatus
from ...models.employee_service import EmployeeService
from ...models.service import Service
from ...schemas.employee_service import (
    EmployeeServiceCreate, EmployeeServiceUpdate, EmployeeServiceResponse,
    EmployeeServiceListResponse
)
from ...services.rag_service import sync_employee_to_rag

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/employee-services", tags=["Employee Services"])


@router.post("/", response_model=EmployeeServiceResponse, status_code=status.HTTP_201_CREATED)
def assign_service_to_employee(
    assignment_data: EmployeeServiceCreate,
    db: Session = Depends(get_database)
):
    """
    Asignar un servicio a un empleado.
    
    - **employee_id**: ID del empleado
    - **service_id**: ID del servicio
    - **duration_override**: (Opcional) Duración custom para este empleado
    - **price_override**: (Opcional) Precio custom para este empleado
    """
    
    # Verificar que el empleado existe y está activo
    employee = db.query(Employee).filter(
        and_(
            Employee.id == assignment_data.employee_id,
            Employee.business_id == assignment_data.business_id
        )
    ).first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Empleado {assignment_data.employee_id} no encontrado"
        )
    
    # Verificar que el servicio existe
    service = db.query(Service).filter(
        and_(
            Service.id == assignment_data.service_id,
            Service.business_id == assignment_data.business_id
        )
    ).first()
    
    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Servicio {assignment_data.service_id} no encontrado"
        )
    
    # Verificar que no existe ya esta asignación
    existing = db.query(EmployeeService).filter(
        and_(
            EmployeeService.employee_id == assignment_data.employee_id,
            EmployeeService.service_id == assignment_data.service_id
        )
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"El empleado ya tiene asignado este servicio (ID: {existing.id})"
        )
    
    # Crear asignación
    employee_service = EmployeeService(
        employee_id=assignment_data.employee_id,
        service_id=assignment_data.service_id,
        business_id=assignment_data.business_id,
        duration_override=assignment_data.duration_override,
        price_override=assignment_data.price_override,
        expertise_level=assignment_data.expertise_level,
        priority=assignment_data.priority or 0,
        is_active=True
    )
    
    db.add(employee_service)
    db.commit()
    db.refresh(employee_service)
    
    # 🆕 Re-sincronizar empleado al RAG (sus servicios cambiaron)
    try:
        _logger.info(f"Re-sincronizando empleado {employee.id} al RAG después de asignar servicio...")
        sync_employee_to_rag(employee, db)
    except Exception as e:
        _logger.error(f"Error sincronizando empleado al RAG: {e}")
        # No fallar el request si la sincronización falla
    
    return employee_service


@router.get("/{assignment_id}", response_model=EmployeeServiceResponse)
def get_employee_service(
    assignment_id: int,
    db: Session = Depends(get_database)
):
    """Obtener asignación empleado-servicio por ID"""
    
    assignment = db.query(EmployeeService).filter(
        EmployeeService.id == assignment_id
    ).first()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asignación {assignment_id} no encontrada"
        )
    
    return assignment


@router.get("/", response_model=EmployeeServiceListResponse)
def list_employee_services(
    business_id: int,
    employee_id: Optional[int] = None,
    service_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    page: int = 1,
    per_page: int = 50,
    db: Session = Depends(get_database)
):
    """
    Listar asignaciones empleado-servicio con filtros.
    
    - **business_id**: ID del negocio (requerido)
    - **employee_id**: Filtrar por empleado
    - **service_id**: Filtrar por servicio
    - **is_active**: Filtrar por estado activo/inactivo
    """
    
    query = db.query(EmployeeService).filter(
        EmployeeService.business_id == business_id
    )
    
    if employee_id:
        query = query.filter(EmployeeService.employee_id == employee_id)
    
    if service_id:
        query = query.filter(EmployeeService.service_id == service_id)
    
    if is_active is not None:
        query = query.filter(EmployeeService.is_active == is_active)
    
    # Contar total
    total = query.count()
    
    # Aplicar paginación
    offset = (page - 1) * per_page
    assignments = query.offset(offset).limit(per_page).all()
    
    return {
        "assignments": assignments,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": (total + per_page - 1) // per_page
    }


@router.get("/employee/{employee_id}/services", response_model=List[EmployeeServiceResponse])
def get_services_by_employee(
    employee_id: int,
    business_id: int,
    is_active: bool = True,
    db: Session = Depends(get_database)
):
    """
    Obtener todos los servicios que puede prestar un empleado.
    
    - **employee_id**: ID del empleado
    - **business_id**: ID del negocio
    - **is_active**: Incluir solo servicios activos (default: True)
    """
    
    query = db.query(EmployeeService).filter(
        and_(
            EmployeeService.employee_id == employee_id,
            EmployeeService.business_id == business_id
        )
    )
    
    if is_active:
        query = query.filter(EmployeeService.is_active == True)
    
    return query.all()


@router.get("/service/{service_id}/employees", response_model=List[EmployeeServiceResponse])
def get_employees_by_service(
    service_id: int,
    business_id: int,
    is_active: bool = True,
    db: Session = Depends(get_database)
):
    """
    Obtener todos los empleados que pueden prestar un servicio.
    
    - **service_id**: ID del servicio
    - **business_id**: ID del negocio
    - **is_active**: Incluir solo empleados activos (default: True)
    """
    
    query = db.query(EmployeeService).join(Employee).filter(
        and_(
            EmployeeService.service_id == service_id,
            EmployeeService.business_id == business_id
        )
    )
    
    if is_active:
        query = query.filter(
            EmployeeService.is_active == True,
            Employee.status == EmployeeStatus.ACTIVE
        )
    
    return query.all()


@router.put("/{assignment_id}", response_model=EmployeeServiceResponse)
def update_employee_service(
    assignment_id: int,
    assignment_data: EmployeeServiceUpdate,
    db: Session = Depends(get_database)
):
    """
    Actualizar asignación empleado-servicio.
    
    Permite modificar:
    - duration_override
    - price_override
    - expertise_level
    - priority
    - is_active
    """
    
    assignment = db.query(EmployeeService).filter(
        EmployeeService.id == assignment_id
    ).first()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asignación {assignment_id} no encontrada"
        )
    
    # Actualizar campos
    update_data = assignment_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(assignment, field, value)
    
    db.commit()
    db.refresh(assignment)
    
    # 🆕 Re-sincronizar empleado al RAG (configuración de servicio cambió)
    try:
        employee = db.query(Employee).filter(Employee.id == assignment.employee_id).first()
        if employee:
            _logger.info(f"Re-sincronizando empleado {employee.id} al RAG después de actualizar asignación...")
            sync_employee_to_rag(employee, db)
    except Exception as e:
        _logger.error(f"Error sincronizando empleado al RAG: {e}")
        # No fallar el request si la sincronización falla
    
    return assignment


@router.delete("/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee_service(
    assignment_id: int,
    db: Session = Depends(get_database)
):
    """
    Eliminar asignación empleado-servicio (hard delete).
    El empleado ya no podrá prestar ese servicio.
    """
    
    assignment = db.query(EmployeeService).filter(
        EmployeeService.id == assignment_id
    ).first()
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asignación {assignment_id} no encontrada"
        )
    
    # Guardar info del empleado antes de eliminar
    employee_id = assignment.employee_id
    
    db.delete(assignment)
    db.commit()
    
    # 🆕 Re-sincronizar empleado al RAG (servicio eliminado)
    try:
        employee = db.query(Employee).filter(Employee.id == employee_id).first()
        if employee:
            _logger.info(f"Re-sincronizando empleado {employee.id} al RAG después de eliminar asignación...")
            sync_employee_to_rag(employee, db)
    except Exception as e:
        _logger.error(f"Error sincronizando empleado al RAG: {e}")
        # No fallar el request si la sincronización falla
    
    return None
