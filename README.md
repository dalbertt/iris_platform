# Iris Platform

Plataforma SaaS multi-tenant de **asistentes de IA conversacionales para negocios del sector belleza** (salones, lashistas, cejas, tratamientos faciales, barberías, etc.).

Cada negocio obtiene un asistente virtual que conversa con sus clientes por **chat web** y **ejecuta acciones reales**, no solo responde preguntas: agenda citas verificando la disponibilidad real del equipo, responde sobre servicios/precios/profesionales usando la información del negocio, y notifica al equipo al instante.

---

## 💇 ¿Qué ofrece a los negocios?

### Para los clientes del negocio

- **Chat web 24/7** en `/chat/{slug}` — sin instalar nada, desde cualquier dispositivo.
- **Agendamiento de citas conversacional**: el cliente escribe en lenguaje natural (*"quiero un turno mañana por la tarde"*) y el asistente:
  1. Detecta la intención de agendamiento.
  2. Verifica disponibilidad real (empleados, horarios, slots ocupados).
  3. Ofrece horarios libres y confirma la reserva, que queda registrada en el sistema.
- **Respuestas informadas** sobre servicios, precios, duración, profesionales, políticas, cuidados post-servicio y horarios (búsqueda semántica sobre la base de conocimiento del negocio).
- **Catálogo público** en `/{slug}` con los servicios del negocio y su identidad visual, con acceso integrado al chat.

### Para el equipo del negocio (panel de administración)

| Módulo | Qué permite |
|---|---|
| **Citas** | Confirmar, reprogramar, cancelar; estados: pendiente / confirmada / completada / cancelada / no-show |
| **Servicios** | Precios, duración, categorías; sincronización automática al buscador del asistente |
| **Empleados** | Profesionales, servicios que presta cada uno, slots de disponibilidad |
| **Horarios** | Horario de atención por día de la semana, con breaks |
| **Base de conocimiento** | Documentos que el asistente usa para responder (FAQs, políticas, recomendaciones) |
| **Productos e inventario** | Catálogo de productos con variantes y control de stock |
| **Finanzas** | Registro de gastos por categoría y reportes de flujo de caja |
| **Branding** | Logo, colores, banner y favicon propios del negocio |
| **Usuarios** | Acceso con Google; invitaciones con roles (propietario, administrador, empleado) |
| **Notificaciones** | Push (PWA) al equipo cuando llega una cita nueva |

Extras transversales: **moneda dual CUP/USD**, zonas de entrega para productos, y diseño **mobile-first** en todas las interfaces.

---

## 🤖 Cómo funciona el asistente

Pipeline conversacional del chat web:

```mermaid
flowchart LR
    A[Mensaje del cliente] --> B[IntentAnalyzer<br/>GPT-4o-mini]
    B --> C[RetrievalStrategy<br/>qué buscar y cuánto]
    C --> D[(ChromaDB<br/>datos del negocio)]
    D --> E[GPT-4o-mini<br/>+ OpenAI Tools]
    E --> F{¿Acción real?}
    F -->|Sí| G[check_availability<br/>get_available_slots<br/>create_appointment]
    F -->|No| H[Respuesta]
    G --> H
    H --> I[Respuesta en streaming<br/>SSE al cliente]
```

1. **IntentAnalyzer** ([app/services/intent_analyzer.py](app/services/intent_analyzer.py)): detecta intención y entidades (servicio, empleado, fecha/hora) en ~200 ms.
2. **RetrievalStrategy** ([app/services/retrieval_strategy.py](app/services/retrieval_strategy.py)): decide qué tipos de documentos recuperar y cuántos, según la intención.
3. **RAGService** ([app/services/rag_service.py](app/services/rag_service.py)): búsqueda vectorial en ChromaDB sobre servicios, empleados, conocimiento y productos del negocio.
4. **UnifiedConversationWithTools** ([app/services/unified_conversation_with_tools.py](app/services/unified_conversation_with_tools.py)): orquesta GPT-4o-mini con las herramientas disponibles según el tipo de negocio.
5. **OpenAI Tools** ([app/services/openai_tools_service.py](app/services/openai_tools_service.py)): el LLM ejecuta acciones deterministas sobre la base de datos:
   - `check_availability` — verifica un horario específico.
   - `get_available_slots` — lista horarios libres en un rango de fechas.
   - `create_appointment` — registra la cita y dispara la notificación al equipo.

El contexto de conversación se mantiene en **Redis** (ver `conversation_context_service.py`), y todo CRUD de servicios/productos/conocimiento se sincroniza automáticamente a ChromaDB para que el asistente siempre responda con datos actualizados.

### Multi-tenancy

Cada negocio tiene datos completamente aislados:

- Colecciones ChromaDB propias: `chroma_db/business_{id}/` (`services_{id}`, `products_{id}`, `employees_{id}`, `knowledge_{id}`).
- Su propio equipo, agenda, catálogo, branding y contexto de conversaciones.
- Tipos de negocio soportados: **servicios** (citas), **productos** (órdenes), **mixto**.

---

## 🛠️ Stack técnico

| Capa | Tecnología |
|---|---|
| Backend | FastAPI 0.115 (async) · Python 3.11 · Uvicorn |
| Base de datos | PostgreSQL 15 · SQLAlchemy 2.0 · Alembic 1.14 |
| Caché / contexto | Redis 7 |
| Vector DB | ChromaDB 0.5 (colecciones aisladas por negocio) |
| IA | OpenAI GPT-4o-mini (chat) · Whisper (audio) · text-embedding-3-small · LangChain 0.3 |
| Frontend | Jinja2 + vanilla JS (sin frameworks) · CSS mobile-first · PWA con Web Push |
| Validación | Pydantic 2.10 |
| Auth | Google OAuth + JWT + invitaciones por rol |
| Deploy | Docker Compose (app + postgres + redis) tras Nginx |

---

## ⚡ Instalación rápida

```bash
git clone <repo>
cp .env.example .env   # completar las variables (ver abajo)
docker compose up --build
```

- API: http://localhost:8000
- Documentación interactiva (Swagger): http://localhost:8000/docs
- Health check: http://localhost:8000/health

### Variables de entorno principales

```bash
# OpenAI (requerido)
OPENAI_API_KEY=sk-...

# Base de datos y caché
DATABASE_URL=postgresql://postgres:password@db:5432/telegram_saas
REDIS_HOST=redis
REDIS_PORT=6379
# REDIS_PASSWORD=            # opcional

# Autenticación (requerido)
JWT_SECRET_KEY=...           # generar: openssl rand -hex 32
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=http://localhost:8000/api/v1/auth/callback/google

# Notificaciones push PWA (requerido para notificaciones)
VAPID_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n"  # \n literales
VAPID_PUBLIC_KEY=...
VAPID_CLAIMS_EMAIL=info@lab406.com

# Bootstrap del primer admin de plataforma (activar solo en el setup inicial)
ALLOW_BOOTSTRAP=false
BOOTSTRAP_SECRET_KEY=...

# Audio (Whisper)
MAX_AUDIO_DURATION_SECONDS=120
MAX_AUDIO_FILE_SIZE_MB=25
```

> Las variables `USE_WEBHOOKS`, `WEBHOOK_BASE_URL` y `WEBHOOK_SECRET_TOKEN` pertenecen al canal deprecado de Telegram y no son necesarias.

---

## 🚀 Despliegue

`docker-compose.yml` define tres servicios: **app** (FastAPI, expuesta solo en `127.0.0.1:8000` detrás de Nginx), **db** (PostgreSQL 15) y **redis** (Redis 7). Volúmenes persistentes: `postgres_data`, `redis_data`, `./chroma_db` y `./uploads`.

Comandos del [Makefile](Makefile):

```bash
make deploy     # git pull + build + migraciones + logs
make rebuild    # rebuild completo
make restart    # aplicar cambios de .env
make migrate    # alembic upgrade head
make logs       # logs de la app en vivo
make shell      # shell dentro del contenedor
```

Las migraciones de base de datos viven en `alembic/versions/` y se ejecutan con `alembic upgrade head` durante el deploy. Configuración de Nginx de referencia en `nginx/`.

---

## 📊 Estado del proyecto

### ✅ Funcional (en producción)

- Agendamiento de citas end-to-end vía chat (intención → disponibilidad real → reserva en BD → notificación).
- Chat web en `/chat/{slug}` con respuestas en streaming.
- Panel de administración completo: citas, servicios, empleados, horarios, conocimiento, productos, inventario, gastos, cashflow, branding, usuarios.
- RAG multi-tenant con ChromaDB y sincronización automática del catálogo.
- Autenticación con Google + invitaciones con roles.
- Notificaciones Web Push (PWA) al equipo.
- Catálogo público `/{slug}` con identidad visual del negocio.
- Moneda dual CUP/USD.

### 🟡 Parcial (infraestructura lista, falta afinar)

- **Pedidos de productos por chat**: las tools `search_products` y `create_order` existen, pero falta el descuento automático de stock y la notificación al negocio al crear el pedido.
- **Intents de productos** en el analizador de intención.
- **Prompts por tipo de negocio**: hoy el prompt del asistente está orientado a belleza/servicios.

### ❌ No implementado

- Mensajes de voz en el chat web (la transcripción con Whisper existe, pero solo integrada en el flujo legacy).
- SEO / Open Graph del catálogo público.

### ⚠️ Deprecado

- **Bot de Telegram**: el código permanece en el repositorio (`app/services/telegram_*`, endpoints `telegram_*`) pero **no recibe mantenimiento**; solo se conserva el fallback de notificaciones a managers. Las nuevas funcionalidades se implementan exclusivamente sobre el chat web.

---

## 📁 Estructura del proyecto

```
app/
├── api/
│   ├── endpoints/        # Controladores REST + rutas del webapp (thin controllers)
│   └── dependencies/     # Autenticación e inyección de dependencias
├── core/                 # OAuth (Google)
├── models/               # Modelos SQLAlchemy (Business, Appointment, Employee, Product, ...)
├── schemas/              # Validación Pydantic
├── services/             # TODA la lógica de negocio
├── static/               # CSS/JS (mobile-first)
├── templates/            # Jinja2: panel admin, chat web, catálogo público
├── config.py             # Configuración por variables de entorno
├── database.py           # Sesión SQLAlchemy (get_database)
└── main.py               # App FastAPI y registro de routers
alembic/versions/         # Migraciones de base de datos
chroma_db/business_<id>/  # Colecciones vectoriales aisladas por negocio
uploads/                  # Logos, avatares y assets subidos
docs/                     # Documentación técnica y ejecutiva
nginx/                    # Configuración de reverse proxy
scripts/                  # Utilidades operativas y de seguridad
test/                     # Tests y pruebas de concepto
```

Convenciones clave: los endpoints son controladores delgados (toda la lógica vive en `app/services/`), todas las rutas API van bajo `/api/v1`, y cualquier cambio en servicios/productos/conocimiento debe sincronizarse a ChromaDB a través de la capa de servicios.

---

## 📚 Documentación

- [docs/](docs/README.md) — índice completo: arquitectura, despliegue, guías, migraciones y seguridad.
- [docs/executive/](docs/executive/README.md) — visión de producto, estrategia y estado del proyecto (documentos datados).
- [docs/architecture/](docs/architecture/) — decisiones técnicas y sistema RAG.
- [docs/deployment/](docs/deployment/) — operación y despliegue.
