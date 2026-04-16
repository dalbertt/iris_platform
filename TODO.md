# Próxima sesión de trabajo

## Specs listos para implementar

| Prioridad | Spec | Descripción | Esfuerzo estimado |
|-----------|------|-------------|-------------------|
| 1 | [0003](docs/specs/0003-og-meta-tags.md) | OG meta tags para preview en WhatsApp | ~30 min |
| 2 | [0004](docs/specs/0004-platform-admin-dashboard.md) | Dashboard de Platform Admin (visor de chats) | ~2 días |

## Operaciones pendientes

- [ ] Configurar deploy automático nocturno con cron → [guía paso a paso](docs/deployment/2026-04-12-automated-deploy-cron.md)
- [ ] Analizar el System Prompt tomado de logs para diagnosticar → [ubicacion del log](Ejemplo_SystemPrompt_tomado_de_logs.md) logs de producción

## Pendiente de deploy a producción

Cambios implementados localmente que aún no están en el servidor:

- `app/static/service-worker.js` — badge ícono monocromo Android ([spec 0005](docs/specs/0005-notification-badge-icon.md))
- `app/static/img/Lab406_icono_96_badge.png` — nuevo asset
- Cambios de spec 0001 (post-agendamiento, número de cuenta copiable)
- Cambios de spec [0002](docs/specs/0002-notification-permission-modal.md) — modal personalizado de permisos de notificación

```bash
# Desde el VPS
make deploy
```

---

*Actualizar esta lista al final de cada sesión: tachar lo completado, agregar lo nuevo.*
