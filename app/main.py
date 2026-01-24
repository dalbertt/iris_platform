# /telegram_saas/app/main.py
# Este es el punto de entrada principal de tu aplicación FastAPI.

import asyncio
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.api.endpoints import (
    business, business_assets, product_management, service_management, rag_testing, 
    telegram_bot, telegram_webhook, orders, health, webapp, manychat, 
    knowledge_documents, appointments, webapp_appointments, webapp_employees, webapp_knowledge, auth, admin,
    employees, employee_services, employee_slots, metadata, webapp_chat
)
from app.services.telegram_bot_manager import TelegramBotManager
from app.services.telegram_service import start_all_bots
from app.services.rag_service import initialize_vector_db_for_business
from .config import settings

import os
import logging

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

# Inicializa la aplicación FastAPI
app = FastAPI(
    title="Telegram SaaS - Conversational Commerce",
    description="Plataforma para automatizar ventas en Telegram usando un Chatbot con IA (RAG).",
    version="0.1.0"
)

# NOTA: Security headers manejados por Nginx (más eficiente)
# No se agregan middlewares de seguridad aquí para evitar duplicación

# Configurar CORS para permitir cookies en desarrollo y producción
# En desarrollo (sin webhooks), permitir todos los orígenes para facilitar pruebas con ngrok
allowed_origins = [
    "http://localhost:8000",
    "http://localhost:3000",
    "https://iris.lab406.com"
]

# Si hay WEBHOOK_BASE_URL configurado, agregarlo a los orígenes permitidos (para ngrok u otros túneles)
if settings.WEBHOOK_BASE_URL:
    allowed_origins.append(settings.WEBHOOK_BASE_URL)

# En desarrollo sin webhooks, permitir todos los orígenes
if not settings.USE_WEBHOOKS:
    allowed_origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Agregar SessionMiddleware para OAuth
app.add_middleware(
    SessionMiddleware, 
    secret_key=settings.JWT_SECRET_KEY,  # Usar la misma clave secreta que JWT
    max_age=86400  # 24 horas
)

# Incluye los endpoints de la API definidos en otros módulos.
app.include_router(auth.router, prefix="/api/v1", tags=["authentication"])
app.include_router(admin.router, prefix="/api/v1", tags=["admin"])
app.include_router(business.router, prefix="/api/v1")
app.include_router(business_assets.router, prefix="/api/v1")  # 🎨 UI Redesign - Assets
app.include_router(product_management.router, prefix="/api/v1")
app.include_router(service_management.router, prefix="/api/v1")
app.include_router(rag_testing.router, prefix="/api/v1")
app.include_router(orders.router, prefix="/api/v1")
app.include_router(telegram_bot.router, prefix="/api/v1")
app.include_router(telegram_webhook.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")
app.include_router(webapp.router, tags=["webapp"])
app.include_router(webapp_chat.router, tags=["webapp_chat"])  # 🆕 Chat WebApp
app.include_router(manychat.router, prefix="/api/v1")
app.include_router(knowledge_documents.router, prefix="/api/v1")
app.include_router(appointments.router, prefix="/api/v1/appointments", tags=["appointments"])
app.include_router(webapp_appointments.router, tags=["webapp_appointments"])

# 🆕 Nuevos routers para sistema de empleados
app.include_router(employees.router, prefix="/api/v1", tags=["employees"])
app.include_router(employee_services.router, prefix="/api/v1", tags=["employee_services"])
app.include_router(employee_slots.router, prefix="/api/v1", tags=["employee_slots"])
app.include_router(webapp_employees.router, tags=["webapp_employees"])
app.include_router(webapp_knowledge.router, tags=["webapp_knowledge"])  # Sin prefix - el router ya tiene /webapp/knowledge

# 🆕 Router de metadatos (ENUMs centralizados)
app.include_router(metadata.router, prefix="/api/v1", tags=["metadata"])

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(CURRENT_DIR, "static")
TEMPLATES_DIR = os.path.join(CURRENT_DIR, "templates")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

templates = Jinja2Templates(directory=TEMPLATES_DIR)

@app.exception_handler(HTTPException)
async def webapp_exception_handler(request: Request, exc: HTTPException):
    """
    Convierte HTTPExceptions en paginas HTML para rutas webapp
    """
    if not request.url.path.startswith("/webapp"):
        raise exc
    
    if exc.status_code == 302:
        location = exc.headers.get("Location", "/")
        return RedirectResponse(url=location, status_code=302)
    
    if exc.status_code == 403:
        return templates.TemplateResponse(
            "error_access.html",
            {
                "request": request,
                "error": exc.detail,
                "error_code": 403
            },
            status_code=403
        )
    
    if exc.status_code == 401:
        current_path = request.url.path
        login_url = f"/api/v1/auth/login?next={current_path}"
        return RedirectResponse(url=login_url, status_code=302)
    
    return templates.TemplateResponse(
        "error.html",
        {
            "request": request,
            "error": exc.detail or "Ha ocurrido un error",
            "error_code": exc.status_code
        },
        status_code=exc.status_code
    )

@app.on_event("startup")
async def startup_event():
    """
    Esta función se ejecuta cuando la aplicación se inicia.
    """
    _logger.info("🚀 Iniciando Telegram SaaS Platform...")

    _logger.info("Inicializando BD Vectorial...")
    bot_instances = TelegramBotManager.load_active_businesses()
    for bot in bot_instances:
        initialize_vector_db_for_business(bot.business_id)

    mode = "webhooks" if settings.USE_WEBHOOKS else "long polling"

    _logger.info(f"Iniciando la aplicación en modo {mode}...")
    # Creamos una tarea en segundo plano para el long polling
    # para que no bloquee el inicio del servidor web.
    asyncio.create_task(start_all_bots())

    _logger.info("✅ Aplicación iniciada correctamente")

@app.get("/", tags=["Root"])
async def read_root():
    """
    Redirige al dashboard de la aplicación web.
    """
    return RedirectResponse(url="/webapp/dashboard", status_code=302)

@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "mode": "webhooks" if settings.USE_WEBHOOKS else "polling",
        "webhook_url": settings.WEBHOOK_BASE_URL if settings.USE_WEBHOOKS else None
    }