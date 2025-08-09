FROM python:3.11-slim

WORKDIR /app

# Instalar Poetry
RUN pip install poetry

# Copiar archivos de configuración
COPY pyproject.toml poetry.lock* ./

# Configurar Poetry para no crear entorno virtual (ya estamos en Docker)
RUN poetry config virtualenvs.create false

# Instalar TODAS las dependencias (incluyendo desarrollo)
RUN poetry install --no-root

# Copiar código de la aplicación
COPY app/ ./app/

# Exponer puerto
EXPOSE 8000

# Comando para ejecutar la aplicación
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]