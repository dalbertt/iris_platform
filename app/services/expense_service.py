import logging
from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.expense import Expense, ExpenseCategory
from app.schemas.expense import (
    ExpenseCategoryCreate,
    ExpenseCategoryUpdate,
    ExpenseCreate,
    ExpenseUpdate,
)

_logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

def create_expense_category(
    db: Session, business_id: int, data: ExpenseCategoryCreate
) -> ExpenseCategory:
    category = ExpenseCategory(business_id=business_id, name=data.name)
    db.add(category)
    db.commit()
    db.refresh(category)
    _logger.info(f"ExpenseCategory created: id={category.id} business={business_id}")
    return category


def list_expense_categories(
    db: Session, business_id: int, include_inactive: bool = False
) -> list[ExpenseCategory]:
    query = db.query(ExpenseCategory).filter(ExpenseCategory.business_id == business_id)
    if not include_inactive:
        query = query.filter(ExpenseCategory.is_active == True)
    return query.order_by(ExpenseCategory.name).all()


def update_expense_category(
    db: Session, category_id: int, business_id: int, data: ExpenseCategoryUpdate
) -> ExpenseCategory:
    category = _get_category_or_404(db, category_id, business_id)
    if data.name is not None:
        category.name = data.name
    if data.is_active is not None:
        category.is_active = data.is_active
    db.commit()
    db.refresh(category)
    return category


def delete_expense_category(db: Session, category_id: int, business_id: int) -> None:
    category = _get_category_or_404(db, category_id, business_id)
    has_expenses = db.query(Expense).filter(Expense.category_id == category_id).first()
    if has_expenses:
        # Cannot delete — deactivate instead to preserve referential integrity
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Category has associated expenses. Deactivate it instead of deleting.",
        )
    db.delete(category)
    db.commit()


# ---------------------------------------------------------------------------
# Expenses
# ---------------------------------------------------------------------------

def create_expense(
    db: Session, business_id: int, created_by: Optional[int], data: ExpenseCreate
) -> Expense:
    if data.category_id is not None:
        _get_category_or_404(db, data.category_id, business_id)

    expense = Expense(
        business_id=business_id,
        category_id=data.category_id,
        amount=data.amount,
        currency=data.currency,
        description=data.description,
        date=data.date,
        created_by=created_by,
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    _logger.info(f"Expense created: id={expense.id} business={business_id} amount={data.amount} {data.currency}")
    return expense


def list_expenses(
    db: Session,
    business_id: int,
    category_id: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    page: int = 1,
    per_page: int = 50,
) -> tuple[list[Expense], int]:
    page = max(1, page)
    per_page = max(1, min(per_page, 100))

    query = db.query(Expense).filter(Expense.business_id == business_id)

    if category_id is not None:
        query = query.filter(Expense.category_id == category_id)
    if date_from is not None:
        query = query.filter(Expense.date >= date_from)
    if date_to is not None:
        query = query.filter(Expense.date <= date_to)

    total = query.count()
    items = (
        query.order_by(Expense.date.desc(), Expense.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return items, total


def update_expense(
    db: Session, expense_id: int, business_id: int, data: ExpenseUpdate
) -> Expense:
    expense = _get_expense_or_404(db, expense_id, business_id)

    if data.category_id is not None:
        _get_category_or_404(db, data.category_id, business_id)
        expense.category_id = data.category_id
    if data.amount is not None:
        expense.amount = data.amount
    if data.currency is not None:
        expense.currency = data.currency
    if data.description is not None:
        expense.description = data.description
    if data.date is not None:
        expense.date = data.date

    db.commit()
    db.refresh(expense)
    return expense


def delete_expense(db: Session, expense_id: int, business_id: int) -> None:
    expense = _get_expense_or_404(db, expense_id, business_id)
    db.delete(expense)
    db.commit()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_category_or_404(db: Session, category_id: int, business_id: int) -> ExpenseCategory:
    category = db.query(ExpenseCategory).filter(
        ExpenseCategory.id == category_id,
        ExpenseCategory.business_id == business_id,
    ).first()
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense category not found")
    return category


def _get_expense_or_404(db: Session, expense_id: int, business_id: int) -> Expense:
    expense = db.query(Expense).filter(
        Expense.id == expense_id,
        Expense.business_id == business_id,
    ).first()
    if not expense:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense
