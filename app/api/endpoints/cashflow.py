import logging
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies.auth import BusinessAccessDep
from app.database import get_database
from app.models.business_user import BusinessUser
from app.schemas.cashflow import CashflowResponse, ProductMarginRow
from app.services import cashflow_service

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cashflow", tags=["Cashflow"])


@router.get("/", response_model=CashflowResponse)
def get_cashflow(
    date_from: date = Query(..., description="Fecha inicial (YYYY-MM-DD)"),
    date_to: date = Query(..., description="Fecha final (YYYY-MM-DD)"),
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    return cashflow_service.get_cashflow(db, business_id, date_from, date_to)


@router.get("/products", response_model=list[ProductMarginRow])
def get_product_margins(
    date_from: date = Query(..., description="Fecha inicial (YYYY-MM-DD)"),
    date_to: date = Query(..., description="Fecha final (YYYY-MM-DD)"),
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    return cashflow_service.get_product_margins(db, business_id, date_from, date_to)
