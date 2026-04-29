# Próxima sesión de trabajo

## Specs listos para implementar

| Prioridad | Spec | Descripción | Esfuerzo estimado |
|-----------|------|-------------|-------------------|
| 1 | [0004](docs/specs/0004-platform-admin-dashboard.md) | Dashboard de Platform Admin (visor de chats) | ~2 días |
| 2 | [0007](docs/specs/0007-inventory-management.md) | Gestión de inventario | ~2 días |
| 3 | [0008](docs/specs/0008-inventory-conversational.md) | Integración de inventario al pipeline conversacional | ~2 días |

## Operaciones pendientes

- [ ] Configurar deploy automático nocturno con cron → [guía paso a paso](docs/deployment/2026-04-12-automated-deploy-cron.md)
- [ ] Analizar el System Prompt tomado de logs para diagnosticar → [ubicacion del log](Ejemplo_SystemPrompt_tomado_de_logs.md) logs de producción

## Pendiente de deploy a producción

Cambios implementados localmente que aún no están en el servidor:

-

```bash
# Desde el VPS
make deploy
```

---

*Actualizar esta lista al final de cada sesión: tachar lo completado, agregar lo nuevo.*
