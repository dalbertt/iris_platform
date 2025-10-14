from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
import os
import sys

# Agregar el directorio de la aplicación al path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

# Importar todos los modelos
from app.database import Base
from app.models import *  # Asegúrate de que todos los modelos estén importados aquí
# from app.models.business import Business
# from app.models.user import User
# from app.models.product import Product, ProductCategory
# from app.models.order import Order 
# from app.models.knowledge import KnowledgeDocument

# this is the Alembic Config object
config = context.config

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
target_metadata = Base.metadata

def get_database_url():
    """Obtiene la URL de la base de datos desde variables de entorno"""
    return os.getenv("DATABASE_URL", "postgresql://postgres:password@db:5432/telegram_saas")

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    # Sobrescribir la URL de la base de datos
    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = get_database_url()
    
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()