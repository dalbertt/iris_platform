# 0007 — Gestión de inventario: panel admin (Fase 1)

**Estado:** Completado — 02 de mayo de 2026

## Contexto

RosmeLash (cliente existente, $35/mes por Manychat) necesita un sistema simple de gestión de inventario para su marca de productos de belleza. La plataforma ya tiene los campos `stock_quantity` y `track_inventory` en el modelo `Product`, pero están deshabilitados en los schemas de la API y no hay UI ni lógica de negocio para gestionarlos.

**Objetivo de esta fase**: Habilitar gestión de inventario con stock tracking, historial de movimientos, ajuste manual de cantidades, precios de costo y venta, y una vista dedicada en el admin panel.

El descuento automático de stock desde el pipeline conversacional se implementa en [0008 — Gestión de inventario: pipeline conversacional](0008-inventory-conversational.md).

**Referencia**: [Propuesta RosmeLash](../executive/2026-04-19-propuesta-rosmelash.md) — Fase 1.

## Cambios requeridos

### Modelo: `app/models/product.py`

#### Nuevos modelos `StockMove` y `StockMoveLine`

`StockMove` es la cabecera del movimiento (quién, cuándo, por qué). `StockMoveLine` es el detalle por producto. En Fase 1 cada `StockMove` tiene exactamente una línea; la estructura permite agregar entradas multi-producto en el futuro sin cambios de esquema.

```python
class StockMoveType(enum.Enum):
    INITIAL    = "INITIAL"     # Carga inicial al activar inventario del producto
    INCOMING   = "INCOMING"    # Entrada: compra a proveedor, reposición
    OUTGOING   = "OUTGOING"    # Salida: venta (manual por admin/empleado o automática por asistente)
    RETURN     = "RETURN"      # Devolución de cliente
    CORRECTION = "CORRECTION"  # Corrección de conteo (inventario físico)

class StockMove(Base):
    __tablename__ = "stock_moves"

    id          = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    move_type   = Column(Enum(StockMoveType), nullable=False)
    reason      = Column(String(500))               # texto libre opcional
    created_by  = Column(Integer, ForeignKey("users.id"), nullable=True)  # null = sistema
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    business = relationship("Business")
    creator  = relationship("User", foreign_keys=[created_by])
    lines    = relationship("StockMoveLine", back_populates="move", cascade="all, delete-orphan")


class StockMoveLine(Base):
    __tablename__ = "stock_move_lines"

    id         = Column(Integer, primary_key=True, index=True)
    move_id    = Column(Integer, ForeignKey("stock_moves.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity   = Column(Integer, nullable=False)  # con signo: positivo = entrada, negativo = salida
    qty_before = Column(Integer, nullable=False)  # stock antes (auditoría autocontenida)
    qty_after  = Column(Integer, nullable=False)  # stock después
    unit_cost  = Column(Numeric(10, 2))           # costo unitario del lote (solo para INCOMING)

    move    = relationship("StockMove", back_populates="lines")
    product = relationship("Product", back_populates="stock_move_lines")
```

> **Trazabilidad INCOMING vs OUTGOING**: la diferencia entre venta manual y venta automática del asistente se resuelve con `created_by` en `StockMove`. Cada negocio tiene un usuario de sistema `assistant@<slug>` creado en el onboarding; cuando el asistente crea un movimiento lo hace con ese `user_id`. Los admins y empleados usan su propio `user_id`. Esto también aplica a futuras citas y pedidos.

#### Cambios en `Product`

Agregar dos campos de precio:

```python
cost_price = Column(Numeric(10, 2))   # precio de costo (nullable, opcional)
```

`price` ya existe como precio de venta. `cost_price` es nullable — si no se informa, el panel no muestra métricas de margen.

Agregar relación inversa:

```python
stock_move_lines = relationship("StockMoveLine", back_populates="product", order_by="StockMoveLine.id.desc()")
```

### Schema: `app/schemas/product.py`

#### Habilitar campos de inventario en clases existentes

**`ProductBase`** — agregar:
```python
track_inventory: bool = False
stock_quantity: int = 0
cost_price: Optional[Decimal] = None
```

**`ProductUpdate`** — agregar:
```python
track_inventory: Optional[bool] = None
stock_quantity: Optional[int] = None
cost_price: Optional[Decimal] = None
```

`ProductResponse` hereda de `ProductBase`, por lo que los campos se exponen automáticamente.

#### Nuevos schemas para movimientos de stock

```python
class StockMoveType(str, Enum):
    INITIAL    = "INITIAL"
    INCOMING   = "INCOMING"
    OUTGOING   = "OUTGOING"
    RETURN     = "RETURN"
    CORRECTION = "CORRECTION"

# Request: ajuste de un único producto (Fase 1)
class StockAdjustment(BaseModel):
    move_type: StockMoveType
    quantity:  int            = Field(..., gt=0, description="Cantidad absoluta (siempre positivo; el tipo determina si es entrada o salida)")
    unit_cost: Optional[Decimal] = Field(None, description="Costo unitario del lote, solo para INCOMING")
    reason:    Optional[str] = None

# Respuesta de una línea individual
class StockMoveLineResponse(BaseModel):
    id:         int
    product_id: int
    quantity:   int       # con signo
    qty_before: int
    qty_after:  int
    unit_cost:  Optional[Decimal]

    class Config:
        from_attributes = True

# Respuesta de la cabecera con sus líneas
class StockMoveResponse(BaseModel):
    id:         int
    move_type:  StockMoveType
    reason:     Optional[str]
    created_by: Optional[int]
    created_at: datetime
    lines:      list[StockMoveLineResponse]

    class Config:
        from_attributes = True
```

> `quantity` siempre es positivo en el request. El service aplica el signo según el tipo: `INCOMING`/`INITIAL`/`RETURN` → suma; `OUTGOING` → resta.

### Service: `app/services/product_service.py` (nuevo)

Crear service layer para productos. La lógica actual vive directamente en el endpoint (`app/api/endpoints/product_management.py`), lo cual viola el patrón de la plataforma.

#### CRUD migrado desde el endpoint

- `get_product(db, product_id) → Product`
- `list_products(db, business_id) → list[Product]`
- `create_product(db, product_in: ProductCreate) → Product` — incluye `track_inventory`, `stock_quantity`, `cost_price`; si `stock_quantity > 0` crea un `StockMove` tipo `INITIAL` con su `StockMoveLine`; sync RAG
- `update_product(db, product_id, product_in: ProductUpdate) → Product` — sync RAG
- `delete_product(db, product_id)` — los moves y lines se eliminan en cascada (por `ondelete="CASCADE"`); remove RAG

#### Nuevo método de ajuste de stock

```python
def adjust_stock(db, product_id, adjustment: StockAdjustment, created_by: int) -> Product:
    product = get_product(db, product_id)
    qty_before = product.stock_quantity

    OUTGOING_TYPES = {StockMoveType.OUTGOING}
    delta = -adjustment.quantity if adjustment.move_type in OUTGOING_TYPES else adjustment.quantity

    qty_after = qty_before + delta
    if qty_after < 0:
        raise ValueError(f"Stock insuficiente: disponible {qty_before}, solicitado {adjustment.quantity}")

    # Cabecera del movimiento
    move = StockMove(
        business_id = product.business_id,
        move_type   = adjustment.move_type,
        reason      = adjustment.reason,
        created_by  = created_by,
    )
    # Línea de detalle (Fase 1: siempre una línea por ajuste)
    line = StockMoveLine(
        product_id = product_id,
        quantity   = delta,       # con signo
        qty_before = qty_before,
        qty_after  = qty_after,
        unit_cost  = adjustment.unit_cost if adjustment.move_type == StockMoveType.INCOMING else None,
    )
    move.lines.append(line)

    product.stock_quantity = qty_after

    # Actualizar status automáticamente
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
```

#### Nuevo método de historial

Retorna `StockMove` cabeceras cuyas líneas incluyan el `product_id` dado, con las líneas pre-cargadas.

```python
def get_stock_history(db, product_id, limit=50) -> list[StockMove]:
    return (
        db.query(StockMove)
        .join(StockMove.lines)
        .filter(StockMoveLine.product_id == product_id)
        .order_by(StockMove.created_at.desc())
        .limit(limit)
        .all()
    )
```

### API: `app/api/endpoints/product_management.py`

1. **Refactorizar endpoints existentes** para delegar en `ProductService`.

2. **Nuevo endpoint — ajuste de stock**:
   ```
   POST /api/v1/products/{product_id}/stock/adjust
   Body: StockAdjustment
   Response: ProductResponse
   ```
   Valida que el producto pertenece al negocio del usuario autenticado. Obtiene `current_user.id` para `created_by`. Llama a `ProductService.adjust_stock()`.

3. **Nuevo endpoint — historial de movimientos**:
   ```
   GET /api/v1/products/{product_id}/stock/history
   Response: list[StockMoveResponse]   # cabeceras con lines[] incluidas
   ```

### Service: `app/services/rag_service.py`

Modificar `_create_product_document()` para incluir info de stock y costo en el documento del RAG:

```python
if product.track_inventory:
    if product.stock_quantity > 0:
        doc_sections.append(f"Disponibilidad: {product.stock_quantity} unidades en stock")
    else:
        doc_sections.append("Disponibilidad: Agotado")
```

> `cost_price` **no** se incluye en el RAG — es información interna del negocio.

### Frontend: `app/templates/products/dashboard.html`

#### Vista de tabla

1. **Stat card "Low Stock"**: productos con `track_inventory=True` y `stock_quantity <= 5`. Badge naranja/rojo.

2. **Columna "Stock"** (entre "Price" y "Status"):
   - Badge verde si `stock_quantity > 10`, amarillo si `1–10`, rojo si `0`.
   - `—` si `track_inventory=False`.

3. **Stock en cards (mobile)**: badge junto al precio.

#### Modal de crear/editar producto

- Toggle "Controlar inventario" (`track_inventory`).
- Campo "Cantidad en stock" (`stock_quantity`) — visible solo si toggle activo. En creación esta cantidad genera un `StockMove INITIAL`.
- Campo "Precio de costo" (`cost_price`) — siempre visible, opcional. Muestra margen estimado junto al precio de venta cuando ambos están informados: `Margen: X%`.

#### Modal de ajuste de stock (nuevo)

Botón en la fila de la tabla (solo si `track_inventory=True`). Contiene:
- Nombre del producto y stock actual (readonly).
- Tipo de movimiento: Entrada (INCOMING) / Salida (OUTGOING) / Devolución (RETURN) / Corrección (CORRECTION).
- Campo cantidad (positivo).
- Campo "Costo unitario" — visible solo si tipo = INCOMING.
- Campo razón (texto libre, opcional).
- Botón "Registrar". Llama a `POST /api/v1/products/{id}/stock/adjust`.

#### Vista de historial de movimientos (nueva sección o página)

Accesible desde la fila del producto (ícono historial). Muestra tabla con:
- Fecha, tipo de movimiento, cantidad (con signo), stock antes/después, costo unitario (si aplica), razón, usuario.

### Migración Alembic

Crear nueva migración con:
- Tabla `stock_moves` (`id`, `business_id`, `move_type`, `reason`, `created_by`, `created_at`).
- Tabla `stock_move_lines` (`id`, `move_id` FK → `stock_moves.id`, `product_id` FK → `products.id`, `quantity`, `qty_before`, `qty_after`, `unit_cost`).
- Columna `cost_price Numeric(10,2)` en tabla `products`.

> `stock_quantity` y `track_inventory` ya existen en la BD — no requieren migración.

## Flujo

### Creación de producto con inventario (admin panel)
```
Admin crea producto → Activa toggle "Controlar inventario"
→ Ingresa cantidad inicial (ej: 50) y costo (ej: $3.00)
→ Producto se crea con track_inventory=True, stock_quantity=50, cost_price=3.00
→ Se crea StockMove tipo INITIAL con una StockMoveLine (qty_before=0, qty_after=50)
→ Sync RAG incluye disponibilidad
```

### Ajuste manual de stock (admin panel)
```
Admin abre productos → Ve tabla con columna de stock
→ Click en ícono de ajuste → Modal con stock actual
→ Selecciona INCOMING, ingresa 20 unidades, costo $3.50/ud, razón "Compra mayo"
→ API llama ProductService.adjust_stock() → Crea StockMove + StockMoveLine → Actualiza stock
→ Re-sync RAG → UI actualiza stock y badge de color
```

### Consulta de margen (admin panel)
```
Admin ve tabla de productos → Columna "Costo" muestra $3.00
→ Columna "Precio" muestra $8.00 → Margen calculado: 62.5%
→ Stat card "Valor inventario" muestra stock × cost_price
```

## Notas

- Los tipos `INCOMING` y `OUTGOING` son intencionales como categorías amplias. La diferenciación entre venta manual vs automática del asistente se resuelve con `created_by` (ver trazabilidad en el modelo). No se necesitan más tipos para lograr esa trazabilidad.
- `track_inventory=False` (default) significa que el producto no tiene control de stock — no se valida ni descuenta. Esto no afecta a negocios de servicios.
- El cambio automático de status (`OUT_OF_STOCK` ↔ `ACTIVE`) solo aplica cuando `track_inventory=True`. Un admin siempre puede cambiar el status manualmente.
- `cost_price` es nullable. Si no se informa, no se muestran métricas de margen — el sistema funciona igual.
- `unit_cost` en `StockMoveLine` permite calcular costo promedio ponderado con el tiempo (útil para futuros reportes), pero en esta fase solo se guarda sin procesamiento adicional.
- La estructura `StockMove` (cabecera) + `StockMoveLine` (detalle) sigue el patrón de Odoo simplificado. En Fase 1 cada move tiene siempre una línea; en el futuro se pueden registrar entradas de múltiples productos en un solo `StockMove` sin cambios de esquema.
- El usuario del asistente (`assistant@<slug>`) se crea en el proceso de onboarding del negocio. Su implementación se define en el spec del onboarding; en esta fase solo se reserva el campo `created_by` para recibirlo.
- **No está en alcance**: descuento automático desde pedidos conversacionales, validación de stock en `order_service.py`. Eso va en [0008](0008-inventory-conversational.md).

## Ajustes a la Implementación

-[x] Se debe manejar correctamente el tipo de movimiento `CORRECTION` pues actualmente siempre suma al inventario. Valorar si para este caso es mejor que la cantidad ingresada sea la cantidad a mano o contada en el inventario, y el sistema calcule la diferencia para registrar el movimiento con la cantidad y el signo correcto.

-[x] La vista del historial de movimientos debe pasarse a una nueva página dedicada dado que esta sección puede crecer mucho con el tiempo y no es óptimo cargarla como modal. En esta nueva página se pueden agregar filtros por fecha, tipo de movimiento, etc. para facilitar la navegación. → Especificado en [0009](0009-inventory-movements-page.md)

-[x] La vista mobile (card) debe mejorarse para mostrar la imagen del producto, nombre, precio y stock, quitando información no relevante. 
