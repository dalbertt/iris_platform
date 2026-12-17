# 0011 — Reporte de Flujo de Caja

**Estado:** Completado — 09 de mayo de 2026

## Contexto

Con la base contable del spec 0010 completada (gastos con categorías dinámicas, `price_snapshot` en `Appointment`), el siguiente paso es la vista de flujo de caja por período: cuánto entró, cuánto salió, qué queda.

El reporte es de **solo lectura**. No hay asientos, no hay doble entrada.

### Decisión de diseño: fuente de ingresos por ventas de productos

Los ingresos de productos **no** se toman de la tabla `Order`. Razones:

1. **El negocio piloto (caso real actual)** registra ventas como movimientos OUTGOING manuales — no usa el asistente para crear órdenes. Su tabla `orders` estará vacía.
2. **Coherencia futura**: cuando el asistente cree órdenes, ese flujo también deberá crear un movimiento OUTGOING en inventario. Si se tomara el ingreso de `orders`, habría que excluirlo cuando hay movimiento asociado — complejidad innecesaria.
3. **Simetría del modelo**: `StockMoveLine` ya tiene `unit_cost` (para INCOMING — costo de compra). Se añade `unit_price` (para OUTGOING — precio de venta). El modelo queda simétrico y autosuficiente.

**Fuentes de datos del reporte:**

| Línea | Fuente |
|---|---|
| Ventas de productos | `SUM(ABS(quantity) * unit_price)` en `stock_move_lines` con `move_type = OUTGOING` y `unit_price IS NOT NULL` |
| Servicios completados | `SUM(price_snapshot)` en `appointments` con `status = COMPLETED` |
| Compras de inventario | `SUM(quantity * unit_cost)` en `stock_move_lines` con `move_type = INCOMING` y `unit_cost IS NOT NULL` |
| Gastos operativos | `SUM(amount)` en `expenses` agrupado por `expense_categories.name` |

Las monedas (USD/CUP) se reportan **por separado** — no se mezclan con tipo de cambio.

---

## Cambios requeridos

### 1. Modelo — `StockMoveLine.unit_price`

Agregar campo nullable a `stock_move_lines`:

```python
# app/models/product.py — en StockMoveLine
unit_price = Column(Numeric(10, 2), nullable=True)  # precio de venta unitario (solo OUTGOING que representen ventas)
```

Solo se llena en movimientos `OUTGOING`. Los tipos `RETURN`, `CORRECTION`, `INITIAL` lo dejan en `NULL` y no se incluyen en el cálculo de ingresos.

### 2. Migración Alembic

```python
# alembic/versions/XXXX_add_unit_price_to_stock_move_lines.py
def upgrade():
    op.add_column('stock_move_lines', sa.Column('unit_price', sa.Numeric(10, 2), nullable=True))

def downgrade():
    op.drop_column('stock_move_lines', 'unit_price')
```

### 3. Servicio — `adjust_stock()` en `product_service.py`

Aceptar parámetro opcional `unit_price: Optional[Decimal] = None` y pasarlo a `StockMoveLine`. Solo válido cuando `move_type = OUTGOING`:

```python
def adjust_stock(
    db, business_id, product_id, move_type, quantity,
    created_by=None, reason=None, unit_cost=None, unit_price=None
):
    # ... lógica existente ...
    line = StockMoveLine(
        move_id=move.id,
        product_id=product_id,
        quantity=delta,
        qty_before=qty_before,
        qty_after=qty_after,
        unit_cost=unit_cost if move_type == MoveType.INCOMING else None,
        unit_price=unit_price if move_type == MoveType.OUTGOING else None,
    )
```

### 4. Schema — `StockMoveLineResponse`

Agregar `unit_price: Optional[Decimal]` al schema de salida (si existe; si no, en el serialization del endpoint de movimientos que ya funciona).

### 5. Modal de ajuste de stock — `stock_adjust_modal.html`

Agregar campo "Precio de venta unitario" visible **solo cuando `move_type = OUTGOING`**, con la misma lógica condicional que ya existe para `unit_cost` en INCOMING:

```html
<!-- Solo visible cuando tipo = OUTGOING -->
<div class="form-group" id="unit-price-group" style="display:none;">
    <label for="unit-price" class="form-label">Precio de venta unitario</label>
    <div class="input-with-suffix">
        <input type="number" id="unit-price" class="form-input" min="0.01" step="0.01" placeholder="0.00">
        <span class="input-suffix">USD</span>
    </div>
    <p class="form-hint">Opcional. Si lo indicas, esta salida se incluye como ingreso en el flujo de caja.</p>
</div>
```

El campo es opcional — si no se llena, la salida se registra igualmente pero no cuenta como ingreso en el reporte.

### 6. API — `/api/v1/cashflow`

Nuevo endpoint de solo lectura:

```
GET /api/v1/cashflow?business_id=X&year=2026&month=5
```

**Parámetros**: `business_id` (obligatorio, vía `BusinessAccessDep.admin_access()`), `year` (int), `month` (int, 1–12).

**Lógica en `cashflow_service.get_cashflow(db, business_id, year, month)`**:

```python
from datetime import date
import calendar

def get_cashflow(db, business_id, year, month):
    date_from = date(year, month, 1)
    date_to   = date(year, month, calendar.monthrange(year, month)[1])

    # Ingresos por ventas de productos (OUTGOING con unit_price)
    product_income = (
        db.query(
            StockMoveLine.unit_price.label('currency'),  # necesita join con move para currency
            func.sum(func.abs(StockMoveLine.quantity) * StockMoveLine.unit_price)
        )
        .join(StockMove, StockMoveLine.move_id == StockMove.id)
        .filter(
            StockMove.business_id == business_id,
            StockMove.move_type == MoveType.OUTGOING,
            StockMoveLine.unit_price.isnot(None),
            func.date(StockMove.created_at).between(date_from, date_to),
        )
        .scalar() or Decimal('0')
    )
    # Nota: StockMove no tiene currency actualmente — ver sección Notas.

    # Ingresos por citas completadas
    service_income_usd = (
        db.query(func.sum(Appointment.price_snapshot))
        .join(Service, Appointment.service_id == Service.id)
        .filter(
            Appointment.business_id == business_id,
            Appointment.status == AppointmentStatus.COMPLETED,
            Appointment.currency_snapshot == 'USD',
            func.date(Appointment.appointment_datetime).between(date_from, date_to),
        )
        .scalar() or Decimal('0')
    )
    # Repetir para CUP

    # Costo de compras de inventario (INCOMING con unit_cost)
    inventory_cost = (
        db.query(func.sum(StockMoveLine.quantity * StockMoveLine.unit_cost))
        .join(StockMove)
        .filter(
            StockMove.business_id == business_id,
            StockMove.move_type == MoveType.INCOMING,
            StockMoveLine.unit_cost.isnot(None),
            func.date(StockMove.created_at).between(date_from, date_to),
        )
        .scalar() or Decimal('0')
    )

    # Gastos operativos agrupados por categoría
    expense_rows = (
        db.query(
            ExpenseCategory.name,
            Expense.currency,
            func.sum(Expense.amount),
        )
        .outerjoin(ExpenseCategory, Expense.category_id == ExpenseCategory.id)
        .filter(
            Expense.business_id == business_id,
            Expense.date.between(date_from, date_to),
        )
        .group_by(ExpenseCategory.name, Expense.currency)
        .all()
    )

    return { ... }  # ver schema de respuesta abajo
```

**Schema de respuesta** (`app/schemas/cashflow.py`):

```python
class CashflowCategoryRow(BaseModel):
    name: str           # nombre de la categoría o "Sin categoría"
    amount_usd: Decimal
    amount_cup: Decimal

class CashflowResponse(BaseModel):
    year: int
    month: int
    # Ingresos
    product_income_usd: Decimal
    product_income_cup: Decimal
    service_income_usd: Decimal
    service_income_cup: Decimal
    total_income_usd: Decimal
    total_income_cup: Decimal
    # Gastos
    inventory_cost_usd: Decimal     # compras INCOMING
    inventory_cost_cup: Decimal
    expense_categories: list[CashflowCategoryRow]
    total_expenses_usd: Decimal
    total_expenses_cup: Decimal
    # Resultado
    net_usd: Decimal
    net_cup: Decimal
```

Registrar en `main.py`:
```python
app.include_router(cashflow.router, prefix="/api/v1")
```

### 7. Ruta webapp — `/webapp/cashflow`

En `app/api/endpoints/webapp.py`, agregar:

```python
@router.get("/webapp/cashflow")
def cashflow_page(request: Request, auth_data=Depends(BusinessAccessDep.admin_access_with_redirect()), db=Depends(get_database)):
    user, business_id = auth_data
    business = db.query(Business).filter(Business.id == business_id).first()
    return templates.TemplateResponse("cashflow/index.html", {
        "request": request, "business": business,
        "business_id": business_id, "user": user,
    })
```

### 8. Template — `cashflow/index.html`

Vista de solo lectura con:

- Selector de período (mes/año) — cambia la URL y recarga datos
- Tres secciones con sus totales: **INGRESOS** / **GASTOS** / **RESULTADO**
- USD y CUP en columnas separadas (o filas con badge de moneda si son montos pequeños)
- Desglose de gastos por categoría (lista dinámica desde la respuesta)
- Estado vacío si no hay datos para el período
- Botón de imprimir (futuro: export CSV)
- Breadcrumb: Inicio / Flujo de Caja

Patrones UI: igual que `expenses/list.html` — filtro en URL, `showAlert()`, `lucide.createIcons()`.

### 9. Sidebar — `base.html`

Agregar nav item "Flujo de Caja" con ícono `trending-up`, después de "Gastos":

```html
<a href="/webapp/cashflow?business_id={{ business.id }}"
   class="sidebar-nav-item {% if 'cashflow' in request.url.path %}active{% endif %}">
    <i data-lucide="trending-up"></i>
    <span>Flujo de Caja</span>
</a>
```

---

## Notas

### Moneda en movimientos OUTGOING

`StockMove` no tiene campo `currency`. `StockMoveLine.unit_price` tampoco. Opciones:

**A (recomendada para esta fase):** Asumir que todas las ventas de productos son en una moneda por defecto del negocio (`Business.default_currency` — campo que quizás no existe aún), o directamente en USD como simplificación documentada.

**B (más correcto, más trabajo):** Añadir `currency` a `StockMove` (o a `StockMoveLine`). Requiere migración adicional y cambio en el modal de ajuste.

Para la Fase C implementar opción A (asumir USD para ventas de productos). Documentar la limitación en la UI. Opción B entra en una iteración futura.

### Períodos sin datos

Si no hay citas, órdenes, movimientos ni gastos en el período seleccionado, el reporte muestra todos los campos en $0.00 — nunca un error. El endpoint siempre retorna 200.

### Gastos sin categoría

`Expense.category_id` es nullable. En el agrupamiento, estos aparecen como `"Sin categoría"` usando `COALESCE` o `outerjoin`.

### Archivos a crear/modificar

| Archivo | Acción |
|---|---|
| `alembic/versions/XXXX_add_unit_price_to_stock_move_lines.py` | Crear |
| `app/models/product.py` | Modificar — añadir `unit_price` a `StockMoveLine` |
| `app/services/product_service.py` | Modificar — aceptar `unit_price` en `adjust_stock()` |
| `app/schemas/cashflow.py` | Crear |
| `app/services/cashflow_service.py` | Crear |
| `app/api/endpoints/cashflow.py` | Crear |
| `app/api/endpoints/webapp.py` | Modificar — añadir ruta `/webapp/cashflow` |
| `app/main.py` | Modificar — registrar router |
| `app/templates/cashflow/index.html` | Crear |
| `app/templates/expenses/components/stock_adjust_modal.html` | Modificar — añadir campo `unit_price` para OUTGOING |
| `app/templates/base.html` | Modificar — añadir nav item |
