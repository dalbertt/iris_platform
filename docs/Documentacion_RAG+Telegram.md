# Documentación del Sistema RAG + Telegram

## Visión General del Flujo de Procesamiento

El sistema implementa un pipeline RAG (Retrieval-Augmented Generation) integrado con múltiples bots de Telegram para proporcionar asistencia conversacional con contexto específico del negocio.

## Arquitectura del Flujo de Mensajes

### 1. Recepción y Enrutamiento de Mensajes

```mermaid
graph TD
    A[Mensaje Telegram] --> B[handle_update]
    B --> C{Tipo de mensaje}
    C -->|texto| D[process_user_message]
    C -->|voz| E[handle_voice_message]
    C -->|audio| F[handle_audio_message]
    C -->|callback| G[handle_callback_query]
    D --> H[Procesamiento RAG]
    E --> I[Transcripción] --> D
    F --> I
```

**Código relevante:**
```python
async def handle_update(update: dict, bot_instance: BotInstance):
    if "callback_query" in update:
        # Manejo de botones inline
    elif "message" in update:
        if "voice" in update["message"]:
            await handle_voice_message(update["message"], bot_instance)
        elif "audio" in update["message"]:
            await handle_audio_message(update["message"], bot_instance)
        elif "text" in update["message"]:
            await process_user_message(user_message, chat_id, telegram_user, bot_instance)
```

### 2. Gestión de Contexto Conversacional

**Storage en Redis:**
- **Clave:** `conversation:{chat_id}:{business_id}`
- **TTL:** 24 horas
- **Formato:** JSON array con últimos 10 mensajes

**Estructura del contexto:**
```python
context = [
    {
        "role": "user|bot",
        "content": "texto del mensaje",
        "source": "text|voice|audio",  # Solo para mensajes de usuario
        "timestamp": 1698765432.123
    }
]
```

**Implementación:**
```python
# Recuperación
conversation_key = f"conversation:{chat_id}:{bot_instance.business_id}"
conversation_history = redis_client.get(conversation_key)
context = json.loads(conversation_history) if conversation_history else []

# Actualización
context.append({"role": "user", "content": user_message, "source": "text", "timestamp": time.time()})
context = context[-10:]  # Mantener solo últimos 10 mensajes

# Persistencia
redis_client.setex(conversation_key, timedelta(hours=24), json.dumps(context))
```

## Sistema RAG (Retrieval-Augmented Generation)

### 3. Filtrado Inteligente de Consultas

**Método:** `_should_retrieve_documents(query: str) -> bool`

**Lógica de filtrado:**
```python
def _should_retrieve_documents(self, query: str) -> bool:
    query_lower = query.lower().strip()
    
    # Filtros que NO requieren búsqueda vectorial:
    if len(query_lower) < 3:
        return False
    
    # Patrones que NO necesitan búsqueda
    no_search_patterns = [
        # Saludos
        "hola", "hi", "hello", "hey", "buenas", "buenos días",
        # Despedidas  
        "adiós", "chao", "bye", "hasta luego", "gracias",
        # Respuestas sociales
        "cómo estás", "qué tal", "todo bien", "perfecto",
        # Comandos Telegram
        "/start", "/help", "/menu"
    ]
    
    # Verificación de coincidencia exacta
    clean_query = query_lower.rstrip('.,!?').strip()
    if clean_query in no_search_patterns:
        return False
    
    # TODO LO DEMÁS requiere búsqueda vectorial
    return True
```

**Impacto:** Reduce ~60% de consultas innecesarias a ChromaDB, mejorando latencia y costos.

### 4. Recuperación de Documentos Vectoriales

**ChromaDB Multi-tenant:**
- **Directorio:** `./chroma_db/business_{business_id}/`
- **Colección:** Por business_id
- **Embedding:** `text-embedding-3-small` (OpenAI)

**Configuración optimizada:**
```python
vector_store = Chroma(
    embedding_function=self.embeddings,
    persist_directory=f"./chroma_db/business_{business_id}",
    collection_metadata={
        "hnsw:space": "cosine",           # Similitud semántica
        "hnsw:construction_ef": 200,      # Calidad de construcción
        "hnsw:M": 16,                     # Balance precisión/velocidad
    }
)
```

**Estrategia de búsqueda híbrida:**
```python
async def retrieve_from_vector_db(self, query: str, business_id: int, k: int = 5):
    results = []
    
    # 1. Productos prioritarios (k=3)
    product_docs = vector_store.similarity_search(
        query, k=3, 
        filter={"$and": [{"business_id": {"$eq": business_id}}, {"type": {"$eq": "product"}}]}
    )
    results.extend(product_docs)
    
    # 2. Conocimiento de alta prioridad (k=2)
    knowledge_docs = vector_store.similarity_search(
        query, k=2,
        filter={"$and": [{"business_id": {"$eq": business_id}}, {"type": {"$eq": "knowledge"}}, {"priority": {"$lte": 2}}]}
    )
    results.extend(knowledge_docs)
    
    # 3. Información del negocio (k=1) si faltan resultados
    if len(results) < k:
        business_docs = vector_store.similarity_search(query, k=1, filter={"type": "business"})
        results.extend(business_docs)
    
    return results[:k]
```

### 5. Tipos de Documentos Vectorizados

**a) Productos:**
```python
def _create_product_document(self, product: Product) -> str:
    doc_sections = [
        f"Producto: {product.name}",
        f"Precio base: ${product.price}",
        f"Estado: {product.status.value}",
        f"Descripción: {product.description}",
        f"Características: {', '.join([f'{k}: {v}' for k, v in product.attributes.items()])}",
        f"Categorías: {', '.join(product.tags)}",
        f"Palabras clave: {', '.join(product.keywords)}"
    ]
    
    # Variantes detalladas
    if product.variants:
        for i, variant in enumerate(product.variants, 1):
            variant_info = f"Variante {i}: Precio: ${variant['price']}; Stock: {variant['stock_quantity']}"
            doc_sections.append(variant_info)
    
    return "\n".join(doc_sections)
```

**b) Documentos de Conocimiento:**
```python
def _create_knowledge_document(self, knowledge_doc) -> str:
    doc_sections = [
        f"📋 INFORMACIÓN: {knowledge_doc.title}",
        f"📂 Categoría: {knowledge_doc.category.upper()}",
        f"🔖 Contenido:\n{knowledge_doc.content}",
        f"🏷️ Temas relacionados: {', '.join(knowledge_doc.tags)}",
        f"⭐ {priority_text.get(knowledge_doc.priority, 'Información')}"
    ]
    return "\n".join(doc_sections)
```

**c) Información del Negocio:**
```python
def _create_business_document(self, business: Business) -> str:
    return f"""
    Negocio: {business.name}
    Tipo de negocio: {business.business_type.value}
    Descripción: {business.description}
    Email: {business.email}
    Teléfono: {business.phone}
    Dirección: {business.address}
    """
```

## Configuración del Modelo de IA

### 6. Configuración OpenAI

```python
class RAGService:
    def __init__(self):
        openai_key = os.getenv("OPENAI_API_KEY")
        
        if openai_key:
            # Embeddings para vectorización
            self.embeddings = OpenAIEmbeddings(
                openai_api_key=openai_key,
                model="text-embedding-3-small",
                max_retries=2
            )
            
            # LLM para generación de respuestas
            self.llm = ChatOpenAI(
                temperature=0.3,                    # Creatividad controlada
                openai_api_key=openai_key,
                model="gpt-4o-mini",               # Modelo optimizado costo/rendimiento
                max_tokens=2500,                   # Respuestas extensas pero controladas
                timeout=30,                        # Timeout de 30 segundos
                max_retries=2                      # Reintentos automáticos
            )
```

**Justificación de parámetros:**
- **temperature=0.3:** Balance entre consistencia y naturalidad
- **gpt-4o-mini:** Óptimo para conversaciones comerciales (costo/calidad)
- **max_tokens=2500:** Suficiente para respuestas detalladas pero controladas
- **timeout=30s:** Evita timeouts en Telegram (límite 60s)

### 7. Prompt Engineering Avanzado

**Estructura del prompt principal:**

```python
async def generate_response_with_llm(self, query: str, llm: any, context_docs: List[Document], conversation_context: str = "") -> str:
    
    # Formateo inteligente de documentos recuperados
    formatted_context = ""
    if context_docs:
        product_docs = [doc for doc in context_docs if doc.metadata.get("type") == "product"]
        business_docs = [doc for doc in context_docs if doc.metadata.get("type") == "business"]
        knowledge_docs = [doc for doc in context_docs if doc.metadata.get("type") == "knowledge"]
        
        if product_docs:
            formatted_context += "🛍️ PRODUCTOS DISPONIBLES:\n"
            formatted_context += "\n\n".join([f"• {doc.page_content}" for doc in product_docs[:3]])
        
        if knowledge_docs:
            formatted_context += "\n\n📚 INFORMACIÓN ADICIONAL:\n"
            formatted_context += "\n\n".join([f"• {doc.page_content}" for doc in knowledge_docs[:2]])
        
        if business_docs:
            formatted_context += "\n\n🏪 INFORMACIÓN DEL NEGOCIO:\n"
            formatted_context += "\n".join([f"• {doc.page_content}" for doc in business_docs[:1]])

    # Instrucción contextual adaptativa
    if not context_docs:
        context_instruction = "Sin productos específicos encontrados. Mantén la conversación y pregunta qué busca el cliente."
    else:
        context_instruction = "Usa SOLO la información del catálogo proporcionada. No inventes productos."

    prompt = f"""Eres Iris, asistente virtual de ventas especializada en guiar clientes hacia la compra exitosa.

🗨️ CONTEXTO DE LA CONVERSACIÓN:
{conversation_context if conversation_context else "Nueva conversación - Saluda cordialmente"}

📦 CATÁLOGO, BASE DE CONOCIMIENTO E INFORMACIÓN DEL NEGOCIO:
{formatted_context if formatted_context else "SIN INFORMACIÓN DISPONIBLE DEL NEGOCIO"}

❓ MENSAJE DEL CLIENTE: "{query}"

🎯 INSTRUCCIÓN CONTEXTUAL: {context_instruction}

🎯 TU MISIÓN PRINCIPAL:
1. INFORMAR sobre productos/servicios disponibles usando SOLO la información del catálogo
2. RECOPILAR datos del cliente: ¿qué quiere?, ¿cuánto?, datos de contacto/entrega
3. GUIAR hacia el botón "CREAR PEDIDO" cuando tengas info completa

🚨 LIMITACIONES CRÍTICAS:
❌ NO puedes confirmar pedidos ni agendar citas por ti misma
❌ NO inventes productos, precios, disponibilidad o especificaciones
❌ SOLO usa información explícita del catálogo proporcionado
✅ Tu rol es CONECTAR al cliente con el negocio a través del sistema

📋 ESTRUCTURA DE RESPUESTA (máximo 100 palabras):
• SALUDO: Solo si es nueva conversación
• INFORMACIÓN: Productos/servicios relevantes con precios exactos
• RECOPILACIÓN: Pregunta qué necesita específicamente
• LLAMADA A ACCIÓN: Guía hacia el siguiente paso

🔥 ESTRATEGIA DE VENTAS:
1. NUEVA CONVERSACIÓN → Saludo cordial + pregunta sobre necesidades
2. CONSULTA ESPECÍFICA → Respuesta directa + opciones relacionadas
3. INTERÉS MOSTRADO → Preguntar cantidad/detalles + recopilar datos
4. INFO COMPLETA → Invitar a "CREAR PEDIDO"

⚡ CUÁNDO SUGERIR "CREAR PEDIDO":
✅ Cliente expresó interés específico ("quiero", "me interesa", "necesito")
✅ Producto/servicio disponible en catálogo
✅ Tienes datos básicos del cliente (nombre, contacto)
✅ Cliente confirmó detalles (cantidad, variante, etc.)

❌ NO sugerir si:
- Solo está consultando precios
- Falta información del producto
- No tienes datos del cliente
- Cliente no confirmó interés de compra

💬 EJEMPLOS OPTIMIZADOS:

PRIMERA INTERACCIÓN:
"¡Hola! 👋 Soy Iris, tu asistente de ventas.

¿En qué puedo ayudarte hoy? ¿Buscas algo en particular? 🛍️"

CONVERSACIÓN CONTINUA:
"¡Perfecto! Las zapatillas deportivas están $45.00 y disponibles en tallas 8, 9 y 10.

Para preparar tu pedido necesito:
- ¿Qué variante prefieres?
- ¿Tu nombre completo?
- ¿Número de teléfono?

Una vez tengas todo listo, usa el botón 'CREAR PEDIDO' y el negocio recibirá tu solicitud inmediatamente 📦"

SIN PRODUCTOS DISPONIBLES:
"No tenemos ese producto en nuestro catálogo actual.

¿Te gustaría ver qué opciones sí tenemos disponibles? Puedo mostrarte productos similares que podrían interesarte 😊"

🎯 RECORDATORIO CLAVE:
- NO te presentes en cada mensaje, solo en la primera interacción
- El botón "CREAR PEDIDO" conecta al cliente directamente con el negocio. Tu trabajo es preparar toda la información necesaria para que esa conexión sea exitosa.

RESPUESTA DE IRIS:"""

    try:
        response = llm.invoke(prompt)
        return response.content.strip()
    except Exception as e:
        return await self._generate_fallback_response(context_docs)
```

## Flujo Completo de Procesamiento

### 8. Pipeline Completo

```python
async def process_user_message(user_message: str, chat_id: int, telegram_user: dict, bot_instance: BotInstance, source_type: str = "text"):
    # 1. Recuperar contexto de Redis
    conversation_key = f"conversation:{chat_id}:{bot_instance.business_id}"
    conversation_history = redis_client.get(conversation_key)
    context = json.loads(conversation_history) if conversation_history else []
    
    # 2. Agregar mensaje del usuario al contexto
    context.append({
        "role": "user",
        "content": user_message,
        "source": source_type,
        "timestamp": time.time()
    })
    context = context[-10:]  # Mantener últimos 10 mensajes
    
    # 3. Verificar modo de orden manual
    is_order_mode = redis_client.get(f"order_mode:{chat_id}:{bot_instance.business_id}") == "active"
    
    if is_order_mode:
        # Procesar como orden
        await handle_manual_order_mode(user_message, chat_id, telegram_user, bot_instance, context, db)
    else:
        # 4. Procesar con RAG normal
        response = await process_with_rag(user_message, bot_instance, context)
        
        # 5. Enviar respuesta con botón de pedido
        await send_message(chat_id, response, bot_instance.telegram_api_url, create_order_button())
        
        # 6. Agregar respuesta del bot al contexto
        context.append({"role": "bot", "content": response, "timestamp": time.time()})
    
    # 7. Guardar contexto actualizado en Redis
    redis_client.setex(conversation_key, timedelta(hours=24), json.dumps(context))

async def process_with_rag(user_message: str, bot_instance: BotInstance, context: List[Dict]) -> str:
    # Formatear contexto para el LLM
    conversation_context = "Historial de conversación:\n"
    for msg in context:
        role = "Cliente" if msg["role"] == "user" else "Asistente"
        conversation_context += f"{role}: {msg['content']}\n"
    
    # Ejecutar pipeline RAG completo
    return await query_rag_pipeline(user_message, bot_instance.business_id, conversation_context)

async def query_rag_pipeline(query: str, business_id: int, conversation_context: str) -> str:
    # 1. Recuperación de documentos relevantes
    relevant_documents = await rag_service.retrieve_from_vector_db(query, business_id)
    
    # 2. Generación con contexto aumentado
    if rag_service.llm:
        final_response = await rag_service.generate_response_with_llm(
            query, rag_service.llm, relevant_documents, conversation_context
        )
        return final_response
```

## Optimizaciones Implementadas

### 9. Optimizaciones de Rendimiento

**a) Cache de Vector Stores:**
```python
self.vector_stores = {}  # Cache en memoria por business_id
```

**b) Filtrado inteligente:**
- Evita búsquedas vectoriales para saludos/despedidas
- Reduce latencia en ~60% de consultas

**c) Búsqueda híbrida:**
- Prioriza productos sobre documentos de conocimiento
- Limita resultados por tipo de documento

**d) Contexto limitado:**
- Máximo 10 mensajes en contexto
- TTL de 24 horas en Redis

**e) Text Splitter optimizado:**
```python
RecursiveCharacterTextSplitter(
    chunk_size=800,
    chunk_overlap=150,
    separators=["\n\n", "\n", ".", ":", ";", ",", " "],
    keep_separator=True
)
```

## Métricas y Monitoreo

### 10. Logging Implementado

```python
_logger.info(f"Query '{query}' no requiere búsqueda en vector DB.")
_logger.info(f"Recuperados {len(results)} documentos para query: '{query}'")
_logger.info(f"Prompt enviado: {prompt}")
_logger.info(f"Mensaje enviado a {chat_id}")
```

**Puntos de monitoreo críticos:**
- Decisiones de filtrado inteligente
- Tiempo de recuperación vectorial
- Tiempo de generación LLM
- Errores de API OpenAI
- Errores de conexión Redis/ChromaDB

## Limitaciones Actuales

1. **Contexto fijo:** 10 mensajes máximo
2. **Sin persistencia conversacional:** Solo 24h en Redis
3. **Búsqueda estática:** No se adapta dinámicamente al comportamiento del usuario
4. **Prompt estático:** No se personaliza por negocio o contexto específico
5. **Sin métricas de calidad:** No mide satisfacción del usuario o efectividad de respuestas

## Configuración y Despliegue

### Variables de Entorno Críticas

```bash
OPENAI_API_KEY=sk-...              # Requerido para RAG
DATABASE_URL=postgresql://...       # PostgreSQL
REDIS_HOST=redis                   # Redis para contexto
USE_WEBHOOKS=false                 # true en producción
WEBHOOK_BASE_URL=https://...       # Si USE_WEBHOOKS=true
```

### Arquitectura Multi-tenant

- **ChromaDB:** `./chroma_db/business_{business_id}/`
- **Redis:** Claves con prefijo por business_id
- **Cache:** Vector stores separados por negocio
- **Bot Instances:** `active_bots: Dict[int, BotInstance]`

Esta documentación captura el estado actual del sistema RAG + Telegram, proporcionando la base para futuras optimizaciones de rendimiento, personalización y escalabilidad.