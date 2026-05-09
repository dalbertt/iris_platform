# Inventario y Contabilidad Básica — Estado actual y pendientes

**Fecha**: 6 mayo 2026  
**Contexto**: Análisis de brechas para completar el módulo de inventario y definir el alcance mínimo de contabilidad básica para el mercado objetivo (negocios pequeños: salones de belleza, tiendas de productos).

---

## Módulo de Inventario — Estado real

### ✅ Completamente implementado

| Componente | Detalle |
|---|---|
| **Modelos** | `StockMove`, `StockMoveLine` con tipos INITIAL, INCOMING, OUTGOING, RETURN, CORRECTION |
| **Campos en Product** | `stock_quantity`, `track_inventory`, `cost_price` |
| **`adjust_stock()` en `product_service.py`** | Lógica completa: delta calculado, modo CORRECTION (conteo físico), validación de stock negativo, auto-actualización de status (OUT_OF_STOCK ↔ ACTIVE), sync a ChromaDB/RAG |
| **`StockMoveLine`** | Registra `qty_before`, `qty_after`, `unit_cost` (solo INCOMING) — auditoría completa |
| **API `POST /{product_id}/stock/adjust`** | Endpoint funcional con autenticación y validación de acceso por negocio |
| **API `GET /inventory/movements`** | Paginación, filtros por producto/tipo/fecha |
| **API `GET /inventory/summary`** | Métricas: unidades entrantes, salientes, valor de inventario, productos con stock bajo |
| **UI historial** | `inventory/movements.html` — tabla + cards mobile, filtros, paginación, breadcrumb |
| **UI modal de ajuste** | `components/stock_adjust_modal.html` — formulario completo (entrada, salida manual, devolución, corrección); campo de costo unitario solo visible en INCOMING |

---

### ❌ Pendiente — Inventario

#### 1. Descuento automático de stock al crear una orden (CRÍTICO)

**Problema**: `OrderService.create_order()` crea la orden en BD y calcula los totales, pero **no llama a `adjust_stock()`**. El stock del producto no se descuenta cuando el asistente toma un pedido conversacionalmente.

**Consecuencia**: El dueño ve el historial de movimientos y el conteo de stock, pero esos datos son incorrectos si hubo pedidos vía asistente. El sistema genera inconsistencia silenciosa.

**Qué hacer**:
- En `order_service.py`, dentro de `create_order()`, después del `db.commit()` de la orden, iterar sobre `validated_items` y para cada producto con `track_inventory=True` llamar a `product_service.adjust_stock()` con `move_type=OUTGOING`, `quantity=item['quantity']`, `created_by=None` (sistema), `reason="Pedido #ORD-XXXXXX"`.
- Si el stock es insuficiente, el comportamiento actual es que el asistente ya confirmó el pedido con el cliente. Decidir si: (a) bloquear el pedido si no hay stock suficiente — requiere que `search_products` tool retorne el stock actual para que el asistente pueda advertir, o (b) permitir stock negativo como alerta para el dueño (más simple, más flexible para negocios que reponen rápido).

**Archivos a modificar**: `app/services/order_service.py`, opcionalmente `app/services/unified_conversation_with_tools.py` (search_products tool — agregar campo `stock_quantity` en la respuesta).

---

#### 2. Notificación al negocio al crear una orden (PENDIENTE desde Fase 2.2)

**Problema**: `OrderService.create_order()` no notifica al dueño del negocio cuando el asistente completa un pedido. Mencionado en `Plan_Estrategico_2026.md` como pendiente menor desde la Fase 2.2.

**Qué hacer**: Al final de `create_order()`, llamar al servicio de notificaciones push existente con mensaje: *"Nuevo pedido #ORD-XXXXXX — [nombre cliente] — Total: $XX"*.

**Archivos a modificar**: `app/services/order_service.py`.

---

#### 3. Alerta de stock bajo al dueño

**Problema**: `get_inventory_summary()` calcula `low_stock_count` (productos con 1–5 unidades), pero ese dato no dispara ninguna notificación. El dueño solo lo ve si entra al panel.

**Qué hacer**:
- Después de `adjust_stock()` (tanto manual como automático desde pedidos), si `qty_after <= 5` y `qty_after > 0`, disparar notificación push al dueño: *"Stock bajo: [nombre producto] — quedan X unidades"*.
- Si `qty_after == 0`, notificación de agotado: *"[nombre producto] quedó sin stock"*.

**Archivos a modificar**: `app/services/product_service.py` (al final de `adjust_stock()`).

---

### Resumen de pendientes de inventario

| Tarea | Urgencia | Esfuerzo estimado | Archivos |
|---|---|---|---|
| Descuento automático en `create_order` | Alta — datos inconsistentes | Medio (~4h) | `order_service.py` |
| Notificación al negocio en `create_order` | Media | Bajo (~1h) | `order_service.py` |
| Alerta de stock bajo post-ajuste | Media | Bajo (~1h) | `product_service.py` |

---

## Módulo de Contabilidad Básica — Alcance y brechas

### Qué necesitan realmente estos negocios

> *¿Cuánto entré este mes? ¿Cuánto gasté? ¿Me quedó algo?*

No necesitan: libro mayor, asientos de diario, cuentas contables, plan de cuentas, IVA, depreciación.  
Necesitan: un flujo de caja simple — **ingresos menos gastos, por período**.

---

### Fuentes de ingresos — estado actual

#### Pedidos de productos (`Order`)
✅ **Completo para contabilidad**: `Order` tiene `total_amount`, `subtotal_currency`, `total_currency`, `exchange_rate_snapshot`, `created_at`, `status`. Con estos campos se puede calcular el ingreso real por período para cualquier negocio de productos.

#### Citas de servicios (`Appointment`)
❌ **Gap crítico**: el modelo `Appointment` tiene `service_id` pero **no guarda el precio al momento de la cita**. El precio vive en `Service.price`, que puede cambiar. Si el dueño actualiza el precio de un servicio, el historial de citas queda huérfano — no hay forma de saber cuánto cobró por una cita de hace 2 meses.

**Qué agregar**: campo `price_snapshot` (Numeric 10,2) y `currency_snapshot` (Enum Currency) en `Appointment`. Se llena automáticamente al crear la cita con el valor actual de `Service.price` y `Service.currency`.

**Archivos**: migración Alembic + `app/models/appointment.py` + `app/services/appointment_service.py` (al crear la cita, copiar el precio del servicio).

---

### Gastos — no existe nada

Para el flujo de caja, el negocio necesita poder registrar gastos: compra de insumos, renta, salarios, servicios públicos.

**Modelo mínimo necesario** — nuevo:

```python
class ExpenseCategory(enum.Enum):
    INVENTORY   = "INVENTORY"    # Compra de productos/insumos para reventa
    SUPPLIES    = "SUPPLIES"     # Insumos del servicio (no revendidos)
    RENT        = "RENT"         # Alquiler del local
    SALARY      = "SALARY"       # Salarios y pagos a empleados
    SERVICES    = "SERVICES"     # Electricidad, internet, agua
    MARKETING   = "MARKETING"    # Publicidad, redes sociales
    OTHER       = "OTHER"        # Cualquier otro gasto

class Expense(Base):
    __tablename__ = "expenses"

    id          = Column(Integer, primary_key=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    amount      = Column(Numeric(10, 2), nullable=False)
    currency    = Column(Enum(Currency), nullable=False)
    category    = Column(Enum(ExpenseCategory), nullable=False)
    description = Column(String(500), nullable=True)
    date        = Column(Date, nullable=False)           # Fecha del gasto (no necesariamente hoy)
    created_by  = Column(Integer, ForeignKey("business_users.id"), nullable=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
```

No hay proveedor, no hay factura, no hay número de referencia. Solo: *cuánto, en qué, cuándo*.

**Nota**: Las entradas de inventario (`StockMoveLine.unit_cost`) ya capturan el costo de compra de mercancía. Si el dueño registra el `unit_cost` al crear una entrada INCOMING, ese dato ya es un gasto de inventario. El módulo `Expense` es para gastos operativos que no son compra de stock (renta, electricidad, sueldos).

---

### Reporte de flujo de caja

Una sola vista en el panel admin (`/webapp/cashflow?business_id=X`) que muestre:

```
Período: [Mayo 2026 ▼]

INGRESOS
  Pedidos completados:     $450.00
  Citas completadas:       $320.00
  ─────────────────────────────────
  Total ingresos:          $770.00

GASTOS
  Inventario (compras):    $180.00   ← de StockMoveLine.unit_cost (INCOMING)
  Insumos:                  $45.00   ← de Expense.category = SUPPLIES
  Renta:                   $100.00   ← de Expense.category = RENT
  ─────────────────────────────────
  Total gastos:            $325.00

RESULTADO
  Neto del período:        $445.00
```

**Fuente de datos**:
- Ingresos de pedidos: `SUM(Order.total_amount) WHERE status IN (COMPLETED, CONFIRMED) AND DATE_TRUNC('month', created_at) = período`
- Ingresos de citas: `SUM(Appointment.price_snapshot) WHERE status = COMPLETED AND DATE_TRUNC('month', appointment_datetime) = período`
- Gastos de inventario: `SUM(StockMoveLine.unit_cost * ABS(quantity)) WHERE StockMove.move_type = INCOMING AND período`
- Gastos operativos: `SUM(Expense.amount) WHERE business_id AND DATE_TRUNC('month', date) = período`

El reporte es **solo lectura** — no hay asientos, no hay doble entrada, no hay correcciones contables.

---

## Plan de implementación

### Fase A — Completar inventario (prioridad inmediata)
1. Descuento automático de stock en `create_order` + notificación al negocio
2. Alerta de stock bajo post-ajuste

### Fase B — Base para contabilidad (antes de RosmeLash)
3. Campo `price_snapshot` + `currency_snapshot` en `Appointment` + migración
4. Modelo `Expense` + migración Alembic
5. CRUD de gastos en panel admin (listado + formulario simple)

### Fase C — Reporte
6. Vista de flujo de caja por período (`/webapp/cashflow`)
7. Exportación básica (CSV o impresión)

**Esfuerzo total estimado**: 5–8 días de desarrollo. No requiere nueva infraestructura — todo usa los modelos, servicios y patrones existentes.

---

## Lo que explícitamente NO entra en alcance

- Libro mayor de doble entrada
- Plan de cuentas contables
- Gestión de impuestos (IVA, retenciones)
- Facturación electrónica
- Depreciación de activos
- Gestión de proveedores con historial de compras
- Cuentas por cobrar / cuentas por pagar

Si un cliente necesita esto, está buscando un ERP, no Iris.
