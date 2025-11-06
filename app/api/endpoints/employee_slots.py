"""
Endpoints REST para gestión de EmployeeSlot
Configuración de horarios disponibles por empleado
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List, Optional
from datetime import date

from ...database import get_database
from ...models.employee import Employee
from ...models.employee_slot import EmployeeSlot
from ...models.business_schedule import DayOfWeek
from ...schemas.employee_slot import (
    EmployeeSlotCreate, EmployeeSlotUpdate, EmployeeSlotResponse,
    EmployeeSlotListResponse, EmployeeSlotBulkCreate
)

router = APIRouter(prefix="/employee-slots", tags=["Employee Slots"])


@router.post("/", response_model=EmployeeSlotResponse, status_code=status.HTTP_201_CREATED)
def create_employee_slot(
    slot_data: EmployeeSlotCreate,
    db: Session = Depends(get_database)
):
    """
    Crear un slot de disponibilidad para un empleado.
    
    - **employee_id**: ID del empleado
    - **day_of_week**: Día de la semana (MONDAY, TUESDAY, etc.)
    - **slot_time**: Hora del slot (ej: 09:00)
    - **is_recurring**: Si se repite semanalmente (default: True)
    """
    
    # Verificar que el empleado existe
    employee = db.query(Employee).filter(
        and_(
            Employee.id == slot_data.employee_id,
            Employee.business_id == slot_data.business_id
        )
    ).first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Empleado {slot_data.employee_id} no encontrado"
        )
    
    # Verificar que no existe ya este slot
    existing = db.query(EmployeeSlot).filter(
        and_(
            EmployeeSlot.employee_id == slot_data.employee_id,
            EmployeeSlot.day_of_week == slot_data.day_of_week,
            EmployeeSlot.slot_time == slot_data.slot_time,
            EmployeeSlot.is_active == True
        )
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ya existe un slot activo para {employee.full_name} el {slot_data.day_of_week.value} a las {slot_data.slot_time}"
        )
    
    # Crear slot
    slot = EmployeeSlot(
        business_id=slot_data.business_id,
        employee_id=slot_data.employee_id,
        day_of_week=slot_data.day_of_week,
        slot_time=slot_data.slot_time,
        is_active=True,
        is_recurring=slot_data.is_recurring if slot_data.is_recurring is not None else True,
        effective_date_from=slot_data.effective_date_from,
        effective_date_until=slot_data.effective_date_until,
        max_duration_minutes=slot_data.max_duration_minutes,
        notes=slot_data.notes
    )
    
    db.add(slot)
    db.commit()
    db.refresh(slot)
    
    return slot


@router.post("/bulk", response_model=List[EmployeeSlotResponse], status_code=status.HTTP_201_CREATED)
def create_employee_slots_bulk(
    bulk_data: EmployeeSlotBulkCreate,
    db: Session = Depends(get_database)
):
    """
    Crear múltiples slots para un empleado de una vez.
    
    Útil para configurar todos los horarios semanales de un empleado.
    
    Ejemplo:
    ```json
    {
        "business_id": 1,
        "employee_id": 1,
        "slots": [
            {"day_of_week": "MONDAY", "slot_time": "09:00"},
            {"day_of_week": "MONDAY", "slot_time": "11:00"},
            {"day_of_week": "TUESDAY", "slot_time": "09:00"}
        ]
    }
    ```
    """
    
    # Verificar que el empleado existe
    employee = db.query(Employee).filter(
        and_(
            Employee.id == bulk_data.employee_id,
            Employee.business_id == bulk_data.business_id
        )
    ).first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Empleado {bulk_data.employee_id} no encontrado"
        )
    
    created_slots = []
    
    for slot_data in bulk_data.slots:
        # Verificar que no existe
        existing = db.query(EmployeeSlot).filter(
            and_(
                EmployeeSlot.employee_id == bulk_data.employee_id,
                EmployeeSlot.day_of_week == slot_data.day_of_week,
                EmployeeSlot.slot_time == slot_data.slot_time,
                EmployeeSlot.is_active == True
            )
        ).first()
        
        if existing:
            continue  # Skip duplicados
        
        slot = EmployeeSlot(
            business_id=bulk_data.business_id,
            employee_id=bulk_data.employee_id,
            day_of_week=slot_data.day_of_week,
            slot_time=slot_data.slot_time,
            is_active=True,
            is_recurring=True
        )
        
        db.add(slot)
        created_slots.append(slot)
    
    db.commit()
    
    # Refresh all created slots
    for slot in created_slots:
        db.refresh(slot)
    
    return created_slots


@router.get("/{slot_id}", response_model=EmployeeSlotResponse)
def get_employee_slot(
    slot_id: int,
    db: Session = Depends(get_database)
):
    """Obtener slot por ID"""
    
    slot = db.query(EmployeeSlot).filter(EmployeeSlot.id == slot_id).first()
    
    if not slot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Slot {slot_id} no encontrado"
        )
    
    return slot


@router.get("/", response_model=EmployeeSlotListResponse)
def list_employee_slots(
    business_id: int,
    employee_id: Optional[int] = None,
    day_of_week: Optional[DayOfWeek] = None,
    is_active: Optional[bool] = None,
    page: int = 1,
    per_page: int = 100,
    db: Session = Depends(get_database)
):
    """
    Listar slots con filtros.
    
    - **business_id**: ID del negocio (requerido)
    - **employee_id**: Filtrar por empleado
    - **day_of_week**: Filtrar por día (MONDAY, TUESDAY, etc.)
    - **is_active**: Filtrar por estado activo/inactivo
    """
    
    query = db.query(EmployeeSlot).filter(
        EmployeeSlot.business_id == business_id
    )
    
    if employee_id:
        query = query.filter(EmployeeSlot.employee_id == employee_id)
    
    if day_of_week:
        query = query.filter(EmployeeSlot.day_of_week == day_of_week)
    
    if is_active is not None:
        query = query.filter(EmployeeSlot.is_active == is_active)
    
    # Ordenar por día y hora
    query = query.order_by(EmployeeSlot.day_of_week, EmployeeSlot.slot_time)
    
    # Contar total
    total = query.count()
    
    # Aplicar paginación
    offset = (page - 1) * per_page
    slots = query.offset(offset).limit(per_page).all()
    
    return {
        "slots": slots,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": (total + per_page - 1) // per_page
    }


@router.get("/employee/{employee_id}/schedule", response_model=List[EmployeeSlotResponse])
def get_employee_schedule(
    employee_id: int,
    business_id: int,
    db: Session = Depends(get_database)
):
    """
    Obtener el horario completo de un empleado (todos sus slots activos).
    
    Retorna slots ordenados por día y hora.
    """
    
    slots = db.query(EmployeeSlot).filter(
        and_(
            EmployeeSlot.employee_id == employee_id,
            EmployeeSlot.business_id == business_id,
            EmployeeSlot.is_active == True
        )
    ).order_by(EmployeeSlot.day_of_week, EmployeeSlot.slot_time).all()
    
    return slots


@router.put("/{slot_id}", response_model=EmployeeSlotResponse)
def update_employee_slot(
    slot_id: int,
    slot_data: EmployeeSlotUpdate,
    db: Session = Depends(get_database)
):
    """
    Actualizar slot existente.
    
    Permite modificar:
    - is_active (habilitar/deshabilitar)
    - effective_date_from/until (vigencia)
    - max_duration_minutes
    - notes
    """
    
    slot = db.query(EmployeeSlot).filter(EmployeeSlot.id == slot_id).first()
    
    if not slot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Slot {slot_id} no encontrado"
        )
    
    # Actualizar campos
    update_data = slot_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(slot, field, value)
    
    db.commit()
    db.refresh(slot)
    
    return slot


@router.delete("/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee_slot(
    slot_id: int,
    soft_delete: bool = True,
    db: Session = Depends(get_database)
):
    """
    Eliminar slot.
    
    - **soft_delete**: Si True, solo desactiva (default). Si False, elimina físicamente.
    """
    
    slot = db.query(EmployeeSlot).filter(EmployeeSlot.id == slot_id).first()
    
    if not slot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Slot {slot_id} no encontrado"
        )
    
    if soft_delete:
        slot.is_active = False
        db.commit()
    else:
        db.delete(slot)
        db.commit()
    
    return None


@router.post("/{slot_id}/activate", response_model=EmployeeSlotResponse)
def activate_employee_slot(
    slot_id: int,
    db: Session = Depends(get_database)
):
    """Activar slot desactivado"""
    
    slot = db.query(EmployeeSlot).filter(EmployeeSlot.id == slot_id).first()
    
    if not slot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Slot {slot_id} no encontrado"
        )
    
    slot.is_active = True
    db.commit()
    db.refresh(slot)
    
    return slot
