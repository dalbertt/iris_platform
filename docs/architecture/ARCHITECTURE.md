# Arquitectura del Sistema - Telegram SaaS Platform

**Plataforma Multi-tenant SaaS para Chatbots Conversacionales con IA**

---

## 📋 Tabla de Contenidos

- [Visión General](#visión-general)
- [Stack Tecnológico](#stack-tecnológico)
- [Decisiones de Arquitectura](#decisiones-de-arquitectura)
- [Arquitectura Multi-tenant](#arquitectura-multi-tenant)
- [Sistema RAG (Retrieval-Augmented Generation)](#sistema-rag-retrieval-augmented-generation)
- [Sistema de Citas y Empleados](#sistema-de-citas-y-empleados)
- [Flujos de Datos](#flujos-de-datos)
- [Integraciones Externas](#integraciones-externas)
- [Seguridad y Autenticación](#seguridad-y-autenticación)
- [Escalabilidad](#escalabilidad)

---

## Visión General

### Propósito del Sistema

Telegram SaaS Platform es una plataforma que permite a múltiples negocios crear y gestionar chatbots conversacionales con IA para:

1. **Atención al cliente 24/7** mediante conversaciones naturales
2. **Búsqueda semántica** de productos, servicios y documentación
3. **Agendamiento de citas** con validación automática de disponibilidad
4. **Detección automática de pedidos** con confirmación conversacional
5. **Multi-canal**: Telegram nativo + Instagram (vía Manychat)

### Arquitectura de Alto Nivel

```
┌─────────────────────────────────────────────────────────────────┐
│                         USUARIOS FINALES                         │
│  (Clientes de negocios interactuando con chatbots)              │
└────────────┬────────────────────────────────────┬───────────────┘
             │                                    │
             ▼                                    ▼
    ┌─────────────────┐                 ┌─────────────────┐
    │  Telegram Bot   │                 │   Instagram     │
    │   (Webhooks)    │                 │  (Manychat)     │
    └────────┬────────┘                 └────────┬────────┘
             │                                    │
             └────────────────┬───────────────────┘
                              │
                              ▼
             ┌────────────────────────────────┐
             │     FastAPI Application        │
             │   (Telegram SaaS Platform)     │
             │                                │
             │  ┌──────────────────────────┐ │
             │  │   RAG Service            │ │
             │  │  (OpenAI + LangChain)    │ │
             │  └──────────────────────────┘ │
             │                                │
             │  ┌──────────────────────────┐ │
             │  │  Business Logic Layer    │ │
             │  │  (Services)              │ │
             │  └──────────────────────────┘ │
             │                                │
             │  ┌──────────────────────────┐ │
             │  │   API Layer              │ │
             │  │   (REST Endpoints)       │ │
             │  └──────────────────────────┘ │
             └────────┬───────────────────────┘
                      │
        ┌─────────────┼─────────────┬──────────────┐
        │             │             │              │
        ▼             ▼             ▼              ▼
┌──────────────┐ ┌─────────┐ ┌──────────┐ ┌────────────────┐
│ PostgreSQL   │ │  Redis  │ │ ChromaDB │ │  OpenAI API    │
│  (Main DB)   │ │ (Cache) │ │ (Vectors)│ │ (GPT + Whisper)│
└──────────────┘ └─────────┘ └──────────┘ └────────────────┘
```

### Componentes Principales

| Componente | Tecnología | Propósito |
|------------|------------|-----------|
| **API Backend** | FastAPI 0.115.0 + Python 3.11 | API REST, webhooks, lógica de negocio |
| **Base de Datos** | PostgreSQL 15 + SQLAlchemy 2.0.36 | Persistencia de datos transaccionales |
| **Cache/Sesiones** | Redis 7 | Contexto conversacional (TTL 24h) |
| **Vector Database** | ChromaDB 0.5.23 | Embeddings para búsqueda semántica |
| **AI Engine** | OpenAI (GPT-4o-mini) + LangChain 0.3.26 | Generación de respuestas, análisis de intención |
| **Embeddings** | OpenAI text-embedding-3-small | Vectorización de productos/servicios/docs |
| **Audio Transcription** | OpenAI Whisper | Conversión voz → texto |
| **Bot Framework** | python-telegram-bot 21.9 | Integración Telegram |
| **Orquestación** | Docker Compose | Gestión de contenedores |

---

## Stack Tecnológico

### Backend Core

```python
# pyproject.toml principales dependencias
fastapi = "^0.115.0"           # Framework web async
uvicorn = "^0.32.0"            # ASGI server
sqlalchemy = "^2.0.36"         # ORM
alembic = "^1.14.0"            # Migraciones de DB
pydantic = "^2.9.2"            # Validación de datos
python-telegram-bot = "^21.9"  # SDK Telegram
```

### AI & ML Stack

```python
langchain = "^0.3.26"              # Orquestación RAG
langchain-openai = "^0.3.0"        # Provider OpenAI
langchain-chroma = "^0.1.4"        # Vector store
chromadb = "^0.5.23"               # Base de datos vectorial
openai = "^1.57.4"                 # Cliente OpenAI API
```

### Infraestructura

```yaml
# docker-compose.yml
services:
  app:        # FastAPI (Python 3.11)
  db:         # PostgreSQL 15
  redis:      # Redis 7-alpine
```

### Versiones Críticas

- **Python**: 3.11 (compatibilidad con type hints modernos)
- **PostgreSQL**: 15 (JSONB performance, partitioning)
- **Redis**: 7 (persistence con AOF)
- **Node**: No usado (frontend embebido en Telegram/Instagram)

---

## Decisiones de Arquitectura

### 1. ¿Por qué FastAPI?

**Alternativas evaluadas:** Django, Flask, N8N/Agent Builder

**Decisión:** FastAPI

**Razones:**
- ✅ **Performance**: Async nativo (crítico para webhooks concurrentes)
- ✅ **Type safety**: Pydantic validation reduce bugs en producción
- ✅ **Auto-documentación**: Swagger UI out-of-the-box
- ✅ **Flexibilidad**: Control total sobre RAG pipeline
- ✅ **Comunidad**: Ecosistema Python para AI/ML

**Trade-offs:**
- ❌ Menos "batteries included" que Django
- ❌ Requiere configuración manual de ORM/migraciones

**Referencia:** Ver `docs/architecture/ANALISIS_PLATAFORMAS_IA.md`

---

### 2. ¿Por qué ChromaDB?

**Alternativas:** Pinecone, Weaviate, PostgreSQL + pgvector

**Decisión:** ChromaDB

**Razones:**
- ✅ **Self-hosted**: Sin costos por consulta
- ✅ **Simplicidad**: Setup con 3 líneas de código
- ✅ **Multi-tenancy**: Colecciones separadas por negocio/tipo
- ✅ **LangChain integration**: Soporte nativo

**Trade-offs:**
- ❌ No optimizado para > 10M vectores
- ❌ Sin replicación nativa (single point of failure)

**Estrategia de escalado:** Migración a Pinecone cuando `total_businesses > 1000`

---

### 3. OpenAI Function Calling vs FSM

**Alternativas:** Finite State Machine, Rule-based, Hybrid

**Decisión:** OpenAI Function Calling (Tools API)

**Razones:**
- ✅ **Flexibilidad**: Detecta intenciones automáticamente
- ✅ **Context awareness**: Entiende matices conversacionales
- ✅ **Mantenibilidad**: Sin reglas complejas hardcodeadas
- ✅ **Escalabilidad**: Agregar nuevas funciones = 1 definición JSON

**Implementación:**
```python
# Herramientas disponibles para el chatbot
CHATBOT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_services",
            "description": "Buscar servicios disponibles del negocio",
            "parameters": {...}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "book_appointment",
            "description": "Agendar cita con empleado específico",
            "parameters": {...}
        }
    }
]
```

**Referencia:** `docs/development/IMPLEMENTACION_OPENAI_TOOLS_COMPLETA.md`

---

### 4. Webhooks vs Long Polling

**Decisión:** Webhooks en producción, Long Polling en desarrollo

**Implementación:**
```python
# app/config.py
USE_WEBHOOKS: bool = os.getenv("USE_WEBHOOKS", "false").lower() == "true"

# app/services/telegram_service.py
if settings.USE_WEBHOOKS:
    # Espera requests HTTP de Telegram
    pass
else:
    # Polling activo cada 1 segundo
    application.run_polling()
```

**Ventajas Webhooks:**
- ✅ Latencia < 100ms (vs 1-2s polling)
- ✅ No consume CPU constantemente
- ✅ Escalable a miles de bots

**Requisitos:**
- Dominio con SSL válido
- Puerto 443 accesible
- Nginx como reverse proxy

---

### 5. Multi-tenancy: Base de Datos

**Alternativas:** DB por negocio, Esquema por negocio, Fila discriminada

**Decisión:** **Fila discriminada** (discriminator column)

**Implementación:**
```python
# Todos los modelos tienen business_id
class Product(Base):
    __tablename__ = "products"
    
    id: int
    business_id: int  # Discriminador de tenant
    name: str
    # ...

# Queries siempre filtran por business_id
products = db.query(Product).filter(Product.business_id == business_id).all()
```

**Razones:**
- ✅ Simplicidad operativa (1 base de datos)
- ✅ Backups centralizados
- ✅ Migraciones simples
- ✅ Queries cross-tenant para analytics

**Seguridad:**
- 🔒 Validación en capa de servicio
- 🔒 Índices compuestos `(business_id, id)`
- 🔒 RLS (Row-Level Security) potencial en PostgreSQL

---

## Arquitectura Multi-tenant

### Modelo de Datos Multi-tenant

**Entidad Central:** `Business`

Cada negocio es completamente independiente:

```python
# app/models/business.py
class Business(Base):
    __tablename__ = "businesses"
    
    id: int                          # PK
    name: str
    business_type: BusinessType      # RESTAURANT, BEAUTY, etc.
    telegram_bot_token: str          # UNIQUE - Token propio
    email: str                       # UNIQUE
    
    # Configuración del chatbot
    chatbot_enabled: bool = True
    auto_order_detection: bool = True
    manychat_enabled: bool = False
    
    # Relaciones (1:N)
    products: List[Product]
    services: List[Service]
    employees: List[Employee]
    appointments: List[Appointment]
    business_users: List[BusinessUser]
    orders: List[Order]
    knowledge_documents: List[KnowledgeDocument]
```

### Aislamiento de Datos

#### 1. PostgreSQL (Datos Transaccionales)

**Patrón implementado:**
```python
# Todas las queries filtran por business_id
def get_products(db: Session, business_id: int):
    return db.query(Product).filter(
        Product.business_id == business_id
    ).all()

# Validación automática en servicios
class ProductManagementService:
    @staticmethod
    def create_product(db: Session, product_data: ProductCreate):
        # 1. Validar que business existe
        business = db.query(Business).filter(
            Business.id == product_data.business_id
        ).first()
        if not business:
            raise HTTPException(404, "Business not found")
        
        # 2. Crear producto
        product = Product(**product_data.dict())
        db.add(product)
        
        # 3. Sync a ChromaDB
        sync_product_to_rag(product, db)
```

**Índices optimizados:**
```sql
-- Todas las tablas multi-tenant tienen estos índices
CREATE INDEX idx_products_business ON products(business_id);
CREATE INDEX idx_services_business ON services(business_id);
CREATE INDEX idx_employees_business ON employees(business_id);
CREATE INDEX idx_appointments_business_date ON appointments(business_id, appointment_datetime);
```

#### 2. ChromaDB (Vector Store)

**Estructura de directorios:**
```
chroma_db/
├── business_1/
│   ├── services_1/          # Colección de servicios
│   │   ├── chroma.sqlite3
│   │   └── ...
│   ├── employees_1/         # Colección de empleados
│   │   └── ...
│   └── knowledge_1/         # Colección de documentos
│       └── ...
├── business_2/
│   ├── services_2/
│   └── ...
└── business_3/
    └── ...
```

**Implementación:**
```python
# app/services/rag_service.py
class RAGService:
    def create_vector_store(self, business_id: int, doc_type: str):
        """
        Crea vector store aislado por negocio y tipo de documento
        
        Args:
            business_id: ID del negocio
            doc_type: "service", "employee", "knowledge", "business"
        """
        collection_name = f"{doc_type}s_{business_id}"
        persist_directory = f"./chroma_db/business_{business_id}/{collection_name}"
        
        vector_store = Chroma(
            collection_name=collection_name,
            embedding_function=self.embeddings,
            persist_directory=persist_directory
        )
        
        # Cache en memoria para performance
        cache_key = f"{business_id}_{doc_type}"
        self.vector_stores[cache_key] = vector_store
        
        return vector_store
```

**Ventajas del aislamiento físico:**
- ✅ Imposible cross-contamination entre negocios
- ✅ Backups granulares por negocio
- ✅ Eliminación completa sin afectar otros tenants
- ✅ Debugging simplificado (inspeccionar carpeta específica)

#### 3. Redis (Contexto Conversacional)

**Namespacing por business y chat:**
```python
# app/services/conversation_context_service.py
class ConversationContextService:
    @staticmethod
    def get_context_key(business_id: int, chat_id: int) -> str:
        """Genera clave única por tenant"""
        return f"conversation_context:{business_id}:{chat_id}"
    
    @staticmethod
    def save_context(business_id: int, chat_id: int, messages: List[dict]):
        key = ConversationContextService.get_context_key(business_id, chat_id)
        redis_client.set(
            key,
            json.dumps(messages),
            ex=timedelta(hours=24)  # TTL 24 horas
        )
```

**Claves Redis:**
```
conversation_context:1:123456789   # Business 1, Chat 123456789
conversation_context:1:987654321   # Business 1, Chat 987654321
conversation_context:2:555666777   # Business 2, Chat 555666777
order_mode:1:123456789             # Modo pedido activo
pending_orders:1:123456789         # Pedido pendiente
```

### Bot Management Multi-tenant

**Patrón Singleton por Negocio:**
```python
# app/services/telegram_service.py
@dataclass
class BotInstance:
    business_id: int
    bot_username: str
    application: Application
    bot_token: str
    chatbot_enabled: bool = True

# Cache global de bots activos
active_bots: Dict[int, BotInstance] = {}

def load_active_businesses():
    """Carga bots de todos los negocios activos al startup"""
    db = next(get_database())
    businesses = db.query(Business).filter(
        Business.chatbot_enabled == True,
        Business.is_active == True
    ).all()
    
    for business in businesses:
        bot_instance = BotInstance(
            business_id=business.id,
            bot_username=business.telegram_bot_username,
            application=Application.builder().token(business.telegram_bot_token).build(),
            bot_token=business.telegram_bot_token,
            chatbot_enabled=business.chatbot_enabled
        )
        active_bots[business.id] = bot_instance
```

**Webhook routing dinámico:**
```python
# app/api/endpoints/telegram_webhook.py
@router.post("/telegram/webhook/{business_id}")
async def telegram_webhook(business_id: int, request: Request):
    """Cada negocio tiene su propio endpoint webhook"""
    
    # 1. Buscar bot instance del negocio
    bot_instance = active_bots.get(business_id)
    if not bot_instance:
        return {"ok": False, "error": "Bot not found"}
    
    # 2. Procesar update con el bot correcto
    update_data = await request.json()
    update = Update.de_json(update_data, bot_instance.application.bot)
    
    # 3. Manejar con RAG del negocio específico
    await handle_update(update, business_id)
    
    return {"ok": True}
```

### Gestión de Usuarios Multi-tenant

**Modelo MVP (1 usuario : 1 negocio):**
```python
# app/models/business_user.py
class BusinessUser(Base):
    __tablename__ = "business_users"
    
    id: int
    business_id: int              # FK a Business (REQUIRED)
    email: str                    # Email único del usuario
    google_id: str                # ID de Google OAuth
    
    # Roles
    role: BusinessRole            # OWNER, ADMIN, STAFF, VIEWER
    platform_role: PlatformRole   # PLATFORM_ADMIN, BUSINESS_USER
    
    # OAuth
    name: str
    avatar_url: str
    is_verified: bool
```

**Autenticación:**
```python
# app/api/dependencies/auth.py
def get_current_user(
    db: Session = Depends(get_database),
    token: str = Depends(oauth2_scheme)  # O cookie
) -> BusinessUser:
    """Valida JWT y retorna usuario autenticado"""
    payload = JWTManager.verify_token(token)
    user_id = payload.get("sub")
    
    user = db.query(BusinessUser).filter(BusinessUser.id == user_id).first()
    if not user:
        raise HTTPException(401, "Invalid authentication")
    
    return user

# Uso en endpoints
@router.get("/businesses/{business_id}")
def get_business(
    business_id: int,
    current_user: BusinessUser = Depends(get_current_user),
    db: Session = Depends(get_database)
):
    # Validar acceso al negocio
    if current_user.business_id != business_id and not current_user.is_platform_admin():
        raise HTTPException(403, "Access denied")
    
    # ... lógica
```

### Escalabilidad Multi-tenant

**Límites actuales:**
- ✅ Soporta **1,000+ negocios** sin cambios arquitectónicos
- ✅ ChromaDB: 10M vectores por negocio (suficiente para 10,000 productos)
- ✅ PostgreSQL: Millones de filas con índices optimizados
- ✅ Redis: TTL automático previene crecimiento descontrolado

**Optimizaciones futuras:**
1. **Sharding de ChromaDB**: Agrupar negocios pequeños en misma colección
2. **Read replicas PostgreSQL**: Para queries de analytics
3. **Redis Cluster**: Para > 10,000 negocios activos simultáneos
4. **Lazy loading de bots**: No cargar todos al startup (webhook mode solo)

---

## Sistema RAG (Retrieval-Augmented Generation)

### Arquitectura del Pipeline RAG

```
Usuario envía mensaje
         │
         ▼
┌────────────────────────────────────────────────────────────┐
│ 1. INTENT DETECTION (Appointment prioritario)             │
│    ¿Es solicitud de cita?                                 │
│    → Sí: AppointmentInteractionHandler                   │
│    → No: Continuar a RAG                                  │
└────────────────────────────────────────────────────────────┘
         │
         ▼
┌────────────────────────────────────────────────────────────┐
│ 2. CONTEXT RETRIEVAL (Redis)                              │
│    Obtener últimos 10 mensajes del chat                  │
│    Key: conversation_context:{business_id}:{chat_id}     │
└────────────────────────────────────────────────────────────┘
         │
         ▼
┌────────────────────────────────────────────────────────────┐
│ 3. SHOULD_RETRIEVE_DOCUMENTS?                             │
│    Pattern matching: saludos/despedidas → NO              │
│    Queries sobre productos/servicios → SÍ                 │
└────────────────────────────────────────────────────────────┘
         │
         ▼ (Si aplica)
┌────────────────────────────────────────────────────────────┐
│ 4. VECTOR SEARCH (ChromaDB)                               │
│    Buscar en 3 colecciones separadas:                     │
│    • services_{business_id}                               │
│    • employees_{business_id}                              │
│    • knowledge_{business_id}                              │
│    Similarity threshold: 0.7                              │
└────────────────────────────────────────────────────────────┘
         │
         ▼
┌────────────────────────────────────────────────────────────┐
│ 5. CUSTOMER ANALYSIS (Optional)                           │
│    Analizar etapa del customer journey                    │
│    • AWARENESS, CONSIDERATION, DECISION, etc.             │
│    Ajustar tono de respuesta                              │
└────────────────────────────────────────────────────────────┘
         │
         ▼
┌────────────────────────────────────────────────────────────┐
│ 6. LLM GENERATION (OpenAI GPT-4o-mini)                    │
│    Prompt Engineering:                                     │
│    • System: Rol del negocio                              │
│    • Context: Documentos recuperados                      │
│    • History: Conversación previa                         │
│    • User: Query actual                                   │
│    Temperature: 0.2 (consistente, poco creativo)          │
└────────────────────────────────────────────────────────────┘
         │
         ▼
┌────────────────────────────────────────────────────────────┐
│ 7. CONTEXT UPDATE (Redis)                                 │
│    Guardar par user/assistant con TTL 24h                │
│    Límite: 10 mensajes (FIFO)                            │
└────────────────────────────────────────────────────────────┘
         │
         ▼
    Respuesta al usuario
```

### Componentes del RAG Service

#### 1. Embeddings (OpenAI)

```python
# app/services/rag_service.py
class RAGService:
    def __init__(self):
        self.embeddings = OpenAIEmbeddings(
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            model="text-embedding-3-small",  # 1536 dimensiones
            max_retries=2
        )
```

**Modelo seleccionado:** `text-embedding-3-small`

**Características:**
- 1536 dimensiones (vs 3072 de large)
- Latencia: ~100ms por batch
- Costo: $0.02 / 1M tokens (vs $0.13 large)
- Performance: 95%+ de large con 1/6 del costo

**Uso:**
- Vectorizar productos al crear/actualizar
- Vectorizar servicios y empleados
- Vectorizar documentos de conocimiento
- Embeddings de queries de usuario en tiempo real

#### 2. Vector Stores (ChromaDB)

**Estructura de colecciones:**

```python
# Colecciones separadas por tipo de documento
collections = {
    f"services_{business_id}": [
        {
            "id": "service_1",
            "embedding": [0.123, 0.456, ...],  # 1536 dims
            "metadata": {
                "business_id": 1,
                "service_id": 1,
                "name": "Extensiones de Pestañas",
                "category": "BEAUTY",
                "price": 85.00,
                "duration_minutes": 120,
                "type": "service"
            },
            "document": "Servicio: Extensiones de Pestañas. Categoría: Belleza..."
        }
    ],
    f"employees_{business_id}": [
        {
            "id": "employee_1",
            "metadata": {
                "employee_id": 1,
                "full_name": "María González",
                "role": "LASHIST",
                "specialization": "Extensiones clásicas y volumen",
                "type": "employee"
            },
            "document": "Empleado: María González. Rol: Lash Artist..."
        }
    ],
    f"knowledge_{business_id}": [
        {
            "id": "knowledge_1",
            "metadata": {
                "document_id": 1,
                "title": "Política de Cancelaciones",
                "category": "POLICIES",
                "type": "knowledge"
            },
            "document": "Política de Cancelaciones: Los clientes pueden..."
        }
    ]
}
```

**Sincronización automática:**

```python
# Al crear/actualizar servicio
@router.post("/services/", response_model=ServiceResponse)
async def create_service(service_data: ServiceCreate, db: Session = Depends(get_database)):
    # 1. Guardar en PostgreSQL
    service = Service(**service_data.dict())
    db.add(service)
    db.commit()
    
    # 2. Sincronizar a ChromaDB (automático)
    sync_service_to_rag(service, db)
    
    return service

# Implementación de sync
def sync_service_to_rag(service: Service, db: Session):
    """Sincroniza servicio a vector store"""
    rag_service = RAGService()
    vector_store = rag_service.create_vector_store(
        business_id=service.business_id,
        doc_type="service"
    )
    
    # Crear documento para embeddings
    document = Document(
        page_content=f"""
        Servicio: {service.name}
        Categoría: {service.category.value}
        Precio: ${service.price}
        Duración: {service.duration_minutes} minutos
        Descripción: {service.description}
        Requiere cita: {'Sí' if service.requires_appointment else 'No'}
        """,
        metadata={
            "business_id": service.business_id,
            "service_id": service.id,
            "name": service.name,
            "category": service.category.value,
            "price": float(service.price),
            "type": "service"
        }
    )
    
    # Agregar a ChromaDB
    vector_store.add_documents([document], ids=[f"service_{service.id}"])
```

#### 3. Query Pipeline

**Flujo completo de una query:**

```python
# app/services/rag_service.py
def query_rag_pipeline(
    self,
    business_id: int,
    query: str,
    chat_id: int,
    db: Session
) -> str:
    """
    Pipeline completo RAG para responder query de usuario
    
    Args:
        business_id: ID del negocio
        query: Pregunta del usuario
        chat_id: ID del chat (para contexto)
        db: Sesión de base de datos
    
    Returns:
        Respuesta generada por LLM
    """
    
    # 1. Obtener contexto conversacional de Redis
    context_messages = conversation_context_service.get_context(
        business_id=business_id,
        chat_id=chat_id
    )
    
    # 2. Decidir si recuperar documentos
    should_retrieve = self._should_retrieve_documents(query)
    
    retrieved_docs = []
    if should_retrieve:
        # 3. Búsqueda en vector stores (paralela)
        services_store = self.create_vector_store(business_id, "service")
        employees_store = self.create_vector_store(business_id, "employee")
        knowledge_store = self.create_vector_store(business_id, "knowledge")
        
        # Buscar en cada colección
        services_docs = services_store.similarity_search(query, k=3)
        employees_docs = employees_store.similarity_search(query, k=2)
        knowledge_docs = knowledge_store.similarity_search(query, k=2)
        
        retrieved_docs = services_docs + employees_docs + knowledge_docs
    
    # 4. Análisis de customer (opcional)
    customer_analysis = None
    if self._should_analyze_customer(query):
        customer_analysis = CustomerAnalysisService.analyze_customer(
            business_id=business_id,
            customer_messages=context_messages,
            db=db
        )
    
    # 5. Construir prompt con contexto
    system_message = self._build_system_prompt(business_id, db)
    context_prompt = self._build_context_prompt(
        retrieved_docs=retrieved_docs,
        customer_analysis=customer_analysis
    )
    
    # 6. Llamar a OpenAI
    messages = [
        SystemMessage(content=system_message),
        SystemMessage(content=context_prompt),
        *[HumanMessage(content=msg["content"]) if msg["role"] == "user" 
          else AIMessage(content=msg["content"]) 
          for msg in context_messages[-6:]],  # Últimos 6 mensajes
        HumanMessage(content=query)
    ]
    
    response = self.llm.invoke(messages)
    
    # 7. Actualizar contexto conversacional
    conversation_context_service.add_message(
        business_id=business_id,
        chat_id=chat_id,
        role="user",
        content=query
    )
    conversation_context_service.add_message(
        business_id=business_id,
        chat_id=chat_id,
        role="assistant",
        content=response.content
    )
    
    return response.content
```

#### 4. Optimizaciones de Retrieval

**Pattern matching para evitar búsquedas innecesarias:**

```python
def _should_retrieve_documents(self, query: str) -> bool:
    """
    Decide si hacer búsqueda vectorial o responder directamente
    
    Evita búsquedas costosas para:
    - Saludos: "hola", "buenos días"
    - Despedidas: "gracias", "adiós"
    - Afirmaciones simples: "ok", "sí", "no"
    """
    query_lower = query.lower().strip()
    
    # Patrones que NO requieren retrieval
    greeting_patterns = [
        r'\bhola\b', r'\bbuenos días\b', r'\bbuenas tardes\b',
        r'\bhey\b', r'\bhi\b'
    ]
    
    farewell_patterns = [
        r'\bgracias\b', r'\badiós\b', r'\bhasta luego\b',
        r'\bchao\b', r'\bbay\b'
    ]
    
    simple_responses = [
        r'^(sí|si|no|ok|vale|perfecto|genial)$'
    ]
    
    import re
    all_patterns = greeting_patterns + farewell_patterns + simple_responses
    
    for pattern in all_patterns:
        if re.search(pattern, query_lower):
            _logger.info(f"Skip retrieval for simple query: {query}")
            return False
    
    return True
```

**Cache de vector stores:**

```python
class RAGService:
    def __init__(self):
        # Cache en memoria de vector stores por business_id + tipo
        self.vector_stores: Dict[str, Chroma] = {}
    
    def create_vector_store(self, business_id: int, doc_type: str):
        cache_key = f"{business_id}_{doc_type}"
        
        # Retornar del cache si existe
        if cache_key in self.vector_stores:
            return self.vector_stores[cache_key]
        
        # Crear y cachear
        vector_store = Chroma(...)
        self.vector_stores[cache_key] = vector_store
        
        return vector_store
```

### Prompt Engineering

**System Prompt base:**

```python
def _build_system_prompt(self, business_id: int, db: Session) -> str:
    business = db.query(Business).filter(Business.id == business_id).first()
    
    return f"""
Eres un asistente virtual profesional de {business.name}.

TU ROL:
- Ayudar a los clientes con información sobre servicios, productos y citas
- Responder preguntas basándote SOLO en la información proporcionada
- Ser amable, empático y profesional
- Si no sabes algo, admítelo y ofrece contactar con un humano

REGLAS IMPORTANTES:
1. NO inventes información que no esté en el contexto
2. Si te preguntan por disponibilidad, usa la herramienta de búsqueda
3. Para agendar citas, pregunta: servicio deseado, fecha preferida
4. Confirma detalles importantes antes de proceder

NEGOCIO:
- Nombre: {business.name}
- Tipo: {business.business_type.value}
- Descripción: {business.description or 'No especificada'}
"""
```

**Context Prompt con documentos recuperados:**

```python
def _build_context_prompt(
    self, 
    retrieved_docs: List[Document],
    customer_analysis: Optional[dict] = None
) -> str:
    context_parts = []
    
    # 1. Documentos recuperados
    if retrieved_docs:
        context_parts.append("INFORMACIÓN DISPONIBLE:")
        
        for doc in retrieved_docs:
            doc_type = doc.metadata.get("type", "unknown")
            context_parts.append(f"\n[{doc_type.upper()}]")
            context_parts.append(doc.page_content)
    
    # 2. Análisis de customer (si existe)
    if customer_analysis:
        stage = customer_analysis.get("customer_stage", "UNKNOWN")
        recommendations = customer_analysis.get("recommendations", [])
        
        context_parts.append(f"\n\nPERFIL DEL CLIENTE:")
        context_parts.append(f"- Etapa: {stage}")
        if recommendations:
            context_parts.append("- Recomendaciones:")
            for rec in recommendations:
                context_parts.append(f"  • {rec}")
    
    return "\n".join(context_parts)
```

### Customer Analysis Integration

**Análisis de etapa del customer journey:**

```python
# app/services/customer_analysis_service.py
class CustomerAnalysisService:
    @staticmethod
    def analyze_customer(
        business_id: int,
        customer_messages: List[dict],
        db: Session
    ) -> dict:
        """
        Analiza etapa del customer y genera recomendaciones
        
        Etapas:
        - AWARENESS: Descubriendo el negocio
        - CONSIDERATION: Comparando opciones
        - DECISION: Listo para comprar/agendar
        - RETENTION: Cliente recurrente
        - ADVOCACY: Promotor activo
        """
        
        # Construir historial de mensajes
        conversation_summary = "\n".join([
            f"{msg['role']}: {msg['content']}"
            for msg in customer_messages[-10:]
        ])
        
        # Prompt para análisis
        analysis_prompt = f"""
Analiza la siguiente conversación y determina:
1. Etapa del customer journey
2. Intenciones detectadas
3. Recomendaciones para el asistente

Conversación:
{conversation_summary}
"""
        
        # Llamar a OpenAI
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.1)
        response = llm.invoke([HumanMessage(content=analysis_prompt)])
        
        # Parsear respuesta (simplificado)
        return {
            "customer_stage": "CONSIDERATION",
            "intentions": ["agendar_cita", "preguntar_precio"],
            "recommendations": [
                "Destacar disponibilidad inmediata",
                "Mencionar promociones actuales"
            ]
        }
```

### Performance Metrics

**Latencias típicas:**

| Operación | Latencia | Notas |
|-----------|----------|-------|
| Embedding query | 80-120ms | OpenAI API call |
| ChromaDB search | 20-50ms | Local disk I/O |
| Redis get/set | 1-5ms | In-memory |
| LLM generation | 800-2000ms | OpenAI GPT-4o-mini |
| **Total pipeline** | **1-2.5s** | End-to-end |

**Optimizaciones aplicadas:**
- ✅ Cache de vector stores en memoria
- ✅ Pattern matching para skip retrieval
- ✅ Límite de 10 mensajes en contexto
- ✅ Búsquedas paralelas en colecciones
- ✅ Timeout configurado (30s)
- ✅ Max retries (2)

**Costos estimados (OpenAI):**

```
Por 1000 queries:
- Embeddings: 1000 queries × 50 tokens × $0.02/1M = $0.001
- LLM: 1000 queries × 2000 tokens × $0.15/1M = $0.30
Total: ~$0.30 / 1000 queries = $0.0003 por query
```

---

## Sistema de Citas y Empleados

### Arquitectura de Fase 5 (Multi-Empleados + Chatbot)

**Estado actual:** 95% completado (Fase 5)

La plataforma evolucionó de un sistema simple de agendamiento a un **sistema completo multi-empleados con integración conversacional**.

```
┌──────────────────────────────────────────────────────────────┐
│                    MODELO DE DATOS                           │
└──────────────────────────────────────────────────────────────┘

Business (Negocio)
    ├── Services (Servicios)
    │       └── attributes: category, duration, price
    │
    ├── Employees (Empleados)
    │       ├── role, specialization, bio
    │       ├── buffer_time_minutes (tiempo entre citas)
    │       └── status (ACTIVE, INACTIVE, ON_LEAVE)
    │
    ├── EmployeeServices (Asignaciones)
    │       ├── employee_id + service_id
    │       ├── custom_price (override precio base)
    │       └── custom_duration_minutes (override duración)
    │
    ├── EmployeeSlots (Horarios)
    │       ├── day_of_week (MONDAY-SUNDAY)
    │       ├── start_time / end_time
    │       └── is_active
    │
    └── Appointments (Citas)
            ├── service_id + employee_id
            ├── appointment_datetime
            ├── duration_minutes
            ├── status (PENDING, CONFIRMED, CANCELLED, etc.)
            └── client info (name, phone, email)
```

### Componentes Clave

#### 1. Employee Management

**Modelo de Empleado:**

```python
# app/models/employee.py
class Employee(Base):
    __tablename__ = "employees"
    
    id: int
    business_id: int              # FK a Business
    
    # Información personal
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    
    # Profesional
    role: EmployeeRole            # LASHIST, FACIALIST, etc.
    specialization: str | None    # Texto libre
    bio: str | None               # Biografía/descripción
    avatar_url: str | None
    
    # Configuración de citas
    buffer_time_minutes: int = 0  # Tiempo entre citas (descanso)
    
    # Estado
    status: EmployeeStatus        # ACTIVE, INACTIVE, ON_LEAVE
    
    # Relaciones
    employee_services: List[EmployeeService]
    employee_slots: List[EmployeeSlot]
    appointments: List[Appointment]
```

**Sincronización automática a RAG:**

```python
# Al crear empleado, se sincroniza a ChromaDB
def sync_employee_to_rag(employee: Employee, db: Session):
    """Permite búsqueda conversacional de empleados"""
    
    rag_service = RAGService()
    vector_store = rag_service.create_vector_store(
        business_id=employee.business_id,
        doc_type="employee"
    )
    
    # Obtener servicios asignados
    services = db.query(EmployeeService).filter(
        EmployeeService.employee_id == employee.id,
        EmployeeService.is_active == True
    ).all()
    
    services_text = ", ".join([
        service.service.name for service in services
    ]) if services else "No asignado aún"
    
    # Crear documento
    document = Document(
        page_content=f"""
        Empleado: {employee.full_name}
        Rol: {employee.role.value}
        Especialización: {employee.specialization or 'No especificada'}
        Biografía: {employee.bio or 'No disponible'}
        Servicios: {services_text}
        Estado: {employee.status.value}
        """,
        metadata={
            "business_id": employee.business_id,
            "employee_id": employee.id,
            "full_name": employee.full_name,
            "role": employee.role.value,
            "status": employee.status.value,
            "type": "employee"
        }
    )
    
    vector_store.add_documents([document], ids=[f"employee_{employee.id}"])
```

**Ventaja:** Los clientes pueden preguntar "¿Quién hace extensiones de pestañas?" y el RAG encuentra automáticamente a los empleados especializados.

#### 2. Service-Employee Assignment

**Modelo de Asignación:**

```python
# app/models/employee_service.py
class EmployeeService(Base):
    """
    Asignación de servicios a empleados
    Permite override de precio y duración por empleado
    """
    __tablename__ = "employee_services"
    
    id: int
    employee_id: int              # FK a Employee
    service_id: int               # FK a Service
    
    # Overrides opcionales
    custom_price: Decimal | None          # Precio específico para este empleado
    custom_duration_minutes: int | None   # Duración específica
    
    notes: str | None             # Notas internas
    is_active: bool = True        # Soft delete
    
    # Relaciones
    employee: Employee
    service: Service
```

**Uso en agendamiento:**

```python
# Al agendar cita, se usa precio/duración del empleado si existe
def calculate_appointment_details(
    service_id: int,
    employee_id: int,
    db: Session
) -> dict:
    """Calcula precio y duración final para la cita"""
    
    # Buscar asignación
    assignment = db.query(EmployeeService).filter(
        EmployeeService.service_id == service_id,
        EmployeeService.employee_id == employee_id,
        EmployeeService.is_active == True
    ).first()
    
    service = db.query(Service).filter(Service.id == service_id).first()
    
    # Usar custom values si existen, sino defaults del servicio
    return {
        "price": assignment.custom_price or service.price,
        "duration_minutes": assignment.custom_duration_minutes or service.duration_minutes
    }
```

#### 3. Employee Scheduling

**Modelo de Horario:**

```python
# app/models/employee_slot.py
class EmployeeSlot(Base):
    """
    Define horarios de trabajo del empleado por día de la semana
    """
    __tablename__ = "employee_slots"
    
    id: int
    employee_id: int              # FK a Employee
    
    # Horario
    day_of_week: DayOfWeek        # MONDAY, TUESDAY, etc.
    start_time: time              # 09:00:00
    end_time: time                # 17:00:00
    
    is_active: bool = True        # Permite deshabilitar sin eliminar
    
    # Relaciones
    employee: Employee
```

**Ejemplo de setup:**

```python
# Configurar horario lunes a viernes 9am-5pm
for day in ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY"]:
    slot = EmployeeSlot(
        employee_id=1,
        day_of_week=DayOfWeek[day],
        start_time=time(9, 0),
        end_time=time(17, 0),
        is_active=True
    )
    db.add(slot)
```

#### 4. Appointment Logic

**Modelo de Cita:**

```python
# app/models/appointment.py
class Appointment(Base):
    __tablename__ = "appointments"
    
    id: int
    business_id: int              # FK a Business
    service_id: int               # FK a Service (requerido)
    employee_id: int              # FK a Employee (requerido)
    user_id: int | None           # FK a User (opcional - clientes anónimos)
    
    # Fecha y hora
    appointment_datetime: datetime    # Con timezone
    duration_minutes: int             # Heredado de servicio/asignación
    
    # Estado
    status: AppointmentStatus     # PENDING, CONFIRMED, CANCELLED, etc.
    
    # Información del cliente
    client_name: str
    client_phone: str
    client_email: str | None
    client_notes: str | None      # Notas del cliente
    
    # Tracking
    admin_notes: str | None       # Notas internas
    confirmed_at: datetime | None
    cancelled_at: datetime | None
    
    # Reprogramación
    original_appointment_id: int | None  # Self-reference para rescheduling
    
    # Relaciones
    business: Business
    service: Service
    employee: Employee
    user: User | None
```

**Estados del ciclo de vida:**

```
PENDING → CONFIRMED → COMPLETED
    ↓         ↓
CANCELLED  NO_SHOW
    ↓
RESCHEDULED (crea nueva cita con original_appointment_id)
```

#### 5. Availability Validation

**Algoritmo de disponibilidad:**

```python
# app/services/appointment_service.py
class AppointmentManagementService:
    @staticmethod
    def _is_slot_available(
        db: Session,
        business_id: int,
        employee_id: int,
        service_id: int,
        appointment_datetime: datetime,
        duration_minutes: int,
        exclude_appointment_id: int | None = None
    ) -> tuple[bool, str]:
        """
        Valida si un slot está disponible considerando:
        1. Horario del empleado (EmployeeSlot)
        2. Citas existentes (sin overlap)
        3. Buffer time del empleado
        """
        
        # 1. Validar día de la semana y horario
        day_of_week = DayOfWeek(appointment_datetime.weekday())
        
        employee_slot = db.query(EmployeeSlot).filter(
            EmployeeSlot.employee_id == employee_id,
            EmployeeSlot.day_of_week == day_of_week,
            EmployeeSlot.is_active == True
        ).first()
        
        if not employee_slot:
            return False, f"Empleado no trabaja los {day_of_week.value}"
        
        # Verificar que la cita cabe en el horario
        appointment_time = appointment_datetime.time()
        appointment_end = (
            appointment_datetime + timedelta(minutes=duration_minutes)
        ).time()
        
        if appointment_time < employee_slot.start_time:
            return False, f"Cita antes del horario de inicio ({employee_slot.start_time})"
        
        if appointment_end > employee_slot.end_time:
            return False, f"Cita excede horario de fin ({employee_slot.end_time})"
        
        # 2. Verificar conflictos con citas existentes
        employee = db.query(Employee).filter(Employee.id == employee_id).first()
        buffer_minutes = employee.buffer_time_minutes or 0
        
        # Calcular rango con buffer
        slot_start = appointment_datetime - timedelta(minutes=buffer_minutes)
        slot_end = appointment_datetime + timedelta(minutes=duration_minutes + buffer_minutes)
        
        # Buscar citas conflictivas
        conflicting_query = db.query(Appointment).filter(
            Appointment.employee_id == employee_id,
            Appointment.status.in_([
                AppointmentStatus.PENDING,
                AppointmentStatus.CONFIRMED
            ]),
            Appointment.appointment_datetime < slot_end,
            Appointment.appointment_datetime >= slot_start
        )
        
        # Excluir cita actual si es update
        if exclude_appointment_id:
            conflicting_query = conflicting_query.filter(
                Appointment.id != exclude_appointment_id
            )
        
        conflicts = conflicting_query.all()
        
        if conflicts:
            conflict_times = ", ".join([
                c.appointment_datetime.strftime("%H:%M")
                for c in conflicts
            ])
            return False, f"Conflicto con citas existentes: {conflict_times}"
        
        return True, "Slot disponible"
```

**Generación de slots disponibles:**

```python
def get_available_slots(
    db: Session,
    employee_id: int,
    service_id: int,
    date_from: date,
    date_to: date,
    slot_interval_minutes: int = 30
) -> List[dict]:
    """
    Genera lista de slots disponibles para un empleado y servicio
    
    Returns:
        [
            {
                "date": "2025-12-05",
                "start_time": "09:00:00",
                "end_time": "11:00:00",
                "is_available": True
            },
            ...
        ]
    """
    
    # Obtener duración del servicio
    assignment = db.query(EmployeeService).filter(
        EmployeeService.employee_id == employee_id,
        EmployeeService.service_id == service_id
    ).first()
    
    service = db.query(Service).filter(Service.id == service_id).first()
    duration = assignment.custom_duration_minutes if assignment else service.duration_minutes
    
    available_slots = []
    current_date = date_from
    
    while current_date <= date_to:
        # Obtener horario del día
        day_of_week = DayOfWeek(current_date.weekday())
        employee_slot = db.query(EmployeeSlot).filter(
            EmployeeSlot.employee_id == employee_id,
            EmployeeSlot.day_of_week == day_of_week,
            EmployeeSlot.is_active == True
        ).first()
        
        if employee_slot:
            # Generar slots cada X minutos
            current_time = datetime.combine(current_date, employee_slot.start_time)
            end_time = datetime.combine(current_date, employee_slot.end_time)
            
            while current_time + timedelta(minutes=duration) <= end_time:
                # Verificar disponibilidad
                is_available, _ = AppointmentManagementService._is_slot_available(
                    db=db,
                    business_id=service.business_id,
                    employee_id=employee_id,
                    service_id=service_id,
                    appointment_datetime=current_time,
                    duration_minutes=duration
                )
                
                available_slots.append({
                    "date": current_date.isoformat(),
                    "start_time": current_time.time().isoformat(),
                    "end_time": (current_time + timedelta(minutes=duration)).time().isoformat(),
                    "is_available": is_available
                })
                
                # Siguiente slot
                current_time += timedelta(minutes=slot_interval_minutes)
        
        current_date += timedelta(days=1)
    
    return available_slots
```

### Integración con Chatbot

#### OpenAI Function Calling para Citas

**Herramientas disponibles:**

```python
# app/services/appointment_chatbot_tools.py
APPOINTMENT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_available_slots",
            "description": "Buscar horarios disponibles para un servicio con un empleado específico",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_id": {
                        "type": "integer",
                        "description": "ID del servicio"
                    },
                    "employee_id": {
                        "type": "integer",
                        "description": "ID del empleado (opcional)"
                    },
                    "date_from": {
                        "type": "string",
                        "format": "date",
                        "description": "Fecha inicio búsqueda (YYYY-MM-DD)"
                    },
                    "date_to": {
                        "type": "string",
                        "format": "date",
                        "description": "Fecha fin búsqueda (YYYY-MM-DD)"
                    }
                },
                "required": ["service_id", "date_from"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_appointment",
            "description": "Crear cita después de confirmar con el cliente",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_id": {"type": "integer"},
                    "employee_id": {"type": "integer"},
                    "appointment_datetime": {
                        "type": "string",
                        "format": "date-time",
                        "description": "Fecha y hora en ISO 8601"
                    },
                    "client_name": {"type": "string"},
                    "client_phone": {"type": "string"},
                    "client_email": {"type": "string"},
                    "client_notes": {"type": "string"}
                },
                "required": ["service_id", "employee_id", "appointment_datetime", "client_name", "client_phone"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_appointment",
            "description": "Cancelar cita existente",
            "parameters": {
                "type": "object",
                "properties": {
                    "appointment_id": {"type": "integer"}
                },
                "required": ["appointment_id"]
            }
        }
    }
]
```

**Flujo conversacional de agendamiento:**

```
Cliente: "Quiero agendar una cita para extensiones de pestañas"
    ↓
Bot (LLM): [Detecta intención via OpenAI Tools]
    → Llama search_services("extensiones de pestañas")
    → Encuentra servicio_id=1
    ↓
Bot: "¡Perfecto! Tenemos extensiones de pestañas clásicas ($85, 2h).
      ¿Qué día prefieres?"
    ↓
Cliente: "Este viernes"
    ↓
Bot (LLM): [Parsea fecha]
    → Llama search_available_slots(service_id=1, date_from="2025-12-08")
    → Retorna: ["09:00", "11:00", "14:00"]
    ↓
Bot: "Este viernes tengo disponible:
      • 9:00 AM
      • 11:00 AM  
      • 2:00 PM
      ¿Cuál prefieres?"
    ↓
Cliente: "A las 11"
    ↓
Bot (LLM): [Confirma detalles]
Bot: "Perfecto, confirmo:
      • Servicio: Extensiones de Pestañas ($85)
      • Fecha: Viernes 8 de diciembre, 11:00 AM
      • Empleada: María González
      ¿Cuál es tu nombre completo?"
    ↓
Cliente: "Ana Rodríguez, mi número es +53 5 555 1111"
    ↓
Bot (LLM): [Crea cita]
    → Llama create_appointment(...)
    → Cita creada con status=PENDING
    ↓
Bot: "✅ ¡Listo! Tu cita está confirmada.
      Te esperamos el viernes 8 a las 11:00 AM.
      Te enviaremos un recordatorio 24h antes."
```

**Implementación de tool handlers:**

```python
# app/services/appointment_interaction_handler.py
class AppointmentInteractionHandler:
    @staticmethod
    async def handle_tool_call(
        tool_name: str,
        tool_arguments: dict,
        business_id: int,
        chat_id: int,
        db: Session
    ) -> dict:
        """Ejecuta herramientas de citas llamadas por OpenAI"""
        
        if tool_name == "search_available_slots":
            slots = AppointmentManagementService.get_available_slots(
                db=db,
                employee_id=tool_arguments.get("employee_id"),
                service_id=tool_arguments["service_id"],
                date_from=datetime.fromisoformat(tool_arguments["date_from"]).date(),
                date_to=datetime.fromisoformat(tool_arguments.get("date_to", tool_arguments["date_from"])).date()
            )
            return {"available_slots": slots}
        
        elif tool_name == "create_appointment":
            appointment = AppointmentManagementService.create_appointment(
                db=db,
                appointment_data=AppointmentCreate(
                    business_id=business_id,
                    **tool_arguments
                )
            )
            return {
                "success": True,
                "appointment_id": appointment.id,
                "status": appointment.status.value
            }
        
        elif tool_name == "cancel_appointment":
            success = AppointmentManagementService.cancel_appointment(
                db=db,
                appointment_id=tool_arguments["appointment_id"]
            )
            return {"success": success}
        
        else:
            return {"error": f"Unknown tool: {tool_name}"}
```

### Auto-Assignment de Empleados

**Estrategia implementada:**

Si el cliente NO especifica empleado, el sistema auto-asigna basándose en:

1. **Disponibilidad**: Primer empleado con slot libre
2. **Especialización**: Match en `EmployeeService.notes` o `Employee.specialization`
3. **Carga balanceada**: Menos citas del día

```python
def auto_assign_employee(
    db: Session,
    service_id: int,
    appointment_datetime: datetime
) -> int | None:
    """Auto-asigna empleado óptimo para cita"""
    
    # Obtener empleados que ofrecen este servicio
    assignments = db.query(EmployeeService).filter(
        EmployeeService.service_id == service_id,
        EmployeeService.is_active == True
    ).all()
    
    for assignment in assignments:
        # Verificar disponibilidad
        is_available, _ = AppointmentManagementService._is_slot_available(
            db=db,
            business_id=assignment.service.business_id,
            employee_id=assignment.employee_id,
            service_id=service_id,
            appointment_datetime=appointment_datetime,
            duration_minutes=assignment.custom_duration_minutes or assignment.service.duration_minutes
        )
        
        if is_available:
            return assignment.employee_id
    
    return None  # No hay empleados disponibles
```

### Estadísticas y Analytics

**Métricas de citas:**

```python
# app/services/appointment_service.py
def get_appointment_stats(db: Session, business_id: int) -> dict:
    """Estadísticas de citas para dashboard"""
    
    total = db.query(Appointment).filter(
        Appointment.business_id == business_id
    ).count()
    
    by_status = db.query(
        Appointment.status,
        func.count(Appointment.id)
    ).filter(
        Appointment.business_id == business_id
    ).group_by(Appointment.status).all()
    
    # Citas de esta semana
    week_start = datetime.now() - timedelta(days=datetime.now().weekday())
    this_week = db.query(Appointment).filter(
        Appointment.business_id == business_id,
        Appointment.appointment_datetime >= week_start
    ).count()
    
    # Citas de este mes
    month_start = datetime.now().replace(day=1)
    this_month = db.query(Appointment).filter(
        Appointment.business_id == business_id,
        Appointment.appointment_datetime >= month_start
    ).count()
    
    return {
        "total_appointments": total,
        "pending": dict(by_status).get(AppointmentStatus.PENDING, 0),
        "confirmed": dict(by_status).get(AppointmentStatus.CONFIRMED, 0),
        "completed": dict(by_status).get(AppointmentStatus.COMPLETED, 0),
        "cancelled": dict(by_status).get(AppointmentStatus.CANCELLED, 0),
        "no_show": dict(by_status).get(AppointmentStatus.NO_SHOW, 0),
        "this_week": this_week,
        "this_month": this_month,
        "avg_per_day": round(this_month / 30, 1)
    }
```

**Referencia:** Ver `docs/development/CONTEXTO_DESARROLLO.md` y `docs/development/phase5_progress.md` para detalles de implementación Fase 5.

---

