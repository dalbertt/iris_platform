# Telegram SaaS Platform

Plataforma SaaS para crear chatbots de Telegram con IA que automatiza ventas y gestión de productos para múltiples negocios.

## 🚀 Características

- **Multi-negocio**: Cada negocio tiene su propio bot y catálogo
- **Chatbot con IA**: Respuestas inteligentes usando RAG (LangChain + OpenAI)
- **Gestión de productos**: Agregar/editar productos por Telegram o Web App
- **Detección automática de pedidos**: El bot identifica y procesa órdenes
- **Base de datos vectorial**: ChromaDB para búsquedas semánticas
- **Redis**: Contexto conversacional persistente
- **Web Apps de Telegram**: Interfaces web integradas en Telegram

## 📁 Estructura

```
app/
├── models/          # Modelos SQLAlchemy (Business, Product, User, Order)
├── services/        # Lógica de negocio (Telegram, RAG, Productos)
├── api/endpoints/   # API REST endpoints
├── static/          # Archivos estáticos para Web Apps
└── examples/        # Ejemplos y prototipos
```

## 🛠️ Setup Rápido

1. **Clonar y configurar**:
   ```bash
   git clone <repo>
   cp .env.example .env
   # Editar .env con tus tokens y claves API
   ```

2. **Levantar con Docker**:
   ```bash
   docker-compose up --build
   ```

3. **Acceder**:
   - API: `http://localhost:8000`
   - Docs: `http://localhost:8000/docs`

## ⚙️ Variables de Entorno

```bash
# Base de datos
DATABASE_URL=postgresql://postgres:password@db:5432/telegram_saas

# OpenAI para el chatbot
OPENAI_API_KEY=sk-...

# Tokens de bots (uno por negocio)
TELEGRAM_BOT_TOKEN_BUSINESS_1=123456789:ABC...
TELEGRAM_BOT_TOKEN_BUSINESS_2=987654321:XYZ...

# Redis (opcional, para contexto conversacional)
REDIS_URL=redis://redis:6379
```

## 💬 Uso del Bot

### Comandos de usuario:
- `/start` - Iniciar conversación
- `/realizar_pedido` - Activar modo pedido
- Preguntas naturales sobre productos

### Comandos de administrador:
- `/producto_agregar` - Agregar productos
- `/producto_listar` - Ver catálogo
- `/productos_web` - Abrir Web App de gestión
- `/help_admin` - Ver todos los comandos

### Ejemplo de agregar producto:
```
/producto_agregar
Nombre: Camiseta Premium
Precio: 35.99
Descripción: Camiseta de algodón orgánico
SKU: CAM-PREM-001
Tags: ropa,premium,algodón
Keywords: camiseta,remera,playera
```

## 🔧 Stack Tecnológico

- **Backend**: FastAPI + SQLAlchemy + PostgreSQL
- **IA**: LangChain + OpenAI + ChromaDB
- **Telegram**: python-telegram-bot
- **Cache**: Redis
- **Deployment**: Docker + Docker Compose
- **Migraciones**: Alembic

## 📖 Documentación

- [`docs/creacion_productos.md`](docs/creacion_productos.md) - Guía para gestionar productos
- [`docs/docker-commands.md`](docs/docker-commands.md) - Comandos Docker útiles

## 🚀 Despliegue

El proyecto está listo para producción con Docker. Solo necesitas:
1. Configurar variables de entorno
2. Obtener tokens de Telegram Bot
3. Configurar webhook (opcional)
4. `docker-compose up -d`

---

**¿Necesitas ayuda?** Revisa la documentación en [`docs/`](docs/) o los ejemplos en [`app/examples/`](app/examples/).