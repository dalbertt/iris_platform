from app.services.rag_service import initialize_vector_db_for_business
from app.services.telegram_service import TelegramService

@app.on_event("startup")
async def startup_event():
    """Inicialización de la aplicación"""
    _logger.info("Iniciando la base de datos y creando tablas...")
    create_tables()
    
    # ✅ CARGAR VECTOR DB PARA TODOS LOS NEGOCIOS ACTIVOS
    _logger.info("Inicializando vector databases...")
    bot_instances = TelegramService.load_active_businesses()
    for bot_instance in bot_instances:
        initialize_vector_db_for_business(bot_instance.business_id)
    
    _logger.info("Iniciando long polling de Telegram...")
    asyncio.create_task(start_all_bots())