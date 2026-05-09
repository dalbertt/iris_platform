# Aplicación de Principios Psicológicos al Catálogo Público con Asistente IA

**Fecha**: 6 mayo 2026  
**Contexto**: Catálogo público en `/{slug}` con grid de productos/servicios y asistente IA integrado (chat flotante). Audiencia: clientes finales del negocio.  
**Referencia**: Principios del documento `Psicologia_detras_apps_exitosas.md` (Lab406)

---

## Estado actual del catálogo

La Fase 3 entregó (`/{slug}`):
- Grid responsive mobile-first (2 col móvil → 4 desktop)
- Filtros por categoría con toggle
- Chat flotante integrado (drawer mobile, sidebar desktop)
- Click en producto/servicio → chat con mensaje pre-cargado vía `?preload=` + postMessage
- Banner de asistente visible desde el inicio
- Branding dinámico: logo, colores, banner

---

## 1. Hook Model — El ciclo está 75% implementado

El catálogo recorre 3 de 4 etapas del modelo:

| Etapa | Estado | Detalle |
|---|---|---|
| **Trigger externo** | ✅ Funciona | El negocio comparte `/{slug}` en redes y WhatsApp |
| **Acción** | ✅ Funciona | Explorar grid, hacer click, abrir chat |
| **Recompensa variable** | ✅ Funciona | El asistente responde dinámicamente — no es un FAQ estático |
| **Inversión** | ❌ Gap crítico | El usuario no deja nada de sí mismo hasta completar el pedido |

**Propuesta**: Solicitar el nombre al inicio del chat antes de responder la primera pregunta. `"¡Hola! ¿Cómo te llamo?"` es una micro-inversión inmediata. El asistente entonces responde personalizado: `"Claro, Marta, déjame explicarte..."`. Esto reduce tasa de abandono porque el usuario ya "está en la conversación".

**Implementación**: Ajuste al system prompt — si no hay nombre en el contexto Redis, hacer la pregunta antes de responder el intent inicial.

---

## 2. Recompensas Variables — El asistente ya es variable, el grid no

Cada respuesta del asistente es impredecible por naturaleza del LLM — esto es inherentemente una recompensa variable. Pero el grid del catálogo es completamente estático entre visitas.

**Propuestas**:

### 2a. Productos destacados rotatorios
El campo `featured` ya existe en el modelo `Product`. Si la selección de destacados cambia según día/temporada, cada visita muestra algo diferente. El usuario que visita el jueves no ve lo mismo que el lunes.

- Implementación: el negocio puede marcar/desmarcar destacados desde el panel admin. La URL del catálogo ordena destacados primero. Sin nueva infraestructura.

### 2b. El asistente revela lo que el grid no muestra
El chat puede mencionar descuentos, combos, disponibilidad exacta de slots, o información que no está visible en las tarjetas. Esto incentiva abrir el chat aunque el usuario ya haya explorado el catálogo visualmente.

- Implementación: incluir en el system prompt la instrucción de mencionar proactivamente información relevante no visible en las tarjetas cuando el usuario pregunta por un item específico.

---

## 3. Prueba Social — Actualmente inexistente, alto ROI bajo esfuerzo

Los modelos `Order` y `Appointment` acumulan datos reales en producción. Esta información no se usa en la UI del catálogo.

**Propuestas**:

### 3a. Badges en tarjetas del grid
- Productos: `"12 pedidos esta semana"` — calculado con `COUNT(order_items) WHERE created_at > now()-7d`
- Servicios: `"Reservado 8 veces este mes"` — calculado desde `Appointment`

Solo mostrar el badge cuando el número supere un umbral mínimo (ej: > 3) para no exponer datos bajos.

### 3b. El asistente lo menciona verbalmente
Sin cambios de UI, el asistente puede decir: *"Este kit es de los más pedidos esta semana, ¿te explico qué incluye?"*

- Implementación: incluir en el contexto RAG que se pasa al LLM una línea de popularidad del producto. Requiere agregar el conteo al `search_products` tool o al contexto de retrieval.

---

## 4. FOMO y Aversión a la Pérdida — Los datos existen, la señal no

El campo `status: OUT_OF_STOCK` existe pero solo muestra el producto como inactivo. No genera urgencia.

**Propuestas**:

### 4a. Stock bajo explícito en tarjeta
`"Solo 3 disponibles"` cuando el negocio configure una cantidad baja. Requiere el campo de inventario (ya identificado como próxima feature para RosmeLash). Una vez implementado el inventario, la tarjeta puede mostrar el conteo cuando sea ≤ 5 unidades.

### 4b. Slots escasos — el asistente ya tiene los datos
Cuando `get_available_slots` retorna pocos resultados (< 3 slots en los próximos 3 días), el asistente puede decir: *"Este horario tiene poca disponibilidad esta semana, ¿quieres que lo reserve ahora?"*

- Implementación: lógica condicional dentro del tool `get_available_slots` — retornar un campo `scarcity_signal: true` cuando el conteo sea bajo, y que el system prompt indique al LLM cómo usarlo.

### 4c. Urgencia de entrega configurable
El negocio puede agregar un knowledge document con texto como: *"Pedidos antes de las 5pm salen el mismo día."* El asistente lo incorpora en sus respuestas naturalmente.

- Implementación: sin nueva infraestructura — usa el pipeline RAG existente.

---

## 5. Ley de Hick — El click-to-chat ya es la mejor implementación posible

Este es el principio **mejor aplicado** en el diseño actual. El mecanismo `?preload=` reduce la conversación de ~10 mensajes a 4-5 porque el usuario nunca tiene que describir lo que quiere — el contexto llega precargado al abrir el chat.

**Gap pendiente: el usuario que entra directo al chat sin pasar por el grid.**

Cuando el usuario llega al chat sin contexto (URL directa, link compartido del chat), el asistente hace una pregunta abierta. Esto viola la Ley de Hick — demasiadas opciones implícitas.

**Propuesta**: Si no hay `preload` en la sesión, el asistente abre con opciones concretas:
> *"¡Hola! Puedo ayudarte a [agendar una cita / ver nuestros productos / resolver dudas]. ¿Por dónde empezamos?"*

Los botones de respuesta rápida (quick replies) en el chat reducen la carga cognitiva a una sola decisión de un click.

- Implementación: botones de quick reply en la UI del chat (JS) + lógica en el backend para detectar primera interacción sin preload.

---

## 6. Efecto Zeigarnik — Conversaciones incompletas son pérdidas silenciosas

Si un usuario llega al catálogo, inicia una conversación con el asistente y cierra el browser antes de completar el pedido o la reserva, ese contexto existe en Redis (TTL 30 días) pero **ninguna de las partes lo sabe**.

**Propuestas por plazo**:

### Corto plazo (sin nueva infraestructura)
El asistente puede preguntar el teléfono o email antes de confirmar el pedido, incluso si no es estrictamente necesario para el `create_order` tool. Esto le da al negocio la posibilidad de hacer seguimiento manual.

### Mediano plazo (Fase 5 PWA — condicional)
Notificaciones push para conversaciones abandonadas. El plan de Fase 5 ya contempla esto explícitamente: `"Recordatorios de citas, estado de pedidos"`.

### Ya implementado implícitamente
La estructura conversacional transaccional ya usa Zeigarnik: `"Ya tengo tu producto → ahora necesito la dirección → ahora el teléfono..."`. Cada mensaje completado mantiene al usuario porque siente que está a un paso de terminar.

---

## Priorización por impacto vs esfuerzo

| # | Propuesta | Principio | Esfuerzo | Impacto |
|---|---|---|---|---|
| 1 | Badges de popularidad en tarjetas del grid | Prueba social | Bajo | Alto |
| 2 | Personalización por nombre al inicio del chat | Inversión (Hook) | Bajo | Medio-alto |
| 3 | Señales de escasez en slots via asistente | FOMO | Bajo | Alto |
| 4 | Quick replies en chat sin preload | Ley de Hick | Medio | Medio |
| 5 | Productos destacados rotatorios | Recompensa variable | Bajo | Medio |
| 6 | Stock bajo visible en tarjeta | FOMO | Medio (requiere inventario) | Alto |
| 7 | Seguimiento de conversaciones abandonadas | Zeigarnik | Alto (requiere Fase 5) | Alto |

Los items 1, 2 y 3 se pueden implementar sin nueva infraestructura, usando datos y modelos que ya existen en producción.
