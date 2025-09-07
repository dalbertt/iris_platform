# Telegram SaaS Platform

Plataforma SaaS para crear chatbots de Telegram con IA que automatiza ventas y gestión de productos para múltiples negocios.

## 🚀 ¿Qué hace?

- **Chatbots inteligentes**: Cada negocio tiene su bot con IA que responde preguntas sobre productos
- **Gestión de productos**: Agregar y editar productos desde Telegram o interfaz web
- **Procesamiento de pedidos**: El bot detecta automáticamente cuando un cliente quiere comprar
- **Multi-negocio**: Una plataforma, múltiples empresas con sus propios catálogos

## 🛠️ Tecnologías

- **Backend**: FastAPI + PostgreSQL + Redis
- **IA**: OpenAI + LangChain + ChromaDB (búsquedas semánticas)
- **Bot**: python-telegram-bot
- **Deploy**: Docker Compose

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
# OpenAI (para la IA del chatbot)
OPENAI_API_KEY=tu_key_aqui

# Base de datos
DATABASE_URL=
POSTGRES_DB=
POSTGRES_USER=
POSTGRES_PASSWORD=

# Redis (para conversaciones)
REDIS_HOST=
REDIS_PORT=
REDIS_DB=

# Webhook (opcional, para producción)
USE_WEBHOOKS=
WEBHOOK_BASE_URL=
WEBHOOK_SECRET_TOKEN=
```

## 💬 Cómo usar el Bot

### Para clientes:
- `/start` - Comenzar a chatear
- Hacer preguntas: *"¿Tienen camisetas rojas?"*
- Hacer pedidos: *"Quiero 2 camisetas talla M"*

### Para administradores:
- `/producto_agregar` - Agregar nuevo producto
- `/producto_listar` - Ver catálogo completo
- `/productos_web` - Abrir interfaz web para gestión
- `/help_admin` - Ver todos los comandos

### Ejemplo: Agregar producto
```
Administrador: /producto_agregar
Bot: Envía los datos del producto:

Administrador:
Nombre: Camiseta Premium
Precio: 35.99
Descripción: Camiseta de algodón 100% orgánico
SKU: CAM-001
Tags: ropa,premium
```

## 📁 Estructura del Proyecto

```
app/
├── models/          # Modelos de datos (Business, Product, Order, User)
├── services/        # Lógica de negocio (Telegram, IA, Productos)
├── api/endpoints/   # Endpoints de la API REST
├── static/          # Archivos web para Telegram Web Apps
└── examples/        # Ejemplos y prototipos
```

## 🚀 Despliegue en Producción

1. Configurar variables de entorno
2. Crear bot en @BotFather de Telegram
3. Configurar webhook (recomendado para producción)
4. Ejecutar: `docker-compose up -d`

## 📋 Funcionalidades Principales

- ✅ Chatbot con IA conversacional
- ✅ Gestión de productos multi-negocio
- ✅ Detección automática de pedidos
- ✅ Búsquedas semánticas de productos
- ✅ Interfaz web integrada en Telegram
- ✅ Contexto conversacional persistente
- ✅ API REST completa

---

**¿Problemas?** Revisa los ejemplos en [`app/examples/`](app/examples/) o la documentación en [`docs/`](docs/).