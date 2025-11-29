# 📊 Informe Técnico: Sistema RAG Conversacional para Agendamiento de Servicios

**Fecha:** 29 de Noviembre de 2025  
**Plataforma:** Telegram SaaS Platform - Chatbot Conversacional  
**Enfoque:** Experiencia del Usuario desde el Chat  
**Versión del Sistema:** unified-conversation-service (Branch actual)

---

## 📋 Índice

1. [Resumen Ejecutivo](#resumen-ejecutivo)
2. [Arquitectura del Sistema RAG](#arquitectura-del-sistema-rag)
3. [Flujo de Conversación (Experiencia del Usuario)](#flujo-de-conversación-experiencia-del-usuario)
4. [Base de Datos Vectorial (ChromaDB)](#base-de-datos-vectorial-chromadb)
5. [Pipeline de Análisis y Respuesta](#pipeline-de-análisis-y-respuesta)
6. [Gestión de Contexto Conversacional](#gestión-de-contexto-conversacional)
7. [Sistema de Agendamiento Conversacional](#sistema-de-agendamiento-conversacional)
8. [Limitaciones y Áreas de Mejora](#limitaciones-y-áreas-de-mejora)
9. [Palabras Clave para Investigación](#palabras-clave-para-investigación)

---

## 🎯 Resumen Ejecutivo

### **Propósito del Sistema**
Plataforma SaaS multi-tenant que permite a negocios de belleza/bienestar crear chatbots conversacionales en Telegram con capacidad de:
- Responder consultas sobre servicios usando RAG (Retrieval-Augmented Generation)
- Analizar intenciones del cliente en tiempo real
- Agendar citas automáticamente mediante conversación natural
- Gestionar contexto conversacional de hasta 10 mensajes

### **Stack Tecnológico Actual**
- **LLM Principal:** GPT-4o (OpenAI) - Generación de respuestas conversacionales
- **LLM Análisis:** GPT-4o-mini (OpenAI) - Análisis pre-retrieval de intenciones (~200-300ms)
- **Embeddings:** text-embedding-3-small (OpenAI)
- **Vector DB:** ChromaDB (persistencia en disco, colección por negocio)
- **Contexto:** Redis (TTL 24h, máximo 10 mensajes)
- **Bot Framework:** python-telegram-bot 21.9
- **Backend:** FastAPI (async)

### **Métrica Clave de Usuario**
**Tiempo de respuesta típico:** 2-4 segundos (análisis + retrieval + generación + envío)

---

## 🏗️ Arquitectura del Sistema RAG

### **Componentes Principales**

```
┌─────────────────────────────────────────────────────────────────┐
│                    TELEGRAM USER (Cliente)                       │
└────────────────────────┬────────────────────────────────────────┘
                         │ Mensaje de texto/voz
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│              telegram_service.py (Routing Layer)                 │
│  • Procesa update de Telegram                                    │
│  • Detecta tipo (mensaje, callback, comando)                     │
│  • Extrae contexto conversacional de Redis                       │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│          intent_analyzer.py (Pre-Retrieval Analysis)             │
│  • Analiza intención con GPT-4o-mini (rápido, ~200ms)           │
│  • Extrae entidades: servicio, empleado, fecha, hora             │
│  • Expande query con contexto conversacional                     │
│  • Output: IntentAnalysis (intention, entities, expanded_query)  │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│       retrieval_strategy.py (RAG Configuration Router)           │
│  • Mapea intención → configuración de búsqueda                   │
│  • Define doc_types a buscar (service, employee, availability)   │
│  • Configura k (número de documentos)                            │
│  • Aplica filtros de metadata                                    │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│           rag_service.py (Vector Retrieval Engine)               │
│  • Ejecuta búsqueda semántica en ChromaDB                        │
│  • Usa expanded_query del intent analyzer                        │
│  • Aplica filtros dirigidos por intención                        │
│  • Recupera documentos relevantes ordenados por similitud        │
└────────────────────────┬────────────────────────────────────────┘
                         │ Documentos recuperados
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│   unified_conversation_service.py (Response Generation)          │
│  • Procesa mensaje con GPT-4o                                    │
│  • Analiza: etapa del cliente, intención, sentimiento            │
│  • Genera: mensajes conversacionales + booking_confirmation      │
│  • Decide: qué botones/acciones mostrar                          │
└────────────────────────┬────────────────────────────────────────┘
                         │
            ┌────────────┴────────────┐
            │                         │
            ▼                         ▼
┌───────────────────┐     ┌──────────────────────────┐
│ Booking Status:   │     │ Respuesta conversacional │
│ READY_TO_CREATE?  │     │ (1-3 mensajes divididos) │
└────────┬──────────┘     └─────────┬────────────────┘
         │ SÍ                        │
         ▼                           ▼
┌──────────────────────┐   ┌────────────────────────┐
│ Crear cita en BD     │   │ Enviar a Telegram con  │
│ + Notificar manager  │   │ timing natural (delays)│
└──────────────────────┘   └────────────────────────┘
```

---

## 💬 Flujo de Conversación (Experiencia del Usuario)

### **Escenario 1: Consulta de Servicios** ⏱️ ~2-3 seg

```
👤 Usuario: "Hola, qué servicios de pestañas tienen?"

🤖 Sistema:
  1️⃣ Análisis de intención (200ms)
     → Intención: consultar_servicios
     → Entidades: {service: "pestañas"}
     → Query expandida: "servicios extensiones pestañas disponibles"
  
  2️⃣ Configuración RAG
     → doc_types: ["service", "knowledge", "business"]
     → k_distribution: {service: 5, knowledge: 2, business: 1}
     → skip_retrieval: False
  
  3️⃣ Búsqueda vectorial en ChromaDB (300-500ms)
     → Recupera 8 documentos:
        • 5 servicios de pestañas con precios/duración
        • 2 documentos de conocimiento sobre técnicas
        • 1 info del negocio
  
  4️⃣ Generación con GPT-4o (1-2 seg)
     → Analiza: stage=discovery, persona=exploradora
     → Genera: 2 mensajes conversacionales
  
  5️⃣ Envío al usuario (500ms)
     → Mensaje 1: "¡Hola! 👋 Tenemos 3 tipos de extensiones..."
     → [Pausa 1.2s - indicador "escribiendo"]
     → Mensaje 2: "¿Te gustaría saber más sobre alguna?"

⏱️ Tiempo total: ~2.5 segundos
```

### **Escenario 2: Agendamiento de Cita** ⏱️ ~3-5 seg (con creación en BD)

```
👤 Usuario: "Quiero las extensiones clásicas para el martes a las 11"

🤖 Sistema:
  1️⃣ Análisis de intención (200ms)
     → Intención: agendar_cita
     → Entidades: {
         service: "extensiones clásicas",
         date: "martes",
         time: "11"
       }
     → Query expandida: "extensiones clásicas disponibilidad martes"
  
  2️⃣ Configuración RAG (intención: agendar_cita)
     → doc_types: ["availability", "employee", "service"]
     → k_distribution: {availability: 5, employee: 4, service: 3}
     → metadata_filters: {requires_appointment: True}
  
  3️⃣ Búsqueda vectorial (400ms)
     → Recupera:
        • 5 docs de disponibilidad (horarios semana)
        • 4 docs de empleados (Wendy, Gretel, etc.)
        • 3 docs de servicios (extensiones clásicas $45, 90min)
  
  4️⃣ Generación unificada con GPT-4o (1.5 seg)
     → Analiza:
        • stage: intent (decidido a agendar)
        • persona: facilitadora
        • booking_confirmation.status: PENDING (falta confirmación)
     → Genera: "Perfecto, te propongo: Martes 3 de diciembre a las 11:00. ¿Confirmamos?"
  
  5️⃣ Usuario responde: "Sí"
  
  6️⃣ Segunda llamada al LLM (1 seg)
     → Analiza contexto previo + "Sí"
     → booking_confirmation.status: READY_TO_CREATE
     → booking_confirmation.details: {
         service_name: "Extensiones Clásicas",
         date: "2025-12-03",
         time: "11:00",
         duration_minutes: 90
       }
  
  7️⃣ Orquestador de agendamiento (500ms)
     → Valida seguridad (fecha futura, confianza >80%)
     → Resuelve service_id desde nombre
     → Obtiene customer desde chat_id
     → Crea Appointment en PostgreSQL
     → Notifica al manager del negocio
  
  8️⃣ Respuesta final al usuario
     → "🎉 ¡Tu cita ha sido agendada exitosamente!"
     → [Detalles completos con número de reserva]

⏱️ Tiempo total ciclo completo: ~4-5 segundos
```

### **Escenario 3: Pregunta sobre Profesional** ⏱️ ~2 seg

```
👤 Usuario: "¿Wendy trabaja el viernes?"

🤖 Sistema:
  1️⃣ Análisis de intención (200ms)
     → Intención: preferencia_empleado
     → Entidades: {employee: "Wendy", date: "viernes"}
     → Query expandida: "disponibilidad horarios Wendy viernes"
  
  2️⃣ Configuración RAG
     → doc_types: ["employee", "service", "availability"]
     → k_distribution: {employee: 4, service: 2, availability: 2}
  
  3️⃣ Búsqueda vectorial (300ms)
     → Recupera documento de Wendy:
        "👤 Wendy González - Lashista
         🔧 SERVICIOS: Extensiones Clásicas, Volumen Ruso
         📅 DISPONIBILIDAD: Lunes a Viernes 09:00-18:00. Además: Sábados 09:00-14:00"
  
  4️⃣ Generación (1 seg)
     → "Sí, Wendy trabaja el viernes de 9am a 6pm. Ella es especialista en volumen ruso..."

⏱️ Tiempo total: ~2 segundos
```

---

## 🗄️ Base de Datos Vectorial (ChromaDB)

### **Estructura de Colecciones**

**Aislamiento por Negocio:**
- Cada negocio tiene su propia colección: `business_{business_id}`
- Directorio de persistencia: `./chroma_db/business_{id}/`
- Configuración HNSW optimizada para búsqueda semántica:
  ```python
  collection_metadata = {
      "hnsw:space": "cosine",        # Similitud coseno
      "hnsw:construction_ef": 200,   # Calidad de construcción
      "hnsw:M": 16                   # Balance precisión/velocidad
  }
  ```

### **Tipos de Documentos Almacenados**

#### **1. Servicios (`type: "service"`)** 
**Contenido del documento embeddeado:**
```
🔧 SERVICIO: Extensiones de Pestañas Clásicas
💰 Precio: $45.00
⏱️ Duración: 90 minutos
📂 Categoría: Beauty
👥 Tipo: Individual
📊 Estado: Active
📝 Descripción: Extensiones naturales pelo a pelo...
🎯 Modalidad: presencial únicamente, requiere cita previa, servicio individual
💵 Rango de precios: $40.00 - $50.00
📋 Requisitos: Pestañas limpias sin maquillaje
🔧 Características: técnica: pelo a pelo, material: sintético premium
🏷️ Categorías: pestañas, beauty, extensiones
🔍 Palabras clave: lashes, eyelashes, volume, extensiones
⭐ SERVICIO DESTACADO

📅 HORARIOS DISPONIBLES (Horarios del negocio):
   Lunes: 09:00 - 18:00
   Martes: 09:00 - 18:00
   ...
⏰ Duración estimada: 1h 30min
📞 IMPORTANTE: Requiere cita previa - Contacta para agendar
```

**Metadata almacenada (no embeddeada):**
```python
{
    "type": "service",
    "service_id": 1,
    "business_id": 1,
    "name": "Extensiones de Pestañas Clásicas",
    "price": 45.0,
    "duration_minutes": 90,
    "category": "BEAUTY",
    "service_type": "INDIVIDUAL",
    "status": "ACTIVE",
    "requires_appointment": True,
    "is_featured": True,
    "tags": "pestañas, beauty, extensiones",
    "keywords": "lashes, eyelashes, volume"
}
```

**Sincronización:** Automática al crear/actualizar servicio via `sync_service_to_vector_db()`

---

#### **2. Empleados/Profesionales (`type: "employee"`)**
**Contenido del documento embeddeado:**
```
👤 PROFESIONAL: Wendy González - Lashista
🔧 SERVICIOS QUE PRESTA:
  • Extensiones Clásicas (Senior) - $45, 90min
  • Volumen Ruso (Expert) - $65, 120min
📋 ESPECIALIZACIÓN: Técnicas de volumen ruso avanzadas
🎓 CERTIFICACIONES: Certificación Internacional en Extensiones de Pestañas, Master en Volumen Ruso
💼 EXPERIENCIA: 5 años en el sector, especialista en volumen mega y volumen híbrido
📅 DISPONIBILIDAD: Lunes a Viernes a las 09:00. Además: Martes y Jueves a las 11:00; Sábado a las 09:00
⭐ ESTADO: ACTIVO
📞 Contacto: +53-5-1234-5678
```

**Metadata:**
```python
{
    "type": "employee",
    "employee_id": 1,
    "business_id": 1,
    "first_name": "Wendy",
    "last_name": "González",
    "full_name": "Wendy González",
    "role": "lashist",
    "status": "active",
    "specialization": "Técnicas de volumen ruso avanzadas",
    "service_count": 2,
    "service_ids": "1, 2"
}
```

**Sincronización:** Automática al crear/actualizar empleado via `sync_employee_to_vector_db()`

---

#### **3. Disponibilidad Consolidada (`type: "availability"`)**
**Contenido del documento embeddeado (generado semanalmente):**
```
📅 DISPONIBILIDAD SEMANAL - Belleza Wendy
Actualizado: 2025-11-29

🔧 SERVICIO: Extensiones Clásicas (BEAUTY)
👥 Empleados disponibles: 2
📊 Total de horarios semanales: 84
⭐ Mejores días para agendar: Martes, Miércoles, Jueves

PROFESIONALES DISPONIBLES:
  • Wendy González (Senior)
    - Lunes: 09:00, 10:00, 11:00, 14:00, 15:00, 16:00, 17:00
    - Martes: 09:00, 10:00, 11:00, 14:00, 15:00, 16:00, 17:00
    - Miércoles: 09:00, 10:00, 11:00, 14:00, 15:00, 16:00, 17:00
    - Jueves: 09:00, 10:00, 11:00, 14:00, 15:00, 16:00, 17:00
    - Viernes: 09:00, 10:00, 11:00, 14:00, 15:00
    Total: 42 horarios/semana

  • Gretel Martínez (Junior)
    - Lunes: 11:00, 14:00, 15:00, 16:00, 17:00
    - Martes: 11:00, 14:00, 15:00, 16:00, 17:00
    ...
    Total: 42 horarios/semana

--------------------------------------------------
```

**Metadata:**
```python
{
    "type": "availability",
    "business_id": 1,
    "total_services": 3,
    "generated_at": "2025-11-29"
}
```

**Sincronización:** Manual via `sync_availability_summary_to_rag()` o automática al crear/cancelar citas

---

#### **4. Documentos de Conocimiento (`type: "knowledge"`)**
**Contenido:**
```
📋 INFORMACIÓN: Política de Cancelación de Citas
📂 Categoría: POLICIES
🔖 Contenido:
Puedes cancelar tu cita sin cargo hasta 24 horas antes. Cancelaciones con menos de 24h tienen un cargo del 50% del servicio...
🏷️ Temas relacionados: cancelación, políticas, reembolso
⭐ INFORMACIÓN PRIORITARIA
```

**Sincronización:** Automática al crear/actualizar documento via `sync_knowledge_to_vector_db()`

---

#### **5. Información del Negocio (`type: "business"`)**
**Contenido:**
```
Negocio: Belleza Wendy
Tipo de negocio: BEAUTY_SALON
Descripción: Centro de belleza especializado en extensiones de pestañas
Email de contacto: info@bellezawendy.com
Teléfono: +53-5-1234-5678
Dirección: Calle 23 #456, La Habana, Cuba
```

**Sincronización:** Al crear/actualizar negocio via `sync_business_to_vector_db()`

---

### **Proceso de Búsqueda Vectorial**

**Método:** `retrieve_from_vector_db()` en `rag_service.py`

**Parámetros configurables:**
```python
async def retrieve_from_vector_db(
    query: str,                      # Query expandida del IntentAnalyzer
    business_id: int,                # Colección específica
    k: int = 5,                      # Total de documentos a recuperar
    doc_types: List[str] = None,     # ["service", "employee", "availability"]
    metadata_filters: Dict = None,   # {requires_appointment: True}
    k_distribution: Dict[str, int] = None  # {service: 3, employee: 2}
) -> List[Document]
```

**Estrategia de búsqueda dirigida por intención:**
```python
# Ejemplo para intención "agendar_cita"
config = RetrievalConfig(
    doc_types=["availability", "employee", "service"],
    k=12,
    metadata_filters={"requires_appointment": True},
    k_distribution={"availability": 5, "employee": 4, "service": 3}
)
```

**Sistema de fallback progresivo:**
1. Intenta filtro complejo: `{"$and": [{"type": {"$eq": "service"}}, ...]}`
2. Si falla, intenta filtro simple: `{"type": "service"}`
3. Si falla, búsqueda sin filtros + filtrado manual de resultados

**Resultado:** Lista de documentos ordenados por similitud coseno

---

## 🧠 Pipeline de Análisis y Respuesta

### **Fase 1: Análisis Pre-Retrieval (IntentAnalyzer)**

**Objetivo:** Optimizar búsqueda vectorial antes de ejecutarla

**Modelo:** GPT-4o-mini (rápido, ~200-300ms, temperatura=0.0 para determinismo)

**Input:**
```python
{
    "user_message": "¿Wendy trabaja el viernes?",
    "conversation_context": [
        {"role": "user", "content": "Hola, qué servicios de pestañas tienen?"},
        {"role": "assistant", "content": "Tenemos 3 tipos..."},
        {"role": "user", "content": "¿Wendy trabaja el viernes?"}
    ]
}
```

**Output (IntentAnalysis):**
```python
{
    "intention": "preferencia_empleado",
    "entities": {
        "service": None,
        "employee": "Wendy",
        "date": "viernes",
        "time": None,
        "price_range": None
    },
    "expanded_query": "disponibilidad horarios Wendy viernes",
    "confidence": 0.92,
    "reasoning": "Usuario pregunta por disponibilidad de empleada específica en día concreto"
}
```

**Prompt del IntentAnalyzer (simplificado):**
```
Analiza el mensaje considerando el contexto y determina:

1. INTENCIÓN PRINCIPAL (selecciona UNA):
   - consultar_servicios, agendar_cita, preferencia_empleado, etc.

2. ENTIDADES CLAVE:
   - service, employee, date, time, price_range

3. QUERY EXPANDIDA para búsqueda vectorial:
   - Combina mensaje + entidades del contexto
   - Evita pronombres ambiguos
   - Ejemplo: "¿y con quién?" + Contexto: "extensiones"
     → "profesionales empleados extensiones pestañas"

4. CONFIANZA (0.0 a 1.0)

Responde SOLO con JSON.
```

---

### **Fase 2: Configuración de Recuperación (RetrievalStrategy)**

**Mapeo de Intenciones:**

| Intención | doc_types | k | k_distribution | Filtros |
|-----------|-----------|---|----------------|---------|
| `consultar_servicios` | service, knowledge, business | 8 | service:5, knowledge:2, business:1 | None |
| `agendar_cita` | availability, employee, service | 12 | availability:5, employee:4, service:3 | requires_appointment:True |
| `preferencia_empleado` | employee, service, availability | 8 | employee:4, service:2, availability:2 | None |
| `pregunta_precio` | service | 5 | service:5 | None |
| `saludo_inicial` | [] | 0 | - | skip_retrieval:True |

**Enriquecimiento con entidades:**
```python
# Si entities["employee"] = "Wendy"
# Problema: ChromaDB solo soporta filtros de igualdad exacta
# Solución: La búsqueda semántica ya priorizará documentos de Wendy
# No aplicamos filtro metadata, confiamos en embeddings

# Si entities["price_range"] = "económico"
metadata_filters["price_max"] = 15
```

---

### **Fase 3: Recuperación Vectorial (RAGService)**

**Búsqueda dirigida por tipo:**
```python
for doc_type in ["availability", "employee", "service"]:
    k_target = k_distribution[doc_type]  # Ej: availability=5
    
    # Búsqueda con filtros
    docs = vector_store.similarity_search(
        query="disponibilidad horarios Wendy viernes",
        k=k_target,
        filter={
            "business_id": 1,
            "type": "availability"
        }
    )
    
    results.extend(docs)
```

**Logging detallado:**
```
[RAG] Buscando 'disponibilidad horarios Wendy viernes' en negocio 1
[RAG] Configuración: doc_types=['availability', 'employee', 'service'], k=12
[RAG] Buscando 5 docs tipo 'availability' con filtros: {business_id: 1, type: availability}
[RAG] Recuperados 5 documentos de tipo 'availability'
[RAG] ✅ Recuperados 12 documentos: {availability: 5, employee: 4, service: 3}
```

---

### **Fase 4: Generación Unificada (UnifiedConversationService)**

**Modelo:** GPT-4o (mejor razonamiento, temperatura=0.3)

**Prompt Master (8000+ caracteres):**

```
Eres Iris, asistente virtual experta en ventas conversacionales...

PARTE 1: ANÁLISIS DEL CLIENTE
- Etapa: discovery, consideration, intent, action, post_booking
- Intención: consultar_servicios, agendar_cita, etc.
- Estado emocional: sentiment_score, emotional_intensity, urgency_level
- Extracción de preferencias: service, employee, date, time

PARTE 2: ESTRATEGIA DE RESPUESTA PERSONALIZADA
- Personas: exploradora, consultora, facilitadora, coordinadora, asistente
- Adaptación emocional según sentiment

PARTE 3: CONTEXTO DEL NEGOCIO
{business_context}
SERVICIOS: {services_context}
PROFESIONALES: {employees_context}
DISPONIBILIDAD: {availability_context}

PARTE 4: DETECCIÓN DE CONFIRMACIÓN DE CITA (CRÍTICO)
OBJETIVO: Detectar cuando usuario está CONFIRMANDO cita

PROCESO DE ANÁLISIS:
1. VERIFICAR CONTEXTO PREVIO: ¿servicio + fecha + hora mencionados?
2. ANALIZAR MENSAJE ACTUAL: ¿Afirmación explícita sin condiciones?
3. DECIDIR booking_confirmation.status:
   - READY_TO_CREATE: Solo si servicio+fecha+hora+confirmación explícita
   - PENDING: Falta información o propone cambios
   - CANCELLED: Rechazo explícito
   - NONE: Conversación no relacionada con citas

SI ESTADO = READY_TO_CREATE:
Extraer detalles:
- service_name: Nombre EXACTO del servicio
- employee_name: Solo si mencionado explícitamente
- date: YYYY-MM-DD (calcular desde HOY: {datetime.now()})
- time: HH:MM (formato 24h)

CONTEXTO TEMPORAL ACTUAL:
- Fecha de hoy: 2025-11-29
- Día de la semana actual: viernes

INSTRUCCIONES DE GENERACIÓN:
Genera JSON con:
{
  "customer_analysis": {...},
  "response_strategy": {...},
  "conversation": {
    "messages": [
      {
        "content": "texto_mensaje",
        "type": "acknowledgment|information|question|call_to_action|empathy",
        "delay_seconds": 0.5 a 2.0
      }
    ]
  },
  "booking_confirmation": {
    "status": "none|pending|ready|cancelled",
    "confidence": 0.0 a 1.0,
    "details": {...} o null,
    "reasoning": "por qué decidiste este estado"
  }
}

REGLAS CRÍTICAS:
- messages puede tener 1-3 mensajes (no más)
- Mensajes concisos (máximo 40 palabras cada uno)
- SÉ CONSERVADOR con booking_confirmation.status="ready"
```

**Output (UnifiedResponse):**
```python
{
    "stage": "intent",
    "intention": "preferencia_empleado",
    "sentiment_score": 0.8,
    "emotional_intensity": "moderate",
    "urgency_level": "relaxed",
    
    "persona": "consultora",
    "tone": "profesional y educativa",
    
    "messages": [
        {
            "content": "¡Sí! Wendy trabaja el viernes de 9am a 3pm.",
            "type": "information",
            "delay_seconds": 1.0
        },
        {
            "content": "Ella es nuestra especialista en volumen ruso con 5 años de experiencia. ¿Te gustaría agendar con ella?",
            "type": "call_to_action",
            "delay_seconds": 1.5
        }
    ],
    
    "booking_confirmation": {
        "status": "none",
        "confidence": 0.0,
        "details": None,
        "reasoning": "Usuario consulta disponibilidad, no confirma cita"
    }
}
```

---

### **Fase 5: Orquestación de Agendamiento (cuando status=READY_TO_CREATE)**

**Validaciones de Seguridad:**
```python
def validate_booking_safety(booking_confirmation):
    # 1. Estado correcto
    if status != READY_TO_CREATE:
        return False, "Estado no es READY_TO_CREATE"
    
    # 2. Detalles completos
    if not details or not service_name or not date or not time:
        return False, "Faltan datos obligatorios"
    
    # 3. Fecha no es pasado (margen 1h)
    booking_datetime = parse(f"{date} {time}")
    if booking_datetime < now() - timedelta(hours=1):
        return False, "Fecha es pasado"
    
    # 4. Confianza mínima (80%)
    if confidence < 0.80:
        return False, f"Confianza baja: {confidence}"
    
    # 5. Sin errores de validación
    if validation_errors:
        return False, f"Errores: {validation_errors}"
    
    return True, None
```

**Resolución de IDs:**
```python
# Servicio: Buscar por nombre con coincidencia parcial
service = db.query(Service).filter(
    Service.name.ilike(f"%{service_name}%"),
    Service.status == ACTIVE
).first()

# Cliente: Buscar por chat_id
customer = db.query(Customer).filter(
    Customer.telegram_user_id == chat_id,
    Customer.business_id == business_id
).first()

# Empleado (opcional): Buscar por nombre
if employee_name:
    employee = db.query(Employee).filter(
        Employee.first_name.ilike(f"%{employee_name}%"),
        Employee.status == ACTIVE
    ).first()
```

**Creación en PostgreSQL:**
```python
appointment = AppointmentManagementService.create_appointment(
    AppointmentCreate(
        business_id=business_id,
        user_id=customer.id,
        service_id=service.id,
        employee_id=employee.id or None,  # Auto-assign si es None
        appointment_datetime=datetime(...),
        duration_minutes=duration or service.duration_minutes,
        client_name=f"{customer.first_name} {customer.last_name}",
        client_phone=customer.phone,
        client_email=customer.email,
        client_notes=client_notes or f"Reserva vía Telegram chat {chat_id}",
        status="PENDING"
    ),
    db
)
```

**Notificación al Manager:**
```python
notification = f"""🔔 NUEVA CITA CONFIRMADA

📅 Fecha: {appointment_date}
🕐 Hora: {appointment_time}
💼 Servicio: {service.name}
👤 Profesional: {employee.full_name}
👥 Cliente: {appointment.client_name}
📞 {appointment.client_phone}
🆔 ID Cita: #{appointment.id}"""

send_message(business.sales_notification_chat_id, notification)
```

---

## 🔄 Gestión de Contexto Conversacional

### **Almacenamiento en Redis**

**Clave:** `conversation_context:{chat_id}`

**Estructura:**
```json
[
  {"role": "user", "content": "Hola, qué servicios de pestañas tienen?"},
  {"role": "assistant", "content": "¡Hola! 👋 Tenemos 3 tipos de extensiones..."},
  {"role": "user", "content": "¿Cuánto cuesta el volumen ruso?"},
  {"role": "assistant", "content": "El volumen ruso cuesta $65 y dura 120 minutos..."},
  {"role": "user", "content": "Quiero agendarlo para el martes a las 11"}
]
```

**Límites y TTL:**
- **Máximo:** 10 mensajes (se descartan los más antiguos)
- **TTL:** 24 horas (expires automáticamente)
- **Limitación al guardar:**
  ```python
  limited_context = context[-10:] if len(context) > 10 else context
  redis.set(key, json.dumps(limited_context), ex=timedelta(hours=24))
  ```

**Formateo para LLM:**
```python
def get_formatted_context(chat_id, max_messages=5):
    context = get_context(chat_id)
    recent = context[-max_messages:]
    
    return "\n".join([
        f"{msg['role'].capitalize()}: {msg['content']}"
        for msg in recent
    ])
```

**Resultado:**
```
User: Hola, qué servicios de pestañas tienen?
Assistant: ¡Hola! 👋 Tenemos 3 tipos de extensiones...
User: ¿Cuánto cuesta el volumen ruso?
Assistant: El volumen ruso cuesta $65...
User: Quiero agendarlo para el martes a las 11
```

---

## 📅 Sistema de Agendamiento Conversacional

### **Estados de Confirmación (BookingStatus)**

```python
class BookingStatus(str, Enum):
    NONE = "none"              # Sin intención de agendar
    PENDING = "pending"        # Intención detectada, falta info
    READY_TO_CREATE = "ready"  # TODO listo, crear cita AHORA
    CANCELLED = "cancelled"    # Usuario rechazó/canceló
```

### **Flujo Completo de Agendamiento**

**Turno 1: Inicio**
```
👤 "Quiero extensiones de pestañas"

🤖 Análisis:
   - stage: discovery → intent (detecta intención de agendar)
   - persona: exploradora → facilitadora
   - booking_confirmation.status: PENDING
   - reasoning: "Usuario expresa interés, falta fecha y hora"

💬 Respuesta:
   "¡Perfecto! Tenemos extensiones clásicas ($45, 90min) y volumen ruso ($65, 120min).
   ¿Cuál prefieres y qué día te viene bien?"
```

**Turno 2: Especificación**
```
👤 "Las clásicas, el martes a las 11"

🤖 Análisis:
   - Contexto previo: "extensiones pestañas" → "clásicas"
   - Entidades: {service: "clásicas", date: "martes", time: "11"}
   - booking_confirmation.status: PENDING
   - reasoning: "Tiene servicio+fecha+hora, pero FALTA confirmación explícita"
   - booking_confirmation.details: {
       service_name: "Extensiones Clásicas",
       date: "2025-12-03",  # Calculado desde HOY
       time: "11:00",
       duration_minutes: 90
     }

💬 Respuesta (persona: coordinadora):
   "Perfecto, te propongo: Martes 3 de diciembre a las 11:00 con Wendy.
   Duración: 1h 30min. ¿Confirmamos tu cita?"

⚠️ Nota: NO usa "te confirmo" porque status != READY
```

**Turno 3: Confirmación**
```
👤 "Sí"

🤖 Análisis:
   - Contexto previo: servicio+fecha+hora YA especificados
   - Mensaje actual: afirmación EXPLÍCITA sin condiciones
   - booking_confirmation.status: READY_TO_CREATE ✅
   - confidence: 0.95
   - reasoning: "Usuario confirma explícitamente todos los detalles propuestos"
   - booking_confirmation.details: {...} (mismo del turno anterior)

🔧 Orquestador:
   1. Valida seguridad (PASS)
   2. Resuelve service_id=1 desde "Extensiones Clásicas"
   3. Obtiene customer_id=5 desde chat_id
   4. Crea Appointment en PostgreSQL
   5. Notifica al manager

💬 Respuesta (REEMPLAZADA por mensaje de éxito):
   "🎉 ¡Tu cita ha sido agendada exitosamente!
   
   📋 Número de reserva: #42
   
   📌 Detalles:
   🎯 Servicio: Extensiones Clásicas
   📅 Fecha: Martes 3 de diciembre, 2025
   🕐 Hora: 11:00
   ⏱️ Duración: 90 min (hasta las 12:30)
   👨‍⚕️ Profesional: Wendy González
   💰 Inversión: $45
   
   📝 Recordatorios:
   ✓ Llega 5-10 minutos antes
   ✓ Cancelaciones con 24h de anticipación
   
   📲 Estado: Pendiente de confirmación del negocio"
```

### **Casos Edge Manejados**

**Usuario propone cambios en turno 3:**
```
👤 "Mejor el viernes"

🤖 booking_confirmation.status: PENDING (downgrade)
   reasoning: "Usuario propone cambio de fecha, no confirma propuesta original"
```

**Usuario agrega condición:**
```
👤 "Sí, pero solo si es con Wendy"

🤖 booking_confirmation.status: PENDING
   reasoning: "Usuario agrega condición que debe validarse"
```

**Fecha en el pasado (error del LLM):**
```
🔧 Validador: validate_booking_safety()
   → Detecta booking_datetime < now() - 1h
   → Downgrade a PENDING
   → Mensaje: "Disculpa, necesito confirmar la fecha. El martes 26 ya pasó..."
```

**Confianza <80%:**
```
🔧 Validador: booking_confirmation.confidence = 0.75
   → Fallo de seguridad
   → Downgrade a PENDING
   → Mensaje: "Quiero asegurarme de agendar correctamente. ¿Confirmas...?"
```

---

## ⚠️ Limitaciones y Áreas de Mejora

### **1. Gestión de Contexto**

**Limitación Actual:**
- Redis solo guarda últimos 10 mensajes
- TTL fijo de 24h sin diferenciación por tipo de conversación
- No hay compresión de contexto antiguo

**Problemas que causa:**
- Conversaciones largas (>10 turnos) pierden contexto inicial
- Usuario que retoma conversación después de 24h debe empezar de cero
- No hay "memoria" de citas previas o preferencias del cliente

**Mejoras sugeridas:**
- **Context Window Management:** Comprimir mensajes antiguos usando summarization
- **Persistent User Profiles:** Guardar preferencias en PostgreSQL (empleado favorito, horarios típicos)
- **Session Types:** TTL variable según tipo de conversación (agendamiento activo = 2h, consulta = 24h)
- **Investigar:** LangChain Memory, Redis TimeSeries para eventos clave

---

### **2. Precisión de Fechas/Horarios**

**Limitación Actual:**
- LLM a veces calcula fechas incorrectamente ("próximo martes" cuando hoy es viernes)
- Timezone hardcoded a `America/Havana` en el prompt
- No valida si el horario está realmente disponible ANTES de proponer

**Problemas que causa:**
- Usuario ve "Martes 19" cuando debería ser "Martes 3"
- Propone horarios que ya están ocupados
- Confusión con "el próximo X" vs "este X"

**Mejoras sugeridas:**
- **Pre-validar disponibilidad:** Consultar slots libres ANTES de llamar al LLM
- **Structured Output Mode:** Forzar JSON con campos date/time validados (GPT-4o tiene `response_format`)
- **Date Parser:** Usar librería como `dateparser` o `python-dateutil` para parsear ANTES del LLM
- **Investigar:** Prompts tipo Chain-of-Thought para cálculo de fechas, Function Calling de OpenAI

---

### **3. Recuperación Vectorial No Óptima**

**Limitación Actual:**
- Búsqueda híbrida (keyword + semantic) no implementada
- No hay re-ranking de documentos recuperados
- `expanded_query` del IntentAnalyzer no siempre mejora resultados
- Filtros de metadata limitados (ChromaDB solo soporta igualdad exacta)

**Problemas que causa:**
- Pregunta "¿cuánto cuesta el más barato?" no filtra por precio
- Búsqueda de empleado por especialización ("la que hace volumen mega") no funciona bien
- Documentos relevantes pueden quedar fuera del top-k

**Mejoras sugeridas:**
- **Hybrid Search:** Combinar BM25 (keyword) + embeddings (semantic)
- **Re-ranking:** Usar Cross-Encoder (ej: `ms-marco-MiniLM`) para re-ordenar top-k
- **Query Rewriting:** Múltiples variaciones de query + score aggregation
- **Metadata Enrichment:** Agregar más campos estructurados (ej: `price_category`, `employee_specialties`)
- **Investigar:** LlamaIndex, Haystack, Weaviate (vector DBs avanzadas)

---

### **4. Análisis de Intención Pre-Retrieval**

**Limitación Actual:**
- Un solo paso de análisis (no hay refinamiento iterativo)
- Entidades simples (no maneja compuestas: "extensiones de pestañas con la especialista en volumen")
- No detecta múltiples intenciones en un mensaje ("¿cuánto cuesta y quién lo hace?")

**Problemas que causa:**
- Pregunta compuesta recupera solo documentos de UNA intención
- Extracción de entidades a veces falla (ej: "Wendy" se pierde si hay mucho contexto)

**Mejoras sugeridas:**
- **Multi-Intent Detection:** Detectar y procesar múltiples intenciones en paralelo
- **Entity Linking:** Resolver entidades ambiguas usando knowledge graph del negocio
- **Intent Confidence Threshold:** Si confidence <0.7, hacer pregunta aclaratoria ANTES de retrieval
- **Investigar:** Rasa NLU, Dialogflow CX, spaCy para NER

---

### **5. Confirmación de Citas (Booking Confirmation)**

**Limitación Actual:**
- Depende 100% del LLM para detectar confirmación (puede fallar)
- No hay doble confirmación si hay ambigüedad
- Validación de seguridad post-LLM (debería ser pre-LLM)
- No maneja cambios de última hora ("mejor a las 3pm" después de confirmar)

**Problemas que causa:**
- Falsos positivos: Crea cita cuando usuario no confirmó realmente
- Falsos negativos: No crea cita cuando usuario SÍ confirmó pero de forma indirecta
- Usuario puede confirmar datos incorrectos sin darse cuenta

**Mejoras sugeridas:**
- **Explicit Confirmation UI:** Botones inline "✅ Confirmar" "✏️ Cambiar" después de propuesta
- **Structured Booking State Machine:** FSM con estados explícitos (service_selected → date_selected → time_selected → confirming → confirmed)
- **Pre-Validation:** Consultar availability ANTES de proponer al usuario
- **Edit Window:** Permitir editar cita hasta 5 minutos después de creada
- **Investigar:** Rasa Forms, Botpress Flows, DialogFlow Sessions

---

### **6. Latencia del Sistema**

**Limitación Actual:**
- Tiempo de respuesta: 2-5 segundos (usuario espera)
- Dos llamadas al LLM en flujo de agendamiento (análisis + generación)
- Búsqueda vectorial no está optimizada (sin cache)

**Problemas que causa:**
- Usuario puede enviar múltiples mensajes antes de recibir respuesta
- Experiencia menos fluida que chat humano

**Mejoras sugeridas:**
- **Streaming Responses:** Enviar mensajes progresivamente mientras se generan
- **Cache de Embeddings:** Pre-computar embeddings de queries comunes
- **Async Parallel:** Ejecutar intent analysis + retrieval en paralelo (si es posible)
- **Response Indicators:** Mostrar "Iris está escribiendo..." inmediatamente
- **Investigar:** LangChain Streaming, Server-Sent Events (SSE)

---

### **7. Personalización y Aprendizaje**

**Limitación Actual:**
- No hay aprendizaje de preferencias del usuario
- No se rastrea éxito/fracaso de conversaciones
- No hay A/B testing de prompts o estrategias
- Respuestas genéricas (no adapta tono a historial del usuario)

**Problemas que causa:**
- Usuario repite misma pregunta en diferentes conversaciones
- No mejora automáticamente con el uso
- Difícil identificar qué prompts funcionan mejor

**Mejoras sugeridas:**
- **User Profiling:** Guardar preferencias (empleado favorito, horarios típicos, servicios de interés)
- **Conversation Analytics:** Rastrear: tiempo de conversión, número de turnos, intención final
- **Feedback Loop:** Botones de "👍 Útil" / "👎 No útil" después de cada respuesta
- **Prompt Versioning:** Sistema de versionado de prompts con métricas de performance
- **Investigar:** LangSmith, Weights & Biases, Evidently AI

---

## 🔍 Palabras Clave para Investigación

### **Sistemas Conversacionales Avanzados**

1. **Conversational AI Frameworks:**
   - Rasa Open Source (NLU + Dialog Management)
   - Botpress (Visual Flow Builder + NLU)
   - Microsoft Bot Framework + LUIS
   - Dialogflow CX (Google) - Estado de conversación avanzado
   - Amazon Lex V2

2. **State Management & Dialogue:**
   - Finite State Machines (FSM) para booking flows
   - Dialogue State Tracking (DST)
   - Slot Filling con validación
   - Multi-turn conversation management
   - Context switching y topic modeling

3. **RAG Optimization:**
   - Hybrid Search (BM25 + Dense Retrieval)
   - Re-ranking con Cross-Encoders
   - Query Rewriting & Expansion
   - Multi-Query Retrieval
   - Contextual Compression
   - Parent Document Retrieval

---

### **Herramientas y Librerías Específicas**

4. **Vector Databases Avanzadas:**
   - Weaviate (GraphQL + hybrid search)
   - Qdrant (filtros avanzados + snapshots)
   - Pinecone (managed, scaling automático)
   - Milvus (clusters distribuidos)
   - LanceDB (embedded, serverless)

5. **RAG Frameworks:**
   - LlamaIndex (query engines + agents)
   - Haystack (pipelines modulares)
   - LangChain LCEL (chains complejas)
   - DSPy (optimización de prompts)
   - AutoRAG (evaluación automática)

6. **NLU & Entity Extraction:**
   - spaCy + custom NER models
   - Hugging Face Transformers (BERT, RoBERTa)
   - Rasa NLU
   - AWS Comprehend
   - Stanford CoreNLP

---

### **Optimización de Latencia**

7. **Streaming & Async:**
   - LangChain Streaming
   - Server-Sent Events (SSE)
   - WebSockets para bidireccionalidad
   - AsyncIO patterns
   - OpenAI Streaming API

8. **Caching Strategies:**
   - Semantic Cache (embeddings similarity)
   - Redis TimeSeries
   - Prompt caching (Anthropic Claude)
   - Embedding cache con TTL

---

### **Evaluación y Monitoreo**

9. **Observability:**
   - LangSmith (LangChain tracing)
   - Weights & Biases (experiment tracking)
   - Evidently AI (data drift)
   - Phoenix (Arize) - LLM observability
   - Helicone - proxy con analytics

10. **Evaluation Metrics:**
    - RAGAS (RAG Assessment)
    - TruLens (feedback functions)
    - LlamaIndex Evaluation
    - DeepEval framework
    - Conversational metrics: NPS, CSAT, task completion rate

---

### **Booking & Scheduling Specifics**

11. **Appointment Scheduling:**
    - Calendly API integration patterns
    - Google Calendar API + OAuth
    - Microsoft Bookings
    - Nylas Scheduler
    - Cal.com (open source alternative)

12. **Date/Time Parsing:**
   - `dateparser` library (Python)
   - `python-dateutil`
   - `arrow` (better datetime handling)
   - Duckling (Facebook) - time entity extraction
   - SUTime (Stanford)

---

### **Action-Taking Systems**

13. **Agent Frameworks:**
    - LangChain Agents + Tools
    - AutoGPT / BabyAGI patterns
    - OpenAI Function Calling
    - Anthropic Tool Use
    - ReAct (Reasoning + Acting)

14. **Workflow Orchestration:**
    - Temporal.io (durable workflows)
    - Prefect (data workflows)
    - Apache Airflow
    - n8n (visual automation)
    - Zapier-like patterns

---

### **Prompt Engineering Avanzado**

15. **Structured Output:**
    - OpenAI Structured Outputs (JSON Schema)
    - Instructor library (type-safe LLM outputs)
    - Outlines (constrained generation)
    - LMQL (Language Model Query Language)
    - Guardrails AI (output validation)

16. **Prompt Optimization:**
    - DSPy (optimize prompts automatically)
    - PromptPerfect
    - LangChain Hub
    - Few-shot learning strategies
    - Chain-of-Thought prompting

---

### **Multi-tenant & Scaling**

17. **Vector DB Multi-tenancy:**
    - Namespacing strategies
    - Collection-per-tenant vs shared collection
    - Access control patterns
    - Quota management

18. **Scaling Patterns:**
    - Async workers (Celery, RQ)
    - Load balancing LLM calls
    - Rate limiting strategies
    - Connection pooling (PostgreSQL, Redis)
    - Horizontal scaling ChromaDB

---

### **User Experience**

19. **Conversational UX Patterns:**
    - Progressive disclosure
    - Error recovery strategies
    - Confirmation patterns
    - Typing indicators
    - Message chunking/streaming

20. **Telegram-Specific:**
    - Inline keyboards vs Reply keyboards
    - WebApp integration patterns
    - Deep linking
    - Payment integration
    - Channel management

---

## 📚 Referencias para Investigación Profunda

### **Papers Académicos Clave**
- "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks" (Lewis et al., 2020)
- "REALM: Retrieval-Augmented Language Model Pre-Training" (Guu et al., 2020)
- "Dense Passage Retrieval for Open-Domain Question Answering" (Karpukhin et al., 2020)
- "RAG vs Fine-tuning: Pipelines, Tradeoffs, and a Case Study" (Ovadia et al., 2023)

### **Recursos Prácticos**
- LangChain Documentation (RAG section)
- LlamaIndex Guides (Query Engines)
- Pinecone Learning Center (RAG tutorials)
- Weaviate Blog (hybrid search)
- Rasa Masterclass (dialogue management)

### **Comunidades y Foros**
- r/LocalLLaMA (Reddit)
- LangChain Discord
- Hugging Face Forums
- Stack Overflow (langchain, rag tags)

---

## ✅ Conclusión

Este sistema representa un **enfoque híbrido entre retrieval dirigido por intención y generación unificada**, con capacidad de tomar acciones (crear citas) basándose en confirmación conversacional. Las áreas principales de mejora son:

1. **Optimización de latencia** (streaming, cache)
2. **Validación de disponibilidad pre-LLM** (evitar proponer slots ocupados)
3. **Confirmación explícita con UI** (botones en vez de depender solo del LLM)
4. **Re-ranking de documentos** (mejorar relevancia)
5. **Memoria persistente** (aprender preferencias del usuario)

La investigación debe enfocarse en frameworks de estado de conversación (Rasa, Dialogflow CX) y herramientas de RAG optimization (LlamaIndex, Haystack) para crear flujos más robustos y predecibles.
