"""
Product service layer — all business logic for products and stock management.
"""
import logging
from sqlalchemy.orm import Session

from app.models.product import Product, ProductStatus, StockMove, StockMoveLine, StockMoveType
from app.schemas.product import ProductCreate, ProductUpdate, StockAdjustment
from app.services.rag_service import sync_product_to_rag, remove_product_from_rag

_logger = logging.getLogger(__name__)


# ===== CRUD =====

def get_product(db: Session, product_id: int) -> Product:
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise ValueError(f"Producto {product_id} no encontrado")
    return product


def list_products(db: Session, business_id: int) -> list[Product]:
    return db.query(Product).filter(Product.business_id == business_id).all()


def create_product(db: Session, product_in: ProductCreate, created_by: int | None = None) -> Product:
    variants_dict = [v.dict() for v in product_in.variants]
    product = Product(
        name=product_in.name,
        description=product_in.description,
        price=product_in.price,
        currency=product_in.currency,
        business_id=product_in.business_id,
        image_url=product_in.image_url,
        attributes=product_in.attributes,
        variants=variants_dict,
        tags=product_in.tags,
        keywords=product_in.keywords,
        is_featured=product_in.is_featured,
        status=product_in.status,
        track_inventory=product_in.track_inventory,
        stock_quantity=product_in.stock_quantity if product_in.track_inventory else 0,
        cost_price=product_in.cost_price,
    )
    db.add(product)
    db.flush()  # get product.id without full commit

    # Si se activa inventario con cantidad inicial, crear StockMove INITIAL
    if product_in.track_inventory and product_in.stock_quantity > 0:
        move = StockMove(
            business_id=product.business_id,
            move_type=StockMoveType.INITIAL,
            reason="Carga inicial",
            created_by=created_by,
        )
        line = StockMoveLine(
            product_id=product.id,
            quantity=product_in.stock_quantity,
            qty_before=0,
            qty_after=product_in.stock_quantity,
            unit_cost=product_in.cost_price,
        )
        move.lines.append(line)
        db.add(move)

    db.commit()
    db.refresh(product)
    sync_product_to_rag(product)
    return product


def update_product(db: Session, product_id: int, product_in: ProductUpdate) -> Product:
    product = get_product(db, product_id)
    update_data = product_in.dict(exclude_unset=True)

    if "variants" in update_data and update_data["variants"] is not None:
        update_data["variants"] = [v.dict() for v in product_in.variants]

    for key, value in update_data.items():
        setattr(product, key, value)

    db.commit()
    db.refresh(product)
    sync_product_to_rag(product)
    return product


def delete_product(db: Session, product_id: int) -> None:
    product = get_product(db, product_id)
    remove_product_from_rag(product.id, product.business_id)
    db.delete(product)
    db.commit()


# ===== STOCK MANAGEMENT =====

def adjust_stock(
    db: Session,
    product_id: int,
    adjustment: StockAdjustment,
    created_by: int | None,
) -> Product:
    product = get_product(db, product_id)
    qty_before = product.stock_quantity

    _logger.info(f"Solicitando ajuste de stock de tipo: {adjustment.move_type}, tipo value: {adjustment.move_type.value} para producto {product_id} (antes {qty_before}, ajuste {adjustment.quantity})")
    _logger.info(f"Valores de StockMoveType Enum: {StockMoveType.CORRECTION}, value: {StockMoveType.CORRECTION.value} ")

    if adjustment.move_type.value == StockMoveType.CORRECTION.value:
        # La cantidad representa el conteo físico real; el sistema calcula la diferencia
        qty_after = adjustment.quantity
        delta = qty_after - qty_before
        _logger.info(f"Stock CORRECTION para producto {product_id}: antes {qty_before}, después {qty_after} (delta {delta})")
    else:
        delta = -adjustment.quantity if adjustment.move_type.value == StockMoveType.OUTGOING.value else adjustment.quantity
        qty_after = qty_before + delta
        _logger.info(f"Stock {adjustment.move_type.value} para producto {product_id}: antes {qty_before}, ajuste {delta}, después {qty_after}")
        if qty_after < 0:
            raise ValueError(
                f"Stock insuficiente: disponible {qty_before}, solicitado {adjustment.quantity}"
            )

    move = StockMove(
        business_id=product.business_id,
        move_type=adjustment.move_type,
        reason=adjustment.reason,
        created_by=created_by,
    )
    line = StockMoveLine(
        product_id=product_id,
        quantity=delta,
        qty_before=qty_before,
        qty_after=qty_after,
        unit_cost=adjustment.unit_cost if adjustment.move_type.value == StockMoveType.INCOMING.value else None,
        unit_price=adjustment.unit_price if adjustment.move_type.value == StockMoveType.OUTGOING.value else None,
    )
    move.lines.append(line)

    product.stock_quantity = qty_after

    # Actualizar status automáticamente si tiene control de inventario
    if product.track_inventory:
        if qty_after == 0:
            product.status = ProductStatus.OUT_OF_STOCK
        elif product.status == ProductStatus.OUT_OF_STOCK and qty_after > 0:
            product.status = ProductStatus.ACTIVE

    db.add(move)
    db.commit()
    db.refresh(product)
    sync_product_to_rag(product)
    return product


def get_stock_history(db: Session, product_id: int, limit: int = 50) -> list[StockMove]:
    return (
        db.query(StockMove)
        .join(StockMove.lines)
        .filter(StockMoveLine.product_id == product_id)
        .order_by(StockMove.created_at.desc())
        .limit(limit)
        .all()
    )
