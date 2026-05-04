"""Inventory service layer for stock movement pages and summary metrics."""

import logging
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.product import (
    Product,
    ProductStatus,
    StockMove,
    StockMoveLine,
    StockMoveType,
)

_logger = logging.getLogger(__name__)


def get_movements_page(
    db: Session,
    business_id: int,
    product_id: Optional[int] = None,
    move_type: Optional[StockMoveType] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    page: int = 1,
    per_page: int = 50,
) -> tuple[list[StockMove], int]:
    """Return paginated stock movements plus total count for a business."""
    page = max(1, page)
    per_page = max(1, min(per_page, 100))

    query = db.query(StockMove).filter(StockMove.business_id == business_id)

    if product_id:
        query = query.join(StockMove.lines).filter(StockMoveLine.product_id == product_id)
    if move_type:
        query = query.filter(StockMove.move_type == move_type)
    if date_from:
        query = query.filter(StockMove.created_at >= date_from)
    if date_to:
        query = query.filter(StockMove.created_at < date_to + timedelta(days=1))

    count_query = query.with_entities(StockMove.id)
    if product_id:
        count_query = count_query.distinct()

    total = count_query.count()

    moves_query = query.options(
        joinedload(StockMove.creator),
        joinedload(StockMove.lines).joinedload(StockMoveLine.product),
    ).order_by(StockMove.created_at.desc())

    if product_id:
        moves_query = moves_query.distinct()

    moves = moves_query.offset((page - 1) * per_page).limit(per_page).all()

    return moves, total


def get_inventory_summary(
    db: Session,
    business_id: int,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> dict:
    """
    Return summary metrics for inventory dashboard cards.

    - incoming_units: sum of positive quantities for INCOMING + INITIAL + RETURN in range
    - outgoing_units: absolute sum of negative quantities for OUTGOING in range
    - inventory_value: current sum(stock_quantity * cost_price) for active tracked products
    - low_stock_count: current products with tracked stock between 1 and 5 units
    """
    period_query = (
        db.query(StockMoveLine.quantity, StockMove.move_type)
        .join(StockMove, StockMove.id == StockMoveLine.move_id)
        .filter(StockMove.business_id == business_id)
    )

    if date_from:
        period_query = period_query.filter(StockMove.created_at >= date_from)
    if date_to:
        period_query = period_query.filter(StockMove.created_at < date_to + timedelta(days=1))

    period_rows = period_query.all()

    incoming_types = {
        StockMoveType.INCOMING,
        StockMoveType.INITIAL,
        StockMoveType.RETURN,
    }

    incoming_units = sum(
        int(quantity) for quantity, m_type in period_rows if m_type in incoming_types and quantity > 0
    )

    outgoing_total = sum(
        int(quantity)
        for quantity, m_type in period_rows
        if m_type == StockMoveType.OUTGOING and quantity < 0
    )
    outgoing_units = abs(outgoing_total)

    inventory_value = (
        db.query(func.sum(Product.stock_quantity * Product.cost_price))
        .filter(
            Product.business_id == business_id,
            Product.status == ProductStatus.ACTIVE,
            Product.track_inventory.is_(True),
            Product.cost_price.isnot(None),
        )
        .scalar()
    )

    low_stock_count = (
        db.query(func.count(Product.id))
        .filter(
            Product.business_id == business_id,
            Product.track_inventory.is_(True),
            Product.stock_quantity >= 1,
            Product.stock_quantity <= 5,
        )
        .scalar()
        or 0
    )

    return {
        "incoming_units": incoming_units,
        "outgoing_units": outgoing_units,
        "inventory_value": Decimal(inventory_value) if inventory_value is not None else None,
        "low_stock_count": int(low_stock_count),
    }
