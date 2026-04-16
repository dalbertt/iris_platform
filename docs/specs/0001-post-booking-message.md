# 0001 — Mensaje post-agendamiento configurable

**Estado:** Completado — 16 de abril de 2026

## Contexto

Actualmente cuando se crea una cita, el sistema envía un mensaje que dice **"CITA CONFIRMADA"** tanto al cliente como al manager. En realidad la cita queda en estado `PENDIENTE` — el negocio la confirma manualmente después de recibir un adelanto por transferencia bancaria. Esto confunde a los clientes.

Los negocios necesitan:
1. Que el mensaje diga **"CITA AGENDADA"** (pendiente de confirmación), no "CONFIRMADA".
2. Enviar un mensaje adicional post-agendamiento con instrucciones de pago y número de cuenta bancaria.
3. Que el número de cuenta sea fácilmente copiable por el cliente final (para pegar en Transfermóvil/EnZona).

## Cambios requeridos

### Model: `app/models/business.py`

Agregar 2 campos al modelo `Business`:

```python
post_booking_message = Column(Text, nullable=True)
payment_account_number = Column(String(50), nullable=True)
```

- `post_booking_message`: Texto libre que el negocio configura. Ej: "Tu cita está pendiente de confirmación. Realiza la transferencia del 50% del servicio para asegurar tu turno."
- `payment_account_number`: Número de cuenta bancaria (se muestra como burbuja independiente con botón copiar).

Migración Alembic correspondiente.

### Schema: `app/schemas/business.py`

Agregar ambos campos a `BusinessUpdate` y `BusinessResponse`:

```python
post_booking_message: Optional[str] = None
payment_account_number: Optional[str] = None
```

### Service: `app/services/appointment_booking_orchestrator.py`

**Línea ~240-290** — Modificar el mensaje de confirmación:

1. Cambiar `"¡Tu cita ha sido agendada exitosamente!"` → mantener (ya dice "agendada", correcto).
2. Cambiar `📲 **Estado:** Pendiente de confirmación del negocio` → mantener.
3. **Eliminar** o reformular cualquier texto que diga "confirmada" en el contexto de la cita.
4. **Después del mensaje principal**, si `business.post_booking_message` existe, retornar un mensaje adicional con ese texto.
5. **Después del post_booking_message**, si `business.payment_account_number` existe, retornar un tercer mensaje con solo el número de cuenta, marcado con un flag para que el frontend lo renderice con botón de copiar.

El orchestrator debe retornar una **lista de mensajes** en vez de un string único. Estructura propuesta:

```python
messages = [
    {"type": "confirmation", "text": confirmation_text},
]

if business.post_booking_message:
    messages.append({"type": "text", "text": business.post_booking_message})

if business.payment_account_number:
    messages.append({
        "type": "copyable",
        "text": f"📋 Número de cuenta para transferencia:",
        "copyable_value": business.payment_account_number
    })
```

### Service: `app/services/openai_tools_service.py`

**Línea ~690-850** (`_tool_create_appointment`):

- Cambiar `"message": "¡Cita confirmada!..."` → `"¡Cita agendada!..."`.
- Cambiar `"status": "confirmed"` → `"status": "pending"` en el response al LLM.  
- Esto es lo que el LLM recibe como resultado del tool call y usa para formular su respuesta. Si el LLM lee "confirmed", puede decirle al cliente que está confirmada.

### Service: `app/services/telegram_service.py`

**Línea ~694-750** (`notify_manager_new_appointment`):

- Cambiar `"🔔 NUEVA CITA CONFIRMADA"` → `"🔔 NUEVA CITA AGENDADA"`.

**Línea ~436-460** (`send_structured_conversational_messages`):

- Adaptar para manejar la lista de mensajes del orchestrator.
- Cada mensaje de tipo `"copyable"` se envía como mensaje separado en Telegram (el texto + el valor en un mensaje aparte para que el usuario lo copie fácil con long-press).

### Frontend Chat Web: `app/static/catalog/catalog.js` (o el JS del chat)

Para mensajes de tipo `"copyable"`:
- Renderizar una burbuja de chat con el texto.
- Debajo, mostrar el valor en un contenedor con estilo destacado + botón/ícono de copiar.
- Al hacer click: `navigator.clipboard.writeText(value)` + feedback visual ("¡Copiado!").

### Template Admin: `app/templates/business/settings.html`

Agregar una nueva sección o tab **"Citas"** (o dentro del tab "Chatbot" existente) con:

```
[Mensaje post-agendamiento]
textarea — placeholder: "Ej: Tu cita está pendiente. Realiza una transferencia del 50% para confirmar."

[Número de cuenta para pagos]
input text — placeholder: "Ej: 9225 1234 5678 9012"
```

## Flujo completo

```
Cliente agenda cita vía asistente
  → Tool create_appointment ejecuta (status: pending)
  → Orchestrator genera mensaje de CITA AGENDADA (detalles del servicio, fecha, hora)
  → Si business.post_booking_message existe → mensaje adicional con instrucciones
  → Si business.payment_account_number existe → burbuja con número + botón copiar
  → Manager recibe notificación "NUEVA CITA AGENDADA" (push + Telegram)
  → Manager verifica transferencia fuera del sistema
  → Manager confirma cita manualmente en el admin
```

## Notas

- El campo `payment_account_number` se almacena como string simple. No se valida formato — los formatos de cuenta cubanos varían entre bancos.
- El `post_booking_message` tiene un default sugerido al crear el negocio, pero no es obligatorio. Si no hay mensaje configurado, el flujo se mantiene como está hoy (solo el mensaje de confirmación).
- En Telegram, el "botón copiar" no existe como tal — se envía el número como mensaje independiente para que el usuario haga long-press → copiar. En web chat sí se implementa el botón de copiar real.
