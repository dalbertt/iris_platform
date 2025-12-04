# Migración de chatbot.susanadeoro.com a iris.lab406.com

## Situación Actual

✅ **Ya tienes configurado:**
- VPS Hostinger (31.97.138.88) con Ubuntu 22.04
- Docker + Docker Compose instalados
- Nginx configurado con SSL (Cloudflare Origin Certificate)
- Proyecto anterior corriendo en `/opt` (probablemente)
- Certificado SSL autofirmado confiado por Cloudflare
- Base de datos PostgreSQL antigua (versión de productos)

❌ **Necesitas cambiar:**
- Dominio: `chatbot.susanadeoro.com` → `iris.lab406.com`
- Código: Versión antigua (productos) → Fase 5 (multi-empleados)
- Base de datos: Esquema antiguo → Esquema nuevo (incompatible)
- OAuth: Redirect URI con nuevo dominio
- Variables de entorno: Nuevo dominio en webhooks

---

## Paso 1: Verificar Infraestructura Existente

```bash
# Ya estás conectado via SSH: root@31.97.138.88

# Verificar Docker
docker --version
docker compose version

# Ver contenedores actuales
docker ps -a

# Verificar Nginx
systemctl status nginx

# Buscar proyecto anterior
ls /opt
ls /root
find /opt -name "docker-compose.yml" -o -name "telegram*" 2>/dev/null

# Verificar certificados SSL
ls -la /etc/ssl/cloudflare/
# O buscar en otro directorio
find /etc -name "*cloudflare*" -o -name "*.pem" 2>/dev/null | head -20

# Verificar configuración Nginx
ls /etc/nginx/sites-available/
cat /etc/nginx/sites-available/chatbot-susana*  # O el nombre que tenga
```

**Anota:**
- Ubicación del proyecto: _______________
- Ubicación del certificado SSL: _______________
- Nombre del archivo de config Nginx: _______________

---

## Paso 2: Actualizar DNS en Cloudflare

### En Cloudflare Dashboard (https://dash.cloudflare.com)

1. **Selecciona dominio:** lab406.com

2. **DNS → Records → Añadir registro para iris:**

   | Type | Name | Content | Proxy |
   |------|------|---------|-------|
   | A | iris | 31.97.138.88 | ☁️ Proxied |

3. **Verificar propagación (espera 1-5 min):**

```bash
# Desde VPS o tu máquina local
nslookup iris.lab406.com

# Deberías ver IPs de Cloudflare (ej: 104.21.x.x, 172.67.x.x)
# Eso es correcto si está en modo Proxied
```

4. **Opcional:** Si ya no usas `chatbot.susanadeoro.com`, elimina ese registro DNS

---

## Paso 3: Verificar/Actualizar Certificado SSL

### Opción A: Certificado existente cubre wildcard

Si tu certificado actual tiene `*.lab406.com` en los hostnames:

```bash
# Verificar hostnames en certificado
openssl x509 -in /etc/ssl/cloudflare/cert.pem -text -noout | grep "DNS:"

# Si ves "DNS:*.lab406.com" → ¡Perfecto! No necesitas regenerar
# Si solo ves "DNS:*.susanadeoro.com" → Necesitas nuevo certificado
```

**Si cubre `*.lab406.com`:** ✅ Salta al Paso 4

**Si NO cubre `*.lab406.com`:** ⚠️ Continúa con Opción B

### Opción B: Generar nuevo certificado para lab406.com

1. **En Cloudflare Dashboard:**
   - SSL/TLS → Origin Server → Create Certificate
   - Private key type: RSA (2048)
   - Hostnames:
     ```
     *.lab406.com
     lab406.com
     ```
   - Certificate Validity: 15 años
   - Click "Create"

2. **Reemplazar certificados en VPS:**

```bash
# Backup del certificado anterior (por si acaso)
cp /etc/ssl/cloudflare/cert.pem /etc/ssl/cloudflare/cert.pem.backup
cp /etc/ssl/cloudflare/key.pem /etc/ssl/cloudflare/key.pem.backup

# Editar certificado (pega el nuevo de Cloudflare)
nano /etc/ssl/cloudflare/cert.pem
# Borra contenido anterior, pega "Origin Certificate" completo
# Guarda: Ctrl+O, Enter, Ctrl+X

# Editar clave privada (pega la nueva de Cloudflare)
nano /etc/ssl/cloudflare/key.pem
# Borra contenido anterior, pega "Private Key" completo
# Guarda: Ctrl+O, Enter, Ctrl+X

# Verificar permisos
chmod 600 /etc/ssl/cloudflare/key.pem
chmod 644 /etc/ssl/cloudflare/cert.pem
```

3. **Recargar Nginx:**

```bash
nginx -t
systemctl reload nginx
```

---

## Paso 4: Actualizar Configuración de Nginx

```bash
# Ubicar archivo de configuración (ajusta el nombre según lo que encontraste)
cd /etc/nginx/sites-available

# Opción A: Editar archivo existente
nano chatbot-susana  # O el nombre que tenga

# Opción B: Crear nuevo archivo para iris
nano iris-lab406
```

**Contenido actualizado:**

```nginx
# Redirigir HTTP a HTTPS
server {
    listen 80;
    server_name iris.lab406.com;
    return 301 https://$server_name$request_uri;
}

# Servidor HTTPS principal
server {
    listen 443 ssl http2;
    server_name iris.lab406.com;

    # Cloudflare Origin Certificate (mismo path si no cambiaste)
    ssl_certificate /etc/ssl/cloudflare/cert.pem;
    ssl_certificate_key /etc/ssl/cloudflare/key.pem;

    # SSL config
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;

    # Logs
    access_log /var/log/nginx/iris-lab406-access.log;
    error_log /var/log/nginx/iris-lab406-error.log;

    client_max_body_size 50M;

    # Proxy a FastAPI
    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        
        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;
        
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    # OAuth callback (CRÍTICO para Google OAuth)
    location /api/v1/auth/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_redirect off;
    }

    # Health check
    location /health {
        proxy_pass http://localhost:8000/health;
        access_log off;
    }
}
```

**Activar configuración:**

```bash
# Si creaste archivo nuevo
ln -sf /etc/nginx/sites-available/iris-lab406 /etc/nginx/sites-enabled/

# Si editaste archivo existente, ya está activo

# Desactivar configuración antigua (si creaste nueva)
rm /etc/nginx/sites-enabled/chatbot-susana  # Ajusta nombre

# Verificar sintaxis
nginx -t

# Recargar Nginx
systemctl reload nginx
```

---

## Paso 5: Detener Aplicación Antigua

```bash
# Ir al directorio del proyecto anterior
cd /opt/telegram_saas_platform  # Ajusta path según tu caso

# Detener contenedores
docker compose down

# Verificar que se detuvieron
docker ps
# No deberías ver contenedores corriendo
```

---

## Paso 6: Actualizar Código del Proyecto

### Opción A: Git Pull (si está en Git)

```bash
cd /opt/telegram_saas_platform  # O donde esté tu proyecto

# Ver estado actual
git status
git log --oneline -5

# Backup por si acaso
cd /opt
cp -r telegram_saas_platform telegram_saas_platform.backup

# Actualizar código
cd telegram_saas_platform
git fetch origin
git pull origin main  # O tu branch de producción

# Si hay conflictos en .env, restaura tu .env después del pull
```

### Opción B: Reemplazar Código Completo

```bash
# Backup del proyecto anterior
cd /opt
mv telegram_saas_platform telegram_saas_platform.old

# Subir nuevo código desde tu máquina local
# Opción 1: Git clone
git clone git@github.com:dalbertt/telegram_saas_platform.git
cd telegram_saas_platform

# Opción 2: SCP desde tu máquina (PowerShell)
# cd C:\Users\yo\Desktop\WORK\Personal\code\telegram_saas_platform
# tar -czf telegram_saas_platform.tar.gz --exclude='.git' --exclude='__pycache__' --exclude='chroma_db' --exclude='.env' .
# scp telegram_saas_platform.tar.gz root@31.97.138.88:/opt/
# 
# En VPS:
# cd /opt
# tar -xzf telegram_saas_platform.tar.gz
# mv telegram_saas_platform telegram_saas_platform_new
```

---

## Paso 7: Recrear Base de Datos (DB Limpia)

⚠️ **IMPORTANTE:** La estructura antigua es incompatible con Fase 5

```bash
# Backup de DB antigua (por si acaso)
docker compose -f /opt/telegram_saas_platform.old/docker-compose.yml up -d db
docker compose exec db pg_dump -U postgres telegram_saas > /root/backup_db_antigua_$(date +%Y%m%d).sql
docker compose down

# Opción A: Eliminar DB desde contenedor
cd /opt/telegram_saas_platform  # Nueva versión
docker compose up -d db

# Esperar 5 segundos a que inicie
sleep 5

docker compose exec db psql -U postgres -c "DROP DATABASE IF EXISTS telegram_saas;"
docker compose exec db psql -U postgres -c "CREATE DATABASE telegram_saas;"

# Opción B: Eliminar volumen de Docker (más limpio)
docker compose down
docker volume ls | grep postgres
docker volume rm <nombre_del_volumen_postgres>  # Ajusta nombre
```

---

## Paso 8: Actualizar Variables de Entorno (.env)

```bash
cd /opt/telegram_saas_platform

# Backup del .env anterior (si existe)
cp .env .env.backup 2>/dev/null || echo "No hay .env anterior"

# Crear nuevo .env desde ejemplo
cp .env.example .env

# Editar
nano .env
```

**Variables CRÍTICAS a actualizar:**

```bash
# OpenAI
OPENAI_API_KEY=sk-proj-TU_CLAVE_EXISTENTE

# Database
DATABASE_URL=postgresql://postgres:PASSWORD_SEGURO@db:5432/telegram_saas
POSTGRES_DB=telegram_saas
POSTGRES_USER=postgres
POSTGRES_PASSWORD=PASSWORD_SEGURO_NUEVO_O_EXISTENTE

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# Webhooks (NUEVO DOMINIO)
USE_WEBHOOKS=true
WEBHOOK_BASE_URL=https://iris.lab406.com
WEBHOOK_SECRET_TOKEN=$(openssl rand -base64 32)

# Google OAuth (NUEVO DOMINIO)
GOOGLE_CLIENT_ID=TU_CLIENT_ID_GOOGLE
GOOGLE_CLIENT_SECRET=TU_CLIENT_SECRET_GOOGLE
GOOGLE_REDIRECT_URI=https://iris.lab406.com/api/v1/auth/callback/google

# JWT Secret
JWT_SECRET_KEY=$(openssl rand -hex 32)

# Bootstrap (Solo para setup inicial)
ALLOW_BOOTSTRAP=true
BOOTSTRAP_SECRET_KEY=$(openssl rand -base64 24)

# ChromaDB
CHROMA_TELEMETRY=false
```

**Generar claves seguras:**

```bash
# JWT Secret
openssl rand -hex 32

# Webhook Token
openssl rand -base64 32

# Bootstrap Key
openssl rand -base64 24
```

---

## Paso 9: Actualizar Google OAuth Redirect URI

### En Google Cloud Console

1. **Ir a:** https://console.cloud.google.com
2. **APIs & Services → Credentials**
3. **Seleccionar tu OAuth 2.0 Client ID existente**
4. **Authorized redirect URIs:**

   **AÑADIR:**
   ```
   https://iris.lab406.com/api/v1/auth/callback/google
   ```

   **OPCIONAL - ELIMINAR (si ya no lo usas):**
   ```
   https://chatbot.susanadeoro.com/api/v1/auth/callback/google
   ```

5. **Guardar cambios**

---

## Paso 10: Iniciar Nueva Aplicación

```bash
cd /opt/telegram_saas_platform

# Reconstruir imágenes (por cambios de código)
docker compose build --no-cache

# Iniciar servicios
docker compose up -d

# Ver logs
docker compose logs -f

# Espera a ver:
# ✅ "Application startup complete"
# ✅ "Connected to database"
# ✅ "Connected to Redis"

# Ctrl+C para salir de logs (servicios siguen corriendo)
```

---

## Paso 11: Ejecutar Migraciones (DB Limpia)

```bash
# Ejecutar migraciones
docker compose exec app alembic upgrade head

# Verificar estado
docker compose exec app alembic current
# Esperado: 6d55e11ec7f3 (head)

# Ver tablas creadas
docker compose exec db psql -U postgres -d telegram_saas -c "\dt"

# Deberías ver 15+ tablas:
# businesses, employees, employee_services, employee_slots,
# appointments, services, products, etc.
```

---

## Paso 12: Verificar Health Check

```bash
# Desde el VPS
curl http://localhost:8000/health

# Desde Internet (tu máquina local)
curl https://iris.lab406.com/health

# Esperado:
# {
#   "status": "healthy",
#   "mode": "webhook",
#   "database": "connected",
#   "redis": "connected"
# }
```

**Si falla:**

```bash
# Ver logs
docker compose logs app | tail -50

# Verificar que Nginx escucha en 443
netstat -tlnp | grep 443

# Verificar que FastAPI escucha en 8000
docker compose exec app netstat -tlnp | grep 8000

# Ver logs de Nginx
tail -f /var/log/nginx/iris-lab406-error.log
```

---

## Paso 13: Bootstrap Platform Admin

```bash
# Verificar ALLOW_BOOTSTRAP=true en .env
cd /opt/telegram_saas_platform
grep ALLOW_BOOTSTRAP .env

# Crear primer platform admin
curl -X POST https://iris.lab406.com/api/v1/auth/bootstrap/platform-admin \
  -H "X-Bootstrap-Key: TU_BOOTSTRAP_SECRET_KEY_DEL_ENV" \
  -H "Content-Type: application/json" \
  -d '{
    "admin_email": "admin@lab406.com",
    "admin_name": "Admin Lab406",
    "business_name": "Lab406 Iris Platform",
    "business_type": "SERVICE"
  }'

# Esperado: JSON con admin y business creados
```

---

## Paso 14: Deshabilitar Bootstrap

```bash
# Editar .env
nano .env

# Cambiar línea
ALLOW_BOOTSTRAP=false

# Guardar: Ctrl+O, Enter, Ctrl+X

# Reiniciar app
docker compose restart app
```

---

## Paso 15: Probar OAuth Login

```bash
# Desde navegador, visita:
https://iris.lab406.com/api/v1/auth/login/google

# Deberías:
# 1. Ser redirigido a Google
# 2. Autorizar con admin@lab406.com
# 3. Volver con un access_token JWT

# Verificar perfil
curl -X GET https://iris.lab406.com/api/v1/auth/me \
  -H "Authorization: Bearer TU_ACCESS_TOKEN"
```

---

## Paso 16: Limpieza (Opcional)

```bash
# Después de verificar que todo funciona

# Eliminar backup del proyecto anterior
rm -rf /opt/telegram_saas_platform.old
rm -rf /opt/telegram_saas_platform.backup

# Eliminar backup de DB antigua (después de 1 semana de verificación)
# rm /root/backup_db_antigua_*.sql

# Eliminar configuración Nginx antigua
rm /etc/nginx/sites-available/chatbot-susana*  # Ajusta nombre
```

---

## Checklist de Migración

- [ ] Infraestructura existente verificada (Docker, Nginx, SSL)
- [ ] DNS actualizado en Cloudflare (iris.lab406.com → 31.97.138.88)
- [ ] Certificado SSL cubre *.lab406.com o regenerado
- [ ] Nginx configurado con server_name iris.lab406.com
- [ ] Aplicación antigua detenida
- [ ] Código actualizado a Fase 5
- [ ] Base de datos antigua eliminada y recreada
- [ ] Variables .env actualizadas (WEBHOOK_BASE_URL, GOOGLE_REDIRECT_URI)
- [ ] Google OAuth redirect URI actualizado a iris.lab406.com
- [ ] `docker compose up -d` ejecutado
- [ ] Migraciones ejecutadas (`alembic upgrade head`)
- [ ] Health check OK: `https://iris.lab406.com/health`
- [ ] Platform admin creado
- [ ] Bootstrap deshabilitado
- [ ] OAuth login funcionando

---

## Comandos Útiles Post-Migración

```bash
# Ver logs en vivo
docker compose logs -f app

# Reiniciar servicios
docker compose restart app

# Ver estado
docker compose ps

# Backup de nueva DB
docker compose exec db pg_dump -U postgres telegram_saas > backup_nueva_$(date +%Y%m%d).sql

# Ver logs de Nginx
tail -f /var/log/nginx/iris-lab406-access.log
tail -f /var/log/nginx/iris-lab406-error.log
```

---

## Rollback (Si algo sale mal)

### Volver a versión anterior

```bash
# Detener nueva versión
cd /opt/telegram_saas_platform
docker compose down

# Restaurar proyecto anterior
cd /opt
mv telegram_saas_platform telegram_saas_platform.failed
mv telegram_saas_platform.old telegram_saas_platform

# Restaurar DB antigua
docker compose up -d db
sleep 5
docker compose exec db psql -U postgres -c "DROP DATABASE telegram_saas;"
docker compose exec db psql -U postgres -c "CREATE DATABASE telegram_saas;"
docker compose exec -T db psql -U postgres telegram_saas < /root/backup_db_antigua_*.sql

# Iniciar versión anterior
docker compose up -d

# Restaurar Nginx config (si cambiaste)
rm /etc/nginx/sites-enabled/iris-lab406
ln -sf /etc/nginx/sites-available/chatbot-susana /etc/nginx/sites-enabled/
nginx -t
systemctl reload nginx
```

---

## Diferencias Clave con Dominio Nuevo

### Lo que CAMBIA con iris.lab406.com:

1. **DNS:** Nuevo registro A en Cloudflare
2. **Nginx:** `server_name iris.lab406.com`
3. **.env:** `WEBHOOK_BASE_URL=https://iris.lab406.com`
4. **.env:** `GOOGLE_REDIRECT_URI=https://iris.lab406.com/api/v1/auth/callback/google`
5. **Google Console:** Redirect URI actualizado
6. **Logs de Nginx:** Nuevos archivos `iris-lab406-*.log`

### Lo que NO CAMBIA:

1. ✅ Certificado SSL (si ya cubre `*.lab406.com`)
2. ✅ Docker, PostgreSQL, Redis (misma configuración)
3. ✅ Puerto 8000 para FastAPI
4. ✅ Estructura de directorios
5. ✅ Configuración de Cloudflare (solo añades registro DNS)

---

## Soporte

- **Guía completa desde cero:** `docs/deployment/VPS_SETUP_FROM_SCRATCH.md`
- **Guía rápida Hostinger:** `docs/deployment/HOSTINGER_VPS_QUICKSTART.md`
- **Upgrade a Fase 5:** `docs/deployment/UPGRADE_TO_FASE5.md`
