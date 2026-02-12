from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_database
from ...schemas.business import BusinessCreate, BusinessResponse, BusinessUpdate
from ...services.business_service import BusinessService

router = APIRouter(prefix="/businesses", tags=["Businesses"])


@router.post("/", response_model=BusinessResponse, status_code=status.HTTP_201_CREATED)
async def create_business(
    business: BusinessCreate,
    db: Session = Depends(get_database)
):
    """
    Crear un nuevo negocio.
    
    - **name**: Nombre del negocio (requerido)
    - **business_type**: Tipo de negocio (restaurant, retail, service, ecommerce, other)
    - **email**: Email único del negocio (requerido)
    - **telegram_bot_token**: Token del bot de Telegram (OPCIONAL - solo si usarás Telegram)
    - **phone**: Teléfono de contacto (opcional)
    - **address**: Dirección del negocio (opcional)
    - **description**: Descripción del negocio (opcional)
    
    **Nota**: El token de Telegram solo es necesario si planeas usar el canal de Telegram.
    El negocio funcionará completamente sin él usando Chat Web o la plataforma administrativa.
    """
    return await BusinessService.create_business(db=db, business_data=business)


@router.get("/", response_model=List[BusinessResponse])
async def get_businesses(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_database)
):
    """Obtener lista de negocios con paginación"""
    return BusinessService.get_businesses(db=db, skip=skip, limit=limit)


@router.get("/{business_id}", response_model=BusinessResponse)
async def get_business(
    business_id: int,
    db: Session = Depends(get_database)
):
    """Obtener un negocio por ID"""
    business = BusinessService.get_business_by_id(db=db, business_id=business_id)
    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Negocio no encontrado"
        )
    return business


@router.put("/{business_id}", response_model=BusinessResponse)
async def update_business(
    business_id: int,
    business_update: BusinessUpdate,
    db: Session = Depends(get_database)
):
    """Actualizar un negocio"""
    business = await BusinessService.update_business(
        db=db, business_id=business_id, business_data=business_update
    )
    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Negocio no encontrado"
        )
    return business


@router.delete("/{business_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_business(
    business_id: int,
    db: Session = Depends(get_database)
):
    """Eliminar un negocio"""
    success = await BusinessService.delete_business(db=db, business_id=business_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Negocio no encontrado"
        )