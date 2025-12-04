# Guía de Despliegue en Producción - Telegram SaaS Platform

## 📋 Tabla de Contenidos
- [Pre-requisitos](#pre-requisitos)
- [Variables de Entorno](#variables-de-entorno)
- [Configuración de Webhooks](#configuración-de-webhooks)
- [Despliegue con Docker](#despliegue-con-docker)
- [Migraciones de Base de Datos](#migraciones-de-base-de-datos)
- [Monitoreo y Health Checks](#monitoreo-y-health-checks)
- [Seguridad](#seguridad)
- [Escalabilidad](#escalabilidad)
- [Troubleshooting](#troubleshooting)

---

## Pre-requisitos

### Requisitos del Sistema
- **Docker**: 20.10+ y Docker Compose 2.0+
- **PostgreSQL**: 15+ (manejado por Docker)
- **Redis**: 7+ (manejado por Docker)
- **Dominio con SSL**: Requerido para webhooks de Telegram
- **Memoria RAM**: Mínimo 4GB (recomendado 8GB)
- **CPU**: Mínimo 2 cores
- **Almacenamiento**: 20GB+ (para ChromaDB y logs)

### Cuentas y APIs Necesarias
- ✅ **OpenAI API Key**: Para embeddings (text-embedding-3-small), chat (GPT-4o-mini), y Whisper
- ✅ **Telegram Bot Token**: De [@BotFather](https://t.me/BotFather) por cada negocio
- ✅ **Google OAuth Credentials** (opcional): Para autenticación web
- ✅ **Dominio con certificado SSL**: Para webhooks (Let's Encrypt recomendado)

---

## Variables de Entorno

### Archivo `.env` de Producción

Crear archivo `.env` en la raíz del proyecto con las siguientes variables:

```bash
# ============================================================================
# OPENAI - REQUERIDO
# ============================================================================
OPENAI_API_KEY=sk-proj-...                    # API Key de OpenAI
OPENAI_WHISPER_MODEL=whisper-1                # Modelo para transcripción de audio

# ============================================================================
# DATABASE - REQUERIDO
# ============================================================================
DATABASE_URL=postgresql://postgres:STRONG_PASSWORD_HERE@db:5432/telegram_saas
POSTGRES_DB=telegram_saas
POSTGRES_USER=postgres
POSTGRES_PASSWORD=STRONG_PASSWORD_HERE        # ⚠️ CAMBIAR EN PRODUCCIÓN

# ============================================================================
# REDIS - REQUERIDO
# ============================================================================
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0
# REDIS_PASSWORD=                             # Opcional: descomentar para Redis con auth

# ============================================================================
# WEBHOOKS - REQUERIDO EN PRODUCCIÓN
# ============================================================================
USE_WEBHOOKS=true                             # ⚠️ DEBE SER "true" en producción
WEBHOOK_BASE_URL=https://api.tudominio.com   # URL pública con SSL
WEBHOOK_SECRET_TOKEN=TOKEN_SECRETO_RANDOM     # Token para validar webhooks (generar aleatorio)

# ============================================================================
# AUDIO PROCESSING - OPCIONAL
# ============================================================================
MAX_AUDIO_DURATION_SECONDS=120                # Límite de duración de audios (2 min)
MAX_AUDIO_FILE_SIZE_MB=25                     # Límite de tamaño de archivo
TEMP_AUDIO_DIR=./temp_audio                   # Directorio temporal para audios
AUDIO_CLEANUP_INTERVAL_HOURS=24               # Limpieza automática cada 24h

# ============================================================================
# GOOGLE OAUTH - OPCIONAL
# ============================================================================
GOOGLE_CLIENT_ID=your_google_client_id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your_google_client_secret

# ============================================================================
# JWT - REQUERIDO PARA AUTENTICACIÓN WEB
# ============================================================================
JWT_SECRET_KEY=GENERAR_CLAVE_SECRETA_ALEATORIA_AQUI  # ⚠️ Usar generador seguro

# ============================================================================
# BOOTSTRAP ADMIN - SOLO PARA SETUP INICIAL
# ============================================================================
ALLOW_BOOTSTRAP=false                         # ⚠️ DEBE SER "false" después del primer uso
BOOTSTRAP_SECRET_KEY=                         # Solo usar en setup inicial (ver docs/guides/BOOTSTRAP_PLATFORM_ADMIN_GUIDE.md)

# ============================================================================
# CHROMADB - OPCIONAL
# ============================================================================
CHROMA_TELEMETRY=false                        # Desactivar telemetría en producción
```

### ⚠️ Seguridad de Variables Críticas

**Generar claves seguras:**
```bash
# JWT Secret (256 bits)
openssl rand -hex 32

# Webhook Secret Token
openssl rand -hex 24

# PostgreSQL Password
openssl rand -base64 32
```

**Variables que DEBEN cambiarse en producción:**
1. `POSTGRES_PASSWORD` - Contraseña fuerte de base de datos
2. `JWT_SECRET_KEY` - Clave secreta para tokens JWT
3. `WEBHOOK_SECRET_TOKEN` - Token para validar webhooks de Telegram
4. `WEBHOOK_BASE_URL` - Tu dominio público con SSL
5. `OPENAI_API_KEY` - Tu API key de OpenAI

---

## Configuración de Webhooks

### 1. Configurar DNS y SSL

**Requisitos:**
- Dominio apuntando a tu servidor (A record)
- Certificado SSL válido (Let's Encrypt con Certbot)
- Puerto 443 abierto en firewall

**Ejemplo con Nginx como reverse proxy:**
```nginx
server {
    listen 443 ssl http2;
    server_name api.tudominio.com;

    ssl_certificate /etc/letsencrypt/live/api.tudominio.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.tudominio.com/privkey.pem;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### 2. Configurar Webhooks en Telegram

**Endpoint para configurar webhooks:**
```bash
POST https://api.tudominio.com/api/v1/telegram/setup-webhooks
```

**Request body (JSON):**
```json
{
  "business_ids": [1, 2, 3]  // IDs de negocios a configurar
}
```

**Response esperado:**
```json
{
  "results": [
    {
      "business_id": 1,
      "success": true,
      "webhook_url": "https://api.tudominio.com/api/v1/telegram/webhook/1"
    }
  ]
}
```

### 3. Verificar Estado de Webhooks

```bash
GET https://api.tudominio.com/api/v1/telegram/webhook-status
```

**Response esperado:**
```json
{
  "webhooks": [
    {
      "business_id": 1,
      "bot_username": "mi_negocio_bot",
      "webhook_configured": true,
      "webhook_url": "https://api.tudominio.com/api/v1/telegram/webhook/1"
    }
  ]
}
```

---

## Despliegue con Docker

### 1. Clonar Repositorio

```bash
git clone https://github.com/tuorg/telegram_saas_platform.git
cd telegram_saas_platform
```

### 2. Configurar Variables de Entorno

```bash
cp .env.example .env
nano .env  # Editar con valores de producción
```

### 3. Build y Deploy

```bash
# Build de imágenes
docker-compose build

# Iniciar servicios
docker-compose up -d

# Verificar logs
docker-compose logs -f app
```

### 4. Verificar Servicios

```bash
# Health check general
curl https://api.tudominio.com/health

# Health check detallado
curl https://api.tudominio.com/api/v1/health
```

**Response esperado:**
```json
{
  "status": "healthy",
  "mode": "webhooks",
  "webhook_url": "https://api.tudominio.com"
}
```

### Comandos Docker Útiles

```bash
# Ver logs en tiempo real
docker-compose logs -f app

# Ver logs de base de datos
docker-compose logs -f db

# Reiniciar aplicación
docker-compose restart app

# Detener todos los servicios
docker-compose down

# Detener y eliminar volúmenes (⚠️ CUIDADO: Borra datos)
docker-compose down -v

# Ver estado de contenedores
docker-compose ps

# Acceder a shell del contenedor
docker-compose exec app bash

# Ver recursos utilizados
docker stats
```

---

## Migraciones de Base de Datos

### Aplicar Migraciones en Producción

```bash
# Ejecutar migraciones dentro del contenedor
docker-compose exec app alembic upgrade head

# Ver historial de migraciones
docker-compose exec app alembic history

# Ver estado actual
docker-compose exec app alembic current
```

### Crear Nueva Migración (Solo Desarrollo)

```bash
# Generar migración automática
docker-compose exec app alembic revision --autogenerate -m "descripción del cambio"

# Crear migración manual
docker-compose exec app alembic revision -m "descripción del cambio"
```

### Rollback de Migraciones

```bash
# Revertir última migración
docker-compose exec app alembic downgrade -1

# Revertir a migración específica
docker-compose exec app alembic downgrade <revision_id>
```

### ⚠️ Backup Antes de Migraciones

```bash
# Backup de PostgreSQL
docker-compose exec db pg_dump -U postgres telegram_saas > backup_$(date +%Y%m%d_%H%M%S).sql

# Restaurar backup
docker-compose exec -T db psql -U postgres telegram_saas < backup_20241203_150000.sql
```

---

## Monitoreo y Health Checks

### Health Check Endpoints

| Endpoint | Propósito | Respuesta |
|----------|-----------|-----------|
| `/health` | Health check básico | `{"status": "healthy", "mode": "webhooks"}` |
| `/api/v1/health` | Health check detallado | Incluye modo y webhook URL |
| `/api/v1/bots/status` | Estado de bots activos | Lista de bots y configuración |

### Configuración de Health Checks Docker

El `docker-compose.yml` incluye health checks automáticos:

```yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
  interval: 30s      # Cada 30 segundos
  timeout: 10s       # Timeout de 10s
  retries: 3         # 3 intentos antes de marcar como unhealthy
```

### Monitoreo Recomendado

**Métricas a monitorear:**
1. **CPU y RAM**: Uso de contenedores
2. **Disco**: Espacio en volúmenes Docker (PostgreSQL, Redis, ChromaDB)
3. **Logs**: Errores en `docker-compose logs`
4. **Health checks**: Estado de `/health` endpoint
5. **PostgreSQL**: Conexiones activas y queries lentas
6. **Redis**: Uso de memoria y latencia
7. **OpenAI API**: Rate limits y errores

**Herramientas sugeridas:**
- **Prometheus + Grafana**: Métricas y dashboards
- **ELK Stack**: Agregación de logs
- **Uptime Robot**: Monitoreo externo de disponibilidad
- **Sentry**: Tracking de errores en tiempo real

### Logs de Producción

```bash
# Logs de aplicación con timestamp
docker-compose logs --timestamps app

# Filtrar por errores
docker-compose logs app | grep ERROR

# Logs en formato JSON (si configurado)
docker-compose logs --json app

# Últimas 100 líneas
docker-compose logs --tail=100 app
```

---

## Seguridad

### Checklist de Seguridad

- [ ] **PostgreSQL**: Contraseña fuerte, puerto no expuesto públicamente
- [ ] **Redis**: Sin acceso público directo (solo interno a Docker)
- [ ] **JWT Secret**: Clave aleatoria de 256+ bits
- [ ] **WEBHOOK_SECRET_TOKEN**: Token aleatorio para validar webhooks
- [ ] **SSL/TLS**: Certificado válido para webhooks (Telegram requiere HTTPS)
- [ ] **ALLOW_BOOTSTRAP**: Desactivado (`false`) después del setup inicial
- [ ] **Firewall**: Solo puertos 80, 443 y SSH abiertos
- [ ] **Docker volumes**: Backups regulares de PostgreSQL y ChromaDB
- [ ] **Rate limiting**: Implementar en Nginx/CloudFlare
- [ ] **CORS**: Configurar orígenes permitidos (si usas frontend web)

### Rotación de Secretos

**JWT Secret:**
1. Generar nuevo secret con `openssl rand -hex 32`
2. Actualizar `.env` con nuevo valor
3. Reiniciar aplicación: `docker-compose restart app`
4. ⚠️ Esto invalidará todas las sesiones activas

**Webhook Secret Token:**
1. Generar nuevo token con `openssl rand -hex 24`
2. Actualizar `.env`
3. Reconfigurar webhooks con endpoint `/telegram/setup-webhooks`
4. Reiniciar aplicación

### Backups Automáticos

**Script de backup PostgreSQL (cron diario):**
```bash
#!/bin/bash
# /opt/backups/backup_postgres.sh

BACKUP_DIR="/opt/backups/postgres"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/telegram_saas_${TIMESTAMP}.sql"

# Crear backup
docker-compose exec -T db pg_dump -U postgres telegram_saas > "${BACKUP_FILE}"

# Comprimir
gzip "${BACKUP_FILE}"

# Mantener solo últimos 7 días
find "${BACKUP_DIR}" -name "*.sql.gz" -mtime +7 -delete

echo "Backup completado: ${BACKUP_FILE}.gz"
```

**Configurar cron:**
```bash
crontab -e

# Backup diario a las 2 AM
0 2 * * * /opt/backups/backup_postgres.sh >> /var/log/backup.log 2>&1
```

**Backup de ChromaDB:**
```bash
# Backup manual de vector stores
tar -czf chroma_backup_$(date +%Y%m%d).tar.gz ./chroma_db/
```

---

## Escalabilidad

### Optimización de Recursos

**Configuración Docker para Producción:**

```yaml
# docker-compose.override.yml para producción
services:
  app:
    deploy:
      resources:
        limits:
          cpus: '2.0'
          memory: 2G
        reservations:
          cpus: '1.0'
          memory: 1G
    restart: always

  db:
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 1G
    restart: always

  redis:
    deploy:
      resources:
        limits:
          cpus: '0.5'
          memory: 512M
    restart: always
```

### ChromaDB Performance

**Optimizaciones:**
1. **Colecciones separadas**: Ya implementado (`services_<id>`, `employees_<id>`, `knowledge_<id>`)
2. **Embeddings cacheados**: Vector stores cacheados en memoria (`self.vector_stores`)
3. **Limpieza periódica**: Archivar productos/servicios inactivos

**Monitorear tamaño de ChromaDB:**
```bash
du -sh ./chroma_db/*
```

### PostgreSQL Tuning

**Configuración recomendada en `.env`:**
```bash
# Para ~4GB RAM total
POSTGRES_SHARED_BUFFERS=1GB
POSTGRES_EFFECTIVE_CACHE_SIZE=2GB
POSTGRES_MAINTENANCE_WORK_MEM=256MB
POSTGRES_MAX_CONNECTIONS=100
```

### Redis Performance

**Configuración de persistencia:**
```bash
# En docker-compose.yml ya configurado:
command: redis-server --appendonly yes
```

**Monitorear memoria:**
```bash
docker-compose exec redis redis-cli info memory
```

### Horizontal Scaling (Futuro)

**Estrategias para escalar:**
1. **Load balancer**: Nginx/HAProxy con múltiples instancias de `app`
2. **PostgreSQL**: Read replicas para queries de lectura
3. **Redis**: Redis Cluster para alta disponibilidad
4. **ChromaDB**: Considerar migración a Pinecone/Weaviate para producción a gran escala
5. **Webhooks**: Un contenedor `app` por grupo de negocios

---

## Troubleshooting

### Problemas Comunes

#### 1. Webhooks no funcionan

**Síntomas:**
- Bot no responde en Telegram
- Logs muestran: `Webhook not configured`

**Solución:**
```bash
# Verificar configuración
curl https://api.tudominio.com/api/v1/telegram/webhook-status

# Reconfigurar webhooks
curl -X POST https://api.tudominio.com/api/v1/telegram/setup-webhooks \
  -H "Content-Type: application/json" \
  -d '{"business_ids": [1]}'

# Verificar en logs
docker-compose logs -f app | grep webhook
```

#### 2. OpenAI API Errors

**Síntomas:**
- `429 Rate Limit Exceeded`
- `Timeout error`

**Solución:**
```bash
# Verificar API key
docker-compose exec app env | grep OPENAI_API_KEY

# Aumentar timeout en app/services/rag_service.py
# timeout=30 → timeout=60

# Verificar límites en OpenAI dashboard
# https://platform.openai.com/usage
```

#### 3. Base de Datos no Conecta

**Síntomas:**
- `FATAL: password authentication failed`
- `could not connect to server`

**Solución:**
```bash
# Verificar servicio PostgreSQL
docker-compose ps db

# Ver logs de PostgreSQL
docker-compose logs db

# Verificar credenciales en .env
docker-compose exec app env | grep DATABASE_URL

# Reiniciar base de datos
docker-compose restart db
```

#### 4. Memoria Insuficiente

**Síntomas:**
- Contenedores se reinician constantemente
- `OOMKilled` en logs de Docker

**Solución:**
```bash
# Ver uso de memoria
docker stats

# Aumentar límites en docker-compose.override.yml
# O reducir memoria de ChromaDB cacheando menos vector stores
```

#### 5. ChromaDB Corruption

**Síntomas:**
- Errores al hacer queries RAG
- `Collection not found`

**Solución:**
```bash
# Backup actual
cp -r ./chroma_db ./chroma_db.backup

# Resync vector stores por negocio
curl -X POST http://localhost:8000/api/v1/knowledge/sync/1

# Si persiste, eliminar y recrear:
rm -rf ./chroma_db/business_1
# Reiniciar app para regenerar
docker-compose restart app
```

### Logs de Debug

**Habilitar logs detallados:**
```python
# En app/main.py cambiar:
logging.basicConfig(level=logging.DEBUG)

# Reiniciar contenedor
docker-compose restart app
```

### Contacto de Soporte

- **Documentación técnica**: `docs/README.md`
- **Issues**: GitHub repository issues
- **Emergency admin**: Ver `docs/guides/BOOTSTRAP_PLATFORM_ADMIN_GUIDE.md`

---

## Checklist Final de Despliegue

### Pre-Deploy
- [ ] `.env` configurado con valores de producción
- [ ] Secretos generados y seguros (JWT, PostgreSQL, Webhook)
- [ ] Dominio con SSL configurado
- [ ] Nginx/reverse proxy configurado
- [ ] Firewall con puertos correctos (80, 443, SSH)
- [ ] Backups automáticos configurados

### Deploy
- [ ] `docker-compose build` exitoso
- [ ] `docker-compose up -d` levanta todos los servicios
- [ ] Health checks pasan: `/health` retorna `healthy`
- [ ] Migraciones aplicadas: `alembic upgrade head`
- [ ] Webhooks configurados para todos los bots
- [ ] Bots responden en Telegram

### Post-Deploy
- [ ] Monitoreo configurado (Prometheus/Grafana/Sentry)
- [ ] Logs rotando correctamente
- [ ] Backups automáticos ejecutándose
- [ ] `ALLOW_BOOTSTRAP=false` en `.env`
- [ ] Documentación actualizada con URLs de producción
- [ ] Team informado de URLs y credenciales

---

**Última actualización:** Diciembre 2025  
**Versión:** 1.0  
**Mantenido por:** Daniel Tamayo - [GitHub](https://github.com/dalbertt)
