# Próxima sesión de trabajo

## Specs listos para implementar

| Prioridad | Spec | Descripción | Esfuerzo estimado |
|-----------|------|-------------|-------------------|
| 1 | [0008](docs/specs/0008-inventory-conversational.md) | Integración de inventario al pipeline conversacional | ~2 días |

## Operaciones pendientes

- [ ] Configurar deploy automático nocturno con cron → [guía paso a paso](docs/deployment/2026-04-12-automated-deploy-cron.md)
- [ ] Analizar el System Prompt tomado de logs para diagnosticar → [ubicacion del log](Ejemplo_SystemPrompt_tomado_de_logs.md) logs de producción

## Pendiente de deploy a producción

Cambios implementados localmente que aún no están en el servidor:

- [0012] Catalog UX: FAB pulse animation + burbuja bienvenida + notificaciones post-booking (`catalog.js`, `catalog.html`, `styles.css`, `chat.js`)
- [0013] SSE streaming feedback para pipeline conversacional (`webapp_chat.py`, `chat.js`)
- Actualización de configuración de Nginx para SSE (`nginx.conf`)
- Tener pendiente posible configuración en Cloudflare para permitir SSE (si es que no funciona con la configuración actual)

```bash
# Desde el VPS
make deploy
```

---

*Actualizar esta lista al final de cada sesión: tachar lo completado, agregar lo nuevo.*
