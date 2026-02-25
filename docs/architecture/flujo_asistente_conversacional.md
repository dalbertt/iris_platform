# Flujo del Asistente Conversacional - Análisis Técnico

**Fecha**: 24 Feb 2026  
**Alcance**: Pipeline completo desde consulta HTTP hasta respuesta del LLM  
**Canales**: Chat Web (`/chat/{slug}`) y Telegram (webhook/polling)

---

## Resumen Ejecutivo

El asistente procesa cada mensaje del usuario a través de 8 fases secuenciales con un tiempo total de **2-3.5 segundos**. El pipeline es idéntico para Telegram y Chat Web, con diferencias solo en el punto de entrada y formato de respuesta.

**Costo por conversación**: ~$0.003 (5-8 mensajes)  
**Tiempo de respuesta**: 2-3.5s (análisis + retrieval + generación)  
**Herramientas disponibles**: 3 para citas, 2 para pedidos (selección dinámica según tipo de negocio)

---

## 1. Arquitectura General

```
Usuario envía mensaje
    ↓
[Endpoint] POST /api/v1/chat/send (Chat Web) o Telegram webhook
    ↓
[Validaciones] Rate limit + Business verificado + Chatbot activo
    ↓
[Contexto Redis] Recuperar historial completo (últimos 15 para LLM)
    ↓
[IntentAnalyzer] GPT-4o-mini → análisis ligero de intención (200-300ms)
    ↓
[RetrievalStrategy] Mapeo intención → config RAG (doc_types, k, filters)
    ↓
[RAG Service] ChromaDB multi-collection → recuperación vectorial (300-500ms)
    ↓
[UnifiedConversationWithTools] GPT-4o-mini + OpenAI Tools loop (1-2s)
    ├─ Análisis de cliente (stage/persona/sentiment) - INFERIDO desde IntentAnalyzer
    ├─ Generación de respuesta conversacional
    └─ Ejecución de herramientas determinísticas (loop hasta 10 iteraciones)
    ↓
[Guardar contexto] Redis → historial completo sin límite + respuesta asistente
    ↓
[Respuesta] JSON → cliente (Chat Web) o Telegram API
```

---

## 2. Fase 1: Punto de Entrada

### Chat Web
- **Endpoint**: `POST /api/v1/chat/send`
- **Archivo**: `app/api/endpoints/webapp_chat.py`
- **Payload**: `ChatMessageRequest` (session_id, business_id, message)
- **Rate limit**: 10 mensajes/minuto por sesión

### Telegram
- **Endpoint**: `POST /telegram-webhook/{business_id}` (webhooks) o long polling
- **Archivo**: `app/api/endpoints/telegram_webhook.py` / `telegram_bot.py`
- **Identificador**: chat_id de Telegram

**⏱ Tiempo**: <10ms (validaciones)

---

## 3. Fase 2: Recuperación de Contexto

**Servicio**: `conversation_context_service` (Redis)  
**Key pattern**: `conversation_context:webapp_{session_id}_{business_id}` (Chat Web) o `conversation_context:{chat_id}` (Telegram)  
**TTL**: 24 horas

**Recuperación dual**:
- **Historial completo**: Todos los mensajes guardados (para UI completa)
- **Contexto para LLM**: Solo últimos **15 mensajes** (balance contexto/eficiencia)

**Formato almacenado**:
```json
[
  {"role": "user", "content": "...", "timestamp": 1708766400.0},
  {"role": "assistant", "content": "...", "timestamp": 1708766402.5}
]
```

**⏱ Tiempo**: 5-10ms (Redis local)

**📝 Nota**: Se mantiene TODO el historial en Redis pero el LLM solo procesa los últimos 15 mensajes. Esto evita sobrecarga de contexto en conversaciones largas sin perder visibilidad para el frontend.

---

## 4. Fase 3: Análisis de Intención (IntentAnalyzer)

**Servicio**: `IntentAnalyzer` (`app/services/intent_analyzer.py`)  
**Modelo**: GPT-4o-mini (temperatura=0.0, respuesta JSON estructurada)  
**Propósito**: Análisis PRE-retrieval para optimizar búsqueda RAG

**Input**:
- Mensaje actual del usuario
- Últimos 2-3 mensajes de contexto (no todo el historial)

**Output** (`IntentAnalysis`):
```python
{
  "intention": str,           # ej: "agendar_cita", "consultar_productos"
  "entities": {               # Entidades extraídas
    "service": str,
    "employee": str,
    "date": str,
    "time": str,
    "product": str
  },
  "expanded_query": str,      # Query optimizada para embeddings
  "confidence": float,        # 0.0 - 1.0
  "reasoning": str            # Explicación del análisis
}
```

**Intenciones soportadas**:
- **Servicios**: `consultar_servicios`, `solicitar_info_servicio`, `agendar_cita`, `consultar_disponibilidad`, `comparar_opciones`, `pregunta_precio`, `modificar_cita`, `consultar_cita`
- **Productos**: `consultar_productos`, `pedir_producto`, `consultar_pedido`, `consultar_catalogo`
- **General**: `saludo`, `agradecimiento`, `despedida`, `queja`, `pregunta_general`

**⏱ Tiempo**: 200-300ms (GPT-4o-mini es rápido)

**💡 Optimización aplicada**: Temperatura=0 para respuestas determinísticas, timeout=10s, max_retries=2

---

## 5. Fase 4: Estrategia de Recuperación (RetrievalStrategy)

**Servicio**: `get_retrieval_config()` + `enrich_config_with_entities()`  
**Archivo**: `app/services/retrieval_strategy.py`  
**Propósito**: Mapear intención → configuración RAG óptima

**Mapeo intención → config**:
```python
"agendar_cita": RetrievalConfig(
    doc_types=["employee", "service"],
    k=7,
    metadata_filters={"requires_appointment": True},
    k_distribution={"employee": 4, "service": 3}
)

"pedir_producto": RetrievalConfig(
    doc_types=["product"],
    k=5,
    metadata_filters={"status": "ACTIVE"},
    k_distribution={"product": 5}
)
```

**Enriquecimiento con entidades**:
- Si `entities["service"]`: `metadata_filters["service_name"] = "Corte de pelo"`
- Si `entities["employee"]`: `metadata_filters["employee_name"] = "María"`

**Decisión de skip retrieval**:
- Saludos/despedidas: `skip_retrieval=True` (no consume recursos de ChromaDB)

**⏱ Tiempo**: <5ms (puro código Python, sin I/O)

---

## 6. Fase 5: Recuperación Vectorial (RAG Service)

**Servicio**: `rag_service.retrieve_from_vector_db()`  
**Archivo**: `app/services/rag_service.py`  
**Vector DB**: ChromaDB (local en `chroma_db/business_{id}/`)  
**Embeddings**: OpenAI `text-embedding-3-small`

**Collections aisladas por tipo**:
- `services_{business_id}`: Servicios del catálogo
- `employees_{business_id}`: Profesionales y sus especialidades
- `products_{business_id}`: Productos con variantes
- `knowledge_{business_id}`: Documentos FAQ, políticas

**Búsqueda multi-collection**:
1. Para cada `doc_type` en `retrieval_config.doc_types`:
   - Obtener vector_store específico de la collection
   - Ejecutar `similarity_search(query, k=k_target, filter=metadata_filters)`
   - Agregar resultados a lista combinada
2. Limitar al `k` total configurado
3. Ordenar por relevancia (score de similitud)

**Ejemplo consulta "agendar cita"**:
```python
# Búsqueda en employees_{1}: k=4
# Búsqueda en services_{1}: k=3
# Total: 7 documentos recuperados
```

**⏱ Tiempo**: 300-500ms (depende de k y número de collections)

**📝 Nota**: Las collections ya están filtradas por tipo, no hay post-procesamiento. Los `metadata_filters` adicionales se aplican DURANTE la búsqueda (ej: `requires_appointment=true`).

---

## 7. Fase 6: Procesamiento con OpenAI Tools

**Servicio**: `UnifiedConversationWithTools.process_message_with_tools()`  
**Archivo**: `app/services/unified_conversation_with_tools.py`  
**Modelo**: GPT-4o-mini (temperatura=0.3, max_tokens=1500)

### 7.1 Sub-fase: Análisis de Cliente (stage/persona)

**Método**: `_analyze_customer()` — INFERENCIA sin llamadas adicionales a OpenAI

Ahora se infiere directamente desde el `IntentAnalysis` del paso 3:

**Mapeo intención → stage**:
- `consultar_servicios`, `consultar_productos`, `consultar_catalogo` → `discovery`
- `agendar_cita`, `pedir_producto` → `intent`
- `consultar_cita`, `consultar_pedido` → `post_booking`

**Mapeo intención → persona**:
- `consultar_*` → `exploradora` (busca información)
- `agendar_*`, `pedir_*` → `facilitadora` (quiere acción)
- `modificar_*`, `consultar_cita` → `coordinadora` (organiza)

**Output**:
```python
{
  "stage": str,              # discovery | intent | confirmation | post_booking
  "persona": str,            # exploradora | facilitadora | coordinadora
  "intention": str,          # reutilizado del IntentAnalyzer
  "sentiment_score": float,  # inferido de confidence
  "tone": str,               # amigable | profesional | urgente
  # ... más campos para contexto conversacional
}
```

**⏱ Tiempo**: <1ms (sin llamadas a LLM, pura lógica Python)

**💡 Optimización crítica**: Antes se hacía una llamada adicional a GPT-4o-mini (~200ms). Ahora se infiere del IntentAnalyzer existente.

---

### 7.2 Sub-fase: Construcción del System Prompt

**Método**: `_build_conversation_prompt()`

El prompt se adapta dinámicamente según:
1. **Tipo de negocio** (SERVICE, PRODUCTS, MIXED)
2. **Intención del cliente** (stage/persona/tono)
3. **Documentos recuperados** (servicios, empleados, productos, knowledge)

**Estructura del prompt**:

```
═════════════════════════════════════════════════════
IDENTIDAD
═════════════════════════════════════════════════════
- SERVICE: "Eres Iris, asistente de [negocio]. Agendas citas."
- PRODUCTS: "Eres Iris, asistente de [tienda]. Tomas pedidos."
- MIXED: "Eres Iris. Agendas citas Y tomas pedidos."

═════════════════════════════════════════════════════
HERRAMIENTAS DISPONIBLES
═════════════════════════════════════════════════════
- SERVICE: 3 tools (check_availability, get_available_slots, create_appointment)
- PRODUCTS: 2 tools (search_products, create_order)
- MIXED: 5 tools (todos los anteriores)

═════════════════════════════════════════════════════
INFORMACIÓN DEL NEGOCIO
═════════════════════════════════════════════════════
- SERVICIOS DISPONIBLES: [retrieved_documents tipo "service"]
- PROFESIONALES: [retrieved_documents tipo "employee"]
- PRODUCTOS DISPONIBLES: [retrieved_documents tipo "product"]
- BASE DE CONOCIMIENTO: [retrieved_documents tipo "knowledge"]
- DATOS GENERALES: [info de Business desde DB]

═════════════════════════════════════════════════════
CONTEXTO TEMPORAL (cached daily)
═════════════════════════════════════════════════════
- Fecha actual: 2026-02-24
- Día: lunes
- Hora: 14:30
- Referencia próximos 7 días con nombres en español

═════════════════════════════════════════════════════
FLUJO CONVERSACIONAL (adaptado a tipo de negocio)
═════════════════════════════════════════════════════
- SERVICE: "NUNCA confirmes cita sin check_availability primero"
- PRODUCTS: "NUNCA inventes precios, usa search_products"
- MIXED: "Identifica si quiere CITA o PEDIDO, usa tools correctas"

═════════════════════════════════════════════════════
TONO Y ESTILO (adaptado a persona)
═════════════════════════════════════════════════════
- exploradora: Amigable, sin presión, preguntas abiertas
- facilitadora: Directa, acción, eficiente
- coordinadora: Confirma detalles, organizada
```

**💡 Optimizaciones implementadas**:
1. **Cache temporal diario**: Fechas próximas 7 días pre-calculadas (no se recalcula en cada mensaje)
2. **Selección dinámica de tools**: Solo se exponen al LLM las herramientas relevantes según `business_type`
3. **Docs condicionales**: Secciones de productos/servicios/empleados filtradas según tipo de negocio

---

### 7.3 Sub-fase: Loop de Ejecución de Tools

**Límite**: Máximo 10 iteraciones (previene loops infinitos)

**Flujo de ejecución**:

```
┌─────────────────────────────────────────┐
│ Llamar a GPT-4o-mini con tools          │
│ (messages + system_prompt + ALL_TOOLS)  │
└─────────────┬───────────────────────────┘
              │
              ▼
    ¿Modelo solicitó tool_calls?
              │
      ┌───────┴───────┐
      │ NO            │ SÍ
      │               │
      ▼               ▼
  Retornar      Ejecutar cada tool:
  respuesta     - parse tool_name + args
  final         - execute_tool() → JSON result
                - agregar mensaje "tool" con resultado
                - CONTINUAR loop (siguiente iteración)
                      │
                      └──────┐
                             │
                   ┌─────────▼─────────┐
                   │ Modelo procesa     │
                   │ resultados de      │
                   │ herramientas       │
                   └─────────┬──────────┘
                             │
                       Siguiente iteración
```

**Ejemplo real - agendar cita**:

```
Iteración 1:
  User: "Quiero turno para mañana a las 10am"
  LLM → tool_call: check_availability(date="2026-02-25", time="10:00", service_id=5)
  Result: {"available": true, "employee_name": "María López"}

Iteración 2:
  LLM procesa: "El horario está disponible con María"
  LLM → tool_call: create_appointment(...)
  Result: {"success": true, "confirmation_code": "APT-000042"}

Iteración 3:
  LLM procesa: "Cita creada exitosamente"
  LLM → NO tool_calls
  Respuesta final: "¡Listo! Tu cita está confirmada para mañana a las 10am con María. Tu código es APT-000042."
```

**Herramientas disponibles por tipo de negocio**:

| Tool | SERVICE | PRODUCTS | MIXED | Tiempo ejecución |
|------|---------|----------|-------|------------------|
| `check_availability` | ✅ | ❌ | ✅ | 50-100ms (query BD) |
| `get_available_slots` | ✅ | ❌ | ✅ | 100-200ms (query + join) |
| `create_appointment` | ✅ | ❌ | ✅ | 80-150ms (INSERT + notificación) |
| `search_products` | ❌ | ✅ | ✅ | 40-80ms (SQL LIKE) |
| `create_order` | ❌ | ✅ | ✅ | 100-180ms (INSERT + cálculos) |

**⏱ Tiempo total fase 6**: 1-2.5 segundos (depende de número de iteraciones y tools ejecutadas)

**📝 Notas importantes**:
- Las tools son **determinísticas**: ejecutan acciones reales en BD
- El LLM decide **cuándo** y **con qué argumentos** llamarlas
- Los resultados de las tools se agregan como mensajes de tipo `"tool"` al contexto
- El loop continúa hasta que el LLM retorna respuesta sin `tool_calls`

---

## 8. Fase 7: Guardado de Contexto

**Servicio**: `conversation_context_service.save_context()`  
**Storage**: Redis (key: `conversation_context:{chat_id}`)  
**TTL**: 24 horas

**Datos guardados**:
```python
full_context = [
  # ... historial previo ...
  {"role": "user", "content": mensaje_actual, "timestamp": 1708766400.0},
  {"role": "assistant", "content": respuesta_generada, "timestamp": 1708766403.5}
]
```

**Parámetro**: `max_messages=-1` → guardar TODO el historial sin límite

**⏱ Tiempo**: 5-10ms (Redis local)

---

## 9. Fase 8: Respuesta al Cliente

### Chat Web
**Response**: `ChatMessageResponse` (JSON)
```json
{
  "response": "¡Listo! Tu cita está confirmada...",
  "timestamp": "2026-02-24T14:30:45-05:00",
  "message_id": "msg_1708766445123_a4f2c8d1",
  "conversation_ended": false
}
```

**Formato**: Markdown convertido a texto plano (sin sintaxis `**bold**`, `*italics*`)

### Telegram
**Response**: Llamadas a Telegram Bot API
- `bot.send_message(chat_id, text)`
- Markdown preservado (Telegram lo renderiza nativamente)

**⏱ Tiempo**: 100-200ms (HTTP a Telegram API o respuesta JSON local)

---

## 10. Diferencias Productos vs Servicios

| Aspecto | SERVICIOS | PRODUCTOS |
|---------|-----------|-----------|
| **Intenciones** | `agendar_cita`, `consultar_disponibilidad` | `pedir_producto`, `consultar_productos` |
| **Retrieval** | `["employee", "service"]` | `["product"]` |
| **Tools disponibles** | 3 (availability + create_appointment) | 2 (search_products + create_order) |
| **System prompt** | "Agendas citas, verifica disponibilidad real" | "Tomas pedidos, calcula totales con entrega" |
| **Datos capturados** | Servicio, fecha, hora, empleado, nombre, teléfono | Producto, cantidad, zona entrega, dirección, teléfono |
| **Validación crítica** | `check_availability` ANTES de `create_appointment` | `search_products` para confirmar precio ANTES de `create_order` |
| **Collections ChromaDB** | `services_{id}`, `employees_{id}` | `products_{id}` |
| **Cálculos adicionales** | Duración del servicio | Subtotal + costo entrega por zona |

**Negocios MIXED**: Activan TODAS las intenciones, tools y collections. El LLM identifica la intención del cliente y elige el flujo correcto.

---

## 11. Tiempos de Respuesta Desglosados

| Fase | Subsistema | Tiempo promedio | Observaciones |
|------|------------|-----------------|---------------|
| 1 | Validaciones | 5-10ms | Rate limit + queries BD |
| 2 | Contexto Redis | 5-10ms | Redis local, clave indexada |
| 3 | IntentAnalyzer | **200-300ms** | GPT-4o-mini, JSON mode |
| 4 | RetrievalStrategy | <5ms | Puro Python, sin I/O |
| 5 | RAG ChromaDB | **300-500ms** | Multi-collection, k=5-10 |
| 6.1 | Análisis cliente | <1ms | Inferencia lógica, sin LLM |
| 6.2 | System prompt | 10-20ms | Formateo docs + cache temporal |
| 6.3 | OpenAI Tools loop | **1-2.5s** | 1-3 iteraciones típicas |
| 7 | Guardar contexto | 5-10ms | Redis SET |
| 8 | Respuesta HTTP/Telegram | 100-200ms | I/O de red |
| **TOTAL** | | **2-3.5s** | Sin herramientas: ~2s / Con herramientas: ~3.5s |

**Breakdown de costos OpenAI** (por mensaje):
- IntentAnalyzer: ~$0.0003 (500 tokens prompt + 100 tokens respuesta)
- UnifiedConversationWithTools: ~$0.0015-0.0025 (1500-2500 tokens prompt + 300-500 respuesta)
- **Total por mensaje**: ~$0.002-0.003

**Conversación completa** (5-8 mensajes): **$0.010-0.024**

---

## 12. Oportunidades de Optimización

### 12.1 Optimizaciones YA Implementadas ✅

1. **Cache de contexto temporal** (fechas próximas 7 días)
   - Antes: recalculaba en cada mensaje (~5ms)
   - Ahora: pre-calculado una vez al día (~0ms)

2. **Análisis de cliente sin LLM adicional**
   - Antes: llamada extra a GPT-4o-mini (~200ms)
   - Ahora: inferencia desde IntentAnalyzer (~0ms)
   - **Ahorro**: 200ms + $0.0003 por mensaje

3. **Selección dinámica de tools por business_type**
   - Antes: 5 tools expuestas siempre
   - Ahora: 2-3 tools relevantes según tipo
   - **Beneficio**: Reduce tokens del system prompt (~150 tokens = ~5% más rápido)

4. **Historial dual** (completo para UI, últimos 15 para LLM)
   - Evita sobrecarga de contexto en conversaciones largas
   - **Ahorro**: ~$0.001 por mensaje en conversaciones >20 mensajes

5. **Multi-collection en ChromaDB**
   - Antes: búsqueda en collection única + filtros post-retrieval
   - Ahora: búsqueda directa en collections separadas
   - **Ganancia**: ~100-150ms en retrieval

---

### 12.2 Optimizaciones Pendientes (Impacto Alto) 🎯

#### A. Paralelizar IntentAnalyzer + RAG Retrieval

**Problema actual**: Flujo secuencial
```
IntentAnalyzer (300ms) → RetrievalStrategy (5ms) → RAG (500ms)
Total: 805ms
```

**Propuesta**: Ejecutar análisis + retrieval en paralelo
```python
async def process_message_optimized(...):
    # Lanzar ambos concurrentemente
    intent_task = asyncio.create_task(intent_analyzer.analyze_light(...))
    rag_task = asyncio.create_task(rag_service.retrieve_baseline(...))  # búsqueda base
    
    intent_analysis, base_docs = await asyncio.gather(intent_task, rag_task)
    
    # Refinar retrieval si la intención lo requiere (casos edge)
    if needs_refinement(intent_analysis):
        refined_docs = await rag_service.retrieve_targeted(...)
        docs = combine(base_docs, refined_docs)
    else:
        docs = base_docs
```

**Ganancia estimada**: 250-350ms (casi 40% más rápido en fase pre-LLM)  
**Riesgo**: Medio (puede recuperar documentos irrelevantes si la intención no coincide con baseline)  
**Mitigación**: Usar intención "consultar_servicios" como baseline (cubre 60% de los casos)

---

#### B. Búsqueda de Productos con ChromaDB en lugar de SQL LIKE

**Problema actual**: `search_products` tool usa SQL `ILIKE`
```sql
WHERE name ILIKE '%vestido%' OR description ILIKE '%vestido%'
```

**Propuesta**: Usar embeddings en ChromaDB como otros doc_types
```python
# Búsqueda semántica en products_{business_id}
vector_store.similarity_search(
    query="vestido rojo manga larga",
    k=5,
    filter={"status": "ACTIVE"}
)
```

**Ganancia estimada**: 
- Mejor precisión semántica (encuentra "blusa carmesí" cuando buscan "vestido rojo")
- Tiempo similar (~40-80ms) pero más relevante
- Consistencia arquitectónica (todo RAG usa ChromaDB)

**Esfuerzo**: Bajo (ya existe la infraestructura, solo cambiar implementación del tool)

**⚠️ Nota**: Ya implementado en retrieval pipeline principal. Pendiente en `search_products` tool.

---

#### C. Streaming de Respuestas (Server-Sent Events)

**Problema actual**: Cliente espera 2-3.5s para ver la primera palabra

**Propuesta**: Usar streaming de OpenAI
```python
stream = await client.chat.completions.create(
    model="gpt-4o-mini",
    messages=messages,
    tools=ALL_TOOLS,
    stream=True  # 🔥 Activar streaming
)

async for chunk in stream:
    if chunk.choices[0].delta.content:
        yield chunk.choices[0].delta.content  # SSE al frontend
```

**Beneficio UX**: 
- Tiempo a primera palabra: **200-400ms** (vs 2-3.5s actual)
- Percepción de velocidad: "instantánea"
- Reduce bounce rate en esperas largas

**Desafío técnico**:
- Tools NO son compatibles con streaming (OpenAI API limitation)
- Solución híbrida:
  1. Si intención requiere tools → respuesta completa (actual)
  2. Si intención es informativa → streaming puro
- Frontend necesita manejar SSE (EventSource API)

**Esfuerzo**: Medio-Alto (requiere cambios en endpoint + frontend + lógica condicional)

---

#### D. Cache de Prompts Frecuentes (Redis)

**Observación**: Consultas comunes se repiten entre clientes
- "¿Qué servicios ofrecen?"
- "¿Cuánto cuesta [servicio]?"
- "¿Tienen disponible hoy?"

**Propuesta**: Cache L2 para consultas no-personalizadas
```python
cache_key = f"response_cache:{business_id}:{normalized_query_embedding}"

# Verificar cache antes de LLM
cached_response = redis.get(cache_key)
if cached_response:
    return cached_response  # TTL: 1 hora

# Si no hay cache → procesar normalmente
response = await unified_conversation_with_tools.process_message(...)

# Guardar en cache solo si no ejecutó tools personalizadas
if not response["tools_executed"]:
    redis.setex(cache_key, 3600, response)
```

**Ganancia**: 
- Consultas cacheadas: **<50ms** (vs 2-3.5s)
- Ahorro: $0.002-0.003 por hit de cache
- Hit rate estimado: 15-25% de consultas

**Riesgo**: Respuestas desactualizadas (mitigado con TTL corto de 1 hora)

---

#### E. Pre-warm de ChromaDB en Startup

**Problema**: Primera consulta a cada collection es más lenta (~800ms vs ~400ms subsiguientes)

**Propuesta**: Pre-cargar collections en memoria al iniciar FastAPI
```python
@app.on_event("startup")
async def warmup_chromadb():
    businesses = db.query(Business).filter(Business.chatbot_enabled == True).all()
    for business in businesses:
        for doc_type in ["service", "employee", "product", "knowledge"]:
            vector_store = rag_service.get_vector_store(business.id, doc_type)
            # Dummy query para cargar índice en memoria
            _ = vector_store.similarity_search("warmup", k=1)
    logger.info(f"ChromaDB pre-warmed para {len(businesses)} negocios")
```

**Ganancia**: Primera consulta ~400ms más rápida (solo afecta al primer usuario post-deploy)  
**Trade-off**: Startup time +5-10s (aceptable en deploy, no afecta a usuarios)

---

### 12.3 Optimizaciones Futuras (Impacto Medio) 🔄

#### F. Modelo más pequeño para IntentAnalyzer

Probar `gpt-4o-mini` vs `gpt-3.5-turbo` para análisis ligero
- Potencial ganancia: 50-100ms
- Potencial ahorro: 40% en costo de IntentAnalyzer
- Riesgo: Menor precisión en intenciones ambiguas

#### G. Embeddings locales (Sentence Transformers)

Reemplazar OpenAI embeddings con modelo local (ej: `paraphrase-multilingual-MiniLM-L12-v2`)
- Ganancia: Sin latencia de red (~50-100ms), sin costo por embedding
- Trade-off: Menor calidad semántica, requiere GPU/CPU dedicado

#### H. Quantización de ChromaDB

Usar `ScalarQuantizer` para reducir tamaño de índices
- Ganancia: Menor uso de RAM (~50%), búsquedas ~10-20% más rápidas
- Trade-off: Pérdida de precisión ~2-3% en relevancia

---

## 13. Resumen de Optimizaciones

| Optimización | Ganancia tiempo | Ahorro costo | Esfuerzo | Prioridad |
|--------------|-----------------|--------------|----------|-----------|
| ✅ Cache temporal (implementado) | ~5ms | - | Bajo | - |
| ✅ Análisis sin LLM extra (implementado) | ~200ms | ~$0.0003/msg | Bajo | - |
| ✅ Historial dual (implementado) | Variable | ~$0.001/msg | Medio | - |
| 🎯 Paralelizar Intent+RAG | **250-350ms** | - | Medio | **Alta** |
| 🎯 ChromaDB en search_products | ~0ms (mejora precisión) | - | Bajo | Alta |
| 🎯 Streaming SSE | **1.5-2.5s** (percibidos) | - | Alto | Media |
| 🔄 Cache Redis L2 | ~2s (en hits) | ~$0.002/hit | Alto | Media |
| 🔄 Pre-warm ChromaDB | ~400ms (solo primera) | - | Bajo | Baja |

**Meta realista**: Con paralelización + ChromaDB products, reducir tiempo promedio de **2.5s → 1.8-2s** (~30% mejora)

---

## 14. Recomendaciones Finales

### Mantenimiento de Calidad

1. **Monitoring crítico**:
   - Tiempo por fase (alertas si >threshold)
   - Tasa de ejecución de tools (detectar loops)
   - Cache hit rate (Redis L2 si se implementa)

2. **Testing de regresión**:
   - Test suite de intenciones complejas (ej: "quiero turno mañana pero si no hay pasado")
   - Validar que tools se ejecutan en orden correcto
   - Verificar que negocios MIXED usan tools apropiadas según intención

3. **Auditoría de prompts**:
   - Revisar cada 2 semanas los system prompts
   - A/B testing de variaciones de tono
   - Feedback loop: analizar conversaciones que terminan sin acción

### Escalabilidad

- **Actual**: ~50 conversaciones/día → cómodo
- **Threshold crítico**: ~500 conversaciones/día → considerar:
  - Separar ChromaDB a servidor dedicado
  - Redis Cluster para contextos
  - Rate limiting más agresivo (5 msg/min)

### Costos

- **Actual**: $80-120/mes con 20 negocios activos
- **Con optimizaciones**: $60-90/mes (ahorro ~25% por análisis sin LLM extra + cache L2)

---

**Documento generado**: 24 Feb 2026  
**Próxima revisión**: Post-implementación de optimizaciones A y B  
**Contacto técnico**: Ver `docs/architecture/` para diagramas detallados
