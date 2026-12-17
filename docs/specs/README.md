# Feature Specifications

Technical specs for features to be implemented. Each spec describes the what, why, and how at a level sufficient for implementation.

## Naming Convention

```
NNNN-feature-name.md
```

- `NNNN`: Sequential number (0001, 0002, ...)
- `feature-name`: Kebab-case, concise English name
- Content language: Spanish (matching team and market context)

## Document Structure

Each spec follows this template:

```
# NNNN — Feature Title
## Contexto
## Cambios requeridos
### Backend (Model / Schema / Service / API)
### Frontend (Template / JS)
## Flujo
## Notas
```

Specs should be concise and implementation-oriented. No boilerplate, no edge cases that won't happen in practice.

## Lifecycle

- **Pendiente** — spec escrito, no implementado
- **En progreso** — implementación en curso
- **Completado** — implementado y desplegado; agregar `**Estado:** Completado — DD de mes de YYYY` al inicio del spec

## Index

| Spec | Feature | Estado |
|------|---------|--------|
| [0001](0001-post-booking-message.md) | Mensaje post-agendamiento configurable | Completado |
| [0002](0002-notification-permission-modal.md) | Modal personalizado de permisos de notificación | Completado |
| [0003](0003-og-meta-tags.md) | OG meta tags para preview en WhatsApp | Subsumido en 0006 |
| [0004](0004-platform-admin-dashboard.md) | Dashboard de Platform Admin | Completado |
| [0005](0005-notification-badge-icon.md) | Ícono monocromo para notificaciones Android | Completado |
| [0006](0006-simplified-business-assets.md) | Simplificación de assets + auto-generación + OG tags | Completado |
| [0007](0007-inventory-management.md) | Gestión de inventario: panel admin (Fase 1) | Completado |
| [0008](0008-inventory-conversational.md) | Gestión de inventario: pipeline conversacional (Fase 2) | Pendiente |
| [0009](0009-inventory-movements-page.md) | Módulo Inventario: página de movimientos con filtros URL | Completado |
| [0010](0010-accounting-foundation.md) | Base contable: price_snapshot en Appointment + Expense con categorías dinámicas | Completado |
| [0011](0011-cashflow-report.md) | Reporte de flujo de caja por período (ingresos + gastos + resultado) | Completado |
| [0012](0012-catalog-ux-chat-discovery.md) | Catálogo UX: FAB animation + burbuja de bienvenida + notificaciones post-booking | Completado |
| [0013](0013-sse-streaming-chat.md) | SSE streaming feedback para pipeline conversacional | Completado |
| [0014](0014-intent-driven-prompt-routing.md) | Prompt routing por intención en unified_conversation_with_tools | Completado |
