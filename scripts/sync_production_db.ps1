<# 
.SYNOPSIS
    Sincroniza la base de datos de produccion al entorno de desarrollo local
    
.DESCRIPTION
    Este script automatiza el proceso de:
    1. Crear un dump de la base de datos de produccion en el VPS
    2. Descargar el dump a la maquina local
    3. Restaurar el dump en la base de datos local
    4. Opcionalmente sincronizar ChromaDB y archivos uploads
    
.PARAMETER VpsHost
    Direccion IP o dominio del VPS. Si se omite, se usa la variable de entorno IRIS_VPS_HOST
    
.PARAMETER VpsUser
    Usuario SSH del VPS (default: root)
    
.PARAMETER IncludeChromaDB
    Si se debe sincronizar tambien ChromaDB (default: $false)
    
.PARAMETER IncludeUploads
    Si se debe sincronizar archivos uploads (default: $false)
    
.PARAMETER KeepDump
    Si se debe mantener el archivo dump localmente despues de restaurar (default: $false)
    
.EXAMPLE
    .\sync_production_db.ps1 -VpsHost mi-vps.example.com
    Sincroniza solo la base de datos PostgreSQL
    
.EXAMPLE
    .\sync_production_db.ps1 -IncludeChromaDB -IncludeUploads
    Sincroniza DB, ChromaDB y archivos uploads
    
.EXAMPLE
    .\sync_production_db.ps1 -KeepDump
    Sincroniza DB y mantiene el archivo dump para analisis
#>

param(
    [string]$VpsHost = $env:IRIS_VPS_HOST,
    [string]$VpsUser = "root",
    [switch]$IncludeChromaDB = $false,
    [switch]$IncludeUploads = $false,
    [switch]$KeepDump = $false
)

# Configuracion
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($VpsHost)) {
    Write-Error "Falta el host del VPS: usa -VpsHost <ip-o-dominio> o define IRIS_VPS_HOST"
    exit 1
}
$DumpFileName = "production_dump.sql.gz"
$VpsContainerName = "telegram_saas_platform-db-1"  # nombre del contenedor en el VPS

# Ejecutar siempre desde la raiz del repo (docker-compose usa la carpeta actual)
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

# Nombres locales derivados del proyecto Docker Compose (por defecto, el nombre de la carpeta del repo)
$ComposeProject = if ($env:COMPOSE_PROJECT_NAME) { $env:COMPOSE_PROJECT_NAME } else { (Split-Path -Leaf $RepoRoot).ToLower() }
$LocalContainerName = "$ComposeProject-db-1"
$LocalVolumeName = "${ComposeProject}_postgres_data"
$DbName = "telegram_saas"
$DbUser = "postgres"

# Funcion para imprimir mensajes con color
function Write-ColorOutput {
    param(
        [string]$Message,
        [string]$Color = "White"
    )
    Write-Host $Message -ForegroundColor $Color
}

# Funcion para manejar errores
function Handle-Error {
    param([string]$Message)
    Write-ColorOutput "[ERROR] ERROR: $Message" "Red"
    exit 1
}

# Banner
Write-Host ""
Write-ColorOutput "+============================================================+" "Cyan"
Write-ColorOutput "|  Sincronizacion de Base de Datos de Produccion             |" "Cyan"
Write-ColorOutput "+============================================================+" "Cyan"
Write-Host ""

# Verificar que estamos en el directorio correcto
if (-not (Test-Path "docker-compose.yml")) {
    Handle-Error "No se encontro docker-compose.yml. Ejecuta este script desde la raiz del proyecto."
}

# Verificar que Docker esta corriendo
try {
    docker ps | Out-Null
} catch {
    Handle-Error "Docker no esta corriendo. Inicia Docker Desktop y vuelve a intentar."
}

# Confirmar accion
Write-ColorOutput "[!]  ADVERTENCIA:" "Yellow"
Write-ColorOutput "   Este proceso eliminara tu base de datos local actual" "Yellow"
Write-ColorOutput "   y la reemplazara con datos de produccion." "Yellow"
Write-Host ""
$confirmation = Read-Host "Deseas continuar? (s/n)"
if ($confirmation -ne 's' -and $confirmation -ne 'S') {
    Write-ColorOutput "[ERROR] Operacion cancelada por el usuario." "Yellow"
    exit 0
}

Write-Host ""

# Paso 1: Crear dump en VPS
Write-ColorOutput "Paso 1/7: Creando dump en VPS..." "Green"
try {
    $sshCommand = "docker exec $VpsContainerName pg_dump -U $DbUser $DbName | gzip > /root/$DumpFileName"
    ssh "$VpsUser@$VpsHost" $sshCommand
    
    # Verificar tamano del dump
    $dumpSize = ssh "$VpsUser@$VpsHost" "ls -lh /root/$DumpFileName | awk '{print `$5}'"
    Write-ColorOutput "   [OK] Dump creado exitosamente ($dumpSize)" "Gray"
} catch {
    Handle-Error "No se pudo crear el dump en el VPS. Verifica la conexion SSH."
}

# Paso 2: Descargar dump
Write-ColorOutput "`n Paso 2/7: Descargando dump..." "Green"
try {
    scp "${VpsUser}@${VpsHost}:/root/$DumpFileName" "./$DumpFileName"
    
    if (Test-Path $DumpFileName) {
        $localSize = (Get-Item $DumpFileName).Length / 1MB
        Write-ColorOutput ("   [OK] Dump descargado ({0:N2} MB)" -f $localSize) "Gray"
    } else {
        Handle-Error "El archivo no se descargo correctamente."
    }
} catch {
    Handle-Error "No se pudo descargar el dump. Verifica la conexion SSH."
}

# Paso 3: Detener contenedores locales
Write-ColorOutput "`nPaso 3/7: Deteniendo contenedores locales..." "Green"
try {
    docker-compose down | Out-Null
    Write-ColorOutput "   [OK] Contenedores detenidos" "Gray"
} catch {
    Write-ColorOutput "   [!]  Advertencia: No se pudieron detener algunos contenedores" "Yellow"
}

# Paso 4: Eliminar volumen anterior
Write-ColorOutput "`n Paso 4/7: Eliminando volumen de base de datos anterior..." "Green"
try {
    docker volume rm $LocalVolumeName 2>$null
    Write-ColorOutput "   [OK] Volumen eliminado" "Gray"
} catch {
    Write-ColorOutput "   [i]  No habia volumen anterior (esto es normal en la primera ejecucion)" "Gray"
}

# Paso 5: Iniciar base de datos
Write-ColorOutput "`nPaso 5/7: Iniciando base de datos local..." "Green"
try {
    docker-compose up -d db | Out-Null
    Write-ColorOutput "   ... Esperando 15 segundos para que PostgreSQL este listo..." "Gray"
    Start-Sleep -Seconds 15
    Write-ColorOutput "   [OK] Base de datos iniciada" "Gray"
} catch {
    Handle-Error "No se pudo iniciar el contenedor de base de datos."
}

# Paso 6: Restaurar dump
Write-ColorOutput "`nPaso 6/7: Restaurando dump en base de datos local..." "Green"
try {
    # Verificar si bash esta disponible (Git Bash)
    $bashAvailable = Get-Command bash -ErrorAction SilentlyContinue
    
    if ($bashAvailable) {
        Write-ColorOutput "   Usando bash para descomprimir y restaurar..." "Gray"
        bash -c "gunzip -c $DumpFileName | docker exec -i $LocalContainerName psql -U $DbUser -d $DbName"
    } else {
        Write-ColorOutput "   Descomprimiendo con PowerShell..." "Gray"
        
        # Verificar si 7-Zip esta instalado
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
            Handle-Error "No se encontro bash ni 7-Zip. Instala Git Bash o 7-Zip para continuar."
        }
    }
    
    Write-ColorOutput "   [OK] Dump restaurado exitosamente" "Gray"
} catch {
    Handle-Error "Error al restaurar el dump: $_"
}

# Verificar restauracion
Write-ColorOutput "`nVerificando restauracion..." "Green"
try {
    $tableCount = docker exec $LocalContainerName psql -U $DbUser -d $DbName -t -c "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public';" 2>$null
    Write-ColorOutput "   [OK] Base de datos restaurada con $($tableCount.Trim()) tablas" "Gray"
} catch {
    Write-ColorOutput "   [!]  No se pudo verificar la restauracion (puede ser normal)" "Yellow"
}

# Paso 7: Iniciar todos los servicios
Write-ColorOutput "`nPaso 7/7: Iniciando todos los servicios..." "Green"
try {
    docker-compose up -d | Out-Null
    Write-ColorOutput "   [OK] Servicios iniciados" "Gray"
} catch {
    Handle-Error "Error al iniciar los servicios."
}

# Paso opcional: Sincronizar ChromaDB
if ($IncludeChromaDB) {
    Write-ColorOutput "`nSincronizando ChromaDB..." "Green"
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
        
        Write-ColorOutput "   [OK] ChromaDB sincronizado" "Gray"
    } catch {
        Write-ColorOutput "   [ERROR] Error al sincronizar ChromaDB: $_" "Red"
    }
}

# Paso opcional: Sincronizar uploads
if ($IncludeUploads) {
    Write-ColorOutput "`n Sincronizando archivos uploads..." "Green"
    try {
        # Usar SCP recursivo
        scp -r "${VpsUser}@${VpsHost}:/root/telegram_saas_platform/uploads" "./uploads_backup"
        
        # Reemplazar
        if (Test-Path "uploads") {
            Remove-Item -Recurse -Force uploads
        }
        Move-Item uploads_backup uploads
        
        Write-ColorOutput "   [OK] Archivos uploads sincronizados" "Gray"
    } catch {
        Write-ColorOutput "   [ERROR] Error al sincronizar uploads: $_" "Red"
    }
}

# Paso 8: Limpiar archivos temporales
Write-ColorOutput "`nLimpiando archivos temporales..." "Green"

# Limpiar dump local
if (-not $KeepDump) {
    Remove-Item $DumpFileName
    Write-ColorOutput "   [OK] Dump local eliminado" "Gray"
} else {
    Write-ColorOutput "   [i]  Dump local mantenido: $DumpFileName" "Cyan"
}

# Limpiar dump del VPS
try {
    ssh "$VpsUser@$VpsHost" "rm /root/$DumpFileName"
    Write-ColorOutput "   [OK] Dump eliminado del VPS" "Gray"
} catch {
    Write-ColorOutput "   [!]  No se pudo eliminar el dump del VPS" "Yellow"
}

# Resumen final
Write-Host ""
Write-ColorOutput "+============================================================+" "Cyan"
Write-ColorOutput "|  [OK] Sincronizacion completada exitosamente               |" "Cyan"
Write-ColorOutput "+============================================================+" "Cyan"
Write-Host ""

Write-ColorOutput "Resumen:" "White"
Write-ColorOutput "   - Base de datos PostgreSQL: [OK] Sincronizada" "White"
if ($IncludeChromaDB) {
    Write-ColorOutput "   - ChromaDB: [OK] Sincronizado" "White"
}
if ($IncludeUploads) {
    Write-ColorOutput "   - Archivos uploads: [OK] Sincronizados" "White"
}

Write-Host ""
Write-ColorOutput "Accesos:" "Cyan"
Write-ColorOutput "   - Panel Admin: http://localhost:8000/admin" "Cyan"
Write-ColorOutput "   - API Docs: http://localhost:8000/docs" "Cyan"
Write-ColorOutput "   - Logs: docker-compose logs -f app" "Cyan"

Write-Host ""
Write-ColorOutput "[!]  Recuerda: Estas usando datos de produccion en local" "Yellow"
Write-ColorOutput "   No modifiques datos sensibles ni los expongas publicamente" "Yellow"
Write-Host ""
