# 0009 — Módulo Inventario: página de movimientos

**Estado:** Completado — 4 de mayo de 2026

## Contexto

Implementado el sistema de movimientos de stock en [0007](0007-inventory-management.md), el historial de movimientos se expone como modal cargado desde el product dashboard. A medida que el volumen de movimientos crece, esa vista no escala. Este spec convierte el historial en una **página dedicada** dentro de un nuevo módulo **Inventario** a nivel de menú (paralelo a Productos, Servicios, Empleados).

La página soporta filtros vía URL params para que se pueda navegar a ella con contexto preestablecido (ej. desde un producto: `/webapp/inventory/movements?product_id=12`). Todos los filtros son URL-driven — shareables, bookmarkables, y compatibles con back/forward del browser.

## Cambios requeridos

### Service: `app/services/inventory_service.py` (nuevo)

Nuevo service específico del módulo Inventario. En el futuro puede crecer con lógica de proveedores, órdenes de compra, etc.

```python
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
    """Retorna (lista de movimientos, total) para un negocio con filtros opcionales."""
    query = (
        db.query(StockMove)
        .filter(StockMove.business_id == business_id)
        .options(joinedload(StockMove.lines), joinedload(StockMove.creator))
    )
    if product_id:
        query = query.join(StockMove.lines).filter(StockMoveLine.product_id == product_id)
    if move_type:
        query = query.filter(StockMove.move_type == move_type)
    if date_from:
        query = query.filter(StockMove.created_at >= date_from)
    if date_to:
        query = query.filter(StockMove.created_at < date_to + timedelta(days=1))

    total = query.count()
    moves = (
        query.order_by(StockMove.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return moves, total


def get_inventory_summary(
    db: Session,
    business_id: int,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> dict:
    """
    Métricas resumen para el mini-dashboard de la página.
    - incoming_units: suma de qty positivas en el período (INCOMING + INITIAL + RETURN)
    - outgoing_units: suma de qty negativas en el período (OUTGOING), como valor absoluto
    - inventory_value: Σ (stock_quantity × cost_price) para productos con ambos valores
    - low_stock_count: productos con track_inventory=True y stock_quantity entre 1 y 5
    """
```

> `inventory_value` y `low_stock_count` no dependen del rango de fechas — reflejan el estado actual del inventario. Los filtros de fecha aplican solo a `incoming_units` y `outgoing_units`.

### Schema: `app/schemas/product.py`

Agregar a los schemas existentes:

```python
class MovementsPageResponse(BaseModel):
    items: list[StockMoveResponse]
    total: int
    page: int
    per_page: int
    pages: int  # ceil(total / per_page)

    class Config:
        from_attributes = True


class InventorySummary(BaseModel):
    incoming_units: int
    outgoing_units: int
    inventory_value: Optional[Decimal]  # null si ningún producto tiene cost_price
    low_stock_count: int
```

### API: `app/api/endpoints/inventory.py` (nuevo)

Router bajo `/api/v1/inventory`. Registrar en `app/main.py`.

```
GET /api/v1/inventory/movements
  Query params:
    product_id  int (opcional)
    move_type   str (opcional) — INCOMING | OUTGOING | RETURN | CORRECTION | INITIAL
    date_from   date ISO (opcional)
    date_to     date ISO (opcional)
    page        int = 1
    per_page    int = 50 (máximo 100)
  Response: MovementsPageResponse

GET /api/v1/inventory/summary
  Query params:
    date_from   date ISO (opcional)
    date_to     date ISO (opcional)
  Response: InventorySummary
```

Ambos endpoints requieren autenticación de admin del negocio. Seguir el mismo patrón de dependencias que `product_management.py` (`get_current_business_user`, validación de `business_id`).

### Webapp route: `app/api/endpoints/webapp.py`

Nueva ruta HTML:

```python
@router.get("/webapp/inventory/movements", response_class=HTMLResponse)
async def get_inventory_movements(
    request: Request,
    product_id: Optional[int] = None,
    auth_data: tuple[BusinessUser, int] = Depends(BusinessAccessDep.admin_access_with_redirect()),
    db: Session = Depends(get_database),
):
```

Pasar al template:
- `initial_product_id`: el `product_id` de la query string (puede ser `None`)
- `initial_product_name`: nombre del producto si `product_id` es válido (buscarlo en BD antes de renderizar, para el breadcrumb y label del filtro preseleccionado)

### Frontend: `app/templates/inventory/movements.html`

Nueva página que extiende `base.html`.

#### Mini-dashboard (stat cards)

4 stat cards en la parte superior, mismo estilo visual que otras secciones del panel:

| Card | Valor | Color |
|------|-------|-------|
| Entradas | Total unidades entradas en el período | Verde |
| Salidas | Total unidades salidas en el período | Rojo |
| Valor inventario | `Σ stock × cost_price` de productos activos | Azul |
| Stock bajo | Productos con `stock_quantity` entre 1 y 5 | Naranja |

Cargadas vía `GET /api/v1/inventory/summary?date_from=...&date_to=...`. Se actualizan al cambiar los filtros de fecha.

#### Barra de filtros

Todos los filtros se sincronizan bidireccionalmente con la URL usando `history.pushState`:

| Filtro | Tipo de control | URL param |
|--------|----------------|-----------|
| Producto | `<select>` poblado vía `GET /api/v1/products/business/{id}` (solo `track_inventory=True`) | `product_id` |
| Tipo de movimiento | `<select>` estático | `move_type` |
| Fecha desde | `<input type="date">` | `date_from` |
| Fecha hasta | `<input type="date">` | `date_to` |

Botón "Limpiar filtros" elimina todos los params y navega a la URL base.

Inicialización: el JS lee `URLSearchParams` al cargar la página y pre-selecciona los filtros correspondientes. Cuando `initial_product_id` viene del template Jinja2, el select de producto muestra el nombre correcto.

#### Breadcrumb contextual

- Sin filtro de producto: `Inventario > Movimientos`
- Con filtro de producto activo: `Inventario > Movimientos > [Nombre del producto]`

#### Tabla de movimientos (desktop)

Columnas: Fecha, Producto, Tipo, Cantidad, Stock antes → después, Costo unitario, Razón, Usuario.

- **Tipo**: badge de color
  - `INCOMING` → verde ("Entrada")
  - `OUTGOING` → rojo ("Salida")
  - `RETURN` → azul ("Devolución")
  - `INITIAL` → gris ("Carga inicial")
  - `CORRECTION` → amarillo ("Corrección")
- **Cantidad**: `+N` en verde para entradas (qty > 0), `-N` en rojo para salidas (qty < 0)
- **Stock antes → después**: `42 → 62`
- **Costo unitario**: valor o `—` si no aplica
- **Usuario**: nombre del creador, o `Sistema` si `created_by` es null

#### Cards (mobile)

Cada card muestra: nombre del producto (con imagen miniatura si existe), tipo (badge), cantidad con color, fecha, razón. Diseño mobile-first, CSS con `@media (min-width: 768px)` para la vista tabla.

#### Paginación

Controles al pie: `Anterior | Página X de Y | Siguiente`. Cada cambio actualiza el URL param `page=X` vía `pushState` y hace nuevo fetch.

### Frontend: `app/templates/base.html`

Agregar ítem "Inventario" en el sidebar, entre "Productos" y "Citas":

```html
<a href="/webapp/inventory/movements?business_id={{ business.id }}"
   class="nav-item {% if 'inventory' in request.url.path %}active{% endif %}">
  <i data-lucide="package-check"></i>
  <span>Inventario</span>
</a>
```

El ítem solo se muestra si `business.business_type` es `PRODUCTS` o `MIXED`. Si el negocio es solo de servicios, el ítem se oculta (verificar los valores exactos del enum `BusinessType` en el modelo).

### Frontend: `app/templates/products/dashboard.html`

Reemplazar el handler del ícono de historial en cada fila de producto para navegar a la nueva página en lugar de abrir un modal:

```javascript
// Antes: abría modal con historial limitado a 50 registros
// Después:
function viewStockHistory(productId) {
    window.location.href = `/webapp/inventory/movements?business_id=${businessId}&product_id=${productId}`;
}
```

## Flujo

### Acceso desde el menú lateral
```
Admin hace click en "Inventario" en el menú
→ /webapp/inventory/movements?business_id=1
→ Página carga sin filtros activos
→ Tabla muestra todos los movimientos del negocio (paginados)
→ Stat cards muestran resumen general (sin restricción de fechas)
```

### Acceso desde un producto
```
Admin está en /webapp/products → ve columna Stock
→ Click en ícono historial de la fila del producto "Rizos 2-in-1" (id=42)
→ Navega a /webapp/inventory/movements?business_id=1&product_id=42
→ Breadcrumb: Inventario > Movimientos > Rizos 2-in-1
→ Select "Producto" pre-seleccionado con "Rizos 2-in-1"
→ Tabla muestra solo movimientos de ese producto
```

### Filtrado y compartir vista
```
Admin selecciona Tipo=INCOMING y Fecha desde=2026-05-01
→ URL cambia a ...&move_type=INCOMING&date_from=2026-05-01 (pushState)
→ JS hace fetch a /api/v1/inventory/movements con esos params
→ Tabla y stat cards de entradas/salidas se actualizan
→ Admin copia URL y la comparte — el destinatario ve la misma vista filtrada
```

## Notas

- `per_page` por defecto 50, máximo 100. La paginación maneja volúmenes mayores sin cargar todo en memoria.
- Los filtros de fecha afectan `incoming_units` y `outgoing_units` del summary. `inventory_value` y `low_stock_count` siempre reflejan el estado actual del inventario (no tienen sentido acumulados en un período).
- El endpoint existente `GET /api/v1/products/{product_id}/stock/history` (limit=50) se mantiene sin cambios — puede reutilizarse en otros contextos (ej. widget de historial rápido en el modal de ajuste de stock del product dashboard).
- El filtro de producto en la barra solo muestra productos con `track_inventory=True` — no tiene sentido mostrar productos sin control de stock en una vista de movimientos.
- La visibilidad del ítem "Inventario" en el menú depende de `business.business_type`. Verificar el enum `BusinessType` en `app/models/business.py` para los valores exactos de `PRODUCTS` y `MIXED`.
- El ícono `package-check` de Lucide es coherente con el uso en el resto de la UI (`package` ya se usa para Productos, `package-check` distingue el módulo de inventario operativo).
- No se requiere migración de base de datos — todos los modelos necesarios (`StockMove`, `StockMoveLine`) se crean en 0007.
