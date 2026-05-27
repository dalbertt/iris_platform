from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class CashflowCategoryRow(BaseModel):
    name: str
    amount_usd: Decimal
    amount_cup: Decimal


class CashflowResponse(BaseModel):
    date_from: date
    date_to: date
    # Ingresos
    product_income_usd: Decimal
    product_income_cup: Decimal
    service_income_usd: Decimal
    service_income_cup: Decimal
    total_income_usd: Decimal
    total_income_cup: Decimal
    # Gastos
    inventory_cost_usd: Decimal
    inventory_cost_cup: Decimal
    expense_categories: list[CashflowCategoryRow]
    total_expenses_usd: Decimal
    total_expenses_cup: Decimal
    # Resultado
    net_usd: Decimal
    net_cup: Decimal


class ProductMarginRow(BaseModel):
    product_id: int
    product_name: str
    units_sold: int
    revenue: Decimal
    cogs: Decimal
    gross_profit: Decimal
    margin_pct: Decimal
