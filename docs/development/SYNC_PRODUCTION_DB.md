# Sincronizar Base de Datos de Producción a Entorno Local

Esta guía te ayudará a traer una copia de la base de datos de producción a tu entorno de desarrollo local para pruebas con datos reales.

## ⚠️ Advertencias de Seguridad

1. **NUNCA hagas cambios destructivos en producción antes del dump**
2. **Los datos de producción pueden contener información sensible** (tokens, contraseñas, datos de clientes)
3. **NO subas el archivo .sql a repositorios públicos**
4. **Usa este dump solo para desarrollo/pruebas, nunca lo expongas públicamente**
5. **Considera eliminar el dump después de usarlo**

---

## Método 1: Dump Directo desde VPS (Recomendado)

### Paso 1: Conectar al VPS y Crear Dump

```bash
# En tu PowerShell local
ssh root@31.97.138.88

# Una vez dentro del VPS, crear el dump
docker exec telegram_saas_platform-db-1 pg_dump -U postgres telegram_saas > /root/production_dump.sql

# Verificar que se creó el archivo
ls -lh /root/production_dump.sql

# Salir del VPS
exit
```

### Paso 2: Transferir Dump a tu Máquina Local

```powershell
# En PowerShell local (en la carpeta del proyecto)
cd c:\Users\yo\Desktop\WORK\Personal\code\telegram_saas_platform

# Descargar el dump usando SCP
scp root@31.97.138.88:/root/production_dump.sql ./production_dump.sql

# Verificar que se descargó
ls production_dump.sql
```

### Paso 3: Detener Contenedores Locales (si están corriendo)

```powershell
# Detener contenedores
docker-compose down

# Opcional: eliminar volumen de base de datos anterior para empezar limpio
docker volume rm telegram_saas_platform_postgres_data
```

### Paso 4: Iniciar Base de Datos Local

```powershell
# Iniciar solo la base de datos
docker-compose up -d db

# Esperar unos segundos para que PostgreSQL esté listo
Start-Sleep -Seconds 10
```

### Paso 5: Restaurar el Dump en Local

```powershell
# Restaurar el dump en la base de datos local
Get-Content production_dump.sql | docker exec -i telegram_saas_platform-db-1 psql -U postgres -d telegram_saas

# Verificar que se restauró correctamente
docker exec -it telegram_saas_platform-db-1 psql -U postgres -d telegram_saas -c "\dt"
```

### Paso 6: Iniciar Todos los Servicios

```powershell
# Levantar toda la aplicación
docker-compose up -d

# Ver logs para confirmar que todo funciona
docker-compose logs -f app
```

### Paso 7: Limpiar Archivo Dump (Opcional pero Recomendado)

```powershell
# Eliminar dump local (contiene datos sensibles)
Remove-Item production_dump.sql

# En el VPS (solo si ya no lo necesitas)
ssh root@31.97.138.88 "rm /root/production_dump.sql"
```

---

## Método 2: Dump Comprimido (Para Bases de Datos Grandes)

Si tu base de datos es muy grande, es mejor comprimirla antes de transferir:

### Paso 1: Crear Dump Comprimido en VPS

```bash
# En el VPS
ssh root@31.97.138.88

# Crear dump comprimido con gzip
docker exec telegram_saas_platform-db-1 pg_dump -U postgres telegram_saas | gzip > /root/production_dump.sql.gz

# Ver tamaño
ls -lh /root/production_dump.sql.gz

exit
```

### Paso 2: Descargar y Restaurar

```powershell
# Descargar archivo comprimido
scp root@31.97.138.88:/root/production_dump.sql.gz ./production_dump.sql.gz

# Detener y limpiar
docker-compose down
docker volume rm telegram_saas_platform_postgres_data

# Iniciar DB
docker-compose up -d db
Start-Sleep -Seconds 10

# Descomprimir y restaurar en un solo comando
# En PowerShell, necesitas 7-Zip o similar instalado
# Si tienes Git Bash instalado, usa:
bash -c "gunzip -c production_dump.sql.gz | docker exec -i telegram_saas_platform-db-1 psql -U postgres -d telegram_saas"

# O manualmente:
# 1. Descomprimir: 7z x production_dump.sql.gz
# 2. Restaurar: Get-Content production_dump.sql | docker exec -i telegram_saas_platform-db-1 psql -U postgres -d telegram_saas
```

---

## Método 3: Dump con Datos Anonimizados (Más Seguro)

Si quieres evitar tener datos sensibles en local, puedes anonimizar ciertos campos:

### Script de Anonimización en VPS

```bash
# En el VPS, crear script de anonimización
cat > /root/anonymize_dump.sh << 'EOF'
#!/bin/bash

# Crear dump
docker exec telegram_saas_platform-db-1 pg_dump -U postgres telegram_saas > /tmp/original_dump.sql

# Anonimizar datos sensibles (ajusta según tus tablas)
sed -i 's/\([0-9]\{10,\}\)/XXXXXXXXXXX/g' /tmp/original_dump.sql  # Teléfonos
sed -i 's/[a-zA-Z0-9._%+-]\+@[a-zA-Z0-9.-]\+\.[a-zA-Z]\{2,\}/anonimo@ejemplo.com/g' /tmp/original_dump.sql  # Emails

# Mover a ubicación final
mv /tmp/original_dump.sql /root/production_dump_anonymized.sql

echo "Dump anonimizado creado en /root/production_dump_anonymized.sql"
EOF

chmod +x /root/anonymize_dump.sh
./anonymize_dump.sh
```

---

## Verificación Post-Restauración

### Verificar Datos en Local

```powershell
# Conectar a la base de datos local
docker exec -it telegram_saas_platform-db-1 psql -U postgres -d telegram_saas

# Dentro de psql, verificar:

-- Ver todas las tablas
\dt

-- Contar registros de tablas principales
SELECT 'businesses' as tabla, COUNT(*) FROM businesses
UNION ALL
SELECT 'users', COUNT(*) FROM users
UNION ALL
SELECT 'customers', COUNT(*) FROM customers
UNION ALL
SELECT 'appointments', COUNT(*) FROM appointments
UNION ALL
SELECT 'products', COUNT(*) FROM products
UNION ALL
SELECT 'services', COUNT(*) FROM services;

-- Ver última migración aplicada
SELECT * FROM alembic_version;

-- Salir
\q
```

---

## Solución de Problemas Comunes

### Error: "database telegram_saas already exists"

```powershell
# Eliminar y recrear la base de datos
docker exec -it telegram_saas_platform-db-1 psql -U postgres -c "DROP DATABASE telegram_saas;"
docker exec -it telegram_saas_platform-db-1 psql -U postgres -c "CREATE DATABASE telegram_saas;"

# Restaurar nuevamente
Get-Content production_dump.sql | docker exec -i telegram_saas_platform-db-1 psql -U postgres -d telegram_saas
```

### Error: "Permission denied"

```powershell
# Asegurarte de tener permisos en el archivo
icacls production_dump.sql /grant ${env:USERNAME}:F
```

### Error: "Connection refused" al conectar a VPS

```bash
# Verificar que el contenedor de DB está corriendo en VPS
ssh root@31.97.138.88 "docker ps | grep db"

# Verificar nombre exacto del contenedor
ssh root@31.97.138.88 "docker ps --format '{{.Names}}'"
```

### Error: "No space left on device"

```bash
# En el VPS, limpiar espacio
ssh root@31.97.138.88

# Eliminar imágenes Docker no usadas
docker system prune -a --volumes

# Verificar espacio disponible
df -h
```

---

## Automatización con Script

Puedes crear un script PowerShell para automatizar todo el proceso:

```powershell
# Crear archivo: sync_production_db.ps1

param(
    [string]$vpsHost = "31.97.138.88",
    [string]$vpsUser = "root"
)

Write-Host "🚀 Iniciando sincronización de base de datos de producción..." -ForegroundColor Green

# 1. Crear dump en VPS
Write-Host "`n📦 Creando dump en VPS..." -ForegroundColor Yellow
ssh $vpsUser@$vpsHost "docker exec telegram_saas_platform-db-1 pg_dump -U postgres telegram_saas | gzip > /root/production_dump.sql.gz"

# 2. Descargar dump
Write-Host "`n⬇️  Descargando dump..." -ForegroundColor Yellow
scp "${vpsUser}@${vpsHost}:/root/production_dump.sql.gz" ./production_dump.sql.gz

# 3. Detener contenedores locales
Write-Host "`n🛑 Deteniendo contenedores locales..." -ForegroundColor Yellow
docker-compose down

# 4. Eliminar volumen anterior
Write-Host "`n🗑️  Eliminando volumen de base de datos anterior..." -ForegroundColor Yellow
docker volume rm telegram_saas_platform_postgres_data -ErrorAction SilentlyContinue

# 5. Iniciar base de datos
Write-Host "`n🔄 Iniciando base de datos..." -ForegroundColor Yellow
docker-compose up -d db
Start-Sleep -Seconds 15

# 6. Restaurar dump
Write-Host "`n📥 Restaurando dump..." -ForegroundColor Yellow
if (Get-Command bash -ErrorAction SilentlyContinue) {
    bash -c "gunzip -c production_dump.sql.gz | docker exec -i telegram_saas_platform-db-1 psql -U postgres -d telegram_saas"
} else {
    Write-Host "Descomprimiendo..." -ForegroundColor Yellow
    7z x production_dump.sql.gz -y
    Get-Content production_dump.sql | docker exec -i telegram_saas_platform-db-1 psql -U postgres -d telegram_saas
    Remove-Item production_dump.sql
}

# 7. Iniciar todos los servicios
Write-Host "`n🚀 Iniciando todos los servicios..." -ForegroundColor Yellow
docker-compose up -d

# 8. Limpiar archivos temporales
Write-Host "`n🧹 Limpiando archivos temporales..." -ForegroundColor Yellow
Remove-Item production_dump.sql.gz

# 9. Limpiar dump del VPS
Write-Host "`n🧹 Limpiando dump en VPS..." -ForegroundColor Yellow
ssh $vpsUser@$vpsHost "rm /root/production_dump.sql.gz"

Write-Host "`n✅ ¡Sincronización completada!" -ForegroundColor Green
Write-Host "Ejecuta 'docker-compose logs -f app' para ver los logs" -ForegroundColor Cyan
```

Para usar el script:

```powershell
# Dar permisos de ejecución (solo la primera vez)
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Ejecutar el script
.\sync_production_db.ps1
```

---

## Nota sobre ChromaDB y Archivos Subidos

**IMPORTANTE:** Este proceso solo sincroniza la base de datos PostgreSQL. También deberías considerar:

### 1. ChromaDB (Vectores de Embeddings)

```powershell
# En el VPS, comprimir ChromaDB
ssh root@31.97.138.88 "tar -czf /root/chroma_backup.tar.gz /root/telegram_saas_platform/chroma_db"

# Descargar
scp root@31.97.138.88:/root/chroma_backup.tar.gz ./chroma_backup.tar.gz

# Extraer en local (elimina tu chroma_db actual primero)
Remove-Item -Recurse -Force chroma_db
tar -xzf chroma_backup.tar.gz

# Limpiar
Remove-Item chroma_backup.tar.gz
ssh root@31.97.138.88 "rm /root/chroma_backup.tar.gz"
```

### 2. Archivos Subidos (Avatares, Imágenes)

```powershell
# Sincronizar carpeta uploads
scp -r root@31.97.138.88:/root/telegram_saas_platform/uploads ./uploads_backup

# Reemplazar uploads local con los de producción
Remove-Item -Recurse -Force uploads
Move-Item uploads_backup uploads
```

---

## Frecuencia Recomendada

- **Durante desarrollo activo:** Semanal o cuando necesites probar con datos reales
- **Para bugs específicos:** Cuando el bug no se reproduce con datos de prueba
- **Antes de releases importantes:** Para validar cambios con datos reales

---

## Seguridad: Lista de Verificación

- [ ] El archivo dump NO está en el repositorio Git
- [ ] Agregaste `*.sql` y `*.sql.gz` al `.gitignore`
- [ ] Eliminaste el dump después de usarlo
- [ ] Los backups de producción se hacen regularmente en el VPS
- [ ] NO compartes dumps con datos de producción públicamente
- [ ] Consideras usar dumps anonimizados para compartir con equipo

---

## Siguiente Paso

Después de sincronizar, prueba que todo funciona:

```powershell
# Acceder al panel de administración
# http://localhost:8000/admin
# (usa credenciales de producción)

# Verificar que ChromaDB también tiene datos
docker-compose logs app | Select-String "chroma"
```
