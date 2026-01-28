"""
Endpoints REST para gestión de empleados (Employee)
CRUD completo para administración de personal del negocio
"""

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import List, Optional
import logging
import os
from pathlib import Path
import shutil
from datetime import datetime

from ...database import get_database
from ...models.employee import Employee, EmployeeStatus
from ...schemas.employee import (
    EmployeeCreate, EmployeeUpdate, EmployeeResponse,
    EmployeeListResponse
)
from ...services.rag_service import sync_employee_to_rag, remove_employee_from_rag

_logger = logging.getLogger(__name__)

# Configuración para upload de avatars
# 🆕 Usar volumen persistente montado en /app/uploads
UPLOAD_DIR = Path("/app/uploads/avatars")
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.post("/", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
def create_employee(
    employee_data: EmployeeCreate,
    db: Session = Depends(get_database)
):
    """
    Crear nuevo empleado para un negocio.
    
    - **business_id**: ID del negocio
    - **first_name**: Nombre del empleado
    - **last_name**: Apellido del empleado
    - **role**: Rol/especialidad (lashist, facialist, etc.)
    - **email**: Email (opcional)
    - **phone**: Teléfono (opcional)
    """
    
    # Verificar que el negocio existe
    from ...models.business import Business
    business = db.query(Business).filter(Business.id == employee_data.business_id).first()
    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Negocio {employee_data.business_id} no encontrado"
        )
    
    # Crear empleado
    employee = Employee(
        business_id=employee_data.business_id,
        first_name=employee_data.first_name,
        last_name=employee_data.last_name,
        email=employee_data.email,
        phone=employee_data.phone,
        role=employee_data.role,
        specialization=employee_data.specialization,
        bio=employee_data.bio,
        avatar_url=employee_data.avatar_url,
        buffer_time_minutes=employee_data.buffer_time_minutes or 0,
        status=EmployeeStatus.ACTIVE
    )
    
    db.add(employee)
    db.commit()
    db.refresh(employee)
    
    # 🆕 Sincronizar empleado al RAG
    try:
        _logger.info(f"Sincronizando empleado {employee.id} al RAG...")
        sync_employee_to_rag(employee, db)
    except Exception as e:
        _logger.error(f"Error sincronizando empleado al RAG: {e}")
        # No fallar el request si la sincronización falla
    
    return employee


@router.get("/{employee_id}", response_model=EmployeeResponse)
def get_employee(
    employee_id: int,
    business_id: Optional[int] = None,
    db: Session = Depends(get_database)
):
    """
    Obtener empleado por ID.
    
    - **employee_id**: ID del empleado
    - **business_id**: (Opcional) Filtrar por negocio (multi-tenant)
    """
    
    query = db.query(Employee).filter(Employee.id == employee_id)
    
    if business_id:
        query = query.filter(Employee.business_id == business_id)
    
    employee = query.first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Empleado {employee_id} no encontrado"
        )
    
    return employee


@router.get("/", response_model=EmployeeListResponse)
def list_employees(
    business_id: int,
    status: Optional[EmployeeStatus] = None,
    role: Optional[str] = None,
    page: int = 1,
    per_page: int = 20,
    db: Session = Depends(get_database)
):
    """
    Listar empleados de un negocio con filtros.
    
    - **business_id**: ID del negocio (requerido)
    - **status**: Filtrar por estado (ACTIVE, INACTIVE, etc.)
    - **role**: Filtrar por rol
    - **page**: Número de página
    - **per_page**: Elementos por página
    """
    
    query = db.query(Employee).filter(Employee.business_id == business_id)
    
    if status:
        query = query.filter(Employee.status == status)
    
    if role:
        query = query.filter(Employee.role == role)
    
    # Contar total
    total = query.count()
    
    # Aplicar paginación
    offset = (page - 1) * per_page
    employees = query.offset(offset).limit(per_page).all()
    
    return {
        "employees": employees,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": (total + per_page - 1) // per_page
    }


@router.put("/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: int,
    employee_data: EmployeeUpdate,
    business_id: Optional[int] = None,
    db: Session = Depends(get_database)
):
    """
    Actualizar información de empleado.
    
    - **employee_id**: ID del empleado
    - **business_id**: (Opcional) Validar que pertenece al negocio
    """
    
    query = db.query(Employee).filter(Employee.id == employee_id)
    
    if business_id:
        query = query.filter(Employee.business_id == business_id)
    
    employee = query.first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Empleado {employee_id} no encontrado"
        )
    
    # Actualizar campos
    update_data = employee_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(employee, field, value)
    
    db.commit()
    db.refresh(employee)
    
    # 🆕 Re-sincronizar empleado al RAG
    try:
        _logger.info(f"Re-sincronizando empleado {employee.id} al RAG después de actualización...")
        sync_employee_to_rag(employee, db)
    except Exception as e:
        _logger.error(f"Error sincronizando empleado al RAG: {e}")
        # No fallar el request si la sincronización falla
    
    return employee


@router.delete("/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee(
    employee_id: int,
    business_id: Optional[int] = None,
    db: Session = Depends(get_database)
):
    """
    Eliminar empleado (soft delete - cambia estado a INACTIVE).
    
    - **employee_id**: ID del empleado
    - **business_id**: (Opcional) Validar que pertenece al negocio
    """
    
    query = db.query(Employee).filter(Employee.id == employee_id)
    
    if business_id:
        query = query.filter(Employee.business_id == business_id)
    
    employee = query.first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Empleado {employee_id} no encontrado"
        )
    
    # Soft delete
    employee.status = EmployeeStatus.INACTIVE
    db.commit()
    
    # 🆕 Eliminar empleado del RAG (ya no está activo)
    try:
        _logger.info(f"Eliminando empleado {employee.id} del RAG después de desactivación...")
        remove_employee_from_rag(employee.id, employee.business_id)
    except Exception as e:
        _logger.error(f"Error eliminando empleado del RAG: {e}")
        # No fallar el request si la sincronización falla
    
    return None


@router.post("/{employee_id}/activate", response_model=EmployeeResponse)
def activate_employee(
    employee_id: int,
    business_id: Optional[int] = None,
    db: Session = Depends(get_database)
):
    """
    Activar empleado (cambiar estado a ACTIVE).
    """
    
    query = db.query(Employee).filter(Employee.id == employee_id)
    
    if business_id:
        query = query.filter(Employee.business_id == business_id)
    
    employee = query.first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Empleado {employee_id} no encontrado"
        )
    
    employee.status = EmployeeStatus.ACTIVE
    db.commit()
    db.refresh(employee)
    
    # 🆕 Sincronizar empleado al RAG (ahora está activo)
    try:
        _logger.info(f"Sincronizando empleado {employee.id} al RAG después de activación...")
        sync_employee_to_rag(employee, db)
    except Exception as e:
        _logger.error(f"Error sincronizando empleado al RAG: {e}")
        # No fallar el request si la sincronización falla
    
    return employee


@router.post("/{employee_id}/avatar", response_model=EmployeeResponse)
async def upload_employee_avatar(
    employee_id: int,
    file: UploadFile = File(...),
    business_id: Optional[int] = None,
    db: Session = Depends(get_database)
):
    """
    Subir avatar para un empleado.
    
    - **employee_id**: ID del empleado
    - **file**: Imagen del avatar (jpg, jpeg, png, webp, máx 5MB)
    - **business_id**: (Opcional) Validar que pertenece al negocio
    """
    
    # Validar que el empleado existe
    query = db.query(Employee).filter(Employee.id == employee_id)
    
    if business_id:
        query = query.filter(Employee.business_id == business_id)
    
    employee = query.first()
    
    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Empleado {employee_id} no encontrado"
        )
    
    # Validar extensión del archivo
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato de archivo no permitido. Use: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # Crear directorio para el negocio si no existe
    business_dir = UPLOAD_DIR / str(employee.business_id)
    business_dir.mkdir(parents=True, exist_ok=True)
    
    # Generar nombre de archivo: {employee_id}_avatar{ext}
    filename = f"{employee_id}_avatar{file_ext}"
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
        
        # Actualizar URL del avatar en base de datos
        # 🆕 URL para servir desde /uploads (volumen Docker)
        avatar_url = f"/uploads/avatars/{employee.business_id}/{filename}"
        employee.avatar_url = avatar_url
        
        db.commit()
        db.refresh(employee)
        
        _logger.info(f"✅ Avatar subido para empleado {employee_id}: {avatar_url}")
        
        # Re-sincronizar empleado al RAG con nueva imagen
        try:
            sync_employee_to_rag(employee, db)
        except Exception as e:
            _logger.error(f"Error sincronizando empleado al RAG: {e}")
        
        return employee
        
    except HTTPException:
        raise
    except Exception as e:
        _logger.error(f"Error al subir avatar: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al procesar el archivo"
        )
