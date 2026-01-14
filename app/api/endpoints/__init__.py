from .auth import router as auth_router
from .business import router as business_router
from .business_assets import router as business_assets_router
from .product_management import router as product_router
from .service_management import router as service_router
from .appointments import router as appointments_router
from .webapp import router as webapp_router
from .webapp_chat import router as webapp_chat_router
from .webapp_appointments import router as webapp_appointments_router
from .webapp_employees import router as webapp_employees_router
from .telegram_webhook import router as telegram_webhook_router
from .health import router as health_router
from .employees import router as employees_router
from .employee_services import router as employee_services_router
from .employee_slots import router as employee_slots_router

__all__ = [
    "auth_router",
    "business_router",
    "business_assets_router",
    "product_router",
    "service_router",
    "appointments_router",
    "webapp_router",
    "webapp_chat_router",
    "webapp_appointments_router",
    "webapp_employees_router",
    "telegram_webhook_router",
    "health_router",
    "employees_router",
    "employee_services_router",
    "employee_slots_router"
]