FROM python:3.11-slim

WORKDIR /app

# Instalar dependencias del sistema
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Instalar Poetry en un venv aislado con version fija, para que sus dependencias
# no choquen con las de la aplicacion (poetry.lock) al instalar en el Python del sistema
RUN python -m venv /opt/poetry-venv \
    && /opt/poetry-venv/bin/pip install poetry==2.5.3 \
    && ln -s /opt/poetry-venv/bin/poetry /usr/local/bin/poetry

# Configurar Poetry para no crear entorno virtual (ya estamos en Docker)
RUN poetry config virtualenvs.create false

# Copiar archivos de configuración
COPY pyproject.toml poetry.lock ./


# Instalar SOLO dependencias de producción
RUN poetry install --no-root --only main

# Copiar código de la aplicación
COPY app/ ./app/

# Copiar archivo de configuración de Alembic
COPY alembic.ini ./

# Copiar directorio alembic (si existe)
COPY alembic/ ./alembic/

# Crear directorio alembic si no existe
RUN mkdir -p alembic/versions

# Copiar scripts operativos (seed de demo, resync de ChromaDB)
COPY scripts/ ./scripts/

# Exponer puerto
EXPOSE 8000

# Comando para ejecutar la aplicación
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]