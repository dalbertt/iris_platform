# Telegram SaaS Platform

Plataforma SaaS avanzada para crear chatbots inteligentes multi-canal con IA que automatiza ventas, gestión de productos y atención al cliente para múltiples negocios.

## 🚀 ¿Qué hace?

- **Chatbots inteligentes multi-canal**: Telegram e Instagram (vía Manychat) con IA conversacional
- **Sistema RAG avanzado**: Respuestas basadas en productos + documentos de conocimiento personalizados
- **Procesamiento de audio**: Transcripción de mensajes de voz con Whisper de OpenAI
- **Análisis de clientes**: Detección automática de intención, sentimiento y etapa del embudo de ventas
- **Gestión integral**: Productos, documentos de conocimiento y pedidos desde API o Telegram
- **Multi-negocio**: Plataforma escalable con datos aislados por empresa

## 🛠️ Tecnologías

- **Backend**: FastAPI 0.115.0 + Python 3.11 + PostgreSQL 15 + Redis 7
- **IA**: OpenAI (GPT-4o-mini, Whisper) + LangChain 0.3.26 + ChromaDB 0.5.23
- **Multi-canal**: python-telegram-bot 21.9 + Manychat (Instagram)
- **Vector DB**: ChromaDB con embeddings per-business (text-embedding-3-small)
- **Deploy**: Docker Compose con health checks

## ⚡ Instalación Rápida

1. **Clonar y configurar**:
   ```bash
   git clone <repo>
   cp .env.example .env
   # Editar .env con tus API keys
   ```

2. **Levantar servicios**:
   ```bash
   docker-compose up --build
   ```

3. **Acceder**:
   - API: http://localhost:8000
   - Documentación: http://localhost:8000/docs

## 🔧 Variables de Entorno Requeridas

```bash
# OpenAI (para IA conversacional y transcripción de audio)
OPENAI_API_KEY=sk-...
OPENAI_WHISPER_MODEL=whisper-1

# Base de datos
DATABASE_URL=postgresql://usuario:password@localhost:5432/telegram_saas
POSTGRES_DB=telegram_saas
POSTGRES_USER=postgres
POSTGRES_PASSWORD=tu_password

# Redis (para contexto conversacional)
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# Webhook (recomendado para producción)
USE_WEBHOOKS=false
WEBHOOK_BASE_URL=https://tu-dominio.com
WEBHOOK_SECRET_TOKEN=tu_token_secreto

# Procesamiento de audio
MAX_AUDIO_DURATION_SECONDS=120
MAX_AUDIO_FILE_SIZE_MB=25
TEMP_AUDIO_DIR=./temp_audio
AUDIO_CLEANUP_INTERVAL_HOURS=24

# Optimización
CHROMA_TELEMETRY=false
```

## 💬 Cómo usar el Bot

### Para clientes:
- `/start` - Comenzar conversación con el bot
- **Mensajes de texto**: *"¿Tienen camisetas rojas?"* o *"Horarios de atención"*
- **Mensajes de voz**: El bot transcribe automáticamente usando Whisper
- **Hacer pedidos**: *"Quiero 2 camisetas talla M"* (detección automática)

### Para administradores:
- `/producto_agregar` - Agregar nuevo producto al catálogo
- `/producto_listar` - Ver catálogo completo con paginación
- `/productos_web` - Abrir interfaz web para gestión masiva
- `/help_admin` - Ver todos los comandos disponibles

### Ejemplo: Agregar producto
```
Administrador: /producto_agregar
Bot: Envía los datos del producto en este formato:

Administrador:
Nombre: Camiseta Premium
Precio: 35.99
Descripción: Camiseta de algodón 100% orgánico con diseño exclusivo
Tags: ropa,premium,algodón
```

### Integración con Instagram (Manychat)
Los negocios pueden habilitar respuestas automáticas en Instagram conectando Manychat:
- Webhook endpoint: `/api/v1/manychat/webhook/{business_id}`
- Sistema RAG compartido entre Telegram e Instagram
- Respuestas coherentes cross-platform

## 📁 Estructura del Proyecto

```
app/
├── models/              # Modelos SQLAlchemy (Business, Product, Order, User, Knowledge)
├── services/            # Lógica de negocio
│   ├── rag_service.py           # Sistema RAG + ChromaDB
│   ├── telegram_service.py     # Gestión de bots de Telegram
│   ├── audio_service.py        # Transcripción de audio con Whisper
│   ├── knowledge_service.py    # Gestión de documentos de conocimiento
│   ├── customer_analysis_service.py  # Análisis de intención y sentimiento
│   └── order_service.py        # Detección y procesamiento de pedidos
├── api/endpoints/       # Endpoints REST
│   ├── telegram_webhook.py     # Webhooks de Telegram
│   ├── manychat.py             # Webhooks de Manychat/Instagram
│   ├── product_management.py   # CRUD de productos
│   ├── knowledge_documents.py  # CRUD de documentos
│   └── business.py             # Gestión de negocios
├── schemas/             # Validación Pydantic
├── static/              # Telegram Web Apps (HTML/CSS/JS)
└── templates/           # Plantillas Jinja2
alembic/                 # Migraciones de base de datos
chroma_db/              # Vector stores por negocio (business_1/, business_2/, etc.)
docs/                   # Documentación técnica
```

## 🚀 Despliegue en Producción

1. **Configurar variables de entorno** (ver sección de variables requeridas)
2. **Crear bot en @BotFather** de Telegram y obtener token
3. **Configurar webhook** (recomendado): `USE_WEBHOOKS=true`
4. **Configurar Manychat** (opcional) para integración con Instagram
5. **Ejecutar**: `docker-compose up -d --build`
6. **Configurar webhooks** vía API: `POST /api/v1/telegram/setup-webhooks`

### Endpoints de gestión:
- **Health check**: `GET /health` (estado general)
- **API docs**: `GET /docs` (Swagger UI)
- **Productos**: `POST /api/v1/products/` (crear producto)
- **Conocimiento**: `POST /api/v1/knowledge/` (agregar documentos FAQ/políticas)
- **Telegram webhook**: `POST /telegram/webhook/{business_id}`
- **Manychat webhook**: `POST /manychat/webhook/{business_id}`

## 📋 Funcionalidades Principales

### 🤖 Inteligencia Artificial
- ✅ **Sistema RAG híbrido**: Productos + documentos de conocimiento personalizados
- ✅ **Análisis de clientes**: Detección de intención, sentimiento y etapa del embudo
- ✅ **Transcripción de audio**: Procesamiento de mensajes de voz con Whisper
- ✅ **Respuestas contextuales**: Memoria conversacional con Redis (24h TTL)

### 📱 Multi-canal
- ✅ **Telegram**: Bot nativo con webhooks o polling
- ✅ **Instagram**: Integración vía Manychat para respuestas automáticas
- ✅ **API REST**: Gestión programática completa

### 🛒 Gestión de Negocios
- ✅ **Catálogo de productos**: CRUD completo con sincronización automática a ChromaDB
- ✅ **Documentos de conocimiento**: FAQ, políticas, servicios categorizados
- ✅ **Detección de pedidos**: Análisis automático de intención de compra
- ✅ **Notificaciones de ventas**: Alertas a administradores por Telegram

### 🏢 Multi-tenancy
- ✅ **Aislamiento por negocio**: Bases de datos vectoriales independientes
- ✅ **Configuración personalizada**: Tokens, mensajes de bienvenida, notificaciones
- ✅ **Escalabilidad**: Arquitectura preparada para miles de negocios

### 🔧 Características Técnicas
- ✅ **Arquitectura async**: FastAPI con alto rendimiento
- ✅ **Migraciones automáticas**: Alembic para evolución de esquema
- ✅ **Health checks**: Monitoreo de servicios integrado
- ✅ **Docker**: Despliegue containerizado con volúmenes persistentes

## 🎯 Casos de Uso

### Para Restaurantes
- Menú digitalizado con búsquedas inteligentes
- Procesamiento de pedidos por Telegram/Instagram
- Información de horarios, ubicación y políticas
- Notificaciones automáticas de nuevos pedidos

### Para E-commerce
- Catálogo de productos con variantes y stock
- Atención al cliente 24/7 con IA
- Respuesta a consultas de envíos, devoluciones
- Cross-selling basado en intención del cliente

### Para Servicios
- Documentos de conocimiento (FAQ, precios, procedimientos)
- Agenda y disponibilidad de citas
- Respuestas automáticas en múltiples canales
- Análisis de sentimiento para escalamiento

---

**¿Problemas o dudas?** Revisa la documentación técnica en [`docs/`](docs/) o consulta los health checks en `/health`.