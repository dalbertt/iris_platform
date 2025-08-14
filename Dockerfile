FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias del sistema
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Instalar Poetry
RUN pip install poetry

# Configurar Poetry para no crear entorno virtual (ya estamos en Docker)
RUN poetry config virtualenvs.create false

# Copiar archivos de configuración
COPY pyproject.toml poetry.lock ./


# Instalar TODAS las dependencias (incluyendo desarrollo)
RUN poetry install --no-root

# Copiar código de la aplicación
COPY app/ ./app/

# Copiar archivo de configuración de Alembic
COPY alembic.ini ./

# Copiar directorio alembic (si existe)
COPY alembic/ ./alembic/

# Crear directorio alembic si no existe
RUN mkdir -p alembic/versions

# Exponer puerto
EXPOSE 8000

# Comando para ejecutar la aplicación
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]