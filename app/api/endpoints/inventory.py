from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies.auth import BusinessAccessDep
from app.database import get_database
from app.models.business_user import BusinessUser
from app.models.product import StockMoveType as ModelStockMoveType
from app.schemas.product import (
    InventorySummary,
    MovementsPageResponse,
    StockMoveType as StockMoveTypeSchema,
)
from app.services import inventory_service

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("/movements", response_model=MovementsPageResponse)
def get_inventory_movements(
    product_id: int | None = Query(None, description="Filtrar por producto"),
    move_type: StockMoveTypeSchema | None = Query(None, description="Filtrar por tipo de movimiento"),
    date_from: date | None = Query(None, description="Fecha inicial (YYYY-MM-DD)"),
    date_to: date | None = Query(None, description="Fecha final (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="Página"),
    per_page: int = Query(50, ge=1, le=100, description="Registros por página"),
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    model_move_type = ModelStockMoveType(move_type.value) if move_type else None

    items, total = inventory_service.get_movements_page(
        db=db,
        business_id=business_id,
        product_id=product_id,
        move_type=model_move_type,
        date_from=date_from,
        date_to=date_to,
        page=page,
        per_page=per_page,
    )

    pages = (total + per_page - 1) // per_page if total else 0

    return MovementsPageResponse(
        items=items,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )


@router.get("/summary", response_model=InventorySummary)
def get_inventory_summary(
    date_from: date | None = Query(None, description="Fecha inicial (YYYY-MM-DD)"),
    date_to: date | None = Query(None, description="Fecha final (YYYY-MM-DD)"),
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data

    summary = inventory_service.get_inventory_summary(
        db=db,
        business_id=business_id,
        date_from=date_from,
        date_to=date_to,
    )

    return InventorySummary(**summary)
