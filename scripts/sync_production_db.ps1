<# 
.SYNOPSIS
    Sincroniza la base de datos de producción al entorno de desarrollo local
    
.DESCRIPTION
    Este script automatiza el proceso de:
    1. Crear un dump de la base de datos de producción en el VPS
    2. Descargar el dump a la máquina local
    3. Restaurar el dump en la base de datos local
    4. Opcionalmente sincronizar ChromaDB y archivos uploads
    
.PARAMETER VpsHost
    Dirección IP o dominio del VPS. Si se omite, se usa la variable de entorno IRIS_VPS_HOST
    
.PARAMETER VpsUser
    Usuario SSH del VPS (default: root)
    
.PARAMETER IncludeChromaDB
    Si se debe sincronizar también ChromaDB (default: $false)
    
.PARAMETER IncludeUploads
    Si se debe sincronizar archivos uploads (default: $false)
    
.PARAMETER KeepDump
    Si se debe mantener el archivo dump localmente después de restaurar (default: $false)
    
.EXAMPLE
    .\sync_production_db.ps1 -VpsHost mi-vps.example.com
    Sincroniza solo la base de datos PostgreSQL
    
.EXAMPLE
    .\sync_production_db.ps1 -IncludeChromaDB -IncludeUploads
    Sincroniza DB, ChromaDB y archivos uploads
    
.EXAMPLE
    .\sync_production_db.ps1 -KeepDump
    Sincroniza DB y mantiene el archivo dump para análisis
#>

param(
    [string]$VpsHost = $env:IRIS_VPS_HOST,
    [string]$VpsUser = "root",
    [switch]$IncludeChromaDB = $false,
    [switch]$IncludeUploads = $false,
    [switch]$KeepDump = $false
)

# Configuración
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($VpsHost)) {
    Write-Error "Falta el host del VPS: usa -VpsHost <ip-o-dominio> o define IRIS_VPS_HOST"
    exit 1
}
$DumpFileName = "production_dump.sql.gz"
$VpsContainerName = "telegram_saas_platform-db-1"
$LocalContainerName = "telegram_saas_platform-db-1"
$DbName = "telegram_saas"
$DbUser = "postgres"

# Función para imprimir mensajes con color
function Write-ColorOutput {
    param(
        [string]$Message,
        [string]$Color = "White"
    )
    Write-Host $Message -ForegroundColor $Color
}

# Función para manejar errores
function Handle-Error {
    param([string]$Message)
    Write-ColorOutput "❌ ERROR: $Message" "Red"
    exit 1
}

# Banner
Write-Host ""
Write-ColorOutput "╔════════════════════════════════════════════════════════════╗" "Cyan"
Write-ColorOutput "║  🔄 Sincronización de Base de Datos de Producción         ║" "Cyan"
Write-ColorOutput "╚════════════════════════════════════════════════════════════╝" "Cyan"
Write-Host ""

# Verificar que estamos en el directorio correcto
if (-not (Test-Path "docker-compose.yml")) {
    Handle-Error "No se encontró docker-compose.yml. Ejecuta este script desde la raíz del proyecto."
}

# Verificar que Docker está corriendo
try {
    docker ps | Out-Null
} catch {
    Handle-Error "Docker no está corriendo. Inicia Docker Desktop y vuelve a intentar."
}

# Confirmar acción
Write-ColorOutput "⚠️  ADVERTENCIA:" "Yellow"
Write-ColorOutput "   Este proceso eliminará tu base de datos local actual" "Yellow"
Write-ColorOutput "   y la reemplazará con datos de producción." "Yellow"
Write-Host ""
$confirmation = Read-Host "¿Deseas continuar? (s/n)"
if ($confirmation -ne 's' -and $confirmation -ne 'S') {
    Write-ColorOutput "❌ Operación cancelada por el usuario." "Yellow"
    exit 0
}

Write-Host ""

# Paso 1: Crear dump en VPS
Write-ColorOutput "📦 Paso 1/7: Creando dump en VPS..." "Green"
try {
    $sshCommand = "docker exec $VpsContainerName pg_dump -U $DbUser $DbName | gzip > /root/$DumpFileName"
    ssh "$VpsUser@$VpsHost" $sshCommand
    
    # Verificar tamaño del dump
    $dumpSize = ssh "$VpsUser@$VpsHost" "ls -lh /root/$DumpFileName | awk '{print `$5}'"
    Write-ColorOutput "   ✅ Dump creado exitosamente ($dumpSize)" "Gray"
} catch {
    Handle-Error "No se pudo crear el dump en el VPS. Verifica la conexión SSH."
}

# Paso 2: Descargar dump
Write-ColorOutput "`n⬇️  Paso 2/7: Descargando dump..." "Green"
try {
    scp "${VpsUser}@${VpsHost}:/root/$DumpFileName" "./$DumpFileName"
    
    if (Test-Path $DumpFileName) {
        $localSize = (Get-Item $DumpFileName).Length / 1MB
        Write-ColorOutput ("   ✅ Dump descargado ({0:N2} MB)" -f $localSize) "Gray"
    } else {
        Handle-Error "El archivo no se descargó correctamente."
    }
} catch {
    Handle-Error "No se pudo descargar el dump. Verifica la conexión SSH."
}

# Paso 3: Detener contenedores locales
Write-ColorOutput "`n🛑 Paso 3/7: Deteniendo contenedores locales..." "Green"
try {
    docker-compose down | Out-Null
    Write-ColorOutput "   ✅ Contenedores detenidos" "Gray"
} catch {
    Write-ColorOutput "   ⚠️  Advertencia: No se pudieron detener algunos contenedores" "Yellow"
}

# Paso 4: Eliminar volumen anterior
Write-ColorOutput "`n🗑️  Paso 4/7: Eliminando volumen de base de datos anterior..." "Green"
try {
    docker volume rm telegram_saas_platform_postgres_data 2>$null
    Write-ColorOutput "   ✅ Volumen eliminado" "Gray"
} catch {
    Write-ColorOutput "   ℹ️  No había volumen anterior (esto es normal en la primera ejecución)" "Gray"
}

# Paso 5: Iniciar base de datos
Write-ColorOutput "`n🔄 Paso 5/7: Iniciando base de datos local..." "Green"
try {
    docker-compose up -d db | Out-Null
    Write-ColorOutput "   ⏳ Esperando 15 segundos para que PostgreSQL esté listo..." "Gray"
    Start-Sleep -Seconds 15
    Write-ColorOutput "   ✅ Base de datos iniciada" "Gray"
} catch {
    Handle-Error "No se pudo iniciar el contenedor de base de datos."
}

# Paso 6: Restaurar dump
Write-ColorOutput "`n📥 Paso 6/7: Restaurando dump en base de datos local..." "Green"
try {
    # Verificar si bash está disponible (Git Bash)
    $bashAvailable = Get-Command bash -ErrorAction SilentlyContinue
    
    if ($bashAvailable) {
        Write-ColorOutput "   🔧 Usando bash para descomprimir y restaurar..." "Gray"
        bash -c "gunzip -c $DumpFileName | docker exec -i $LocalContainerName psql -U $DbUser -d $DbName"
    } else {
        Write-ColorOutput "   🔧 Descomprimiendo con PowerShell..." "Gray"
        
        # Verificar si 7-Zip está instalado
        $7zipPaths = @(
            "C:\Program Files\7-Zip\7z.exe",
            "C:\Program Files (x86)\7-Zip\7z.exe",
            "$env:ProgramFiles\7-Zip\7z.exe"
        )
        
        $7zipPath = $7zipPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
        
        if ($7zipPath) {
            & $7zipPath x $DumpFileName -y | Out-Null
            $sqlFile = $DumpFileName -replace '\.gz$', ''
            Get-Content $sqlFile | docker exec -i $LocalContainerName psql -U $DbUser -d $DbName
            Remove-Item $sqlFile
        } else {
            Handle-Error "No se encontró bash ni 7-Zip. Instala Git Bash o 7-Zip para continuar."
        }
    }
    
    Write-ColorOutput "   ✅ Dump restaurado exitosamente" "Gray"
} catch {
    Handle-Error "Error al restaurar el dump: $_"
}

# Verificar restauración
Write-ColorOutput "`n🔍 Verificando restauración..." "Green"
try {
    $tableCount = docker exec $LocalContainerName psql -U $DbUser -d $DbName -t -c "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public';" 2>$null
    Write-ColorOutput "   ✅ Base de datos restaurada con $($tableCount.Trim()) tablas" "Gray"
} catch {
    Write-ColorOutput "   ⚠️  No se pudo verificar la restauración (puede ser normal)" "Yellow"
}

# Paso 7: Iniciar todos los servicios
Write-ColorOutput "`n🚀 Paso 7/7: Iniciando todos los servicios..." "Green"
try {
    docker-compose up -d | Out-Null
    Write-ColorOutput "   ✅ Servicios iniciados" "Gray"
} catch {
    Handle-Error "Error al iniciar los servicios."
}

# Paso opcional: Sincronizar ChromaDB
if ($IncludeChromaDB) {
    Write-ColorOutput "`n📚 Sincronizando ChromaDB..." "Green"
    try {
        # Crear backup en VPS
        ssh "$VpsUser@$VpsHost" "tar -czf /root/chroma_backup.tar.gz -C /root/telegram_saas_platform chroma_db"
        
        # Descargar
        scp "${VpsUser}@${VpsHost}:/root/chroma_backup.tar.gz" "./chroma_backup.tar.gz"
        
        # Eliminar ChromaDB local
        if (Test-Path "chroma_db") {
            Remove-Item -Recurse -Force chroma_db
        }
        
        # Extraer
        tar -xzf chroma_backup.tar.gz
        
        # Limpiar
        Remove-Item chroma_backup.tar.gz
        ssh "$VpsUser@$VpsHost" "rm /root/chroma_backup.tar.gz"
        
        Write-ColorOutput "   ✅ ChromaDB sincronizado" "Gray"
    } catch {
        Write-ColorOutput "   ❌ Error al sincronizar ChromaDB: $_" "Red"
    }
}

# Paso opcional: Sincronizar uploads
if ($IncludeUploads) {
    Write-ColorOutput "`n🖼️  Sincronizando archivos uploads..." "Green"
    try {
        # Usar SCP recursivo
        scp -r "${VpsUser}@${VpsHost}:/root/telegram_saas_platform/uploads" "./uploads_backup"
        
        # Reemplazar
        if (Test-Path "uploads") {
            Remove-Item -Recurse -Force uploads
        }
        Move-Item uploads_backup uploads
        
        Write-ColorOutput "   ✅ Archivos uploads sincronizados" "Gray"
    } catch {
        Write-ColorOutput "   ❌ Error al sincronizar uploads: $_" "Red"
    }
}

# Paso 8: Limpiar archivos temporales
Write-ColorOutput "`n🧹 Limpiando archivos temporales..." "Green"

# Limpiar dump local
if (-not $KeepDump) {
    Remove-Item $DumpFileName
    Write-ColorOutput "   ✅ Dump local eliminado" "Gray"
} else {
    Write-ColorOutput "   ℹ️  Dump local mantenido: $DumpFileName" "Cyan"
}

# Limpiar dump del VPS
try {
    ssh "$VpsUser@$VpsHost" "rm /root/$DumpFileName"
    Write-ColorOutput "   ✅ Dump eliminado del VPS" "Gray"
} catch {
    Write-ColorOutput "   ⚠️  No se pudo eliminar el dump del VPS" "Yellow"
}

# Resumen final
Write-Host ""
Write-ColorOutput "╔════════════════════════════════════════════════════════════╗" "Cyan"
Write-ColorOutput "║  ✅ Sincronización completada exitosamente                ║" "Cyan"
Write-ColorOutput "╚════════════════════════════════════════════════════════════╝" "Cyan"
Write-Host ""

Write-ColorOutput "📋 Resumen:" "White"
Write-ColorOutput "   • Base de datos PostgreSQL: ✅ Sincronizada" "White"
if ($IncludeChromaDB) {
    Write-ColorOutput "   • ChromaDB: ✅ Sincronizado" "White"
}
if ($IncludeUploads) {
    Write-ColorOutput "   • Archivos uploads: ✅ Sincronizados" "White"
}

Write-Host ""
Write-ColorOutput "🔗 Accesos:" "Cyan"
Write-ColorOutput "   • Panel Admin: http://localhost:8000/admin" "Cyan"
Write-ColorOutput "   • API Docs: http://localhost:8000/docs" "Cyan"
Write-ColorOutput "   • Logs: docker-compose logs -f app" "Cyan"

Write-Host ""
Write-ColorOutput "⚠️  Recuerda: Estás usando datos de producción en local" "Yellow"
Write-ColorOutput "   No modifiques datos sensibles ni los expongas públicamente" "Yellow"
Write-Host ""
