# 0008 — Gestión de inventario: pipeline conversacional (Fase 2)

## Contexto

Continuación de [0007 — Gestión de inventario: panel admin](0007-inventory-management.md). Una vez que el admin puede gestionar stock desde el panel, esta fase integra el inventario en el pipeline conversacional: el asistente valida stock antes de crear un pedido y descuenta automáticamente las unidades al confirmar la venta.

**Prerequisito**: 0007 implementado y desplegado.

## Pendiente de diseño

Este spec se redactará cuando 0007 esté completado. Puntos a cubrir:

- Validación de stock en `order_service._validate_and_calculate_items()` para productos con `track_inventory=True`.
- Descuento automático al confirmar pedido: `ProductService.adjust_stock()` con tipo `OUTGOING` y `created_by = assistant_user_id`.
- Respuesta del asistente cuando el stock es insuficiente para la cantidad solicitada.
- RAG: el documento del producto ya incluye disponibilidad real (implementado en 0007) — no requiere cambios adicionales.
- Considerar el usuario del asistente por negocio (definido en 0007, sección de trazabilidad).

## Notas

- Los tipos `INCOMING`/`OUTGOING` y el campo `created_by` en `StockMove` ya están diseñados para soportar esta fase sin cambios de esquema.
- `validate_stock_for_order()` y `deduct_stock_for_order()` se implementan aquí, no en 0007.
