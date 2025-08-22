# ...existing code...

from app.api.endpoints import business, telegram_bot, user_management, telegram_webapp, products_api

# ...existing code...

# Incluye los endpoints de la API definidos en otros módulos.
app.include_router(business.router, prefix="/api/v1")
app.include_router(telegram_bot.router, prefix="/api/v1")
app.include_router(user_management.router, prefix="/api/v1")
app.include_router(telegram_webapp.router, prefix="/api/v1")
app.include_router(products_api.router, prefix="/api/v1")

# ...existing code...
