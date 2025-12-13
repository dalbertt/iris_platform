# Guía de Despliegue a Producción - VPS

## 📋 Índice
1. [Subir cambios al VPS](#1-subir-cambios-al-vps)
2. [Limpieza y resincronización de ChromaDB](#2-limpieza-y-resincronización-de-chromadb)
3. [Invitar al dueño del negocio](#3-invitar-al-dueño-del-negocio)
4. [Verificación post-despliegue](#4-verificación-post-despliegue)

---

## 1. Subir Cambios al VPS

### 1.1 Commit y Push de Cambios
```bash
# En tu máquina local
git add .
git commit -m "feat: optimización RAG con categorías + tools con rangos de fechas"
git push origin main
```

### 1.2 Actualizar el VPS
```bash
# Conectar al VPS
ssh user@tu-vps-ip

# Ir al directorio del proyecto
cd /path/to/telegram_saas_platform

# Pull de cambios
git pull origin main

# Reconstruir contenedores con nuevos cambios
docker-compose down
docker-compose up --build -d

# Verificar que los contenedores están corriendo
docker-compose ps
```

**Archivos clave modificados:**
- `app/models/service.py` - Campo `category_name`
- `app/services/rag_service.py` - Categorías en business docs + nombres de colecciones
- `app/services/retrieval_strategy.py` - Priorización de business docs
- `app/services/unified_conversation_with_tools.py` - Sin análisis duplicado + 10 iteraciones
- `app/services/openai_tools_service.py` - `get_available_slots` con rangos de fechas
- `app/api/endpoints/service_management.py` - Normalización de categorías
- `scripts/cleanup_and_resync_chromadb.py` - Script de limpieza
- `scripts/add_category_names_to_services.py` - Script para asignar categorías

---

## 2. Limpieza y Resincronización de ChromaDB

### 2.1 Preparar el Script

El script ya está en `scripts/cleanup_and_resync_chromadb.py`. Asegúrate de que está en el VPS.

### 2.2 Ejecutar Limpieza

```bash
# En el VPS, ir al directorio del proyecto
cd /opt/telegram_saas/telegram_saas_platform

# Verificar que el script existe en el host
ls -la scripts/cleanup_and_resync_chromadb.py

# OPCIÓN 1: Copiar script al contenedor y ejecutar
docker compose cp scripts/cleanup_and_resync_chromadb.py app:/app/cleanup_chromadb.py
echo "SI" | docker compose exec -T app python /app/cleanup_chromadb.py

# OPCIÓN 2: Ejecutar con pipe desde el host (más directo)
echo "SI" | docker compose exec -T app python - < scripts/cleanup_and_resync_chromadb.py

# OPCIÓN 3: Ejecutar interactivamente (pedirá confirmación manual)
docker compose cp scripts/cleanup_and_resync_chromadb.py app:/app/
docker compose exec app python /app/cleanup_and_resync_chromadb.py
# Escribir: SI

# NOTA: Si usas docker-compose antiguo (con guión), reemplaza "docker compose" por "docker-compose"
```

**⚠️ IMPORTANTE:** Este script hará lo siguiente:
1. ✅ Eliminará **TODO** el directorio `chroma_db/business_1/`
2. ✅ Re-creará las colecciones con nombres correctos:
   - `business_docs_1/` (antes: `businesss_1/`)
   - `knowledge_docs_1/` (antes: `knowledges_1/`)
   - `services_1/`
   - `employees_1/`
3. ✅ Re-sincronizará desde PostgreSQL:
   - Datos del negocio con resumen de categorías
   - Servicios individuales
   - Empleados
   - Documentos de conocimiento

### 2.3 Verificar Resultado

```bash
# Verificar estructura de ChromaDB
docker compose exec app ls -la chroma_db/business_1/

# Deberías ver:
# business_docs_1/
# knowledge_docs_1/
# services_1/
# employees_1/

# Ver logs del contenedor para confirmar sincronización
docker compose logs -f app | grep -i "chroma\|sync\|rag"
```

---

## 3. Invitar al Dueño del Negocio

### 3.1 Sistema de Invitaciones

El sistema de invitaciones permite crear enlaces únicos y seguros para que usuarios se registren y accedan a la webapp de administración.

**Características:**
- ✅ Token único y seguro (URL-safe, 43 caracteres)
- ✅ Fecha de expiración configurable (default: 7 días)
- ✅ Restricción por email (opcional)
- ✅ Uso único (no reutilizable)
- ✅ Roles: OWNER, ADMIN, EMPLOYEE

### 3.2 Crear Invitación para el Dueño

**Método 1: API Directa (Sin Autenticación)**

```bash
# Desde tu máquina local o desde el VPS
curl -X POST "https://tu-dominio.com/api/v1/admin/create-invite" \
  -H "Content-Type: application/json" \
  -d '{
    "business_id": 1,
    "role": "owner",
    "email": "dueno@negocio.com",
    "expires_in_days": 30
  }'

# Respuesta esperada:
{
  "success": true,
  "message": "Enlace de invitación creado exitosamente para [Nombre del Negocio]",
  "invitation_link": "https://tu-dominio.com/api/v1/auth/accept-invite?token=XXXXXXXXXXXXXXXXXXX",
  "token": "XXXXXXXXXXXXXXXXXXX",
  "business_id": 1,
  "business_name": "[Nombre del Negocio]",
  "role": "owner",
  "expires_at": "2025-01-12T12:00:00+00:00",
  "email": "dueno@negocio.com"
}
```

**Método 2: Desde el Contenedor Docker (Producción)**

```bash
# Conectar al contenedor
docker-compose exec app python

# En el shell de Python:
from app.database import get_database
from app.services.invitation_service import InvitationService
from app.models.business_user import BusinessRole

db = next(get_database())

invitation = InvitationService.create_invitation(
    db=db,
    business_id=1,
    role=BusinessRole.OWNER,
    email="dueno@negocio.com",
    expires_in_days=30
)

link = InvitationService.generate_invitation_link(invitation)
print(f"\n✅ ENLACE DE INVITACIÓN:\n{link}\n")

db.close()
exit()
```

### 3.3 Enviar Enlace al Dueño

Una vez generado el enlace, envíalo al dueño del negocio:

**Plantilla de Email:**

```
Asunto: Invitación para administrar [Nombre del Negocio]

Hola,

Te invitamos a acceder a la plataforma de administración para [Nombre del Negocio].

🔗 Enlace de acceso:
https://tu-dominio.com/api/v1/auth/accept-invite?token=XXXXXXXXXXXXXXXXXXX

Este enlace:
✅ Es personal e intransferible
✅ Expira el [FECHA]
✅ Solo puede usarse una vez
✅ Te dará acceso como PROPIETARIO

Pasos:
1. Haz clic en el enlace
2. Regístrate con Google/GitHub o crea una cuenta
3. Serás redirigido automáticamente al panel de administración

¿Necesitas ayuda? Responde este email.

Saludos
```

### 3.4 Flujo del Usuario al Aceptar

1. Usuario hace clic en el enlace
2. Es redirigido a `/api/v1/auth/accept-invite?token=XXX`
3. Si NO está autenticado: se le pide login/registro
4. Después de autenticarse: se acepta la invitación automáticamente
5. Se crea el `BusinessUser` con rol OWNER
6. Se redirige a `/webapp/dashboard/{business_id}`

### 3.5 Roles Disponibles

```python
# BusinessRole enum
OWNER    # Propietario - acceso total
ADMIN    # Administrador - gestión completa excepto cambios críticos
EMPLOYEE # Empleado - acceso limitado según permisos
```

---

## 4. Verificación Post-Despliegue

### 4.1 Verificar ChromaDB
```bash
# Test RAG desde contenedor
docker-compose exec app python

from app.services.rag_service import query_rag_pipeline
result = query_rag_pipeline(
    user_message="¿Qué servicios ofrecen?",
    business_id=1
)
print(result)
exit()
```

**Respuesta esperada:** Resumen de categorías (no lista de servicios individuales)

### 4.2 Verificar Tools
```bash
# Consultar horarios de la próxima semana
# Enviar mensaje al bot de Telegram: "Quiero horarios para extensiones la próxima semana"

# Ver logs del contenedor
docker-compose logs -f app | grep -i "tools\|get_available_slots"

# Deberías ver 1 sola llamada a get_available_slots con date_from/date_to
# NO 5-7 llamadas individuales
```

### 4.3 Verificar Webapp Admin
```bash
# Abrir en navegador
https://tu-dominio.com/webapp/dashboard/1

# Si aún no hay usuario OWNER:
# 1. Crear invitación (sección 3.2)
# 2. Enviar enlace al dueño
# 3. Esperar que complete registro
```

### 4.4 Healthchecks
```bash
# Verificar salud de la API
curl https://tu-dominio.com/health

# Respuesta esperada:
{
  "status": "healthy",
  "timestamp": "2025-12-13T12:00:00Z",
  "mode": "webhook",
  "database": "connected",
  "redis": "connected"
}
```

---

## 5. Troubleshooting

### ChromaDB no sincroniza
```bash
# Ver logs detallados
docker-compose logs -f app | grep -i "chroma"

# Reintentar manualmente
docker-compose exec app python
from app.services.rag_service import initialize_vector_db_for_business
initialize_vector_db_for_business(business_id=1)
exit()
```

### Invitación no funciona
```bash
# Verificar en base de datos
docker-compose exec db psql -U postgres -d telegram_saas

SELECT id, token, business_id, role, email, is_active, is_used, expires_at 
FROM invitations 
ORDER BY created_at DESC 
LIMIT 5;

# Si la invitación expiró o se usó, crear una nueva
```

### Bot no responde correctamente
```bash
# Verificar logs del bot
docker-compose logs -f app | grep -i "telegram\|bot"

# Reiniciar webhook
curl -X POST "https://tu-dominio.com/api/v1/telegram/setup-webhooks"
```

### Errores de permisos
```bash
# Verificar permisos de chroma_db
ls -la chroma_db/
sudo chown -R 1000:1000 chroma_db/  # Ajustar según tu setup
```

---

## 6. Monitoreo Continuo

### Logs en Tiempo Real
```bash
# Ver todos los logs
docker-compose logs -f

# Solo app
docker-compose logs -f app

# Filtrar por palabra clave
docker-compose logs -f app | grep -i "error\|warning"
```

### Métricas de ChromaDB
```bash
# Tamaño de colecciones
docker-compose exec app python

from app.services.rag_service import RAGService
rag = RAGService(business_id=1)
print(rag.vector_store.get_collection("services_1").count())
print(rag.vector_store.get_collection("employees_1").count())
exit()
```

### Estado de Invitaciones
```bash
# Invitaciones activas
docker-compose exec db psql -U postgres -d telegram_saas -c "
SELECT id, business_id, role, email, is_active, is_used, expires_at 
FROM invitations 
WHERE is_active = true AND is_used = false 
ORDER BY expires_at;
"
```

---

## 7. Checklist Final

- [ ] Git push de todos los cambios
- [ ] Pull en el VPS
- [ ] `docker-compose up --build -d`
- [ ] Ejecutar `cleanup_and_resync_chromadb.py` (SI para confirmar)
- [ ] Verificar estructura de ChromaDB (`business_docs_1`, `knowledge_docs_1`, etc.)
- [ ] Ejecutar script de categorías si hay servicios sin categoría
- [ ] Crear invitación OWNER para el dueño
- [ ] Enviar enlace de invitación por email
- [ ] Verificar que el bot responde con categorías generales
- [ ] Probar flujo de appointments con rangos de fechas
- [ ] Verificar webapp admin con usuario OWNER

---

## 8. Contactos de Soporte

- **Logs del Sistema**: `docker-compose logs -f app`
- **Base de Datos**: `docker-compose exec db psql -U postgres -d telegram_saas`
- **Python Shell**: `docker-compose exec app python`
- **Documentación**: `/docs` en el proyecto

---

**Última Actualización**: 2025-12-13  
**Versión**: 1.0.0
