from .auth import router as auth_router
from .business import router as business_router
from .product_management import router as product_router
from .service_management import router as service_router
from .appointments import router as appointments_router
from .webapp import router as webapp_router
from .webapp_appointments import router as webapp_appointments_router
from .telegram_webhook import router as telegram_webhook_router
from .health import router as health_router

__all__ = [
    "auth_router",
    "business_router", 
    "product_router",
    "service_router",
    "appointments_router",
    "webapp_router",
    "webapp_appointments_router",
    "telegram_webhook_router",
    "health_router"
]