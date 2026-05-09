# /telegram_saas/app/main.py
# Este es el punto de entrada principal de tu aplicación FastAPI.

import logging

# Silenciar logs de telemetría de ChromaDB (bug conocido en ChromaDB + PostHog)
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)
logging.getLogger("chromadb.telemetry").setLevel(logging.CRITICAL)

import asyncio
import os
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.api.endpoints import (
    business, business_assets, product_management, service_management, rag_testing, 
    telegram_bot, telegram_webhook, orders, health, webapp, 
    knowledge_documents, appointments, webapp_appointments, webapp_employees, webapp_knowledge, auth, admin,
    employees, employee_services, employee_slots, metadata, webapp_chat, platform_service_categories,
    delivery_zones, catalog, notifications, customer_notifications, platform_admin, inventory, expenses,
    cashflow
)
from app.services.telegram_bot_manager import TelegramBotManager
from app.services.telegram_service import start_all_bots
from app.services.rag_service import initialize_vector_db_for_business
from .config import settings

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://iris.lab406.com",
    ],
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
app.include_router(inventory.router, prefix="/api/v1")
app.include_router(expenses.router, prefix="/api/v1")
app.include_router(cashflow.router, prefix="/api/v1")
app.include_router(service_management.router, prefix="/api/v1")
app.include_router(delivery_zones.router, prefix="/api/v1")  # 🆕 Delivery Zones
app.include_router(rag_testing.router, prefix="/api/v1")
app.include_router(orders.router, prefix="/api/v1")
app.include_router(telegram_bot.router, prefix="/api/v1")
app.include_router(telegram_webhook.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")
app.include_router(webapp.router, tags=["webapp"])
app.include_router(webapp_chat.router, tags=["webapp_chat"])  # 🆕 Chat WebApp
app.include_router(knowledge_documents.router, prefix="/api/v1")
app.include_router(appointments.router, prefix="/api/v1/appointments", tags=["appointments"])
app.include_router(webapp_appointments.router, tags=["webapp_appointments"])
app.include_router(notifications.router, prefix="/api/v1", tags=["notifications"])  # 🆕 Notifications
app.include_router(customer_notifications.router, prefix="/api/v1", tags=["customer_notifications"])  # 🆕 Customer Push

# 🆕 Nuevos routers para sistema de empleados
app.include_router(employees.router, prefix="/api/v1", tags=["employees"])
app.include_router(employee_services.router, prefix="/api/v1", tags=["employee_services"])
app.include_router(employee_slots.router, prefix="/api/v1", tags=["employee_slots"])
app.include_router(webapp_employees.router, tags=["webapp_employees"])
app.include_router(webapp_knowledge.router, tags=["webapp_knowledge"])  # Sin prefix - el router ya tiene /webapp/knowledge

# 🆕 Router de metadatos (ENUMs centralizados)
app.include_router(metadata.router, prefix="/api/v1", tags=["metadata"])

# 🆕 Router de categorías de servicios (catálogo plataforma)
app.include_router(platform_service_categories.router, prefix="/api/v1")

# Platform Admin dashboard (webapp + API routes)
app.include_router(platform_admin.router, tags=["platform_admin"])

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(CURRENT_DIR, "static")
TEMPLATES_DIR = os.path.join(CURRENT_DIR, "templates")
UPLOADS_DIR = "/app/uploads"  # 🆕 Volumen Docker persistente

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
# 🆕 Servir archivos de uploads (avatares, assets) desde volumen Docker
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

# Serve /favicon.ico directly to avoid 500 when browser requests it implicitly
@app.get("/favicon.ico", include_in_schema=False)
async def serve_favicon():
    favicon_path = os.path.join(STATIC_DIR, "img", "Lab406_icono_96.png")
    return FileResponse(favicon_path, media_type="image/png")

# 🆕 PWA: serve service-worker.js at root scope so it can control /webapp/* pages
@app.get("/service-worker.js", include_in_schema=False)
async def serve_service_worker():
    """Serve service worker from root path with correct scope header."""
    sw_path = os.path.join(STATIC_DIR, "service-worker.js")
    return FileResponse(
        sw_path,
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"}
    )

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

    # Inicializar ChromaDB para todos los negocios activos con chatbot habilitado
    # (independiente de si usan Telegram, Chat Web, o ambos)
    _logger.info("Inicializando BD Vectorial para negocios con chatbot...")
    from app.database import get_database
    from app.models.business import Business, BusinessStatus

    db = next(get_database())
    try:
        # Filtrar por: status ACTIVE + chatbot_enabled (con o sin Telegram)
        active_businesses_with_chatbot = db.query(Business).filter(
            Business.status == BusinessStatus.ACTIVE,
            Business.chatbot_enabled == True
        ).all()
        
        initialized_count = 0
        for business in active_businesses_with_chatbot:
            try:
                initialize_vector_db_for_business(business.id)
                channels = ['Chat Web']  # Siempre disponible
                if business.telegram_bot_token:
                    channels.append('Telegram')
                _logger.info(f"✅ ChromaDB inicializado para '{business.name}' (ID: {business.id}) - Canales: {', '.join(channels)}")
                initialized_count += 1
            except Exception as e:
                _logger.error(f"❌ Error inicializando ChromaDB para negocio {business.id}: {e}")
        
        _logger.info(f"✅ ChromaDB inicializado para {initialized_count}/{len(active_businesses_with_chatbot)} negocios")
    finally:
        db.close()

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

# 🌏 Catálogo público — SIEMPRE al final (catch-all /{slug} no debe sombrar rutas del sistema)
app.include_router(catalog.router, tags=["catalog"])