# Telegram SaaS Platform

Plataforma SaaS para crear chatbots de Telegram con RAG (Retrieval-Augmented Generation) para comercio conversacional. Permite a múltiples negocios gestionar sus catálogos de productos y automatizar ventas a través de Telegram.

## Características

- **Multi-tenant**: Soporte para múltiples negocios con sus propios bots
- **RAG Pipeline**: Búsqueda inteligente en catálogos usando LangChain y OpenAI
- **Base de datos PostgreSQL**: Modelos para negocios, productos, usuarios y categorías
- **API REST**: Endpoints para testing y gestión
- **Atributos dinámicos**: Productos con atributos JSONB flexibles y variantes
- **Docker**: Despliegue containerizado con docker-compose

## Estructura del Proyecto

```
app/
├── models/          # SQLAlchemy models (Business, Product, User)
├── schemas/         # Pydantic schemas para validación
├── services/        # Servicios de negocio (Telegram, RAG)
├── api/endpoints/   # Endpoints FastAPI
└── examples/        # Ejemplos de productos
```

## Setup

1. Copiar `.env.example` a `.env` y completar valores:
   ```bash
   cp app/.env.example app/.env
   ```

2. Ejecutar con Docker:
   ```bash
   docker-compose up --build
   ```

3. La API estará disponible en `http://localhost:8000`

## Environment Variables

- `DATABASE_URL`: Conexión PostgreSQL
- `OPENAI_API_KEY`: Clave API de OpenAI
- `TELEGRAM_BOT_TOKEN_BUSINESS_1`: Token del bot para negocio 1
- `TELEGRAM_BOT_TOKEN_BUSINESS_2`: Token del bot para negocio 2

## Tecnologías

- **FastAPI**: Framework web
- **SQLAlchemy**: ORM para PostgreSQL
- **LangChain**: Pipeline RAG
- **python-telegram-bot**: Integración Telegram
- **ChromaDB**: Base de datos vectorial
- **Poetry**: Gestión