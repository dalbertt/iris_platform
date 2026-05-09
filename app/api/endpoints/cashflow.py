import logging
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies.auth import BusinessAccessDep
from app.database import get_database
from app.models.business_user import BusinessUser
from app.schemas.cashflow import CashflowResponse
from app.services import cashflow_service

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cashflow", tags=["Cashflow"])


@router.get("/", response_model=CashflowResponse)
def get_cashflow(
    year: int = Query(..., ge=2020, le=2100),
    month: int = Query(..., ge=1, le=12),
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    return cashflow_service.get_cashflow(db, business_id, year, month)
