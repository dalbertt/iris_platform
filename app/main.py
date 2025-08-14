# /telegram_saas/app/main.py
# Este es el punto de entrada principal de tu aplicación FastAPI.

import asyncio
from fastapi import FastAPI
from app.api.endpoints import chatbot
from app.services.telegram_service import start_all_bots
from .database import create_tables
import logging

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

# Inicializa la aplicación FastAPI
app = FastAPI(
    title="Telegram SaaS - Conversational Commerce",
    description="Plataforma para automatizar ventas en Telegram usando un Chatbot con IA (RAG).",
    version="0.1.0"
)

# Incluye los endpoints de la API definidos en otros módulos.
# En este caso, el endpoint para interactuar con el chatbot.
app.include_router(chatbot.router, prefix="/api/v1", tags=["Chatbot"])

@app.on_event("startup")
async def startup_event():
    """
    Esta función se ejecuta cuando la aplicación se inicia.
    Inicia el proceso de long polling para recibir actualizaciones de Telegram.
    """
    _logger.info("Iniciando la base de datos y creando tablas...")
    create_tables()
    _logger.info("Iniciando la aplicación y el long polling de Telegram...")
    # Creamos una tarea en segundo plano para el long polling
    # para que no bloquee el inicio del servidor web.
    asyncio.create_task(start_all_bots())

@app.get("/", tags=["Root"])
async def read_root():
    """
    Endpoint raíz para verificar que la aplicación está funcionando.
    """
    return {"message": "Bienvenido a la API de Telegram SaaS. Visita /docs para ver la documentación."}

# Para ejecutar esta aplicación localmente:
# 1. Instala las dependencias: pip install fastapi uvicorn python-dotenv httpx
# 2. Crea un archivo .env en la raíz del proyecto con tu TELEGRAM_BOT_TOKEN.
# 3. Ejecuta el servidor: uvicorn app.main:app --reload
