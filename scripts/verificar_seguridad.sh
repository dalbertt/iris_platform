#!/bin/bash

# Script de verificación post-despliegue de seguridad
# Ejecutar desde el VPS después de aplicar cambios

echo "🔍 Verificación de Seguridad - Telegram SaaS Platform"
echo "======================================================"
echo ""

# Colores para output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Función para verificar
check() {
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ PASS${NC}"
    else
        echo -e "${RED}❌ FAIL${NC}"
    fi
}

# 1. Verificar que Nginx está corriendo
echo -n "1. Nginx activo: "
systemctl is-active --quiet nginx
check

# 2. Verificar que FastAPI está corriendo
echo -n "2. FastAPI container activo: "
docker-compose ps | grep -q "app.*Up"
check

# 3. Verificar configuración de Nginx
echo -n "3. Sintaxis de Nginx correcta: "
nginx -t 2>&1 | grep -q "test is successful"
check

# 4. Verificar que el sitio responde
echo -n "4. Sitio responde (health check): "
curl -s https://iris.lab406.com/health | grep -q "healthy"
check

# 5. Verificar headers de seguridad
echo ""
echo "5. Headers de seguridad presentes:"

HEADERS=$(curl -s -I https://iris.lab406.com/health)

echo -n "   X-Frame-Options: "
echo "$HEADERS" | grep -q "X-Frame-Options"
check

echo -n "   X-Content-Type-Options: "
echo "$HEADERS" | grep -q "X-Content-Type-Options"
check

echo -n "   X-XSS-Protection: "
echo "$HEADERS" | grep -q "X-XSS-Protection"
check

echo -n "   Content-Security-Policy: "
echo "$HEADERS" | grep -q "Content-Security-Policy"
check

# 6. Verificar rate limiting (solo mostrar configuración)
echo ""
echo "6. Rate limiting configurado:"
if grep -q "limit_req_zone" /etc/nginx/sites-available/iris.lab406.com; then
    echo -e "   ${GREEN}✅ Configurado en Nginx${NC}"
    grep "limit_req_zone" /etc/nginx/sites-available/iris.lab406.com | head -1
else
    echo -e "   ${YELLOW}⚠️  No encontrado (puede ser opcional)${NC}"
fi

# 7. Ver últimos errores de Nginx
echo ""
echo "7. Últimos errores de Nginx (últimas 5 líneas):"
if [ -f /var/log/nginx/iris-lab406-error.log ]; then
    tail -5 /var/log/nginx/iris-lab406-error.log
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Log accesible${NC}"
    fi
else
    echo -e "${YELLOW}⚠️  Archivo de log no encontrado${NC}"
fi

# 8. Verificar que Docker Compose está actualizado
echo ""
echo -n "8. Docker containers actualizados: "
cd /root/telegram_saas_platform 2>/dev/null || cd ~/telegram_saas_platform 2>/dev/null
if [ -f docker-compose.yml ]; then
    docker-compose ps | grep -q "Up"
    check
else
    echo -e "${RED}❌ docker-compose.yml no encontrado${NC}"
fi

# Resumen final
echo ""
echo "======================================================"
echo "📊 RESUMEN"
echo "======================================================"

# Contar tests exitosos
TOTAL=0
PASSED=0

# Test 1: Nginx
systemctl is-active --quiet nginx && ((PASSED++))
((TOTAL++))

# Test 2: FastAPI
docker-compose ps 2>/dev/null | grep -q "app.*Up" && ((PASSED++))
((TOTAL++))

# Test 3: Sintaxis Nginx
nginx -t 2>&1 | grep -q "test is successful" && ((PASSED++))
((TOTAL++))

# Test 4: Sitio responde
curl -s https://iris.lab406.com/health | grep -q "healthy" && ((PASSED++))
((TOTAL++))

# Test 5: Headers (4 headers = 4 tests)
HEADERS=$(curl -s -I https://iris.lab406.com/health)
echo "$HEADERS" | grep -q "X-Frame-Options" && ((PASSED++))
((TOTAL++))
echo "$HEADERS" | grep -q "X-Content-Type-Options" && ((PASSED++))
((TOTAL++))
echo "$HEADERS" | grep -q "X-XSS-Protection" && ((PASSED++))
((TOTAL++))
echo "$HEADERS" | grep -q "Content-Security-Policy" && ((PASSED++))
((TOTAL++))

PERCENTAGE=$((PASSED * 100 / TOTAL))

echo "Tests pasados: $PASSED de $TOTAL ($PERCENTAGE%)"

if [ $PERCENTAGE -ge 90 ]; then
    echo -e "${GREEN}✅ Sistema en buen estado${NC}"
    echo ""
    echo "🎉 Despliegue exitoso - Tu sitio está protegido"
elif [ $PERCENTAGE -ge 70 ]; then
    echo -e "${YELLOW}⚠️  Sistema funcional pero con advertencias${NC}"
    echo ""
    echo "Revisa los tests que fallaron arriba"
else
    echo -e "${RED}❌ Sistema con problemas${NC}"
    echo ""
    echo "ACCIÓN REQUERIDA:"
    echo "1. Revisa los logs: sudo tail -50 /var/log/nginx/iris-lab406-error.log"
    echo "2. Verifica Docker: docker-compose ps"
    echo "3. Si es necesario, restaura backup: sudo cp /etc/nginx/sites-available/iris.lab406.com.backup /etc/nginx/sites-available/iris.lab406.com"
fi

echo ""
echo "💡 Comandos útiles:"
echo "   Ver headers completos: curl -I https://iris.lab406.com/health"
echo "   Ver logs Nginx: sudo tail -f /var/log/nginx/iris-lab406-error.log"
echo "   Ver logs FastAPI: docker-compose logs -f app"
echo "   Estado Nginx: sudo systemctl status nginx"
