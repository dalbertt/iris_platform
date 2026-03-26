# Plan de Desarrollo — Fase de Pruebas de Prelanzamiento

**Fecha**: 10 Mar 2026  
**Última actualización**: 26 Mar 2026  
**Estado**: En ejecución — PL-1 completado, PL-2 pendiente  
**Contexto**: 2 clientes activos usando la plataforma, 2 más en configuración. Feedback real recibido.

---

## Contexto

La plataforma está en pruebas de prelanzamiento con clientes reales. El feedback ha sido muy positivo en cuanto a valor percibido (clientes sugieren pricing de $80-100 USD vs los $20 USD que planificábamos). Esto valida la oportunidad de negocio.

Los requerimientos de este plan vienen de dos fuentes:
1. **Feedback directo de clientes** (prioridad alta — impacta experiencia del usuario final ahora mismo)
2. **Mejoras identificadas internamente** (prioridad media — mejoran la funcionalidad pero no bloquean el uso actual)

### Decisión estratégica: Web Chat como canal principal

A pesar de que Telegram fue la plataforma original del proyecto, la respuesta del mercado ha dejado claro que **el Chat Web es el canal principal**. Los negocios comparten el link del catálogo (`/{slug}`) entre sus clientes, cosa que no harían con un bot de Telegram. Mantener Telegram como canal de notificación además obliga al dueño del negocio a gestionar tres plataformas (admin panel + catálogo web + Telegram) — fricción innecesaria.

**Implicaciones**:
- Las notificaciones deben ser **internas a la plataforma**, no via Telegram
- El sistema de notificaciones se construye como parte del admin panel
- Telegram queda como canal legacy funcional (no se rompe, pero no se invierte más en él)
- Toda nueva funcionalidad se diseña para web primero

---

## Priorización

| # | Requerimiento | Origen | Prioridad | Justificación |
|---|---|---|---|---|
| 1 | Notificaciones internas en la plataforma | Cliente | **CRÍTICA** | El negocio no se entera de citas/pedidos. Las notificaciones actuales dependen de Telegram. |
| 2 | Mensaje post-agendamiento correcto | Cliente | **ALTA** | Genera confusión: dice "CONFIRMADA" cuando está PENDIENTE. Afecta flujo de cobro. |
| 3 | Cancelación de cita por asistente | Interno | **MEDIA** | Mejora UX. Sin esto, los clientes llaman al negocio para cancelar. |
| 4 | Reprogramación de cita por asistente | Interno | **MEDIA** | Complementa cancelación. Reduce fricción para el cliente final. |

---

## Fase PL-1: Sistema de Notificaciones Internas (~2-3 días)

### Problema
El negocio no se entera cuando un cliente agenda una cita o hace un pedido desde el Chat Web. Las notificaciones actuales dependen de Telegram (`notify_manager_new_appointment`, `notify_manager_new_order`), que deja de ser el canal prioritario.

### Enfoque por capas

El sistema se construye en 2 capas incrementales. La primera resuelve el problema inmediato. La segunda agrega notificaciones en background (navegador cerrado).

---

#### ✅ PL-1A — Notificaciones In-App con Polling (~1 día) — COMPLETADO

Notificaciones dentro del admin panel. Funciona mientras el dueño tenga el panel abierto (que es lo normal durante horario laboral).

**1A.1 — Modelo `Notification` en BD**

Nueva tabla `notifications`:
```
id, business_id, user_id (admin que debe recibirla)
type: ENUM ('new_appointment', 'new_order', 'cancelled_appointment', 'rescheduled_appointment')
title: String (ej: "Nueva cita registrada")
message: Text (detalle completo)
reference_id: Integer (ID de la cita/pedido relacionado)
reference_type: String ('appointment', 'order')
is_read: Boolean (default false)
created_at: DateTime
```

Migración Alembic simple.

**1A.2 — Service layer: `NotificationService`**

Un servicio sencillo con:
- `create_notification(business_id, type, title, message, reference_id, reference_type)` — crea la notificación en BD para todos los admins del negocio
- `get_unread_notifications(user_id, business_id)` — lista las no leídas
- `get_unread_count(user_id, business_id)` — cuenta para el badge
- `mark_as_read(notification_id)` / `mark_all_as_read(user_id, business_id)`

**1A.3 — API Endpoints**

```
GET  /api/v1/notifications?unread_only=true    → lista de notificaciones
GET  /api/v1/notifications/count               → { "unread": 5 }
POST /api/v1/notifications/{id}/read           → marca como leída
POST /api/v1/notifications/read-all            → marca todas como leídas
```

Todos autenticados con JWT (ya existe `get_current_user`).

**1A.4 — UI: Campana en el header del admin panel**

En `base.html`:
- Icono de campana en el header (junto al avatar del usuario)
- Badge con número de notificaciones no leídas
- Click → dropdown con las últimas notificaciones
- Click en notificación → marca como leída + navega a la cita/pedido
- Polling cada 30 segundos al endpoint `/notifications/count`
- Sonido de alerta cuando llega una nueva notificación
- **Browser Notification API**: pedir permiso y mostrar notificación nativa del navegador (funciona con el tab abierto o minimizado, sin necesidad de service worker)

**1A.5 — Integrar creación de notificaciones en los flujos existentes**

Donde antes se llamaba a `notify_manager_new_appointment()` (Telegram), ahora se llama a `NotificationService.create_notification()`. Los puntos de integración:
- `openai_tools_service.py` → después de `create_appointment` exitoso
- `openai_tools_service.py` → después de `create_order` exitoso (este nunca se llamaba, ahora sí)
- Funciona para ambos canales (Telegram y Web Chat) porque se ejecuta en la capa de tools, que es compartida

### Archivos a crear
- `app/models/notification.py` — modelo SQLAlchemy
- `app/services/notification_service.py` — lógica de negocio
- `app/api/endpoints/notifications.py` — endpoints REST
- `app/static/js/notifications.js` — polling, dropdown, sonido, Browser Notification API
- `alembic/versions/` — migración para tabla notifications

### Archivos a modificar
- `app/models/__init__.py` — registrar modelo
- `app/main.py` — registrar router de notifications
- `app/templates/base.html` — campana en el header
- `app/services/openai_tools_service.py` — crear notificación después de create_appointment y create_order

### Criterio de éxito
- Admin panel muestra campana con badge de notificaciones no leídas
- Crear cita desde web chat → aparece notificación en el admin panel (con sonido)
- Crear pedido desde cualquier canal → aparece notificación en el admin panel
- Click en notificación → navega al detalle de la cita/pedido

---

#### ✅ PL-1B — PWA Mínima + Web Push (~1-2 días) — COMPLETADO

Agrega notificaciones en background: el dueño del negocio recibe la alerta aunque tenga el navegador cerrado. También permite "instalar" el admin panel como app en el teléfono.

**Prerequisito**: PL-1A completada.

**1B.1 — Manifest.json + Service Worker**

- `manifest.json` en el admin panel: nombre, iconos, `start_url: /webapp/dashboard`, `display: standalone`
- Service worker mínimo: solo maneja eventos `push` y `notificationclick`. Sin caché offline (no lo necesitamos ahora).
- Prompt sutil para "instalar" la app (banner en el admin, no intrusivo)

**1B.2 — Infraestructura Web Push**

- Generar VAPID keys (una vez, guardar en `.env`)
- Instalar `pywebpush` en backend
- Modelo `PushSubscription`: `user_id, business_id, subscription_json (endpoint + keys), created_at`
- Endpoint `POST /api/v1/notifications/push/subscribe` — guarda la suscripción
- Endpoint `DELETE /api/v1/notifications/push/unsubscribe` — elimina

**1B.3 — Envío de Push desde backend**

En `NotificationService.create_notification()`, después de crear en BD:
- Buscar suscripciones push del usuario
- Enviar Web Push con `pywebpush` (async, fire-and-forget, sin bloquear)
- Si falla (suscripción expirada), eliminar silenciosamente

**1B.4 — Service Worker: mostrar notificación**

El service worker recibe el push y muestra notificación nativa del OS:
- Título: "Nueva cita registrada" / "Nuevo pedido recibido"
- Body: resumen breve
- Click → abre el admin panel en la URL de la cita/pedido

### Archivos a crear
- `app/static/manifest.json`
- `app/static/service-worker.js`
- `app/models/push_subscription.py`
- `alembic/versions/` — migración para push_subscriptions

### Archivos a modificar
- `app/templates/base.html` — link a manifest, registro de service worker, prompt de instalación
- `app/services/notification_service.py` — enviar Web Push al crear notificación
- `app/api/endpoints/notifications.py` — endpoints de subscribe/unsubscribe
- `app/config.py` — VAPID keys desde env vars

### Criterio de éxito
- El dueño puede "instalar" el admin panel desde el navegador
- Con el navegador cerrado, recibe notificación push al crearse una cita/pedido
- Click en la push notification → abre el admin panel en el detalle

### Nota sobre iOS
Web Push en iOS solo funciona si el usuario ha "instalado" la PWA (Add to Home Screen) y usa Safari 16.4+. Esto es una limitación del ecosistema Apple. Para clientes con iPhone, la solución es guiarles a instalar la PWA. Para MVP esto es aceptable — los dueños de negocio que necesitan las notificaciones harán el paso de instalar.

---

## Fase PL-2: Mensaje Post-Agendamiento Correcto (~1-2 días)

### Problema
Cuando se crea una cita:
- El tool retorna `"¡Cita confirmada!"` al LLM, y el LLM genera un mensaje con la palabra "CONFIRMADA"
- La cita en BD queda en estado `PENDING`
- El negocio necesita que el cliente haga una transferencia bancaria antes de confirmar internamente
- No hay forma de que el negocio comunique sus datos bancarios a través del asistente

Esto genera confusión real: el cliente cree que su cita está asegurada, pero el negocio aún espera el pago.

### Solución

**2.1 — Campo de mensaje post-agendamiento en Business**

Agregar a la tabla `businesses`:
- `post_booking_message` (Text, nullable): Mensaje personalizable que se envía junto con la confirmación de la cita. El negocio puede incluir aquí su número de cuenta bancaria, instrucciones de pago, etc.

Ejemplo de contenido:
> "Tu cita ha sido registrada y está pendiente de confirmación. Para asegurar tu turno, realiza una transferencia de [monto] a la cuenta 9225-xxxx-xxxx (BPA) a nombre de [negocio]. Envía el comprobante por este mismo chat."

Migración Alembic simple: un campo de texto nullable.

**2.2 — Cambiar respuesta del tool `create_appointment`**

En `openai_tools_service.py`, cambiar la respuesta del tool:
- Cambiar `"¡Cita confirmada!"` → `"¡Cita registrada! Pendiente de confirmación por el negocio."`
- Cambiar `"status": "confirmed"` → `"status": "pending"`
- Incluir `post_booking_message` del negocio en la respuesta si existe
- Instruir al LLM vía el mensaje de respuesta que comunique el mensaje post-agendamiento al cliente

No se necesita lógica adicional de pagos ni verificación; solo informar correctamente el estado y proporcionar al asistente el mensaje del negocio para que lo incluya en la respuesta.

**2.3 — Configuración en Admin Panel**

En la página de configuración del negocio (`/webapp/business/settings/{business_id}`):
- Agregar campo textarea: "Mensaje post-agendamiento"
- Placeholder que sugiera incluir datos bancarios e instrucciones
- Guardar en `business.post_booking_message`

**2.4 — Actualizar notificación al negocio**

La notificación al manager actualmente dice "NUEVA CITA CONFIRMADA". Cambiar a "NUEVA CITA REGISTRADA" para ser consistente. La cita se confirma manualmente desde el admin cuando el negocio verifica el pago.

### Archivos a modificar
- `alembic/versions/` — nueva migración: agregar `post_booking_message` a businesses
- `app/models/business.py` — agregar campo
- `app/services/openai_tools_service.py` — cambiar mensaje de respuesta de `create_appointment`
- `app/templates/business/settings.html` — agregar textarea para el mensaje
- `app/api/endpoints/webapp.py` — guardar el campo en el update de settings
- `app/services/telegram_service.py` — cambiar "CONFIRMADA" por "REGISTRADA" en notificación

### Criterio de éxito
- El asistente dice "cita registrada/pendiente" en vez de "confirmada"
- El cliente ve las instrucciones de pago del negocio
- El negocio puede configurar su mensaje desde el admin
- La notificación al manager dice "REGISTRADA" en vez de "CONFIRMADA"

---

## Fase PL-3: Cancelación de Cita por Asistente (~2-3 días)

### Problema
Los clientes que agendan citas no pueden cancelarlas a través del asistente. Tienen que contactar al negocio directamente (mensaje, llamada), lo que crea fricción y requiere intervención manual del dueño.

### Solución

**3.1 — Nuevo tool `get_customer_appointments`**

Antes de cancelar, el asistente necesita saber qué citas tiene el cliente.

Definición del tool:
```
name: get_customer_appointments
description: Obtiene las citas activas (PENDING o CONFIRMED) del cliente actual.
parameters:
  - client_phone (string, opcional): teléfono del cliente para buscar sus citas
```

Lógica:
- Identificar al cliente por `client_phone` (proporcionado en la conversación)
- Buscar citas con status `PENDING` o `CONFIRMED` en el negocio actual
- Buscar solo citas futuras (`appointment_datetime >= now`)
- Retornar lista con: código de confirmación, servicio, fecha, hora, profesional
- Si no hay citas activas, informar al cliente

Nota: El approach más simple para MVP es buscar por `client_phone` ya que es el dato que el cliente proporcionó al agendar. No necesitamos un sistema sofisticado de autenticación de identidad.

**3.2 — Nuevo tool `cancel_appointment`**

Definición del tool:
```
name: cancel_appointment
description: Cancela una cita existente del cliente. Requiere el código de confirmación.
parameters:
  - confirmation_code (string, required): código de la cita (ej: CONF-000042)
  - cancellation_reason (string, opcional): motivo de la cancelación
```

Lógica:
- Buscar la cita por `confirmation_code` y `business_id`
- Validar que la cita pertenece al cliente (por `client_phone`)
- Validar que está en estado `PENDING` o `CONFIRMED` (no se puede cancelar una completada)
- Cambiar status a `CANCELLED`, registrar `cancelled_at`, `cancelled_by = "client"`, `cancellation_reason`
- Liberar el slot del empleado (marcar como disponible de nuevo)
- Retornar confirmación al LLM
- Notificar al manager: "⚠️ CITA CANCELADA - [detalles]"

**3.3 — Actualizar IntentAnalyzer**

Agregar intención `cancelar_cita`:
- Triggers: "cancelar", "anular", "no puedo ir", "quiero cancelar mi cita"
- Stage: `post_booking`
- No requiere retrieval de docs (es una acción directa)

**3.4 — Actualizar prompts del asistente**

En los prompts por tipo de negocio (SERVICE y MIXED), agregar instrucciones para el flujo de cancelación:
- Si el cliente quiere cancelar, primero pedir su teléfono (si no lo tiene en el contexto)
- Luego usar `get_customer_appointments` para mostrar las citas
- Confirmar cuál cita quiere cancelar
- Usar `cancel_appointment` con el código

**3.5 — Registrar tools**

Agregar `get_customer_appointments` y `cancel_appointment` a `APPOINTMENT_TOOLS` en `openai_tools_service.py`, y registrar en `unified_conversation_with_tools.py`.

### Archivos a modificar
- `app/services/openai_tools_service.py` — nuevos tools y definiciones
- `app/services/appointment_service.py` — método para buscar citas por teléfono + cancelar
- `app/services/unified_conversation_with_tools.py` — registrar tools, actualizar prompts
- `app/services/intent_analyzer.py` — nueva intención `cancelar_cita`
- `app/services/telegram_service.py` — notificación de cancelación al manager

### Criterio de éxito
- Cliente dice "quiero cancelar mi cita" → asistente pide teléfono → muestra citas → cancela la seleccionada
- El slot se libera y queda disponible para otros clientes
- El manager recibe notificación de la cancelación

---

## Fase PL-4: Reprogramación de Cita por Asistente (~1-2 días)

### Problema
Similar a cancelación: los clientes no pueden cambiar la fecha/hora de su cita sin contactar directamente al negocio.

### Solución

**Prerequisito**: Fase PL-3 completada (reutiliza `get_customer_appointments`).

**4.1 — Nuevo tool `reschedule_appointment`**

Definición:
```
name: reschedule_appointment
description: Reprograma una cita existente a una nueva fecha/hora. Requiere código de confirmación y nueva fecha/hora verificada como disponible.
parameters:
  - confirmation_code (string, required): código de la cita actual
  - new_date (string, required): nueva fecha (YYYY-MM-DD)
  - new_time (string, required): nueva hora (HH:MM)
```

Lógica:
- Buscar la cita original por `confirmation_code` y `business_id`
- Validar que está en estado `PENDING` o `CONFIRMED`
- Verificar disponibilidad del nuevo slot (reutilizar `check_availability` interno)
- Cambiar status de la cita original a `RESCHEDULED`
- Crear nueva cita con los mismos datos del cliente pero nueva fecha/hora
- En la nueva cita, guardar `original_appointment_id` (campo que ya existe en el modelo)
- Liberar slot original, reservar nuevo slot
- Retornar nuevo código de confirmación al LLM
- Notificar al manager: "🔄 CITA REPROGRAMADA - [detalles anteriores] → [nuevos detalles]"

**4.2 — Actualizar IntentAnalyzer**

Agregar intención `reprogramar_cita`:
- Triggers: "cambiar fecha", "mover mi cita", "reprogramar", "cambiar horario"
- Stage: `post_booking`

**4.3 — Actualizar prompts del asistente**

El flujo natural es:
1. Cliente dice "quiero cambiar mi cita"
2. Asistente pide teléfono → usa `get_customer_appointments` → muestra citas
3. Cliente selecciona cuál reprogramar
4. Asistente pregunta nueva fecha/hora preferida
5. Usa `check_availability` o `get_available_slots` para verificar/sugerir
6. Cliente confirma → `reschedule_appointment`

### Archivos a modificar
- `app/services/openai_tools_service.py` — nuevo tool reschedule
- `app/services/appointment_service.py` — método para reprogramar (cancel + create en transacción)
- `app/services/unified_conversation_with_tools.py` — registrar tool, actualizar prompts
- `app/services/intent_analyzer.py` — nueva intención `reprogramar_cita`
- `app/services/telegram_service.py` — notificación de reprogramación al manager

### Criterio de éxito
- Cliente dice "quiero cambiar mi cita para mañana a las 3" → flujo completo funciona
- La cita original se marca como RESCHEDULED con referencia a la nueva
- El slot original se libera
- El manager recibe notificación del cambio

---

## Resumen de Impacto

| Fase | Esfuerzo | Impacto en Clientes | Complejidad Técnica |
|---|---|---|---|
| PL-1A: Notificaciones in-app | ~1 día | **Crítico** — sin esto pierden citas | Baja-Media — modelo + polling + UI |
| PL-1B: PWA + Web Push | ~1-2 días | **Alto** — notificaciones con browser cerrado | Media — VAPID, service worker, push |
| PL-2: Mensaje post-agendamiento | ~1-2 días | **Alto** — elimina confusión de cobro | Baja — 1 campo nuevo, cambios de texto |
| PL-3: Cancelación por asistente | ~2-3 días | **Medio** — mejora UX significativa | Media — 2 tools nuevos, consulta de citas |
| PL-4: Reprogramación por asistente | ~1-2 días | **Medio** — complementa cancelación | Media — reutiliza PL-3 + availability check |

**Total estimado**: ~6-10 días de desarrollo

### Orden de ejecución recomendado

```
PL-1A (notificaciones in-app) → PL-2 (mensaje correcto) → PL-1B (PWA + push) → PL-3 (cancelar) → PL-4 (reprogramar)
```

**Semana 1**: PL-1A + PL-2. Resuelven los 2 problemas que los clientes pidieron explícitamente. PL-1A da notificaciones funcionales inmediatas. PL-2 corrige la confusión del mensaje de confirmación.

**Semana 2**: PL-1B mejora las notificaciones con push en background. Se puede desplegar y pedir feedback antes de invertir en PL-3 y PL-4. Si los clientes no piden cancelación/reprogramación, esas fases pueden esperar.

**Semana 3+**: PL-3 y PL-4 según demanda real.

---

## Nota sobre Telegram

Telegram queda como canal funcional (no se rompe, los clientes existentes que lo usen siguen operando). Las notificaciones via Telegram (`notify_manager_new_appointment`, `notify_manager_new_order`) siguen existiendo como fallback. Sin embargo:
- No se invierte más desarrollo en el canal Telegram
- Las nuevas funcionalidades (cancelación, reprogramación) se validan primero en web chat
- Los nuevos clientes se onboardean directamente con el catálogo web + admin panel

---

## Pendientes Técnicos (No urgentes, no bloquean)

Estos items quedaron pendientes de fases anteriores. No bloquean la experiencia del usuario pero deben abordarse eventualmente:

| Item | Contexto | Urgencia |
|---|---|---|
| Búsqueda de productos con ChromaDB | Actualmente usa SQL LIKE. ChromaDB mejoraría relevancia semántica | Baja — SQL funciona para catálogos pequeños |
| SEO del catálogo público | Meta tags OG para compartir links en redes sociales | Baja — funcional sin ellos, pero mejora conversión |

---

**Última actualización**: 26 Mar 2026 — PL-1A y PL-1B completados y verificados en producción.

---

## Notas de Implementación

Cambios técnicos no contemplados originalmente en el plan, registrados para referencia futura:

**FK naming en modelos ORM (alembic drift)**  
SQLAlchemy declara FK sin nombre (`ForeignKey("table.id")`) pero PostgreSQL asigna nombres automáticos como `notifications_user_id_fkey`. Alembic detecta esto como drift y propone migraciones destructivas en cada `autogenerate`. Solución: declarar `name=` explícito en cada `ForeignKey(...)` con el nombre que PostgreSQL asigna. Afectó a `notification.py` y `push_subscription.py`. Patrón a seguir en todos los modelos futuros.

**`pywebpush` requiere objeto `Vapid`, no string PEM**  
La llamada `webpush(vapid_private_key=...)` no acepta un PEM string directamente — requiere una instancia `Vapid` creada con `Vapid.from_pem(pem_bytes)`. Corregido en `notification_service.py`.

**VAPID_PRIVATE_KEY en `.env` con saltos de línea escapados**  
Docker Compose no convierte `\n` literales en saltos de línea reales. Se agregó `.replace('\\n', '\n')` en `config.py` al leer `VAPID_PRIVATE_KEY`, permitiendo almacenar el PEM multilínea en una sola línea del `.env`.

**Limpieza de dependencias en `pyproject.toml`**  
Se eliminaron 6 paquetes no utilizados (`asyncpg`, `pydantic-settings`, `python-dateutil`, `orjson`, `numpy`, `python-telegram-bot`). Las versiones de LangChain se fijaron con operador `~` (patch-only). El `Dockerfile` se actualizó a `poetry install --only main` para excluir dependencias de desarrollo del contenedor.
