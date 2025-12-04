# Guía de Instalación Limpia - Fase 5 (Multi-Empleados)

## ⚠️ IMPORTANTE: Instalación desde Cero

Esta guía asume que vas a **crear la base de datos completamente nueva** en producción. La estructura antigua (solo productos) es incompatible con Fase 5, por lo que se recomienda:

✅ **Base de datos vacía** → Migraciones crean estructura completa  
❌ **NO intentar migrar datos antiguos** → Conflictos de esquema garantizados

Si tienes datos antiguos que necesitas conservar, contacta antes de proceder.

---

## Resumen de Cambios Fase 5

Arquitectura completamente nueva:

- **Sistema multi-empleados**: Empleados, horarios, asignación de servicios, slots de disponibilidad
- **Autenticación OAuth 2.0**: Google OAuth para platform admins y business users (reemplaza auth antigua)
- **Sistema de invitaciones**: Gestión de usuarios por negocio con roles (OWNER, ADMIN, MANAGER, EMPLOYEE, VIEWER)
- **Base de datos refactorizada**: 2 migraciones limpias que crean toda la estructura desde cero

---

## Pre-requisitos de Despliegue

### 1. Variables de Entorno Nuevas

Añade estas variables a tu `.env` en producción:

```bash
# Google OAuth (NUEVO - REQUERIDO)
GOOGLE_CLIENT_ID=tu_client_id_de_google_console.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=tu_client_secret_de_google
GOOGLE_REDIRECT_URI=https://tudominio.com/api/v1/auth/callback/google

# JWT para autenticación (NUEVO - REQUERIDO)
JWT_SECRET_KEY=tu_clave_secreta_super_segura_minimo_32_caracteres

# Bootstrap Platform Admin (SOLO PARA SETUP INICIAL)
ALLOW_BOOTSTRAP=true
BOOTSTRAP_SECRET_KEY=clave_secreta_para_crear_primer_admin

# Variables existentes que DEBES mantener
OPENAI_API_KEY=sk-...
DATABASE_URL=postgresql://user:pass@host:5432/dbname
REDIS_HOST=localhost
USE_WEBHOOKS=true
WEBHOOK_BASE_URL=https://tudominio.com
WEBHOOK_SECRET_TOKEN=tu_token_secreto
```

### 2. Configuración de Google OAuth

**⚠️ CRÍTICO:** Debes reconfigurar OAuth en Google Cloud Console

#### Paso 1: Acceder a Google Cloud Console

1. Ve a https://console.cloud.google.com
2. Selecciona tu proyecto (o crea uno nuevo)
3. Ve a "APIs & Services" > "Credentials"

#### Paso 2: Configurar OAuth 2.0 Client ID

Si ya tienes un Client ID configurado:

1. Edita el Client ID existente
2. En **"Authorized redirect URIs"**, añade:
   ```
   https://tudominio.com/api/v1/auth/callback/google
   ```
   
   **Ejemplo con tu dominio:**
   ```
   https://lab406.com/api/v1/auth/callback/google
   ```

3. Si usas Cloudflare Tunnel o certificado autofirmado, asegúrate que:
   - El dominio esté en DNS público (Cloudflare lo maneja)
   - El certificado SSL sea válido (Cloudflare Origin Certificate + Full SSL mode)

Si NO tienes Client ID:

1. Click en "Create Credentials" > "OAuth 2.0 Client ID"
2. Application type: **Web application**
3. Name: `Telegram SaaS Platform`
4. Authorized redirect URIs:
   ```
   https://tudominio.com/api/v1/auth/callback/google
   ```
5. Click "Create"
6. Copia el **Client ID** y **Client Secret**

#### Paso 3: Configurar OAuth Consent Screen

1. Ve a "OAuth consent screen"
2. User Type: **Internal** (si es Google Workspace) o **External** (para cualquier cuenta Google)
3. App information:
   - App name: `Telegram SaaS Platform`
   - User support email: tu email
   - Developer contact: tu email
4. Scopes: Añade estos scopes (ya están en el código):
   - `openid`
   - `email`
   - `profile`
5. Test users (si es External): Añade los emails que usarás para login

#### Paso 4: Verificar Configuración en VPS

Añade las variables al `.env` del VPS:

```bash
# En tu VPS
cd /ruta/a/telegram_saas_platform
nano .env

# Añade estas líneas
GOOGLE_CLIENT_ID=123456789-abc123.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-xyz789abc...
GOOGLE_REDIRECT_URI=https://lab406.com/api/v1/auth/callback/google
JWT_SECRET_KEY=$(openssl rand -hex 32)  # Genera clave aleatoria
```

---

## Proceso de Instalación Limpia

### Paso 1: Eliminar Base de Datos Antigua (Si existe)

Si ya tienes una base de datos de la versión anterior:

```bash
# Opción 1: Eliminar y recrear DB completa
docker-compose down
docker volume rm telegram_saas_platform_postgres_data  # Ajusta nombre del volumen

# Opción 2: Conectar a PostgreSQL y eliminar/recrear database
docker-compose exec db psql -U postgres -c "DROP DATABASE IF EXISTS telegram_saas;"
docker-compose exec db psql -U postgres -c "CREATE DATABASE telegram_saas;"

# Opción 3: Si usas PostgreSQL nativo (sin Docker)
sudo -u postgres psql -c "DROP DATABASE IF EXISTS telegram_saas;"
sudo -u postgres psql -c "CREATE DATABASE telegram_saas;"
```

**⚠️ ADVERTENCIA:** Esto elimina TODOS los datos antiguos. Si necesitas backup:

```bash
# Solo si realmente necesitas backup de datos antiguos
pg_dump -U postgres -d telegram_saas > backup_version_antigua_$(date +%Y%m%d).sql
```

### Paso 2: Actualizar Código

```bash
# En el VPS
cd /ruta/a/telegram_saas_platform
git pull origin main  # o tu branch de producción

# O si subes por FTP/SFTP, sube todos los archivos
```

### Paso 3: Reconstruir Contenedores Docker

```bash
### Paso 4: Ejecutar Migraciones (Crear Estructura Completa)

Como la base de datos está vacía, las migraciones crearán **toda la estructura desde cero**:

```bash
# Opción 1: Dentro del contenedor de Docker
docker-compose exec app alembic upgrade head

# Opción 2: Si usas Poetry local
poetry run alembic upgrade head
```

**Migraciones que se ejecutarán (en orden):**

1. **`d10219718a46_initial_database_refactored.py`**
   - Crea estructura base completa:
     - `businesses` - Negocios de la plataforma
     - `business_schedules` - Horarios de negocio
     - `business_users` - Usuarios con roles (PLATFORM_ADMIN, OWNER, ADMIN, etc.)
     - `customers` - Clientes de Telegram
     - `services` - Servicios ofrecidos
     - `service_schedules` - Horarios específicos por servicio
     - `products` - Catálogo de productos
     - `knowledge_documents` - Documentos para RAG
     - `orders` - Órdenes de clientes
     - `appointments` - Sistema de citas base
     - `invitations` - Sistema de invitaciones

2. **`6d55e11ec7f3_add_employee_system_models.py`**
   - Añade sistema multi-empleados:
     - `employees` - Empleados del negocio
     - `employee_services` - Asignación de servicios a empleados
     - `employee_slots` - Horarios de trabajo de empleados
   - Actualiza `business_users` con OAuth (google_id, access_token, refresh_token)
   - Actualiza `appointments` con foreign key a `employees`

**Total de tablas creadas:** 15+ tablas con estructura completa
```

**Migraciones que se ejecutarán:**

1. `d10219718a46_initial_database_refactored.py` - Base de datos inicial (skip si ya existe)
2. `6d55e11ec7f3_add_employee_system_models.py` - **NUEVA**: Añade tablas de empleados

**Tablas nuevas creadas:**

- `employees` - Empleados del negocio
- `employee_services` - Asignación de servicios a empleados
- `employee_slots` - Horarios de trabajo de empleados
- `business_users` (actualizada) - Ahora incluye OAuth (google_id, access_token, refresh_token)

### Paso 5: Verificar Estado de Migraciones

```bash
# Verificar migraciones aplicadas
docker-compose exec app alembic current

# Deberías ver:
# 6d55e11ec7f3 (head)
```

### Paso 6: Crear Platform Admin Inicial

**⚠️ IMPORTANTE:** Este paso SOLO se hace la PRIMERA vez o si perdiste acceso

#### ¿Necesitas crear el primer admin?

Verifica si ya tienes platform admins:

```bash
# Opción 1: Consulta directa a PostgreSQL
docker-compose exec db psql -U postgres -d telegram_saas -c \
  "SELECT email, role FROM business_users WHERE role = 'PLATFORM_ADMIN';"

# Si retorna 0 filas, necesitas crear el primer admin
```

#### Crear primer Platform Admin

```bash
# 1. Asegúrate que bootstrap esté habilitado en .env
# ALLOW_BOOTSTRAP=true
# BOOTSTRAP_SECRET_KEY=tu_clave_secreta

# 2. Reinicia app para cargar variables
docker-compose restart app

# 3. Crea el primer admin
curl -X POST https://tudominio.com/api/v1/auth/bootstrap/platform-admin \
  -H "X-Bootstrap-Key: tu_clave_secreta" \
  -H "Content-Type: application/json" \
  -d '{
    "admin_email": "admin@lab406.com",
    "admin_name": "Admin Lab406",
    "business_name": "Lab406 Platform",
    "business_type": "SERVICE"
  }'

# Respuesta esperada:
# {
#   "message": "Platform admin created successfully",
#   "admin": {
#     "id": 1,
#     "email": "admin@lab406.com",
#     "role": "PLATFORM_ADMIN"
#   },
#   "business": {
#     "id": 1,
#     "name": "Lab406 Platform"
#   },
#   "next_steps": "..."
# }
```

#### ⚠️ DESHABILITAR Bootstrap después del primer uso

```bash
# 1. Edita .env
nano .env

# 2. Cambia esta línea
ALLOW_BOOTSTRAP=false

# 3. Reinicia app
docker-compose restart app
```
---         # Crear empleado genérico
            employee = EmployeeManagementService.create_employee(
                db=db,
                employee_data={
                    "business_id": business.id,
                    "first_name": "Empleado",
                    "last_name": "Principal",
                    "role": EmployeeRole.OTHER,
                    "status": EmployeeStatus.ACTIVE,
                    "bio": "Empleado generado automáticamente en migración",
                    "buffer_time_minutes": 0
                }
            )
            print(f"✅ Empleado creado para {business.name} (ID: {employee.id})")
    
    db.close()

if __name__ == "__main__":
    migrate_businesses()
```

**Ejecutar script:**

```bash
docker-compose exec app python scripts/migrate_businesses_to_fase5.py
```

---

## Verificación Post-Despliegue

### 1. Health Check

```bash
curl https://tudominio.com/health

# Esperado:
# {
#   "status": "healthy",
#   "mode": "webhook",
#   "database": "connected",
#   "redis": "connected",
#   "openai": "configured"
# }
```

### 2. Verificar OAuth

```bash
# Debe redirigir a Google
curl -L https://tudominio.com/api/v1/auth/login/google

# Si falla, revisa logs
docker-compose logs app | grep -i oauth
```

### 3. Verificar Migraciones

```bash
# Ver tablas creadas
docker-compose exec db psql -U postgres -d telegram_saas -c "\dt"

# Deberías ver:
# employees
# employee_services
# employee_slots
# business_users (actualizada)
```

### 4. Verificar Endpoints de Empleados

```bash
# Listar empleados (requiere autenticación)
curl https://tudominio.com/api/v1/employees/?business_id=1 \
  -H "Authorization: Bearer tu_token"
```

---

## Troubleshooting Común

### Error: "OAuth not configured"

**Causa:** Variables de Google OAuth faltantes

**Solución:**

```bash
# Verificar variables
docker-compose exec app env | grep GOOGLE

# Si están vacías, añade a .env:
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=https://tudominio.com/api/v1/auth/callback/google

# Reinicia
docker-compose restart app
```

### Error: "Bootstrap is disabled"

**Causa:** `ALLOW_BOOTSTRAP=false` pero necesitas crear admin

**Solución:**

```bash
# Solo si realmente necesitas crear admin
nano .env
# Cambia a ALLOW_BOOTSTRAP=true
### 3. Verificar Migraciones y Estructura

```bash
# Ver estado de migraciones
docker-compose exec app alembic current
# Esperado: 6d55e11ec7f3 (head)

# Ver historial completo
docker-compose exec app alembic history

# Ver tablas creadas
docker-compose exec db psql -U postgres -d telegram_saas -c "\dt"

# Deberías ver 15+ tablas:
# - businesses
# - business_schedules
# - business_users
# - customers
# - services
# - service_schedules
# - employees
# - employee_services
# - employee_slots
# - appointments
# - products
# - knowledge_documents
# - orders
# - invitations
# - alembic_version
```
```bash
# Forzar upgrade
docker-compose exec app alembic upgrade head

# Si falla, verificar estado
docker-compose exec app alembic current
docker-compose exec app alembic history
```

### Error: "Platform admin already exists"

**Causa:** Ya existe un platform admin

**Solución:**

No necesitas crear otro. Usa el endpoint de login normal:

```bash
# Login con Google
https://tudominio.com/api/v1/auth/login/google
```

### Cloudflare + Certificado Autofirmado

Si Google OAuth falla con SSL error:

1. Verifica que Cloudflare esté en modo **Full (strict)** o **Full**
2. Verifica que el Origin Certificate de Cloudflare esté instalado en VPS
3. Verifica que el redirect URI en Google Console sea **HTTPS**

```bash
# Verificar SSL en VPS
openssl s_client -connect localhost:443 -servername tudominio.com

# Debe mostrar certificado válido (Cloudflare Origin o Let's Encrypt)
```

---

## Rollback (Si algo sale mal)

### Opción 1: Rollback de Migraciones

### Error: "relation employees does not exist"

**Causa:** Migraciones no ejecutadas correctamente

**Solución:**

```bash
# 1. Verificar estado actual
docker-compose exec app alembic current

# 2. Si muestra versión anterior o vacío, forzar upgrade
docker-compose exec app alembic upgrade head

# 3. Si sigue fallando, verificar que la DB esté realmente vacía
docker-compose exec db psql -U postgres -d telegram_saas -c "SELECT tablename FROM pg_tables WHERE schemaname='public';"

# 4. Si hay tablas viejas, ELIMINAR TODO y empezar de nuevo
docker-compose exec db psql -U postgres -d telegram_saas -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
docker-compose exec app alembic upgrade head
```
# Restaurar base de datos
docker-compose up -d db
docker-compose exec db psql -U postgres -d telegram_saas < backup_antes_fase5_*.sql

# Volver a código anterior
git checkout <commit_anterior>
docker-compose build
docker-compose up -d
```

---

## Checklist de Despliegue

Usa este checklist durante el despliegue:

- [ ] 1. Backup de base de datos realizado
- [ ] 2. Google OAuth configurado en Google Console
- [ ] 3. Variables de entorno `.env` actualizadas (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, JWT_SECRET_KEY)
- [ ] 4. Código actualizado en VPS (`git pull` o subida manual)
- [ ] 5. Contenedores reconstruidos (`docker-compose build`)
- [ ] 6. Migraciones ejecutadas (`alembic upgrade head`)
- [ ] 7. Platform admin creado (si es primera vez)
- [ ] 8. Bootstrap deshabilitado (`ALLOW_BOOTSTRAP=false`)
- [ ] 9. Health check pasando (`/health`)
## Rollback (Si algo sale mal)

Como es instalación limpia, el rollback es simple:

### Opción 1: Empezar de Nuevo

```bash
# 1. Detener todo
docker-compose down

# 2. Eliminar base de datos
docker-compose up -d db
docker-compose exec db psql -U postgres -c "DROP DATABASE telegram_saas;"
docker-compose exec db psql -U postgres -c "CREATE DATABASE telegram_saas;"

# 3. Reintentar migraciones
docker-compose up -d
docker-compose exec app alembic upgrade head
```

### Opción 2: Rollback de Migraciones (Solo para testing)

```bash
# Volver a migración inicial
docker-compose exec app alembic downgrade d10219718a46

# Volver a base completamente vacía
docker-compose exec app alembic downgrade base

# Luego re-aplicar
## Checklist de Instalación Limpia

Usa este checklist durante el despliegue:

### Pre-requisitos
- [ ] 1. Google OAuth configurado en Google Console (redirect URI correcta)
- [ ] 2. Variables de entorno `.env` preparadas (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, JWT_SECRET_KEY, BOOTSTRAP_SECRET_KEY)
- [ ] 3. Certificado SSL configurado (Cloudflare + Origin Certificate)

### Instalación
- [ ] 4. Base de datos antigua eliminada (si existía)
- [ ] 5. Código actualizado en VPS (`git pull` o subida manual)
- [ ] 6. Contenedores reconstruidos (`docker-compose build --no-cache`)
- [ ] 7. Servicios iniciados (`docker-compose up -d`)
- [ ] 8. Migraciones ejecutadas correctamente (`alembic upgrade head` → 6d55e11ec7f3)
- [ ] 9. Verificación de tablas creadas (15+ tablas en PostgreSQL)

### Setup Inicial
- [ ] 10. Platform admin creado vía bootstrap endpoint
- [ ] 11. Login OAuth funcionando (`/api/v1/auth/login/google`)
- [ ] 12. Bootstrap deshabilitado (`ALLOW_BOOTSTRAP=false`)

### Validación
- [ ] 13. Health check pasando (`/health`)
- [ ] 14. Endpoints de empleados accesibles
- [ ] 15. Endpoints de servicios accesibles
- [ ] 16. Endpoints de citas accesibles
- [ ] 17. Webhooks de Telegram funcionando (si aplica)
- [ ] 18. Logs sin errores críticos

---

## Soporte y Logs

### Ver logs en tiempo real

```bash
# Todos los servicios
docker-compose logs -f

# Solo app
docker-compose logs -f app

# Solo errores OAuth
docker-compose logs app | grep -i "oauth\|google\|bootstrap"
```

### Logs críticos para auditoría

Busca estos logs después del despliegue:

```
✅ OAuth Google configurado exitosamente
🚨 BOOTSTRAP SUCCESSFUL: Platform admin created
✅ Database migration completed: 6d55e11ec7f3
```

---

## Próximos Pasos Post-Despliegue

1. **Invitar usuarios al negocio:**
   - Usa endpoint `/api/v1/invitations/` para invitar users
   - Los invitados harán login con Google OAuth

2. **Crear empleados y servicios:**
   - Usa endpoints `/api/v1/employees/` y `/api/v1/services/`
   - Asigna servicios a empleados con `/api/v1/employee-services/`

3. **Configurar horarios:**
   - Usa `/api/v1/employee-slots/` para horarios de cada empleado

4. **Probar sistema de citas:**
   - Usa `/api/v1/appointments/` para crear citas
   - Prueba conversacional booking via Telegram bot

5. **Monitorear:**
   - Revisa `/api/v1/appointments/stats/{business_id}` para métricas
   - Configura alertas para errores OAuth

---

## Referencias

- **Documentación OAuth:** `app/core/oauth.py`
- **Bootstrap endpoint:** `app/api/endpoints/auth.py` línea 509
- **Migraciones:** `alembic/versions/6d55e11ec7f3_add_employee_system_models.py`
- **Employee models:** `app/models/employee.py`
- **OAuth setup:** `docs/deployment/PRODUCTION_DEPLOYMENT.md` (sección OAuth)
