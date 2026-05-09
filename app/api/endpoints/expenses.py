import logging
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies.auth import BusinessAccessDep
from app.database import get_database
from app.models.business_user import BusinessUser
from app.schemas.expense import (
    ExpenseCategoryCreate,
    ExpenseCategoryOut,
    ExpenseCategoryUpdate,
    ExpenseCreate,
    ExpenseListResponse,
    ExpenseOut,
    ExpenseUpdate,
)
from app.services import expense_service

_logger = logging.getLogger(__name__)

router = APIRouter(prefix="/expenses", tags=["Expenses"])


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

@router.get("/categories", response_model=list[ExpenseCategoryOut])
def list_categories(
    include_inactive: bool = Query(False),
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    return expense_service.list_expense_categories(db, business_id, include_inactive)


@router.post("/categories", response_model=ExpenseCategoryOut, status_code=201)
def create_category(
    data: ExpenseCategoryCreate,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    return expense_service.create_expense_category(db, business_id, data)


@router.patch("/categories/{category_id}", response_model=ExpenseCategoryOut)
def update_category(
    category_id: int,
    data: ExpenseCategoryUpdate,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    return expense_service.update_expense_category(db, category_id, business_id, data)


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(
    category_id: int,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    expense_service.delete_expense_category(db, category_id, business_id)


# ---------------------------------------------------------------------------
# Expenses
# ---------------------------------------------------------------------------

@router.get("/", response_model=ExpenseListResponse)
def list_expenses(
    category_id: Optional[int] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    items, total = expense_service.list_expenses(
        db, business_id, category_id, date_from, date_to, page, per_page
    )
    pages = (total + per_page - 1) // per_page if total else 0
    return ExpenseListResponse(items=items, total=total, page=page, per_page=per_page, pages=pages)


@router.post("/", response_model=ExpenseOut, status_code=201)
def create_expense(
    data: ExpenseCreate,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    user, business_id = auth_data
    return expense_service.create_expense(db, business_id, user.id, data)


@router.get("/{expense_id}", response_model=ExpenseOut)
def get_expense(
    expense_id: int,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    return expense_service._get_expense_or_404(db, expense_id, business_id)


@router.patch("/{expense_id}", response_model=ExpenseOut)
def update_expense(
    expense_id: int,
    data: ExpenseUpdate,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    return expense_service.update_expense(db, expense_id, business_id, data)


@router.delete("/{expense_id}", status_code=204)
def delete_expense(
    expense_id: int,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access()),
    db: Session = Depends(get_database),
):
    _user, business_id = auth_data
    expense_service.delete_expense(db, expense_id, business_id)
