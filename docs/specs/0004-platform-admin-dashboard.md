# 0004 — Dashboard de Platform Admin

**Estado:** Completado — 02 de mayo de 2026

## Contexto

Actualmente no existe visibilidad cross-business para el Platform Admin. Las 6 citas del negocio 2 se descubrieron por accidente. El Platform Admin necesita ver qué está pasando en todos los negocios sin tener que navegar a cada uno manualmente.

La prioridad principal es **leer los chats reales de los clientes con el asistente** para entender cómo escriben, qué piden, dónde falla el asistente. Esto es lo que más información de mejora aporta en esta fase.

Este dashboard es herramienta interna — no necesita ser pulido, solo funcional.

## Cambios requeridos

### Backend: `app/api/endpoints/platform_admin.py` (nuevo)

Endpoint protegido con verificación `is_platform_admin()`. Rutas:

**`GET /webapp/platform/dashboard`** — Página principal del dashboard. Renderiza template con:
- Lista de negocios activos con conteo de citas del mes actual
- Lista de conversaciones recientes (ver abajo)

**`GET /api/v1/platform/conversations?business_id={id}`** — Lista de conversaciones activas en Redis para un negocio.

Lógica: escanear Redis con `SCAN` buscando keys que matcheen `conversation_context:webapp_*_{business_id}`. Para cada key:
- Obtener el contexto completo
- Extraer: session_id, total de mensajes, timestamp del último mensaje, primer mensaje del usuario (como preview)
- Buscar en tabla `Customer` por `session_id` para obtener nombre si existe

Retorna lista ordenada por última actividad (más reciente primero).

**`GET /api/v1/platform/conversations/{chat_id}`** — Historial completo de una conversación.

Lógica: `conversation_context_service.get_context(chat_id, -1)` — retorna todos los mensajes con timestamps.

### Frontend: `app/templates/platform/dashboard.html` (nuevo)

Template simple (no extiende de `base.html` del admin de negocio — usa un layout propio mínimo o una versión simplificada).

**Layout:**
```
┌─────────────────────────────────────────┐
│ Iris Platform Admin                     │
├──────────────┬──────────────────────────┤
│ Negocios     │ Conversaciones           │
│              │                          │
│ > Negocio 1  │ [Lista de chats]         │
│   Negocio 2  │  📱 sess_abc - 12 msgs  │
│              │  📱 sess_def - 3 msgs    │
│              │  📱 sess_ghi - 8 msgs    │
│              │                          │
│              ├──────────────────────────┤
│              │ Chat viewer              │
│              │                          │
│              │ 👤 Hola, quiero agendar  │
│              │ 🤖 ¡Hola! Claro, ...    │
│              │ 👤 Para el martes        │
│              │ 🤖 Perfecto, tenemos...  │
└──────────────┴──────────────────────────┘
```

En móvil: flujo de drill-down (lista negocios → lista chats → chat viewer), no columnas.

**Chat viewer**: Scroll vertical con burbujas estilo chat. Cada mensaje muestra rol (user/assistant), contenido, y timestamp en hora de La Habana.

### Backend: auth

Reutilizar el patrón existente de `is_platform_admin()`. El middleware/dependency que se use en los endpoints de este módulo debe verificar:
```python
if not current_user.is_platform_admin():
    raise HTTPException(status_code=403, detail="Platform admin only")
```

### Frontend: `app/templates/base.html`

Agregar link al dashboard de plataforma en el dropdown del usuario, junto al "Selector" existente, visible solo para platform admins:
```html
{% if user.is_platform_admin() %}
<a href="/webapp/platform/dashboard">Panel de Plataforma</a>
{% endif %}
```

## Flujo

```
Platform Admin abre /webapp/platform/dashboard
  → Ve lista de negocios activos (sidebar izquierdo)
  → Click en un negocio → carga lista de conversaciones de ese negocio
  → Cada conversación muestra: preview del primer mensaje, cantidad de mensajes, última actividad
  → Click en conversación → carga el historial completo en el panel derecho
```

## Notas

- Los datos vienen de Redis, no de DB. Si Redis se reinicia o el TTL expira, los chats se pierden. Esto es aceptable en esta fase.
- `SCAN` en Redis con patrón es O(N) sobre todas las keys, pero con el volumen actual (decenas de conversaciones) es insignificante.
- No se implementa búsqueda ni filtros. Con el volumen actual, scroll manual es suficiente.
- Si a futuro se necesita persistencia de chats, se migraría a un modelo `ConversationMessage` en PostgreSQL. Por ahora Redis es suficiente.
