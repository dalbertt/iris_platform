#!/bin/bash

# ============================================
# Script de Aplicación de Seguridad Completa
# Telegram SaaS Platform
# Tiempo estimado: 15-20 minutos
# ============================================

echo "============================================"
echo "🔒 Aplicación de Seguridad VPS"
echo "============================================"
echo ""

# Colores
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Función para pausar y confirmar
confirm() {
    read -p "¿Continuar? (s/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[SsYy]$ ]]; then
        echo "Operación cancelada"
        exit 1
    fi
}

echo -e "${BLUE}Este script aplicará las siguientes mejoras:${NC}"
echo "1. ✅ Cerrar puerto 8000 (FastAPI solo localhost)"
echo "2. ✅ Restringir SSH a tu IP"
echo "3. ✅ Actualizar Nginx con Cloudflare IP whitelist"
echo "4. ✅ Agregar security headers y rate limiting"
echo ""
echo "⚠️  Se harán backups automáticos de todo"
echo ""
confirm

# ============================================
# PASO 1: Obtener tu IP pública
# ============================================
echo ""
echo -e "${YELLOW}1. Obteniendo tu IP pública...${NC}"
MY_IP=$(curl -s ifconfig.me)
echo "   Tu IP pública es: $MY_IP"
echo ""
read -p "¿Es correcta esta IP? (s/n): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[SsYy]$ ]]; then
    read -p "Ingresa tu IP pública manualmente: " MY_IP
fi

# ============================================
# PASO 2: Backup de configuraciones
# ============================================
echo ""
echo -e "${YELLOW}2. Haciendo backups...${NC}"

# Backup Nginx
sudo cp /etc/nginx/sites-available/iris.lab406.com /etc/nginx/sites-available/iris.lab406.com.backup-$(date +%Y%m%d-%H%M%S)
echo "   ✅ Backup Nginx creado"

# Backup UFW (exportar reglas)
sudo ufw status numbered > ~/ufw-backup-$(date +%Y%m%d-%H%M%S).txt
echo "   ✅ Backup UFW creado en ~/ufw-backup-*.txt"

# ============================================
# PASO 3: Cerrar puerto 8000 públicamente
# ============================================
echo ""
echo -e "${YELLOW}3. Cerrando puerto 8000 (FastAPI solo localhost)...${NC}"
echo "   Esto previene bypass de Nginx"

# Buscar y eliminar reglas del puerto 8000
sudo ufw status numbered | grep "8000" | while read line; do
    RULE_NUM=$(echo $line | grep -o '^\[[0-9]*\]' | tr -d '[]')
    if [ ! -z "$RULE_NUM" ]; then
        echo "   Eliminando regla $RULE_NUM del puerto 8000"
        sudo ufw delete $RULE_NUM
    fi
done

sudo ufw reload
echo "   ✅ Puerto 8000 cerrado públicamente"

# ============================================
# PASO 4: Restringir SSH a tu IP
# ============================================
echo ""
echo -e "${YELLOW}4. Restringiendo SSH solo a tu IP ($MY_IP)...${NC}"
echo "   ⚠️  Si pierdes acceso SSH, usa la consola de Hostinger"
echo ""
confirm

# Agregar regla específica para tu IP
sudo ufw allow from $MY_IP to any port 22 proto tcp comment "SSH - Mi IP"
echo "   ✅ Regla SSH para tu IP agregada"

# Eliminar regla general de SSH (si existe)
GENERAL_SSH_RULE=$(sudo ufw status numbered | grep "22/tcp" | grep "Anywhere" | head -1 | grep -o '^\[[0-9]*\]' | tr -d '[]')
if [ ! -z "$GENERAL_SSH_RULE" ]; then
    echo "   Eliminando regla general de SSH..."
    sudo ufw delete $GENERAL_SSH_RULE
    echo "   ✅ Regla general eliminada"
else
    echo "   ℹ️  No hay regla general de SSH para eliminar"
fi

sudo ufw reload
echo "   ✅ SSH restringido a tu IP"

# ============================================
# PASO 5: Actualizar configuración de Nginx
# ============================================
echo ""
echo -e "${YELLOW}5. Actualizando Nginx con Cloudflare whitelist y headers...${NC}"

# Crear nueva configuración
cat > /tmp/iris.lab406.com.new <<'EOF'
# Redirigir HTTP a HTTPS
server {
    listen 80;
    server_name iris.lab406.com;
    
    # 🔒 SOLO PERMITIR IPs DE CLOUDFLARE
    # Lista completa: https://www.cloudflare.com/ips/
    # IPv4
    allow 173.245.48.0/20;
    allow 103.21.244.0/22;
    allow 103.22.200.0/22;
    allow 103.31.4.0/22;
    allow 141.101.64.0/18;
    allow 108.162.192.0/18;
    allow 190.93.240.0/20;
    allow 188.114.96.0/20;
    allow 197.234.240.0/22;
    allow 198.41.128.0/17;
    allow 162.158.0.0/15;
    allow 104.16.0.0/13;
    allow 104.24.0.0/14;
    allow 172.64.0.0/13;
    allow 131.0.72.0/22;
    
    deny all;  # Bloquear todo lo demás
    
    return 301 https://$server_name$request_uri;
}

# Servidor HTTPS principal
server {
    listen 443 ssl http2;
    server_name iris.lab406.com;

    # 🔒 SOLO PERMITIR IPs DE CLOUDFLARE
    allow 173.245.48.0/20;
    allow 103.21.244.0/22;
    allow 103.22.200.0/22;
    allow 103.31.4.0/22;
    allow 141.101.64.0/18;
    allow 108.162.192.0/18;
    allow 190.93.240.0/20;
    allow 188.114.96.0/20;
    allow 197.234.240.0/22;
    allow 198.41.128.0/17;
    allow 162.158.0.0/15;
    allow 104.16.0.0/13;
    allow 104.24.0.0/14;
    allow 172.64.0.0/13;
    allow 131.0.72.0/22;
    
    deny all;  # Bloquear todo lo demás

    # 🌐 CLOUDFLARE: Confiar en CF-Connecting-IP para obtener IP real del cliente
    set_real_ip_from 173.245.48.0/20;
    set_real_ip_from 103.21.244.0/22;
    set_real_ip_from 103.22.200.0/22;
    set_real_ip_from 103.31.4.0/22;
    set_real_ip_from 141.101.64.0/18;
    set_real_ip_from 108.162.192.0/18;
    set_real_ip_from 190.93.240.0/20;
    set_real_ip_from 188.114.96.0/20;
    set_real_ip_from 197.234.240.0/22;
    set_real_ip_from 198.41.128.0/17;
    set_real_ip_from 162.158.0.0/15;
    set_real_ip_from 104.16.0.0/13;
    set_real_ip_from 104.24.0.0/14;
    set_real_ip_from 172.64.0.0/13;
    set_real_ip_from 131.0.72.0/22;
    
    real_ip_header CF-Connecting-IP;

    # Cloudflare Origin Certificate
    ssl_certificate /etc/ssl/cloudflare/cert.pem;
    ssl_certificate_key /etc/ssl/cloudflare/key.pem;

    # SSL config mejorado
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384';
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;

    # 🛡️ SECURITY HEADERS - Protección contra ataques comunes
    add_header X-Frame-Options "DENY" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "geolocation=(), microphone=(), camera=()" always;
    
    # Content Security Policy - Controla qué recursos pueden cargarse
    add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://unpkg.com https://telegram.org https://accounts.google.com https://www.gstatic.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com https://accounts.google.com; img-src 'self' data: https:; font-src 'self' data: https://fonts.gstatic.com https://cdnjs.cloudflare.com; connect-src 'self' https://api.telegram.org https://accounts.google.com; frame-src https://accounts.google.com;" always;
    
    # Ocultar versión de Nginx (dificulta fingerprinting)
    server_tokens off;

    # Logs
    access_log /var/log/nginx/iris-lab406-access.log;
    error_log /var/log/nginx/iris-lab406-error.log;

    client_max_body_size 50M;

    # Rate limiting global (protección contra abuso)
    # 10 requests por segundo por IP, con burst de 20
    limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;
    limit_req_status 429;

    # Bloqueo para /docs (mantener del original)
    location ~ ^/(docs|redoc|openapi.json) {
        return 404;
    }

    # Proxy a FastAPI
    location / {
        # Aplicar rate limiting con burst (permite picos de tráfico)
        limit_req zone=api_limit burst=20 nodelay;
        
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # 🌐 Pasar header de Cloudflare con IP real
        proxy_set_header CF-Connecting-IP $http_cf_connecting_ip;

        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        
        # Buffer settings para mejor rendimiento
        proxy_buffering on;
        proxy_buffer_size 4k;
        proxy_buffers 24 4k;
        proxy_busy_buffers_size 8k;
    }

    # OAuth callback (CRÍTICO - sin rate limiting agresivo)
    location /api/v1/auth/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header CF-Connecting-IP $http_cf_connecting_ip;
        proxy_redirect off;
    }

    # Health checks (sin rate limiting ni logs)
    location /health {
        proxy_pass http://localhost:8000/health;
        access_log off;
    }
    
    location /api/v1/health {
        proxy_pass http://localhost:8000/api/v1/health;
        access_log off;
    }
}
EOF

# Copiar nueva configuración
sudo cp /tmp/iris.lab406.com.new /etc/nginx/sites-available/iris.lab406.com

# Probar configuración de Nginx
echo "   Probando configuración de Nginx..."
sudo nginx -t

if [ $? -eq 0 ]; then
    echo "   ✅ Configuración de Nginx válida"
    echo ""
    echo "   Aplicando cambios..."
    sudo systemctl reload nginx
    echo "   ✅ Nginx recargado con éxito"
else
    echo "   ❌ Error en configuración de Nginx"
    echo "   Restaurando backup..."
    sudo cp /etc/nginx/sites-available/iris.lab406.com.backup-* /etc/nginx/sites-available/iris.lab406.com
    exit 1
fi

# ============================================
# PASO 6: Verificación Final
# ============================================
echo ""
echo -e "${YELLOW}6. Verificación final...${NC}"

# Verificar Nginx
if systemctl is-active --quiet nginx; then
    echo "   ✅ Nginx corriendo"
else
    echo "   ❌ Nginx NO está corriendo"
fi

# Verificar sitio
HTTP_CODE=$(curl -o /dev/null -s -w "%{http_code}" https://iris.lab406.com/health)
if [ "$HTTP_CODE" == "200" ]; then
    echo "   ✅ Sitio responde correctamente (HTTP $HTTP_CODE)"
else
    echo "   ⚠️  Sitio responde con HTTP $HTTP_CODE"
fi

# Verificar headers
echo ""
echo "   Verificando security headers..."
HEADERS=$(curl -sI https://iris.lab406.com/health)
if echo "$HEADERS" | grep -q "X-Frame-Options"; then
    echo "   ✅ X-Frame-Options presente"
fi
if echo "$HEADERS" | grep -q "X-Content-Type-Options"; then
    echo "   ✅ X-Content-Type-Options presente"
fi
if echo "$HEADERS" | grep -q "Content-Security-Policy"; then
    echo "   ✅ Content-Security-Policy presente"
fi

# Mostrar reglas UFW finales
echo ""
echo "   Estado final del firewall:"
sudo ufw status numbered

# ============================================
# RESUMEN
# ============================================
echo ""
echo "============================================"
echo -e "${GREEN}✅ Seguridad Aplicada Exitosamente${NC}"
echo "============================================"
echo ""
echo "Cambios realizados:"
echo "  ✅ Puerto 8000 cerrado (solo localhost)"
echo "  ✅ SSH restringido a tu IP: $MY_IP"
echo "  ✅ Cloudflare IP whitelist activado"
echo "  ✅ Security headers configurados"
echo "  ✅ Rate limiting activo (10 req/s)"
echo ""
echo "Backups guardados en:"
echo "  - /etc/nginx/sites-available/iris.lab406.com.backup-*"
echo "  - ~/ufw-backup-*.txt"
echo ""
echo "⚠️  IMPORTANTE:"
echo "  - Solo puedes acceder por SSH desde: $MY_IP"
echo "  - Si tu IP cambia, usa la consola de Hostinger"
echo "  - Acceso directo a IP del VPS ahora está bloqueado"
echo ""
echo "Siguiente paso recomendado:"
echo "  - Instalar Fail2Ban (ver docs/GUIA_SEGURIDAD_COMPLETA.md)"
echo ""
