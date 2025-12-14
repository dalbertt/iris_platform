#!/bin/bash

# ============================================================================
# Script de configuración de firewall UFW para VPS
# ============================================================================
# 
# ¿Qué hace este script?
# - Instala UFW (Uncomplicated Firewall) si no está instalado
# - Configura reglas básicas: bloquea todo EXCEPTO puertos necesarios
# - Agrega rate limiting para prevenir ataques de fuerza bruta
#
# ¿Cuándo ejecutarlo?
# - Primera vez que configuras el VPS
# - Después de cualquier cambio en los puertos que usa tu aplicación
#
# ⚠️  ADVERTENCIA CRÍTICA:
# - Este script modifica el firewall del servidor
# - ASEGÚRATE de que el puerto SSH es 22 (o modifica el script)
# - NO ejecutes esto si no tienes acceso físico/consola al servidor
#
# Ejecución:
#   1. Conecta por SSH a tu VPS
#   2. Copia este archivo al VPS (scp o git pull)
#   3. Ejecuta: sudo bash scripts/setup_firewall.sh
#
# ============================================================================

echo "🛡️ Configurando firewall UFW para Telegram SaaS Platform..."
echo ""

# Verificar que se ejecuta como root
if [[ $EUID -ne 0 ]]; then
   echo "❌ Este script debe ejecutarse como root (usa sudo)"
   exit 1
fi

# Instalar UFW si no está instalado
if ! command -v ufw &> /dev/null; then
    echo "📦 Instalando UFW..."
    apt-get update
    apt-get install -y ufw
    echo "✅ UFW instalado"
fi

echo ""
echo "📋 Configurando reglas de firewall..."
echo ""

# Configuración por defecto: denegar todo entrante, permitir saliente
echo "1️⃣  Regla por defecto: DENEGAR todo tráfico entrante"
ufw default deny incoming

echo "2️⃣  Regla por defecto: PERMITIR todo tráfico saliente"
ufw default allow outgoing

# Permitir SSH con rate limiting (CRÍTICO - sin esto pierdes acceso)
echo "3️⃣  Permitiendo SSH en puerto 22 (con rate limiting)..."
echo "    ⚠️  Si tu SSH usa otro puerto, DETÉN EL SCRIPT y modifícalo"
ufw limit 22/tcp
echo "    ✅ SSH permitido (máximo 6 conexiones en 30 segundos)"

# Permitir HTTP y HTTPS con rate limiting
echo "4️⃣  Permitiendo HTTP (80) y HTTPS (443)..."
ufw limit 80/tcp
ufw limit 443/tcp
echo "    ✅ HTTP/HTTPS permitidos (con rate limiting)"

# Nota sobre PostgreSQL y Redis
echo ""
echo "ℹ️  PostgreSQL (5432) y Redis (6379) NO necesitan reglas"
echo "   Están dentro de Docker y no expuestos públicamente"
echo ""

# Activar el firewall
echo "5️⃣  Activando firewall..."
ufw --force enable

# Mostrar estado final
echo ""
echo "═══════════════════════════════════════════════════════════"
echo "✅ Firewall configurado y activado correctamente"
echo "═══════════════════════════════════════════════════════════"
echo ""
ufw status verbose
echo ""

echo "📊 Resumen:"
echo "   - Puertos abiertos: 22 (SSH), 80 (HTTP), 443 (HTTPS)"
echo "   - Rate limiting activado en todos los puertos"
echo "   - Todos los demás puertos: BLOQUEADOS"
echo ""
echo "🔒 Tu servidor ahora está protegido contra:"
echo "   ✓ Escaneo de puertos"
echo "   ✓ Ataques de fuerza bruta (SSH)"
echo "   ✓ Acceso no autorizado a servicios internos"
echo ""
echo "💡 Comandos útiles:"
echo "   - Ver estado: sudo ufw status verbose"
echo "   - Desactivar: sudo ufw disable"
echo "   - Ver logs: sudo tail -f /var/log/ufw.log"
