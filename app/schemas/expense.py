import datetime as _dt
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


class ExpenseCategoryCreate(BaseModel):
    name: str = Field(..., max_length=100)


class ExpenseCategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    is_active: Optional[bool] = None


class ExpenseCategoryOut(BaseModel):
    id: int
    name: str
    is_active: bool

    class Config:
        from_attributes = True


class ExpenseCreate(BaseModel):
    category_id: Optional[int] = None
    amount: Decimal = Field(..., gt=0)
    currency: str = Field(..., pattern="^(USD|CUP)$")
    description: Optional[str] = Field(None, max_length=500)
    date: _dt.date


class ExpenseUpdate(BaseModel):
    category_id: Optional[int] = None
    amount: Optional[Decimal] = Field(None, gt=0)
    currency: Optional[str] = Field(None, pattern="^(USD|CUP)$")
    description: Optional[str] = Field(None, max_length=500)
    date: Optional[_dt.date] = None


class ExpenseOut(BaseModel):
    id: int
    business_id: int
    category_id: Optional[int]
    category: Optional[ExpenseCategoryOut]
    amount: Decimal
    currency: str
    description: Optional[str]
    date: _dt.date
    created_by: Optional[int]
    created_at: _dt.datetime

    class Config:
        from_attributes = True


class ExpenseListResponse(BaseModel):
    items: list[ExpenseOut]
    total: int
    page: int
    per_page: int
    pages: int
