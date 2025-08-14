# Comandos Docker para Telegram SaaS Platform

Este documento contiene todos los comandos Docker utilizados en el proyecto, junto con explicaciones detalladas de su funcionamiento.

## Estructura del Proyecto

```
telegram_saas_platform/
├── docs/                     # Documentación
│   └── docker-commands.md    # Este archivo
├── docker-compose.yml        # Configuración de servicios
├── Dockerfile               # Imagen de la aplicación
├── alembic.ini              # Configuración de Alembic
├── alembic/                 # Migraciones de base de datos
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── app/                     # Código de la aplicación
│   ├── models/
│   └── ...
└── pyproject.toml          # Dependencias Python
```

## Comandos Básicos de Docker Compose

### 1. Construcción y Gestión de Contenedores

#### Construir los contenedores
```bash
# Construir todos los servicios
docker-compose build

# Construir sin usar caché (fuerza reconstrucción completa)
docker-compose build --no-cache

# Construir un servicio específico
docker-compose build app
```

**¿Qué hace?**
- Lee el `Dockerfile` y construye la imagen de la aplicación
- Instala todas las dependencias definidas en `pyproject.toml`
- `--no-cache` elimina optimizaciones para asegurar instalación limpia

#### Iniciar servicios
```bash
# Iniciar todos los servicios en segundo plano
docker-compose up -d

# Iniciar solo un servicio específico
docker-compose up -d db

# Iniciar y mostrar logs en tiempo real
docker-compose up

# Iniciar con reconstrucción
docker-compose up --build
```

**¿Qué hace?**
- `-d` (detached): Ejecuta en segundo plano
- Sin `-d`: Muestra logs en la terminal
- `--build`: Reconstruye antes de iniciar

#### Detener servicios
```bash
# Detener todos los servicios
docker-compose down

# Detener y eliminar volúmenes (BORRA DATOS)
docker-compose down -v

# Detener un servicio específico
docker-compose stop app
```

**¿Qué hace?**
- `down`: Detiene y elimina contenedores y redes
- `-v`: También elimina volúmenes (incluyendo datos de PostgreSQL)
- `stop`: Solo detiene, no elimina

### 2. Ejecución de Comandos

#### Ejecutar comandos en contenedores
```bash
# Ejecutar comando y eliminar contenedor después
docker-compose run --rm app [comando]

# Ejecutar comando en contenedor existente
docker-compose exec app [comando]

# Abrir terminal interactiva
docker-compose run --rm app bash
docker-compose exec app bash
```

**Diferencias:**
- `run --rm`: Crea nuevo contenedor, lo elimina al terminar
- `exec`: Usa contenedor que ya está corriendo
- `--rm`: Limpia automáticamente el contenedor temporal

## Comandos de Base de Datos

### 1. Gestión de PostgreSQL

#### Conectarse a la base de datos
```bash
# Conectar desde el contenedor de DB
docker-compose exec db psql -U postgres -d telegram_saas

# Comandos útiles dentro de PostgreSQL:
\dt              # Listar todas las tablas
\d users         # Describir estructura de tabla 'users'
\d+ products     # Descripción detallada de tabla 'products'
\l               # Listar todas las bases de datos
\q               # Salir de PostgreSQL
```

#### Backup y restore
```bash
# Crear backup
docker-compose exec db pg_dump -U postgres telegram_saas > backup.sql

# Restaurar backup
docker-compose exec -T db psql -U postgres telegram_saas < backup.sql
```

### 2. Reset completo de base de datos
```bash
# Eliminar todo incluyendo datos
docker-compose down -v

# Iniciar solo DB (crea DB nueva y vacía)
docker-compose up -d db

# Esperar a que esté lista
timeout /t 10   # Windows
sleep 10        # Linux/Mac
```

## Comandos de Alembic (Migraciones)

### 1. Gestión de Migraciones

#### Verificar estado
```bash
# Ver migración actual
docker-compose run --rm app alembic current

# Ver historial de migraciones
docker-compose run --rm app alembic history

# Ver migraciones pendientes
docker-compose run --rm app alembic heads
```

#### Crear migraciones
```bash
# Inicializar Alembic (solo primera vez)
docker-compose run --rm app alembic init alembic

# Crear migración automática (detecta cambios en modelos)
docker-compose run --rm app alembic revision --autogenerate -m "Descripción de cambios"

# Crear migración vacía (para editar manualmente)
docker-compose run --rm app alembic revision -m "Migración manual"
```

#### Aplicar migraciones
```bash
# Aplicar todas las migraciones pendientes
docker-compose run --rm app alembic upgrade head

# Aplicar una migración específica
docker-compose run --rm app alembic upgrade abc123

# Revertir una migración (¡CUIDADO!)
docker-compose run --rm app alembic downgrade -1

# Revertir a migración específica
docker-compose run --rm app alembic downgrade abc123

# Revertir todo (volver a base de datos vacía)
docker-compose run --rm app alembic downgrade base
```

### 2. Flujo típico de migración
```bash
# 1. Modificar modelos en app/models/
# 2. Crear migración
docker-compose run --rm app alembic revision --autogenerate -m "Add new fields"

# 3. Revisar archivo generado en alembic/versions/
# 4. Aplicar migración
docker-compose run --rm app alembic upgrade head

# 5. Verificar en base de datos
docker-compose exec db psql -U postgres -d telegram_saas
\d table_name
```

## Comandos de Desarrollo

### 1. Logs y Debugging

#### Ver logs
```bash
# Ver logs de todos los servicios
docker-compose logs

# Ver logs de un servicio específico
docker-compose logs app
docker-compose logs db

# Seguir logs en tiempo real
docker-compose logs -f app

# Ver últimas 100 líneas
docker-compose logs --tail=100 app
```

#### Debugging
```bash
# Entrar al contenedor para explorar
docker-compose exec app bash

# Ver archivos en el contenedor
docker-compose exec app ls -la
docker-compose exec app ls -la alembic/

# Ver variables de entorno
docker-compose exec app env

# Ver procesos corriendo
docker-compose exec app ps aux
```

### 2. Limpieza y Mantenimiento

#### Limpiar recursos no utilizados
```bash
# Eliminar contenedores detenidos
docker container prune

# Eliminar imágenes no utilizadas
docker image prune

# Eliminar volúmenes no utilizados
docker volume prune

# Limpieza completa del sistema
docker system prune -a
```

#### Reset completo del proyecto
```bash
# Script para resetear todo
docker-compose down -v                    # Detener y eliminar volúmenes
del /q alembic\versions\*.py 2>nul       # Eliminar migraciones (Windows)
rm alembic/versions/*.py 2>/dev/null     # Eliminar migraciones (Linux/Mac)
docker-compose build --no-cache          # Reconstruir desde cero
docker-compose up -d db                  # Iniciar solo DB
timeout /t 10                            # Esperar (Windows)
sleep 10                                 # Esperar (Linux/Mac)
docker-compose run --rm app alembic revision --autogenerate -m "Initial creation"
docker-compose run --rm app alembic upgrade head
```

## Variables de Entorno

### En docker-compose.yml
```yaml
environment:
  - DATABASE_URL=postgresql://postgres:password@db:5432/telegram_saas
```

### En el contenedor
```bash
# Ver todas las variables
docker-compose exec app env

# Ver variable específica
docker-compose exec app echo $DATABASE_URL
```

## Volúmenes y Persistencia

### Tipos de volúmenes configurados
```yaml
volumes:
  # Código de la aplicación (desarrollo)
  - ./app:/app/app
  
  # Configuración de Alembic
  - ./alembic.ini:/app/alembic.ini
  - ./alembic:/app/alembic
  
  # Datos de PostgreSQL (persistente)
  postgres_data:/var/lib/postgresql/data
```

**¿Qué significa cada uno?**
- `./app:/app/app`: Sincroniza código local con contenedor (cambios en tiempo real)
- `postgres_data:`: Volumen nombrado que persiste datos de DB entre reinicios
- `./alembic:/app/alembic`: Sincroniza migraciones entre local y contenedor

## Comandos de Emergencia

### Si algo sale mal
```bash
# 1. Ver qué está corriendo
docker-compose ps

# 2. Ver logs de errores
docker-compose logs app
docker-compose logs db

# 3. Restart completo
docker-compose restart

# 4. Reset completo (BORRA DATOS)
docker-compose down -v
docker-compose up --build

# 5. Limpiar todo Docker
docker system prune -a -f
```

### Verificación de salud
```bash
# Verificar que los servicios respondan
curl http://localhost:8000          # API
docker-compose exec db pg_isready   # PostgreSQL

# Verificar conectividad entre contenedores
docker-compose exec app ping db
```

## Scripts Útiles

### Script de desarrollo diario (Windows)
```batch
@echo off
echo Iniciando entorno de desarrollo...
docker-compose up -d db
timeout /t 5
docker-compose up app
```

### Script de desarrollo diario (Linux/Mac)
```bash
#!/bin/bash
echo "Iniciando entorno de desarrollo..."
docker-compose up -d db
sleep 5
docker-compose up app
```

### Script de reset de base de datos
```bash
# reset_db.sh (Linux/Mac) o reset_db.bat (Windows)
docker-compose down -v
rm -f alembic/versions/*.py
docker-compose up -d db
sleep 10
docker-compose run --rm app alembic revision --autogenerate -m "Initial creation"
docker-compose run --rm app alembic upgrade head
echo "Base de datos reseteada exitosamente!"
```

## Troubleshooting Común

### Problema: Puerto ya en uso
```bash
# Error: port is already allocated
# Solución: Cambiar puerto en docker-compose.yml o detener proceso
netstat -tulpn | grep :8000  # Linux
netstat -ano | findstr :8000 # Windows
```

### Problema: Volumen de datos corrupto
```bash
# Solución: Eliminar volumen y recrear
docker-compose down -v
docker volume rm telegram_saas_platform_postgres_data
docker-compose up -d
```

### Problema: Cambios en código no se reflejan
```bash
# Verificar volúmenes están montados correctamente
docker-compose exec app ls -la /app/app

# Restart del servicio
docker-compose restart app
```

Este documento debe actualizarse conforme el proyecto evolucione y se agreguen nuevos comandos o flujos de