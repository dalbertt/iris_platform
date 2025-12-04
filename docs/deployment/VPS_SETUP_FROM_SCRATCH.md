# Configuración de VPS desde Cero - Telegram SaaS Platform

## Situación Actual

VPS recién reinstalado después de vencimiento del plan. Solo contiene sistema operativo base.

**Necesitas configurar:**
1. ✅ Docker + Docker Compose
2. ✅ Git
3. ✅ Certificado SSL (Cloudflare Origin Certificate)
4. ✅ Nginx (reverse proxy)
5. ✅ Subir código del proyecto
6. ✅ Configurar variables de entorno
7. ✅ Ejecutar migraciones
8. ✅ Bootstrap admin inicial

---

## Paso 1: Información del Sistema

### Tu Configuración Actual (Hostinger VPS)

- **Proveedor:** Hostinger
- **Sistema Operativo:** Ubuntu 22.04 LTS
- **Virtualización:** KVM 1
- **RAM:** 4 GB
- **Disco:** 50 GB SSD
- **Usuario:** root
- **IP Pública:** 31.97.138.88
- **Dominio Principal:** lab406.com (registrado en Hostinger)
- **Subdominio para Plataforma:** iris.lab406.com
- **Dominio Anterior (NO usar):** chatbot.susanadeoro.com

### Verificar Acceso SSH

```bash
# Desde tu máquina local (PowerShell)
ssh root@31.97.138.88

# Primera conexión te pedirá aceptar fingerprint (escribir "yes")
# Luego ingresa la contraseña que te dio Hostinger

# Una vez dentro del VPS, verificar OS
cat /etc/os-release
# Deberías ver: Ubuntu 22.04 LTS

whoami
# Deberías ver: root
```

---

## Paso 2: Actualizar Sistema Operativo

```bash
# Para Ubuntu/Debian
sudo apt update && sudo apt upgrade -y

# Para CentOS/RHEL
sudo yum update -y

# Instalar herramientas básicas
sudo apt install -y curl wget git nano htop net-tools unzip

# Verificar conectividad
ping -c 3 google.com
```

---

## Paso 3: Instalar Docker

### Ubuntu/Debian (Recomendado)

```bash
# Eliminar versiones antiguas si existen
sudo apt remove docker docker-engine docker.io containerd runc

# Instalar dependencias
sudo apt update
sudo apt install -y \
    ca-certificates \
    curl \
    gnupg \
    lsb-release

# Añadir repositorio oficial de Docker
sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Instalar Docker
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Verificar instalación
docker --version
docker compose version

# Iniciar Docker
sudo systemctl start docker
sudo systemctl enable docker

# Añadir usuario actual a grupo docker (evita usar sudo)
sudo usermod -aG docker $USER

# IMPORTANTE: Cerrar sesión y volver a entrar para aplicar cambios de grupo
# O ejecutar: newgrp docker
```

### Verificar Docker Funcional

```bash
# Test rápido
docker run hello-world

# Deberías ver:
# Hello from Docker!
# This message shows that your installation appears to be working correctly.
```

---

## Paso 4: Configurar Firewall

```bash
# Si usas ufw (Ubuntu/Debian)
sudo ufw status

# Si está inactivo, configurar reglas básicas
sudo ufw allow 22/tcp      # SSH
sudo ufw allow 80/tcp      # HTTP
sudo ufw allow 443/tcp     # HTTPS
sudo ufw allow 8000/tcp    # FastAPI (temporal para testing)

sudo ufw enable
sudo ufw status

# Si usas firewalld (CentOS)
sudo firewall-cmd --permanent --add-service=ssh
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --permanent --add-port=8000/tcp
sudo firewall-cmd --reload
```

---

## Paso 5: Generar Certificado SSL de Cloudflare

### Opción A: Cloudflare Origin Certificate (Recomendado)

1. **Login a Cloudflare Dashboard:**
   - Ve a https://dash.cloudflare.com
   - Selecciona tu dominio (lab406.com)

2. **Generar Origin Certificate:**
   - SSL/TLS → Origin Server → Create Certificate
   - Private key type: RSA (2048)
   - Hostnames: 
     - `*.lab406.com` (wildcard para subdominios)
     - `lab406.com` (dominio raíz)
   - Certificate Validity: 15 años
   - Click "Create"

3. **Guardar certificados en VPS:**

```bash
# Crear directorio para certificados
sudo mkdir -p /etc/ssl/cloudflare
sudo chmod 755 /etc/ssl/cloudflare

# Crear archivo de certificado
sudo nano /etc/ssl/cloudflare/cert.pem
# Pega el contenido de "Origin Certificate" (todo el bloque -----BEGIN CERTIFICATE----- ... -----END CERTIFICATE-----)
# Guarda: Ctrl+O, Enter, Ctrl+X

# Crear archivo de clave privada
sudo nano /etc/ssl/cloudflare/key.pem
# Pega el contenido de "Private Key" (todo el bloque -----BEGIN PRIVATE KEY----- ... -----END PRIVATE KEY-----)
# Guarda: Ctrl+O, Enter, Ctrl+X

# Proteger clave privada
sudo chmod 600 /etc/ssl/cloudflare/key.pem
sudo chmod 644 /etc/ssl/cloudflare/cert.pem

# Verificar archivos
sudo ls -lh /etc/ssl/cloudflare/
# Deberías ver:
# -rw-r--r-- cert.pem (1-2KB)
# -rw------- key.pem (1-2KB)
```

4. **Configurar SSL Mode en Cloudflare:**
   - SSL/TLS → Overview → Encryption mode: **Full (strict)**
   - Esto asegura conexión encriptada entre Cloudflare ↔ VPS

### Opción B: Let's Encrypt (Alternativa si NO usas Cloudflare Proxy)

```bash
# Solo si NO usas Cloudflare como proxy
sudo apt install -y certbot

# Generar certificado (requiere dominio apuntando a VPS sin proxy)
sudo certbot certonly --standalone -d lab406.com -d www.lab406.com

# Certificados quedan en:
# /etc/letsencrypt/live/lab406.com/fullchain.pem
# /etc/letsencrypt/live/lab406.com/privkey.pem
```

---

## Paso 6: Instalar Nginx

```bash
# Instalar Nginx
sudo apt install -y nginx

# Iniciar y habilitar
sudo systemctl start nginx
sudo systemctl enable nginx

# Verificar estado
sudo systemctl status nginx

# Verificar que responde
curl http://localhost
# Deberías ver HTML de página por defecto de Nginx
```

### Configurar Nginx como Reverse Proxy

```bash
# Crear configuración para el proyecto
sudo nano /etc/nginx/sites-available/telegram-saas

# Pega esta configuración:
```

```nginx
# /etc/nginx/sites-available/telegram-saas

# Redirigir HTTP a HTTPS
server {
    listen 80;
    server_name iris.lab406.com;
    
    # Redirigir todo el tráfico a HTTPS
    return 301 https://$server_name$request_uri;
}

# Servidor HTTPS principal
server {
    listen 443 ssl http2;
    server_name iris.lab406.com;

    # Certificado Cloudflare Origin
    ssl_certificate /etc/ssl/cloudflare/cert.pem;
    ssl_certificate_key /etc/ssl/cloudflare/key.pem;

    # Configuración SSL recomendada
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;

    # Logs
    access_log /var/log/nginx/telegram-saas-access.log;
    error_log /var/log/nginx/telegram-saas-error.log;

    # Tamaño máximo de request (para subida de archivos)
    client_max_body_size 50M;

    # Proxy a FastAPI (Docker en puerto 8000)
    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts para requests largos (RAG puede tardar)
        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;
        
        # WebSocket support (si lo necesitas en futuro)
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    # OAuth callback específico (crítico para Google OAuth)
    location /api/v1/auth/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        
        # NO redireccionar automáticamente
        proxy_redirect off;
    }

    # Health check endpoint
    location /health {
        proxy_pass http://localhost:8000/health;
        access_log off;
    }
}
```

```bash
# Habilitar configuración
sudo ln -sf /etc/nginx/sites-available/telegram-saas /etc/nginx/sites-enabled/

# Eliminar configuración por defecto
sudo rm -f /etc/nginx/sites-enabled/default

# Verificar sintaxis
sudo nginx -t

# Si todo OK, recargar Nginx
sudo systemctl reload nginx

# Verificar estado
sudo systemctl status nginx
```

---

## Paso 7: Clonar Proyecto desde GitHub

### Opción A: Repositorio Privado con SSH

```bash
# Generar clave SSH en VPS
ssh-keygen -t ed25519 -C "vps@lab406.com"
# Presiona Enter 3 veces (sin passphrase)

# Ver clave pública
cat ~/.ssh/id_ed25519.pub

# Copia todo el contenido (ssh-ed25519 AAAA...)

# Añadir a GitHub:
# 1. Ve a https://github.com/settings/keys
# 2. Click "New SSH key"
# 3. Title: "VPS Lab406"
# 4. Key: Pega la clave pública
# 5. Click "Add SSH key"

# Clonar proyecto
cd ~
git clone git@github.com:dalbertt/telegram_saas_platform.git
cd telegram_saas_platform

# Verificar branch
git branch
git status
```

### Opción B: Repositorio Privado con HTTPS + Token

```bash
# Clonar con token de acceso personal
cd ~
git clone https://<TU_TOKEN>@github.com/dalbertt/telegram_saas_platform.git
cd telegram_saas_platform
```

### Opción C: Subir Código Manualmente via SCP

```bash
# Desde tu máquina local (Windows PowerShell)
cd C:\Users\yo\Desktop\WORK\Personal\code\telegram_saas_platform

# Comprimir proyecto (excluir archivos innecesarios)
tar -czf telegram_saas_platform.tar.gz `
  --exclude='.git' `
  --exclude='__pycache__' `
  --exclude='chroma_db' `
  --exclude='.env' `
  --exclude='*.pyc' `
  .

# Subir a VPS
scp telegram_saas_platform.tar.gz usuario@IP_VPS:~/

# En el VPS, descomprimir
cd ~
tar -xzf telegram_saas_platform.tar.gz
cd telegram_saas_platform
```

---

## Paso 8: Configurar Variables de Entorno

```bash
# Ir al directorio del proyecto
cd ~/telegram_saas_platform

# Crear archivo .env desde ejemplo
cp .env.example .env

# Editar configuración
nano .env
```

```bash
# OpenAI
OPENAI_API_KEY=sk-proj-...

# Database
DATABASE_URL=postgresql://postgres:TU_PASSWORD_SEGURO@db:5432/telegram_saas
POSTGRES_DB=telegram_saas
POSTGRES_USER=postgres
POSTGRES_PASSWORD=TU_PASSWORD_SEGURO_AQUI

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# Configuracion de Webhooks
USE_WEBHOOKS=true
WEBHOOK_BASE_URL=https://iris.lab406.com
WEBHOOK_SECRET_TOKEN=TU_TOKEN_SECRETO_ALEATORIO

# Audio processing (Whisper)
OPENAI_WHISPER_MODEL=whisper-1
MAX_AUDIO_DURATION_SECONDS=120
MAX_AUDIO_FILE_SIZE_MB=25
TEMP_AUDIO_DIR=/tmp/audio
AUDIO_CLEANUP_INTERVAL_HOURS=24

# Google OAuth (CRÍTICO)
GOOGLE_CLIENT_ID=123456789-abc.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-xyz...
GOOGLE_REDIRECT_URI=https://iris.lab406.com/api/v1/auth/callback/google

# JWT Secret (generar clave aleatoria de 32+ caracteres)
JWT_SECRET_KEY=CLAVE_SUPER_SECRETA_MINIMO_32_CARACTERES

# Bootstrap Platform Admin (Solo para setup inicial)
ALLOW_BOOTSTRAP=true
BOOTSTRAP_SECRET_KEY=CLAVE_SECRETA_BOOTSTRAP

# ChromaDB
CHROMA_TELEMETRY=false
```hromaDB
CHROMA_TELEMETRY=false
```

**Generar claves aleatorias seguras:**

```bash
# JWT Secret (32 caracteres hex)
openssl rand -hex 32

# Webhook Secret Token
openssl rand -base64 32

# Bootstrap Secret Key
openssl rand -base64 24
```

**Guarda y cierra:** Ctrl+O, Enter, Ctrl+X

---

## Paso 9: Configurar Google OAuth

### En Google Cloud Console

1. **Ir a:** https://console.cloud.google.com
2. **Seleccionar proyecto** o crear uno nuevo
4. **Crear OAuth 2.0 Client ID:**
   - Application type: **Web application**
   - Name: `Lab406 Iris Platform - Production`
   - Authorized redirect URIs:
     ```
     https://iris.lab406.com/api/v1/auth/callback/google
     ```
   - Click "Create".com/api/v1/auth/callback/google
     ```
   - Click "Create"

5. **Copiar credenciales:**
   - Client ID → Pegar en `.env` como `GOOGLE_CLIENT_ID`
6. **OAuth Consent Screen:**
   - User Type: External (o Internal si tienes Google Workspace)
   - App name: `Lab406 Iris Platform`
   - Support email: admin@lab406.com (o tu email)
   - Developer contact: admin@lab406.com
   - Scopes: `openid`, `email`, `profile` (ya están configurados en el código)
   - Test users: Añade el email que usarás para el primer login (ej: admin@lab406.com)
   - Scopes: `openid`, `email`, `profile`
   - Test users: Añade el email que usarás para login

---

## Paso 10: Configurar DNS (lab406.com → Cloudflare)

### Opción A: Transferir lab406.com a Cloudflare (Recomendado)

**Ventajas:**
- ✅ Protección DDoS de Cloudflare
- ✅ CDN global gratuito
- ✅ SSL/TLS flexible
- ✅ Analytics y firewall
- ✅ Mejor integración con Origin Certificate

**Proceso:**

1. **Añadir dominio a Cloudflare:**
   - Ve a https://dash.cloudflare.com
   - Click "Add a Site"
   - Ingresa: `lab406.com`
   - Plan: Free (suficiente para empezar)
   - Click "Add Site"

2. **Cloudflare te dará 2 nameservers** (ejemplo):
   ```
   dale.ns.cloudflare.com
   roxy.ns.cloudflare.com
   ```

3. **Cambiar nameservers en Hostinger:**
   - Ve a Hostinger Panel → Domains
   - Selecciona `lab406.com`
   - Click "Manage"
   - Busca "Nameservers" o "DNS Settings"
   - Cambia a "Custom Nameservers"
   - Reemplaza los nameservers de Hostinger por los de Cloudflare
   - Ejemplo:
     ```
     Nameserver 1: dale.ns.cloudflare.com
     Nameserver 2: roxy.ns.cloudflare.com
     ```
   - Guardar cambios

4. **Configurar registros DNS en Cloudflare:**
   - Ve a Cloudflare Dashboard → DNS → Records
   - Añade estos registros:

   **Registro A para dominio principal:**
   - Type: `A`
   - Name: `@`
   - IPv4 address: `31.97.138.88`
   - Proxy status: **Proxied** ☁️ (nube naranja)
   - TTL: Auto

   **Registro A para subdominio de la plataforma:**
   - Type: `A`
   - Name: `iris`
   - IPv4 address: `31.97.138.88`
   - Proxy status: **Proxied** ☁️
   - TTL: Auto

   **Registro CNAME para www (opcional):**
   - Type: `CNAME`
   - Name: `www`
   - Target: `lab406.com`
   - Proxy status: **Proxied** ☁️
   - TTL: Auto

5. **Verificar propagación DNS** (puede tardar 5 min - 24 horas):

```bash
# Desde VPS o tu máquina local
dig iris.lab406.com +short
# Deberías ver la IP de Cloudflare (NO tu IP directa - eso es correcto)

dig @1.1.1.1 iris.lab406.com
# Cloudflare resuelve a su red, luego proxy a tu IP

# Ping para verificar (puede no responder si tienes firewall)
ping iris.lab406.com
```

### Opción B: Mantener DNS en Hostinger (NO Recomendado)

Si decides NO transferir a Cloudflare:

1. **En Hostinger Panel → DNS Zone Editor:**
   - Añade registro A:
     ```
     Type: A
     Host: iris
     Points to: 31.97.138.88
     TTL: 14400
     ```

2. **Configurar SSL:**
   - Deberás usar Let's Encrypt en lugar de Cloudflare Origin Certificate
   - Sigue "Opción B: Let's Encrypt" en Paso 5

⚠️ **Limitaciones sin Cloudflare:**
- Sin protección DDoS
- Sin CDN (mayor latencia para usuarios lejanos)
- Sin Web Application Firewall
- SSL menos flexible

### Verificación Final DNS

```bash
# Verificar que iris.lab406.com resuelve correctamente
nslookup iris.lab406.com

# Si usas Cloudflare, deberías ver IPs de Cloudflare
# Si usas Hostinger DNS directo, deberías ver 31.97.138.88
```

---

## Paso 11: Iniciar Aplicación con Docker Compose

```bash
cd ~/telegram_saas_platform

# Verificar que docker-compose.yml existe
ls -lh docker-compose.yml

# Construir imágenes (primera vez o después de cambios)
docker compose build --no-cache

# Iniciar servicios en background
docker compose up -d

# Ver logs en tiempo real
docker compose logs -f

# Presiona Ctrl+C para salir de logs (servicios siguen corriendo)
```

**Verificar servicios corriendo:**

```bash
# Ver contenedores activos
docker compose ps

# Deberías ver 3 servicios:
# - app (FastAPI)
# - db (PostgreSQL)
# - redis (Redis)

# Verificar logs de cada servicio
docker compose logs app
docker compose logs db
docker compose logs redis
```

---

## Paso 12: Ejecutar Migraciones de Base de Datos

```bash
# Ejecutar migraciones dentro del contenedor
docker compose exec app alembic upgrade head

# Verificar estado de migraciones
docker compose exec app alembic current

# Deberías ver:
# 6d55e11ec7f3 (head)
```

**Verificar tablas creadas:**

```bash
# Conectar a PostgreSQL
docker compose exec db psql -U postgres -d telegram_saas

# Dentro de psql, listar tablas
\dt

# Deberías ver 15+ tablas:
# businesses, employees, appointments, services, etc.

# Salir de psql
\q
```

---
```bash
# Desde el VPS
curl http://localhost:8000/health

# Deberías ver JSON:
# {
#   "status": "healthy",
#   "mode": "webhook",
#   "database": "connected",
#   "redis": "connected"
# }

# Desde Internet (tu dominio)
curl https://iris.lab406.com/health

# Desde Internet (tu dominio)
curl https://lab406.com/health

# Si no responde, verificar Nginx
sudo nginx -t
sudo systemctl status nginx
```

**Troubleshooting si falla:**

```bash
# Ver logs de app
docker compose logs app | tail -50

# Ver logs de Nginx
sudo tail -50 /var/log/nginx/telegram-saas-error.log

# Verificar que FastAPI escucha en puerto 8000
docker compose exec app netstat -tlnp | grep 8000
```

---
```bash
# Verificar que ALLOW_BOOTSTRAP=true en .env
grep ALLOW_BOOTSTRAP .env

# Crear primer platform admin
curl -X POST https://iris.lab406.com/api/v1/auth/bootstrap/platform-admin \
  -H "X-Bootstrap-Key: TU_BOOTSTRAP_SECRET_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "admin_email": "admin@lab406.com",
    "admin_name": "Admin Lab406",
    "business_name": "Lab406 Iris Platform",
    "business_type": "SERVICE"
  }'"admin_name": "Admin Lab406",
    "business_name": "Lab406 Platform",
    "business_type": "SERVICE"
  }'

# Deberías ver respuesta JSON con:
# {
#   "message": "Platform admin created successfully",
#   "admin": { ... },
#   "business": { ... }
# }
```

**Si falla con error 500:**

```bash
# Ver logs detallados
docker compose logs app | grep -i bootstrap

# Verificar que las migraciones se ejecutaron correctamente
docker compose exec app alembic current
```

---

## Paso 15: Deshabilitar Bootstrap

**⚠️ CRÍTICO:** Después de crear el primer admin, DESHABILITA bootstrap:

```bash
# Editar .env
nano .env

# Cambiar esta línea
ALLOW_BOOTSTRAP=false

# Guardar: Ctrl+O, Enter, Ctrl+X

# Reiniciar app para aplicar cambios
docker compose restart app
# Verificar que bootstrap está deshabilitado
curl -X POST https://iris.lab406.com/api/v1/auth/bootstrap/platform-admin \
  -H "X-Bootstrap-Key: cualquier_cosa" \
  -H "Content-Type: application/json" \
  -d '{"admin_email": "test@test.com", "admin_name": "Test", "business_name": "Test", "business_type": "OTHER"}'

# Deberías ver error 503:
# {"detail": "Bootstrap is disabled"}
# {"detail": "Bootstrap is disabled"}
```

---

## Paso 16: Probar Google OAuth Login
```bash
# Desde navegador, visita:
https://iris.lab406.com/api/v1/auth/login/google

# Deberías ser redirigido a Google OAuth
# Autoriza con el email que usaste en bootstrap (admin@lab406.com)
# Serás redirigido de vuelta con un access_token JWT

# Probar token
curl -X GET https://iris.lab406.com/api/v1/auth/me \
  -H "Authorization: Bearer TU_ACCESS_TOKEN"e \
  -H "Authorization: Bearer TU_ACCESS_TOKEN"

# Deberías ver tu perfil:
# {
#   "id": 1,
#   "email": "admin@lab406.com",
#   "name": "Admin Lab406",
#   "role": "PLATFORM_ADMIN"
# }
```

---

## Paso 17: Configurar Auto-restart de Docker

Para que los contenedores se reinicien automáticamente si el VPS se reinicia:

```bash
# Editar docker-compose.yml
nano docker-compose.yml

# Añadir restart: always a cada servicio
```

```yaml
services:
  app:
    restart: always
    # ... resto de configuración
  
  db:
    restart: always
    # ... resto de configuración
  
  redis:
    restart: always
    # ... resto de configuración
```

```bash
# Aplicar cambios
docker compose down
docker compose up -d

# Verificar que tienen restart policy
docker compose ps
```

---

## Paso 18: Configurar Logs Persistentes

```bash
# Crear directorio para logs
mkdir -p ~/telegram_saas_platform/logs

# Ver logs en tiempo real
docker compose logs -f --tail=100

# Guardar logs en archivo
docker compose logs --no-color > logs/deploy_$(date +%Y%m%d_%H%M%S).log

# Configurar rotación de logs (opcional)
sudo nano /etc/logrotate.d/docker-compose
```

```
/home/usuario/telegram_saas_platform/logs/*.log {
    daily
    rotate 14
    compress
    missingok
    notifempty
}
```

---

## Paso 19: Verificación Final

### Checklist Completo

- [ ] Docker instalado y corriendo
- [ ] Nginx configurado con SSL (Cloudflare Origin Certificate)
- [ ] Código del proyecto clonado/subido
- [ ] Variables `.env` configuradas (OAuth, JWT, Database, Bootstrap)
- [ ] Google OAuth configurado en Google Console
- [ ] Cloudflare DNS apuntando a VPS con Proxy habilitado
- [ ] `docker compose up -d` ejecutado exitosamente
- [ ] Migraciones ejecutadas (`alembic upgrade head`)
- [ ] Health check respondiendo en `/health`
- [ ] Platform admin creado vía bootstrap
- [ ] Bootstrap deshabilitado (`ALLOW_BOOTSTRAP=false`)
- [ ] Login OAuth funcionando en `/api/v1/auth/login/google`
- [ ] Restart policy configurado en Docker Compose

### Tests de Validación
```bash
# 1. Health check
curl https://iris.lab406.com/health

# 2. OAuth login (navegador)
# https://iris.lab406.com/api/v1/auth/login/google

# 3. API docs
# https://iris.lab406.com/docs
# https://lab406.com/docs

# 4. Ver logs
docker compose logs app | tail -100

# 5. Ver uso de recursos
docker stats --no-stream

# 6. Verificar conectividad DB
docker compose exec db psql -U postgres -d telegram_saas -c "SELECT COUNT(*) FROM businesses;"
```

---

## Comandos Útiles para Mantenimiento

```bash
# Ver logs en vivo
docker compose logs -f app

# Reiniciar servicios
docker compose restart app
docker compose restart db
docker compose restart redis

# Detener todo
docker compose down

# Iniciar todo
docker compose up -d

# Ver uso de recursos
docker stats

# Ver logs de Nginx
sudo tail -f /var/log/nginx/telegram-saas-error.log
sudo tail -f /var/log/nginx/telegram-saas-access.log

# Backup de base de datos
docker compose exec db pg_dump -U postgres telegram_saas > backup_$(date +%Y%m%d).sql

# Actualizar código
cd ~/telegram_saas_platform
git pull origin main
docker compose build --no-cache
docker compose up -d

# Ejecutar migraciones nuevas
docker compose exec app alembic upgrade head
```

---

## Troubleshooting Común

### Error: "Cannot connect to Docker daemon"

```bash
# Verificar que Docker esté corriendo
sudo systemctl status docker

# Si no está corriendo
sudo systemctl start docker

# Verificar permisos de grupo
groups
# Si no ves 'docker', ejecutar:
sudo usermod -aG docker $USER
newgrp docker
```

### Error: "Port 8000 already in use"

```bash
# Ver qué proceso usa puerto 8000
sudo lsof -i :8000
sudo netstat -tlnp | grep 8000

# Matar proceso si es necesario
sudo kill -9 <PID>

# O cambiar puerto en docker-compose.yml
```

### Error: "502 Bad Gateway" en Nginx

```bash
# Verificar que FastAPI esté escuchando
docker compose exec app netstat -tlnp | grep 8000

# Verificar logs de app
docker compose logs app | tail -50

# Reiniciar app
docker compose restart app

# Verificar configuración de Nginx
sudo nginx -t
sudo systemctl reload nginx
```

### Error: OAuth no funciona

```bash
# Verificar variables de entorno
docker compose exec app env | grep GOOGLE

# Verificar redirect URI en Google Console
# Debe ser exactamente: https://lab406.com/api/v1/auth/callback/google

# Verificar logs
docker compose logs app | grep -i oauth
```

### Error: Migraciones fallan

```bash
# Ver error específico
docker compose exec app alembic upgrade head

# Si falla, verificar estado
docker compose exec app alembic current

# Resetear DB si es necesario (SOLO EN DESARROLLO)
docker compose exec db psql -U postgres -d telegram_saas -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
docker compose exec app alembic upgrade head
```

---

## Monitoreo y Seguridad

### Configurar Firewall Adicional (Fail2Ban)

```bash
# Instalar Fail2Ban para proteger SSH
sudo apt install -y fail2ban

# Configurar
sudo cp /etc/fail2ban/jail.conf /etc/fail2ban/jail.local
sudo nano /etc/fail2ban/jail.local

# Buscar [sshd] y asegurar:
[sshd]
enabled = true
port = 22
maxretry = 3
bantime = 3600

# Iniciar
sudo systemctl start fail2ban
sudo systemctl enable fail2ban
```

### Monitoreo de Recursos

```bash
# Instalar htop
sudo apt install -y htop

# Ver uso de CPU/RAM/Disco
htop

# Uso de disco
df -h

# Uso de Docker
docker system df
```

### Backups Automáticos

```bash
# Crear script de backup
nano ~/backup.sh
```

```bash
#!/bin/bash
BACKUP_DIR=~/backups
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p $BACKUP_DIR

# Backup de base de datos
docker compose exec -T db pg_dump -U postgres telegram_saas > $BACKUP_DIR/db_$DATE.sql

# Backup de .env
cp ~/telegram_saas_platform/.env $BACKUP_DIR/env_$DATE.txt

# Eliminar backups de más de 7 días
find $BACKUP_DIR -type f -mtime +7 -delete

echo "Backup completado: $DATE"
```

```bash
# Hacer ejecutable
chmod +x ~/backup.sh

# Probar
~/backup.sh

# Configurar cron para backup diario a las 3am
crontab -e

# Añadir línea:
0 3 * * * /home/usuario/backup.sh >> /home/usuario/backup.log 2>&1
```

---

## Referencias

- **Guía de actualización a Fase 5:** `docs/deployment/UPGRADE_TO_FASE5.md`
- **Guía de producción:** `docs/deployment/PRODUCTION_DEPLOYMENT.md`
- **API Reference:** `docs/deployment/API_REFERENCE.md`
- **Arquitectura:** `docs/architecture/ARCHITECTURE.md`

---

## Soporte

Si encuentras errores, revisa:

1. Logs de Docker: `docker compose logs app`
2. Logs de Nginx: `sudo tail -f /var/log/nginx/telegram-saas-error.log`
3. Estado de servicios: `docker compose ps`
4. Health check: `curl https://lab406.com/health`
