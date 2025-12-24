#!/bin/bash

# ============================================
# Script RÁPIDO - Cerrar Puerto 8000
# Tiempo: 1 minuto
# ============================================

echo "🔒 Cerrando puerto 8000 (FastAPI solo localhost)..."
echo ""

# Hacer backup de reglas UFW
sudo ufw status numbered > ~/ufw-backup-$(date +%Y%m%d-%H%M%S).txt
echo "✅ Backup creado en ~/ufw-backup-*.txt"
echo ""

# Mostrar reglas actuales del puerto 8000
echo "Reglas actuales del puerto 8000:"
sudo ufw status numbered | grep "8000"
echo ""

# Confirmar
read -p "¿Eliminar estas reglas? (s/n): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[SsYy]$ ]]; then
    echo "Operación cancelada"
    exit 0
fi

# Eliminar regla IPv4 del puerto 8000 (regla 2)
echo "Eliminando regla IPv4..."
sudo ufw delete 2

# Eliminar regla IPv6 del puerto 8000 (ahora será regla 5 después de borrar la anterior)
echo "Eliminando regla IPv6..."
sudo ufw delete 5

# Recargar
sudo ufw reload

echo ""
echo "✅ Puerto 8000 cerrado"
echo ""
echo "Reglas finales:"
sudo ufw status numbered
echo ""
echo "ℹ️  FastAPI ahora solo es accesible vía Nginx (localhost:8000)"
echo "ℹ️  Acceso externo debe usar: https://iris.lab406.com"
