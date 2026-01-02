#!/bin/bash

# ============================================
# Script de Verificación de Seguridad VPS
# Telegram SaaS Platform
# ============================================

echo "============================================"
echo "🔒 Verificación de Seguridad VPS"
echo "============================================"
echo ""

# Colores
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Función para imprimir resultado
print_result() {
    if [ $1 -eq 0 ]; then
        echo -e "${GREEN}✅ $2${NC}"
    else
        echo -e "${RED}❌ $2${NC}"
    fi
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

# ============================================
# 1. Verificar Nginx
# ============================================
echo "1. Verificando Nginx..."
if systemctl is-active --quiet nginx; then
    print_result 0 "Nginx está corriendo"
else
    print_result 1 "Nginx NO está corriendo"
fi

# Verificar sintaxis de configuración
sudo nginx -t > /dev/null 2>&1
print_result $? "Configuración de Nginx es válida"

# Verificar headers de seguridad
echo ""
echo "2. Verificando Security Headers..."
HEADERS=$(curl -sI https://iris.lab406.com/health 2>/dev/null)

if echo "$HEADERS" | grep -q "X-Frame-Options"; then
    print_result 0 "X-Frame-Options presente"
else
    print_result 1 "X-Frame-Options FALTA"
fi

if echo "$HEADERS" | grep -q "X-Content-Type-Options"; then
    print_result 0 "X-Content-Type-Options presente"
else
    print_result 1 "X-Content-Type-Options FALTA"
fi

if echo "$HEADERS" | grep -q "Content-Security-Policy"; then
    print_result 0 "Content-Security-Policy presente"
else
    print_result 1 "Content-Security-Policy FALTA"
fi

# ============================================
# 3. Verificar Firewall UFW
# ============================================
echo ""
echo "3. Verificando Firewall UFW..."
if sudo ufw status | grep -q "Status: active"; then
    print_result 0 "UFW está activo"
    
    # Verificar reglas importantes
    if sudo ufw status | grep -q "22/tcp"; then
        print_result 0 "Regla SSH (22/tcp) configurada"
    else
        print_result 1 "Regla SSH NO configurada"
    fi
    
    if sudo ufw status | grep -q "80/tcp"; then
        print_result 0 "Regla HTTP (80/tcp) configurada"
    else
        print_result 1 "Regla HTTP NO configurada"
    fi
    
    if sudo ufw status | grep -q "443/tcp"; then
        print_result 0 "Regla HTTPS (443/tcp) configurada"
    else
        print_result 1 "Regla HTTPS NO configurada"
    fi
else
    print_result 1 "UFW NO está activo"
    print_warning "Considera activar el firewall: sudo ufw enable"
fi

# ============================================
# 4. Verificar Docker
# ============================================
echo ""
echo "4. Verificando Docker Containers..."
if docker-compose ps | grep -q "Up"; then
    print_result 0 "Contenedores Docker corriendo"
    
    # Listar contenedores activos
    echo ""
    docker-compose ps --format "table {{.Service}}\t{{.Status}}"
else
    print_result 1 "NO hay contenedores Docker corriendo"
fi

# ============================================
# 5. Verificar Fail2Ban (si está instalado)
# ============================================
echo ""
echo "5. Verificando Fail2Ban..."
if command -v fail2ban-client &> /dev/null; then
    if systemctl is-active --quiet fail2ban; then
        print_result 0 "Fail2Ban está corriendo"
        
        # Ver estadísticas
        echo ""
        echo "   Jails activas:"
        sudo fail2ban-client status | grep "Jail list" | sed 's/.*://;s/,/\n/g' | sed 's/^/      - /'
        
        # Ver IPs baneadas
        BANNED_COUNT=$(sudo fail2ban-client status | grep -o "Currently banned: [0-9]*" | grep -o "[0-9]*")
        if [ "$BANNED_COUNT" -gt 0 ]; then
            print_warning "Hay $BANNED_COUNT IPs baneadas actualmente"
        else
            echo "   No hay IPs baneadas actualmente"
        fi
    else
        print_result 1 "Fail2Ban instalado pero NO está corriendo"
        print_warning "Iniciar con: sudo systemctl start fail2ban"
    fi
else
    print_warning "Fail2Ban NO está instalado"
    echo "   Instalar con: sudo apt install fail2ban"
fi

# ============================================
# 6. Verificar Rate Limiting
# ============================================
echo ""
echo "6. Verificando Rate Limiting..."
if grep -q "limit_req_zone" /etc/nginx/sites-available/iris.lab406.com 2>/dev/null; then
    print_result 0 "Rate limiting configurado en Nginx"
else
    print_result 1 "Rate limiting NO configurado"
fi

# ============================================
# 7. Verificar Cloudflare IP Whitelist
# ============================================
echo ""
echo "7. Verificando Cloudflare IP Whitelist..."
if grep -q "set_real_ip_from" /etc/nginx/sites-available/iris.lab406.com 2>/dev/null; then
    print_result 0 "Cloudflare IP whitelist configurado"
    
    # Verificar si bloquea acceso directo
    if grep -q "deny all" /etc/nginx/sites-available/iris.lab406.com 2>/dev/null; then
        print_result 0 "Acceso directo bloqueado (solo Cloudflare permitido)"
    else
        print_warning "Acceso directo NO bloqueado - cualquiera puede conectar a la IP del VPS"
    fi
else
    print_warning "Cloudflare IP whitelist NO configurado"
    echo "   Ver: docs/GUIA_SEGURIDAD_COMPLETA.md"
fi

# ============================================
# 8. Verificar Logs Recientes
# ============================================
echo ""
echo "8. Analizando Logs Recientes..."

# Buscar escaneos BCSCOL
BCSCOL_COUNT=$(sudo grep -c "CSCOL\|CSCOE" /var/log/nginx/*-access.log 2>/dev/null || echo "0")
if [ "$BCSCOL_COUNT" -gt 0 ]; then
    print_warning "Detectados $BCSCOL_COUNT escaneos BCSCOL/CSCOE (Cisco VPN)"
    echo "   Esto es normal - bots automatizados"
    echo "   Ver: docs/GUIA_SEGURIDAD_COMPLETA.md para detalles"
fi

# Buscar 404s sospechosos
SUSPICIOUS_404=$(sudo grep " 404 " /var/log/nginx/*-access.log 2>/dev/null | tail -5 | grep -o '"GET [^"]*"' | sed 's/"//g')
if [ -n "$SUSPICIOUS_404" ]; then
    echo ""
    echo "   Últimos 5 errores 404 (rutas no encontradas):"
    echo "$SUSPICIOUS_404" | sed 's/^/      /'
fi

# Buscar rate limiting
RATE_LIMITED=$(sudo grep -c "limiting requests" /var/log/nginx/*-error.log 2>/dev/null || echo "0")
if [ "$RATE_LIMITED" -gt 0 ]; then
    print_warning "Rate limiting activado $RATE_LIMITED veces"
    echo "   Esto es BUENO - significa que está bloqueando abuso"
fi

# ============================================
# 9. Verificar SSH
# ============================================
echo ""
echo "9. Verificando SSH..."
SSH_PORT=$(grep "^Port" /etc/ssh/sshd_config 2>/dev/null | awk '{print $2}')
if [ -z "$SSH_PORT" ]; then
    SSH_PORT="22"
fi
echo "   Puerto SSH: $SSH_PORT"

# Verificar si SSH está restringido por IP
if sudo ufw status numbered | grep "$SSH_PORT/tcp" | grep -qv "Anywhere"; then
    print_result 0 "SSH restringido por IP (más seguro)"
else
    print_warning "SSH NO restringido - cualquier IP puede intentar conectar"
    echo "   Recomendación: restringir SSH a tu IP"
    echo "   Ver: docs/GUIA_SEGURIDAD_COMPLETA.md sección SSH"
fi

# Verificar si PasswordAuthentication está deshabilitado
if grep -q "^PasswordAuthentication no" /etc/ssh/sshd_config 2>/dev/null; then
    print_result 0 "Autenticación por contraseña deshabilitada (solo SSH keys)"
else
    print_warning "Autenticación por contraseña habilitada (menos seguro)"
    echo "   Recomendación: usar solo SSH keys"
fi

# ============================================
# 10. Verificar SSL/TLS
# ============================================
echo ""
echo "10. Verificando SSL/TLS..."
if [ -f "/etc/ssl/cloudflare/cert.pem" ]; then
    print_result 0 "Certificado Cloudflare presente"
    
    # Verificar fecha de expiración
    EXPIRY=$(openssl x509 -enddate -noout -in /etc/ssl/cloudflare/cert.pem 2>/dev/null | cut -d= -f2)
    if [ -n "$EXPIRY" ]; then
        echo "   Expira: $EXPIRY"
    fi
else
    print_result 1 "Certificado Cloudflare NO encontrado"
fi

# ============================================
# RESUMEN
# ============================================
echo ""
echo "============================================"
echo "📊 Resumen"
echo "============================================"
echo ""

# Contar checks pasados/fallados
CHECKS_OK=$(print_result 0 "test" 2>&1 | grep -c "✅" || echo "0")
CHECKS_FAIL=$(print_result 1 "test" 2>&1 | grep -c "❌" || echo "0")

echo "Servicios principales:"
systemctl is-active --quiet nginx && echo "  ✅ Nginx" || echo "  ❌ Nginx"
systemctl is-active --quiet docker && echo "  ✅ Docker" || echo "  ❌ Docker"
command -v fail2ban-client &> /dev/null && systemctl is-active --quiet fail2ban && echo "  ✅ Fail2Ban" || echo "  ⚠️  Fail2Ban (no instalado o inactivo)"

echo ""
echo "Recomendaciones prioritarias:"
echo ""

# Cloudflare whitelist
if ! grep -q "deny all" /etc/nginx/sites-available/iris.lab406.com 2>/dev/null; then
    echo "  🔴 URGENTE: Configurar Cloudflare IP whitelist"
    echo "     Ver: docs/GUIA_SEGURIDAD_COMPLETA.md → Paso 2"
    echo ""
fi

# SSH restriction
if ! sudo ufw status numbered | grep "22/tcp" | grep -qv "Anywhere" 2>/dev/null; then
    echo "  🔴 URGENTE: Restringir SSH solo a tu IP"
    echo "     Ver: docs/GUIA_SEGURIDAD_COMPLETA.md → Paso 1"
    echo ""
fi

# Fail2Ban
if ! command -v fail2ban-client &> /dev/null; then
    echo "  🟠 IMPORTANTE: Instalar Fail2Ban"
    echo "     Ver: docs/GUIA_SEGURIDAD_COMPLETA.md → Paso 3"
    echo ""
fi

echo "============================================"
echo "✅ Verificación completa"
echo "============================================"
echo ""
echo "Para más información, consulta:"
echo "  - docs/GUIA_SEGURIDAD_COMPLETA.md"
echo "  - docs/DESPLIEGUE_SEGURIDAD.md"
echo ""
