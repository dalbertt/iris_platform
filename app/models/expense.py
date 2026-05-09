from sqlalchemy import Column, Integer, String, Numeric, Date, DateTime, ForeignKey, Enum, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
from app.models.enums import Currency


class ExpenseCategory(Base):
    """Categorías de gasto definidas por cada negocio (lookup dinámico)."""
    __tablename__ = "expense_categories"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    business = relationship("Business")
    expenses = relationship("Expense", back_populates="category")


class Expense(Base):
    """Gasto operativo registrado manualmente por el dueño o admin."""
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)
    category_id = Column(Integer, ForeignKey("expense_categories.id"), nullable=True)
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(Enum(Currency), nullable=False)
    description = Column(String(500), nullable=True)
    date = Column(Date, nullable=False)
    created_by = Column(Integer, ForeignKey("business_users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    business = relationship("Business")
    category = relationship("ExpenseCategory", back_populates="expenses")
    creator = relationship("BusinessUser", foreign_keys=[created_by])
