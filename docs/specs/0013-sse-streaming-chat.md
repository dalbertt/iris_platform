# 0013 — SSE Streaming Feedback para Pipeline Conversacional

**Estado:** Completado — 16 de mayo de 2026

## Contexto

El endpoint `POST /api/v1/chat/send` bloquea hasta que todo el pipeline termina:
intent analysis → RAG retrieval → loop de OpenAI Tools (que puede incluir varias llamadas a
`check_availability`, `get_available_slots`, `create_appointment`, etc.) → respuesta final.

En escenarios agénticos, esto puede tardar 5-15 segundos. El usuario solo ve el typing
indicator estático y no sabe si el sistema está consultando disponibilidad, agendando, o
simplemente colgado.

La solución es un endpoint SSE (Server-Sent Events) que emite eventos de progreso en tiempo
real durante la ejecución del pipeline, usando `StreamingResponse` de FastAPI y `fetch` con
`ReadableStream` en el frontend (POST con body JSON, ya que `EventSource` nativo solo soporta GET).

El endpoint existente `POST /api/v1/chat/send` **se mantiene sin cambios** (backward compatible).

---

## Cambios requeridos

### Backend — `app/services/unified_conversation_with_tools.py`

**Añadir parámetro opcional `status_callback`** a `process_message_with_tools`:

```python
async def process_message_with_tools(
    self,
    ...
    status_callback: Optional[Callable[[str], Awaitable[None]]] = None
) -> Dict:
```

Emitir el callback en los checkpoints clave del pipeline (sin romper el flujo actual):

| Checkpoint | Llamada |
|---|---|
| Antes de ejecutar cada tool | `await status_callback(f"tool:{tool_name}")` |
| (Opcional) Antes del análisis de cliente | `await status_callback("analyzing")` |
| (Opcional) Antes del primer call OpenAI | `await status_callback("thinking")` |

El callback es `None` por defecto → cero impacto en el flujo existente (Telegram, tests, etc.).

---

### Backend — `app/api/endpoints/webapp_chat.py`

**Nuevo endpoint** `POST /api/v1/chat/stream` con `StreamingResponse`:

```python
@router.post("/api/v1/chat/stream")
async def stream_chat_message(
    message_data: ChatMessageRequest,
    db: Session = Depends(get_database)
):
    ...
    return StreamingResponse(
        event_generator(...),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",   # Desactiva buffering en Nginx por request
            "Connection": "keep-alive",
        }
    )
```

El generador `event_generator` hace lo mismo que `send_chat_message` (mismas validaciones,
misma lógica de Redis, mismo rate limiting) pero en lugar de `return` al final, hace `yield`
de eventos SSE mientras el pipeline avanza:

```
# Formato SSE — cada evento tiene doble newline al final
event: status\ndata: {"text": "Consultando disponibilidad..."}\n\n
event: message\ndata: {"content": "...", "type": "text", "delay_seconds": 0}\n\n
event: message\ndata: {"content": "...", "type": "copyable", "copyable_value": "..."}\n\n
event: done\ndata: {"message_id": "msg_...", "timestamp": "2026-05-16T10:30:00"}\n\n
event: error\ndata: {"detail": "..."}\n\n
```

**Mapa de tool names a textos de status** (definido en el endpoint):

```python
TOOL_STATUS_MESSAGES = {
    "check_availability":   "Verificando ese horario...",
    "get_available_slots":  "Consultando disponibilidad...",
    "create_appointment":   "Agendando tu cita...",
    "search_products":      "Buscando productos...",
    "create_order":         "Procesando tu pedido...",
}
```

**Patrón de implementación — asyncio.Queue como puente**:

```python
async def event_generator(message_data, business, chat_id, full_context, ...):
    queue: asyncio.Queue = asyncio.Queue()

    async def status_callback(event_key: str):
        await queue.put(("status", event_key))

    async def run_pipeline():
        try:
            result = await unified_conversation_with_tools.process_message_with_tools(
                ...,
                status_callback=status_callback
            )
            await queue.put(("result", result))
        except Exception as e:
            await queue.put(("error", str(e)))

    task = asyncio.create_task(run_pipeline())

    while True:
        kind, data = await queue.get()

        if kind == "status":
            text = TOOL_STATUS_MESSAGES.get(
                data.replace("tool:", ""),
                "Procesando..."
            )
            yield f"event: status\ndata: {json.dumps({'text': text})}\n\n"

        elif kind == "result":
            # Mismo post-procesado que en /chat/send (markdown strip, etc.)
            messages = data.get("messages", [])
            for msg in messages:
                if msg.get("content"):
                    msg["content"] = markdown_to_plain_text(msg["content"])
                yield f"event: message\ndata: {json.dumps(msg, default=str)}\n\n"

            # Guardar contexto en Redis (igual que /chat/send)
            _save_context_to_redis(chat_id, full_context, messages)

            message_id = f"msg_{int(time.time() * 1000)}_{secrets.token_hex(4)}"
            havana_time = datetime.now(tz=HAVANA_TZ)
            yield f"event: done\ndata: {json.dumps({'message_id': message_id, 'timestamp': havana_time.isoformat()})}\n\n"
            break

        elif kind == "error":
            yield f"event: error\ndata: {json.dumps({'detail': data})}\n\n"
            break
```

Para evitar duplicación con `send_chat_message`, extraer el bloque de validaciones y
preparación de contexto a una función interna `_prepare_chat_context(message_data, db)`
que retorna un dataclass o dict con `business`, `chat_id`, `full_context`, `llm_context`,
`conversation_context`, `user_message`. Ambos endpoints la invocan.

---

### Frontend — `app/static/chat/chat.js`

**Reemplazar `fetch` en `sendMessage`** por la nueva función `sendMessageStreaming`:

```js
async function sendMessageStreaming(message) {
    const response = await fetch(`${config.apiBaseUrl}/stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            business_id: config.businessId,
            session_id: state.sessionId,
            message: message.trim()
        })
    });

    if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split('\n\n');
        buffer = events.pop(); // último fragmento puede estar incompleto

        for (const rawEvent of events) {
            if (!rawEvent.trim()) continue;
            const eventLine = rawEvent.match(/^event: (.+)$/m)?.[1];
            const dataLine = rawEvent.match(/^data: (.+)$/m)?.[1];
            if (!dataLine) continue;

            const payload = JSON.parse(dataLine);

            if (eventLine === 'status') {
                updateTypingStatus(payload.text);  // Actualiza texto del typing indicator
            } else if (eventLine === 'message') {
                hideTypingIndicator();
                if (payload.type === 'copyable') {
                    addCopyableMessageToUI(payload.content, payload.copyable_value);
                } else {
                    addMessageToUI(payload.content, true);
                }
            } else if (eventLine === 'done') {
                // Nada extra — los mensajes ya se renderizaron
            } else if (eventLine === 'error') {
                showError(payload.detail || 'Error al procesar tu mensaje.');
            }
        }
    }
}
```

**Nueva función `updateTypingStatus`**: actualiza el texto dentro del typing indicator
existente sin cambiar su HTML base:

```js
function updateTypingStatus(text) {
    const typingText = elements.typingIndicator?.querySelector('.typing-text');
    if (typingText) typingText.textContent = text;
    showTypingIndicator();
}
```

Al terminar (evento `done` o `error`), resetear el texto a `"Escribiendo..."` para la
próxima interacción.

**Mantener `sendMessage` (fetch normal)** como fallback por si el endpoint SSE falla, o
simplemente migrarlo por completo a `sendMessageStreaming`. Dado que `send_chat_message`
sigue existiendo, el historial (`loadChatHistory`) no se ve afectado.

---

### Infra — Nginx (`nginx/sites-available/iris.lab406.com.conf.cloudflare`)

La config actual tiene `proxy_read_timeout 300s` y `proxy_http_version 1.1` — ambos
suficientes para SSE. Sin embargo hay dos problemas que requieren acción:

**Problema 1: `proxy_buffering on` con buffers configurados**

La `location /` tiene `proxy_buffering on` con `proxy_buffers 24 4k`. Nginx buffereará la
respuesta completa antes de enviarla al cliente, anulando el streaming.

El header `X-Accel-Buffering: no` desde FastAPI overridea esto por-request, PERO es frágil
(depende de que el código lo envíe correctamente). La solución robusta es un bloque dedicado:

```nginx
# En el server block HTTPS, ANTES de location /
location /api/v1/chat/stream {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header CF-Connecting-IP $http_cf_connecting_ip;

    proxy_http_version 1.1;
    proxy_set_header Connection "";   # Limpiar — no es WebSocket, no va "upgrade"

    proxy_buffering off;              # Crítico: no bufferear SSE
    proxy_read_timeout 300s;
    proxy_connect_timeout 75s;

    # Desactivar buffering en Cloudflare también (ver sección Cloudflare abajo)
    add_header X-Accel-Buffering no;
}
```

Esto también corrige el segundo problema menor: `location /` tiene
`proxy_set_header Connection "upgrade"` pensado para WebSocket. Para SSE ese header
no aplica; con el bloque dedicado se limpia correctamente.

**Problema 2: Cloudflare buffering — riesgo principal**

La aplicación está detrás de Cloudflare (Cloudflare Origin Certificate confirmado). Cloudflare
puede bufferear la respuesta del origen antes de enviarla al cliente final, lo que anula el
streaming de SSE independientemente de lo que haga nginx.

Solución: añadir una **Cache Rule** en el dashboard de Cloudflare para el path del endpoint:

```
Rule: iris.lab406.com/api/v1/chat/stream
Field: URI Path — contains — /api/v1/chat/stream
Actions:
  - Cache Level: Bypass
  - Disable Apps: on
  - Response Buffering: off   (disponible en Pro+; en Free, Bypass cache suele ser suficiente)
```

En plan Free, Cloudflare soporta SSE nativamente para respuestas con
`Content-Type: text/event-stream` y `Cache-Control: no-cache` (ambos enviados por FastAPI),
pero la Cache Rule de bypass garantiza que no haya transformaciones intermedias.

**Timeout de Cloudflare**: el plan Free tiene un límite de 100s por request HTTP. Cada
mensaje del chat genera una nueva conexión SSE (no es una conexión persistente larga),
así que el pipeline debe completar en < 90s — completamente razonable para el caso de uso.

---

## Flujo completo (estado final)

```
Usuario envía mensaje
  → Frontend: POST /api/v1/chat/stream (fetch + ReadableStream)
  → Backend emite: event: status "Pensando..."  (durante intent + RAG)
  → Backend emite: event: status "Consultando disponibilidad..." (al ejecutar tool)
  → Backend emite: event: status "Agendando tu cita..."        (al ejecutar create_appointment)
  → Backend emite: event: message {content: "¡Listo! Tu cita..."}
  → Backend emite: event: message {type: "copyable", ...}
  → Backend emite: event: done
  → Frontend: oculta typing indicator, muestra burbujas en orden
```

---

## Impacto sobre lo existente

| Elemento | Cambio |
|---|---|
| `POST /api/v1/chat/send` | Sin cambios — sigue funcionando |
| `GET /api/v1/chat/history/{session_id}` | Sin cambios |
| `process_message_with_tools` | Parámetro opcional añadido — no afecta Telegram ni tests |
| `addBotMessagesProgressively` en `chat.js` | Ya no es necesaria para el path SSE; se puede dejar para el caso de carga de historial (`loadChatHistory` devuelve mensajes ya almacenados con `---MSG-BREAK---`) |
| `addCopyableMessageToUI` | Reutilizada directamente al recibir `event: message` con `type: copyable` |
| Separador `---MSG-BREAK---` | Solo relevante para historial persistido en Redis; no cambia en el backend |

---

## Notas

- **No usar `EventSource`** nativo del browser: solo soporta GET, y nuestro payload necesita
  POST con body JSON. `fetch` + `ReadableStream` es la alternativa estándar para POST-SSE.
- **Rate limiting**: aplicar el mismo `check_rate_limit` que en `/chat/send`.
- **Timeout del generador**: si el pipeline tarda más de 90s, el reader del frontend recibirá
  `done: true` del stream por cierre de conexión. Considerar un heartbeat (`event: ping`) cada
  15s si el despliegue lo requiere (no prioritario).
- **Error handling en el generador**: si `run_pipeline` lanza excepción, el `queue.put(("error",
  ...))` garantiza que el frontend siempre reciba un evento final.
- La función `_prepare_chat_context` extraída reduce la duplicación entre los dos endpoints y
  facilita añadir un tercer endpoint en el futuro sin copiar lógica.
