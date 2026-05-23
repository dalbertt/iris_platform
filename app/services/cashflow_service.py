import calendar
import logging
from datetime import date
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.appointment import Appointment, AppointmentStatus
from app.models.expense import Expense, ExpenseCategory
from app.models.enums import Currency
from app.models.product import StockMove, StockMoveLine, StockMoveType
from app.schemas.cashflow import CashflowCategoryRow, CashflowResponse

_logger = logging.getLogger(__name__)

_ZERO = Decimal("0")


def get_cashflow(db: Session, business_id: int, year: int, month: int) -> CashflowResponse:
    date_from = date(year, month, 1)
    date_to = date(year, month, calendar.monthrange(year, month)[1])

    # ── Ingresos por ventas de productos (OUTGOING con unit_price) ──────────
    # Nota: se asume USD para ventas de productos (fase A — sin campo currency en StockMove)
    product_income_usd_raw = (
        db.query(func.sum(func.abs(StockMoveLine.quantity) * StockMoveLine.unit_price))
        .join(StockMove, StockMoveLine.move_id == StockMove.id)
        .filter(
            StockMove.business_id == business_id,
            StockMove.move_type == StockMoveType.OUTGOING,
            StockMoveLine.unit_price.isnot(None),
            func.date(StockMove.created_at).between(date_from, date_to),
        )
        .scalar()
    )
    product_income_usd = Decimal(str(product_income_usd_raw)) if product_income_usd_raw else _ZERO
    product_income_cup = _ZERO  # fase A: ventas siempre en USD

    # ── Ingresos por citas completadas ──────────────────────────────────────
    service_income_usd_raw = (
        db.query(func.sum(Appointment.price_snapshot))
        .filter(
            Appointment.business_id == business_id,
            Appointment.status == AppointmentStatus.COMPLETED,
            Appointment.currency_snapshot == Currency.USD,
            func.date(Appointment.appointment_datetime).between(date_from, date_to),
        )
        .scalar()
    )
    service_income_usd = Decimal(str(service_income_usd_raw)) if service_income_usd_raw else _ZERO

    service_income_cup_raw = (
        db.query(func.sum(Appointment.price_snapshot))
        .filter(
            Appointment.business_id == business_id,
            Appointment.status == AppointmentStatus.COMPLETED,
            Appointment.currency_snapshot == Currency.CUP,
            func.date(Appointment.appointment_datetime).between(date_from, date_to),
        )
        .scalar()
    )
    service_income_cup = Decimal(str(service_income_cup_raw)) if service_income_cup_raw else _ZERO

    total_income_usd = product_income_usd + service_income_usd
    total_income_cup = product_income_cup + service_income_cup

    # ── Costo de compras de inventario (INCOMING con unit_cost) ─────────────
    # Nota: se asume USD para compras de inventario (fase A)
    inventory_cost_usd_raw = (
        db.query(func.sum(StockMoveLine.quantity * StockMoveLine.unit_cost))
        .join(StockMove, StockMoveLine.move_id == StockMove.id)
        .filter(
            StockMove.business_id == business_id,
            StockMove.move_type.in_([StockMoveType.INCOMING, StockMoveType.INITIAL]),
            StockMoveLine.unit_cost.isnot(None),
            func.date(StockMove.created_at).between(date_from, date_to),
        )
        .scalar()
    )
    inventory_cost_usd = Decimal(str(inventory_cost_usd_raw)) if inventory_cost_usd_raw else _ZERO
    inventory_cost_cup = _ZERO

    # ── Gastos operativos agrupados por categoría ────────────────────────────
    expense_rows = (
        db.query(
            func.coalesce(ExpenseCategory.name, "Sin categoría").label("name"),
            Expense.currency,
            func.sum(Expense.amount).label("total"),
        )
        .outerjoin(ExpenseCategory, Expense.category_id == ExpenseCategory.id)
        .filter(
            Expense.business_id == business_id,
            Expense.date.between(date_from, date_to),
        )
        .group_by(func.coalesce(ExpenseCategory.name, "Sin categoría"), Expense.currency)
        .all()
    )

    # Merge rows into category list (one entry per category name, with USD + CUP)
    categories: dict[str, dict] = {}
    total_expenses_usd = _ZERO
    total_expenses_cup = _ZERO

    for name, currency, total in expense_rows:
        if name not in categories:
            categories[name] = {"amount_usd": _ZERO, "amount_cup": _ZERO}
        amount = Decimal(str(total)) if total else _ZERO
        if currency == Currency.USD:
            categories[name]["amount_usd"] += amount
            total_expenses_usd += amount
        else:
            categories[name]["amount_cup"] += amount
            total_expenses_cup += amount

    expense_categories = [
        CashflowCategoryRow(name=name, **amounts)
        for name, amounts in sorted(categories.items())
    ]

    total_expenses_usd += inventory_cost_usd
    total_expenses_cup += inventory_cost_cup

    net_usd = total_income_usd - total_expenses_usd
    net_cup = total_income_cup - total_expenses_cup

    return CashflowResponse(
        year=year,
        month=month,
        product_income_usd=product_income_usd,
        product_income_cup=product_income_cup,
        service_income_usd=service_income_usd,
        service_income_cup=service_income_cup,
        total_income_usd=total_income_usd,
        total_income_cup=total_income_cup,
        inventory_cost_usd=inventory_cost_usd,
        inventory_cost_cup=inventory_cost_cup,
        expense_categories=expense_categories,
        total_expenses_usd=total_expenses_usd,
        total_expenses_cup=total_expenses_cup,
        net_usd=net_usd,
        net_cup=net_cup,
    )
