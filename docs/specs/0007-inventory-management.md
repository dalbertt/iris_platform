# 0007 — Gestión de inventario (stock tracking)

## Contexto

RosmeLash (cliente existente, $35/mes por Manychat) necesita un sistema simple de gestión de inventario para su marca de productos de belleza. La plataforma ya tiene los campos `stock_quantity` y `track_inventory` en el modelo `Product`, pero están deshabilitados en los schemas de la API y no hay UI ni lógica de negocio para gestionarlos.

El pipeline conversacional de productos ya está funcional (intenciones, tools, creación de pedidos, zonas de entrega), pero no valida ni descuenta stock al crear pedidos.

**Objetivo**: Habilitar gestión de inventario con stock tracking, ajuste manual de cantidades, descuento automático al crear pedidos, y una vista dedicada en el admin panel.

**Referencia**: [Propuesta RosmeLash](../executive/2026-04-19-propuesta-rosmelash.md) — Fase 1.

## Cambios requeridos

### Schema: `app/schemas/product.py`

Descomentar los campos de inventario en las 3 clases:

**`ProductBase`**:
```python
track_inventory: bool = False
stock_quantity: int = 0
```

**`ProductUpdate`**:
```python
track_inventory: Optional[bool] = None
stock_quantity: Optional[int] = None
```

`ProductResponse` hereda de `ProductBase`, por lo que los campos se exponen automáticamente.

Agregar nuevo schema para ajustes de stock:

```python
class StockAdjustmentType(str, Enum):
    RESTOCK = "RESTOCK"           # Reposición de inventario
    MANUAL_SALE = "MANUAL_SALE"   # Venta fuera de plataforma
    CORRECTION = "CORRECTION"     # Corrección de conteo
    RETURN = "RETURN"             # Devolución de producto

class StockAdjustment(BaseModel):
    quantity: int = Field(..., description="Cantidad a ajustar (positivo suma, negativo resta)")
    adjustment_type: StockAdjustmentType
    reason: Optional[str] = None
```

### Service: `app/services/product_service.py` (nuevo)

Crear service layer para productos. Actualmente la lógica vive directamente en el endpoint (`app/api/endpoints/product_management.py`), lo cual viola el patrón de la plataforma.

El service debe contener:

1. **CRUD existente migrado** desde `product_management.py`:
   - `create_product(db, product_in)` → crea + sync RAG
   - `update_product(db, product_id, product_in)` → actualiza + sync RAG
   - `delete_product(db, product_id)` → elimina + remove RAG
   - `get_product(db, product_id)`
   - `list_products(db, business_id)`

2. **Nuevos métodos de inventario**:
   - `adjust_stock(db, product_id, adjustment: StockAdjustment)` → ajusta `stock_quantity`, actualiza `status` a `OUT_OF_STOCK` si llega a 0 (y `track_inventory=True`), sync RAG
   - `deduct_stock_for_order(db, order_items)` → descuenta stock de cada producto del pedido. Solo actúa sobre productos con `track_inventory=True`
   - `validate_stock_for_order(db, order_items)` → verifica que hay stock suficiente antes de crear el pedido. Retorna lista de productos sin stock si falla

Lógica clave de `adjust_stock`:
```python
product.stock_quantity += adjustment.quantity
if product.stock_quantity < 0:
    raise ValueError("Stock no puede ser negativo")
if product.track_inventory and product.stock_quantity == 0:
    product.status = ProductStatus.OUT_OF_STOCK
elif product.status == ProductStatus.OUT_OF_STOCK and product.stock_quantity > 0:
    product.status = ProductStatus.ACTIVE
```

### API: `app/api/endpoints/product_management.py`

1. **Refactorizar endpoints existentes** para usar `ProductService` en vez de lógica inline.

2. **Nuevo endpoint de ajuste de stock**:

```
POST /api/v1/products/{product_id}/stock/adjust
Body: StockAdjustment
Response: ProductResponse
```

Valida que el producto existe y pertenece al negocio del usuario autenticado. Llama a `ProductService.adjust_stock()`.

3. **Incluir `stock_quantity` y `track_inventory`** en el `create_product` existente. Actualmente estos campos no se pasan al modelo aunque estén en el schema — agregar al constructor de `Product()`:

```python
product = Product(
    ...campos existentes...,
    stock_quantity=product_in.stock_quantity,
    track_inventory=product_in.track_inventory,
)
```

### Service: `app/services/order_service.py`

Modificar `_validate_and_calculate_items()` para incluir validación de stock:

```python
# Después de validar que el producto está activo:
if product.track_inventory:
    if product.stock_quantity < quantity:
        raise ValueError(
            f"Stock insuficiente para '{product.name}': "
            f"disponible {product.stock_quantity}, solicitado {quantity}"
        )
```

Modificar `create_order()` para descontar stock después de crear el pedido:

```python
# Después de db.commit() del pedido:
ProductService.deduct_stock_for_order(db, validated_items)
```

### Service: `app/services/rag_service.py`

Modificar `_create_product_document()` para incluir info de stock en el documento del RAG:

```python
if product.track_inventory:
    if product.stock_quantity > 0:
        doc_sections.append(f"Disponibilidad: {product.stock_quantity} unidades en stock")
    else:
        doc_sections.append("Disponibilidad: Agotado")
```

Esto permite que el asistente responda "¿tienen disponible X?" con información real de inventario.

### Frontend: `app/templates/products/dashboard.html`

#### Cambios en la vista de productos existente

1. **Stat card nueva**: Agregar card "Low Stock" (productos con `track_inventory=True` y `stock_quantity <= 5`). Color de alerta (naranja/rojo).

2. **Columna de stock en la tabla**: Agregar columna "Stock" entre "Price" y "Status". Mostrar:
   - Número con badge de color (verde > 10, amarillo 1-10, rojo 0)
   - "—" si `track_inventory=False`

3. **Stock en cards (mobile)**: Mostrar stock como badge junto al precio.

4. **Toggle de inventario en el modal de crear/editar**:
   - Toggle switch "Controlar inventario"
   - Campo numérico "Cantidad en stock" (visible solo si toggle está activo)
   - Enviar `track_inventory` y `stock_quantity` en el payload del formulario

5. **Botón de ajuste rápido de stock**: Icono en la columna de acciones (solo visible si `track_inventory=True`). Abre modal de ajuste:
   - Nombre del producto (readonly)
   - Stock actual (readonly)
   - Campo cantidad (+/-)
   - Select tipo de ajuste (Reposición, Venta externa, Corrección, Devolución)
   - Campo razón (opcional, texto libre)
   - Botón "Ajustar"
   - Llama a `POST /api/v1/products/{id}/stock/adjust`

## Flujo

### Ajuste manual de stock (admin panel)
```
Admin abre productos → Ve tabla con columna de stock
→ Click en ícono de ajuste → Modal con cantidad actual
→ Ingresa +20 (reposición) o -3 (venta externa)
→ Selecciona tipo y razón → Confirma
→ API actualiza stock → Re-sync RAG → UI actualiza
```

### Descuento automático al crear pedido (conversacional)
```
Cliente pide producto vía chat → LLM llama create_order tool
→ OrderService valida stock suficiente → Crea pedido
→ ProductService descuenta stock → Re-sync RAG
→ Si stock llega a 0 → status cambia a OUT_OF_STOCK
→ Siguiente consulta del asistente refleja disponibilidad real
```

### Creación de producto con inventario (admin panel)
```
Admin crea producto → Activa toggle "Controlar inventario"
→ Ingresa cantidad inicial (ej: 50)
→ Producto se crea con track_inventory=True, stock_quantity=50
→ Sync RAG incluye disponibilidad
```

## Notas

- No se implementa historial de movimientos de stock (tabla de auditoría). Si se necesita en el futuro, se crea un modelo `StockMovement` con FK a `Product`, pero por ahora el ajuste es directo sobre `stock_quantity`.
- `track_inventory=False` (default) significa que el producto no tiene control de stock — no se valida ni descuenta en pedidos. Esto permite que negocios de servicios (sin productos físicos) no se vean afectados.
- El cambio automático de status (`OUT_OF_STOCK` ↔ `ACTIVE`) solo aplica cuando `track_inventory=True`. Un admin siempre puede cambiar el status manualmente.
- La migración Alembic no es necesaria — los campos `stock_quantity` y `track_inventory` ya existen en el modelo y en la BD.
