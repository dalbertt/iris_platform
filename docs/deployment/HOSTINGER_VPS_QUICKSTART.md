# Guía Rápida: Hostinger VPS → Lab406 Iris Platform

## Configuración del Sistema

- **Proveedor:** Hostinger VPS KVM 1
- **IP:** 31.97.138.88
- **OS:** Ubuntu 22.04 LTS
- **RAM:** 4 GB
- **Disco:** 50 GB SSD
- **Usuario:** root
- **Dominio:** lab406.com (registrado en Hostinger)
- **Subdominio Plataforma:** iris.lab406.com

---

## Paso 1: Conectar al VPS (Primera vez)

```powershell
# Desde tu máquina Windows (PowerShell)
ssh root@31.97.138.88

# Aceptar fingerprint: escribir "yes"
# Ingresar contraseña que te dio Hostinger
```

**⚠️ Recomendación:** Después del primer acceso, configura autenticación por llave SSH (más seguro).

---

## Paso 2: Transferir lab406.com a Cloudflare

### ¿Por qué transferir?
- ✅ Protección DDoS gratuita
- ✅ CDN global (velocidad)
- ✅ SSL/TLS automático
- ✅ Firewall web
- ✅ Analytics

### Proceso (5 minutos)

1. **Añadir dominio a Cloudflare:**
   - https://dash.cloudflare.com → Add a Site
   - Dominio: `lab406.com`
   - Plan: Free

2. **Cloudflare te dará nameservers** (ejemplo):
   ```
   dale.ns.cloudflare.com
   roxy.ns.cloudflare.com
   ```

3. **Cambiar nameservers en Hostinger:**
   - Hostinger Panel → Domains → lab406.com
   - DNS/Nameservers → Custom Nameservers
   - Pegar los nameservers de Cloudflare
   - Guardar

4. **Configurar DNS en Cloudflare:**
   
   | Type | Name | Content | Proxy |
   |------|------|---------|-------|
   | A | iris | 31.97.138.88 | ☁️ Proxied |
   | A | @ | 31.97.138.88 | ☁️ Proxied |
   | CNAME | www | lab406.com | ☁️ Proxied |

5. **Configurar SSL Mode:**
   - Cloudflare → SSL/TLS → Overview
   - Encryption mode: **Full (strict)**

6. **Verificar DNS (espera 5-60 min):**
   ```bash
   nslookup iris.lab406.com
   ```

---

## Paso 3: Generar Certificado SSL (Cloudflare Origin)

1. **Cloudflare Dashboard:**
   - SSL/TLS → Origin Server → Create Certificate
   
2. **Configuración:**
   - Private key type: RSA (2048)
   - Hostnames: `*.lab406.com, lab406.com`
   - Validity: 15 years
   - Click "Create"

3. **Guardar en VPS:**

```bash
# SSH al VPS
ssh root@31.97.138.88

# Crear directorio
mkdir -p /etc/ssl/cloudflare
chmod 755 /etc/ssl/cloudflare

# Crear certificado
nano /etc/ssl/cloudflare/cert.pem
# Pegar contenido de "Origin Certificate"
# Guardar: Ctrl+O, Enter, Ctrl+X

# Crear clave privada
nano /etc/ssl/cloudflare/key.pem
# Pegar contenido de "Private Key"
# Guardar: Ctrl+O, Enter, Ctrl+X

# Proteger archivos
chmod 600 /etc/ssl/cloudflare/key.pem
chmod 644 /etc/ssl/cloudflare/cert.pem
```

---

## Paso 4: Instalar Docker + Git + Nginx

```bash
# Actualizar sistema
apt update && apt upgrade -y

# Instalar herramientas básicas
apt install -y curl wget git nano htop net-tools

# Instalar Docker (método oficial)
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Verificar Docker
docker --version
docker compose version

# Instalar Nginx
apt install -y nginx
systemctl start nginx
systemctl enable nginx
```

---

## Paso 5: Configurar Firewall

```bash
# Configurar ufw
ufw allow 22/tcp      # SSH
ufw allow 80/tcp      # HTTP
ufw allow 443/tcp     # HTTPS

ufw enable
ufw status
```

---

## Paso 6: Configurar Nginx

```bash
# Crear configuración
nano /etc/nginx/sites-available/iris-lab406
```

**Pegar esta configuración:**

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

    # Cloudflare Origin Certificate
    ssl_certificate /etc/ssl/cloudflare/cert.pem;
    ssl_certificate_key /etc/ssl/cloudflare/key.pem;

    # SSL config
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;

    # Logs
    access_log /var/log/nginx/iris-access.log;
    error_log /var/log/nginx/iris-error.log;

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

    # OAuth callback (crítico)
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

```bash
# Habilitar configuración
ln -sf /etc/nginx/sites-available/iris-lab406 /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Verificar sintaxis
nginx -t

# Recargar Nginx
systemctl reload nginx
```

---

## Paso 7: Subir Código del Proyecto

### Opción A: Git Clone (si repo es público o tienes SSH)

```bash
cd /root
git clone git@github.com:dalbertt/telegram_saas_platform.git
cd telegram_saas_platform
```

### Opción B: SCP desde tu máquina

```powershell
# Desde Windows (PowerShell)
cd C:\Users\yo\Desktop\WORK\Personal\code\telegram_saas_platform

# Comprimir proyecto
tar -czf telegram_saas_platform.tar.gz `
  --exclude='.git' `
  --exclude='__pycache__' `
  --exclude='chroma_db' `
  --exclude='.env' `
  .

# Subir a VPS
scp telegram_saas_platform.tar.gz root@31.97.138.88:/root/

# En VPS, descomprimir
ssh root@31.97.138.88
cd /root
tar -xzf telegram_saas_platform.tar.gz
cd telegram_saas_platform
```

---

## Paso 8: Configurar Google OAuth

1. **Google Cloud Console:** https://console.cloud.google.com
2. **APIs & Services → Credentials**
3. **Create Credentials → OAuth 2.0 Client ID**

**Configuración:**
- Application type: Web application
- Name: `Lab406 Iris Platform`
- Authorized redirect URIs:
  ```
  https://iris.lab406.com/api/v1/auth/callback/google
  ```

4. **Copiar Client ID y Secret** (los necesitarás en .env)

5. **OAuth Consent Screen:**
   - App name: `Lab406 Iris Platform`
   - Support email: admin@lab406.com
   - Scopes: openid, email, profile
   - Test users: admin@lab406.com

---

## Paso 9: Configurar .env

```bash
cd /root/telegram_saas_platform

# Crear .env desde ejemplo
cp .env.example .env

# Editar
nano .env
```

**Configuración mínima:**

```bash
# OpenAI
OPENAI_API_KEY=sk-proj-TU_API_KEY_AQUI

# Database
DATABASE_URL=postgresql://postgres:PASSWORD_SEGURO@db:5432/telegram_saas
POSTGRES_DB=telegram_saas
POSTGRES_USER=postgres
POSTGRES_PASSWORD=PASSWORD_SEGURO_AQUI

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0

# Webhooks
USE_WEBHOOKS=true
WEBHOOK_BASE_URL=https://iris.lab406.com
WEBHOOK_SECRET_TOKEN=$(openssl rand -base64 32)

# Google OAuth
GOOGLE_CLIENT_ID=TU_CLIENT_ID_DE_GOOGLE
GOOGLE_CLIENT_SECRET=TU_CLIENT_SECRET_DE_GOOGLE
GOOGLE_REDIRECT_URI=https://iris.lab406.com/api/v1/auth/callback/google

# JWT
JWT_SECRET_KEY=$(openssl rand -hex 32)

# Bootstrap (solo primera vez)
ALLOW_BOOTSTRAP=true
BOOTSTRAP_SECRET_KEY=$(openssl rand -base64 24)

# ChromaDB
CHROMA_TELEMETRY=false
```

**Generar claves aleatorias:**

```bash
# JWT Secret
openssl rand -hex 32

# Webhook Token
openssl rand -base64 32

# Bootstrap Key
openssl rand -base64 24
```

---

## Paso 10: Iniciar Aplicación

```bash
cd /root/telegram_saas_platform

# Build y start
docker compose build --no-cache
docker compose up -d

# Ver logs
docker compose logs -f

# Ctrl+C para salir (servicios siguen corriendo)

# Verificar servicios
docker compose ps
# Deberías ver: app, db, redis
```

---

## Paso 11: Ejecutar Migraciones

```bash
# Ejecutar migraciones
docker compose exec app alembic upgrade head

# Verificar
docker compose exec app alembic current
# Esperado: 6d55e11ec7f3 (head)

# Ver tablas creadas
docker compose exec db psql -U postgres -d telegram_saas -c "\dt"
```

---

## Paso 12: Bootstrap Admin

```bash
# Verificar ALLOW_BOOTSTRAP=true
grep ALLOW_BOOTSTRAP .env

# Crear primer admin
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

## Paso 13: Deshabilitar Bootstrap

```bash
# Editar .env
nano .env

# Cambiar línea
ALLOW_BOOTSTRAP=false

# Reiniciar app
docker compose restart app
```

---

## Paso 14: Probar OAuth

```bash
# En navegador, visita:
https://iris.lab406.com/api/v1/auth/login/google

# Deberías:
# 1. Ser redirigido a Google
# 2. Autorizar con admin@lab406.com
# 3. Volver a la plataforma con token JWT

# Verificar perfil
curl -X GET https://iris.lab406.com/api/v1/auth/me \
  -H "Authorization: Bearer TU_TOKEN"
```

---

## Checklist Final

- [ ] DNS configurado en Cloudflare (iris.lab406.com → 31.97.138.88)
- [ ] Certificado SSL de Cloudflare instalado en VPS
- [ ] Docker + Nginx instalados
- [ ] Código subido al VPS
- [ ] Google OAuth configurado con redirect URI correcto
- [ ] .env configurado con todas las variables
- [ ] `docker compose up -d` ejecutado
- [ ] Migraciones ejecutadas (`alembic upgrade head`)
- [ ] Platform admin creado
- [ ] Bootstrap deshabilitado
- [ ] OAuth login funcionando
- [ ] Health check OK: `https://iris.lab406.com/health`

---

## Comandos Útiles

```bash
# Ver logs
docker compose logs -f app

# Reiniciar servicios
docker compose restart app

# Ver estado
docker compose ps

# Conectar a PostgreSQL
docker compose exec db psql -U postgres -d telegram_saas

# Backup DB
docker compose exec db pg_dump -U postgres telegram_saas > backup_$(date +%Y%m%d).sql

# Ver logs de Nginx
tail -f /var/log/nginx/iris-error.log
```

---

## Troubleshooting

### Error: "502 Bad Gateway"

```bash
# Verificar que FastAPI esté escuchando
docker compose exec app netstat -tlnp | grep 8000

# Ver logs
docker compose logs app

# Reiniciar app
docker compose restart app
```

### Error: OAuth no funciona

```bash
# Verificar variables
docker compose exec app env | grep GOOGLE

# Verificar redirect URI en Google Console
# Debe ser EXACTAMENTE: https://iris.lab406.com/api/v1/auth/callback/google
```

### Error: DNS no resuelve

```bash
# Verificar propagación
nslookup iris.lab406.com

# Verificar nameservers en Cloudflare
# Debe estar en modo "Proxied" (nube naranja)
```

---

## Próximos Pasos

1. **Crear empleados y servicios** via API
2. **Configurar bots de Telegram** con tokens
3. **Probar sistema de citas** conversacional
4. **Configurar backups automáticos**
5. **Monitorear logs y recursos**

---

## Soporte

- **Guía completa:** `docs/deployment/VPS_SETUP_FROM_SCRATCH.md`
- **Guía de actualización:** `docs/deployment/UPGRADE_TO_FASE5.md`
- **API Reference:** `docs/deployment/API_REFERENCE.md`
