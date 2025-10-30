# 📋 SERVICIOS CREADOS Y PLAN DE MIGRACIÓN

## 🆕 SERVICIOS CREADOS

### 1. `CustomerService` (app/services/customer_service.py)
**Propósito**: Reemplaza `UserService` para clientes de Telegram que usan el bot.

**Funcionalidades principales**:
- ✅ `get_or_create_customer()` - Reemplaza `UserService.get_or_create_user()`
- ✅ `get_customer_by_telegram_id()` - Búsqueda por Telegram ID
- ✅ `update_customer_info()` - Actualizar datos del cliente (teléfono, email)
- ✅ `block_customer()` - Bloquear/desbloquear clientes
- ✅ `get_business_customers()` - Listar clientes de un negocio
- ✅ `update_conversation_state()` - Estado de conversación con el bot

**Modelo**: Usa `Customer` en lugar de `User`

### 2. `BusinessUserService` (app/services/business_user_service.py)
**Propósito**: Gestión de usuarios OAuth que administran negocios via WebApp.

**Funcionalidades principales**:
- ✅ `create_business_user()` - Crear usuario OAuth para un negocio
- ✅ `assign_user_to_business()` - Asignar usuario a negocio (MVP: 1 usuario = 1 negocio)
- ✅ `update_business_user_role()` - Cambiar rol del usuario
- ✅ `remove_user_from_business()` - Remover usuario (lo bloquea)
- ✅ `get_business_users()` - Listar usuarios del negocio
- ✅ `user_has_access_to_business()` - Verificar acceso con roles
- ✅ `get_platform_admins()` - Obtener admins de plataforma

**Modelo**: Usa `BusinessUser` (arquitectura MVP simplificada)

### 3. InvitationService ACTUALIZADO
**Cambios**: Actualizado para usar `BusinessUser` en lugar de `User` y `UserBusinessRole`.

## 🔄 MIGRACIONES REQUERIDAS

### ARCHIVOS A ELIMINAR:
```
❌ app/services/user_service.py
❌ app/services/user_business_service.py  
❌ app/models/user.py (después de migrar referencias)
❌ app/models/user_business_role.py (después de migrar referencias)
```

### REFERENCIAS A ACTUALIZAR:

#### 1. `telegram_service.py` (línea 535)
```python
# ANTES
from app.services.user_service import UserService
user_service = UserService()
user = user_service.get_or_create_user(db, telegram_user, bot_instance.business_id)

# DESPUÉS  
from app.services.customer_service import CustomerService
customer = CustomerService.get_or_create_customer(db, telegram_user, bot_instance.business_id)
```

#### 2. `product_management_service.py` (línea 141)
```python
# ANTES
from .user_service import UserService
user = UserService.get_or_create_user(db, telegram_user, bot_instance.business_id)
if not user.can_manage_products():

# DESPUÉS
# Los customers no gestionan productos - solo admins vía webapp
# Esta validación debe moverse a BusinessUser/webapp o eliminarse
# Los comandos de productos por Telegram deben ser solo para admins autenticados
```

#### 3. `user_management.py` (línea 23)  
```python
# ANTES
from ...services.user_service import UserService
user = UserService.promote_user(...)

# DESPUÉS
from ...services.business_user_service import BusinessUserService
# Refactorizar para usar BusinessUser.role en lugar de promover usuarios Telegram
```

#### 4. `webapp.py` (línea 63)
```python
# ANTES
from app.services.user_business_service import UserBusinessService
user_businesses = user_business_service.get_accessible_businesses_for_user(db, current_user)

# DESPUÉS
# Con MVP 1-usuario-1-negocio es más simple:
business = db.query(Business).filter(Business.id == business_user.business_id).first()
# O si necesitas múltiples negocios para platform admins:
if business_user.can_access_any_business():
    businesses = db.query(Business).all()  # Todos los negocios
else:
    businesses = [business_user.business]  # Solo su negocio
```

#### 5. `admin.py` (línea 100)
```python
# ANTES  
assignment = UserBusinessService.assign_user_to_business(...)

# DESPUÉS
from app.services.business_user_service import BusinessUserService
business_user = BusinessUserService.assign_user_to_business(
    db=db,
    email=user_email,
    business_id=business_id,
    role=role,
    assigned_by_user_id=current_user_id
)
```

## ⚠️ CONSIDERACIONES IMPORTANTES

### 1. **Arquitectura Simplificada MVP**
- `Customer`: Solo para clientes Telegram (sin roles complejos)
- `BusinessUser`: Solo para admins OAuth (1 usuario = 1 negocio)
- No más `UserBusinessRole` bridge table

### 2. **Gestión de Usuarios de Negocio**
**Pregunta clave**: ¿Necesitas agregar múltiples usuarios a un negocio?

**SI SÍ**:
- ✅ Usa `BusinessUserService.assign_user_to_business()`
- ✅ Sistema de invitaciones funciona con el servicio actualizado
- ✅ Puedes cambiar roles con `update_business_user_role()`

**Para invitar usuarios**:
```python
# 1. Crear invitación (ya funciona)
invitation = InvitationService.create_invitation(
    db=db,
    business_id=business_id,
    role=BusinessRole.ADMIN,
    email="nuevo@usuario.com"
)

# 2. El usuario acepta (ya funciona con BusinessUser)
success, message, business_user = InvitationService.accept_invitation(
    db=db,
    token=invitation.token,
    user_id=business_user_id
)
```

### 3. **Comandos de Telegram**
Los comandos administrativos de Telegram (como gestión de productos) deberían:
- ❌ NO usar validación de usuarios Telegram 
- ✅ Ser solo para super-admins o moverse completamente a WebApp
- ✅ O requerir autenticación OAuth previa

### 4. **Testing**
Después de la migración, testear:
- ✅ Registro de nuevos customers via Telegram (/start)
- ✅ Sistema de invitaciones para BusinessUsers
- ✅ WebApp dashboard y acceso a negocios
- ✅ Comandos administrativos (si los mantienes)

## 🚀 PRÓXIMOS PASOS

1. **Hacer las 5 migraciones** listadas arriba
2. **Eliminar** `user_service.py` y `user_business_service.py`
3. **Eliminar** modelo `User` (después de verificar que no hay referencias)
4. **Testear** funcionalidad básica
5. **Proceder** con cualquier refactoring adicional

## 💡 RECOMENDACIÓN FINAL

Los servicios que creé son **MVP-ready** y cubren:
- ✅ Gestión completa de customers (Telegram)
- ✅ Gestión completa de business users (OAuth) 
- ✅ Sistema de invitaciones actualizado
- ✅ Arquitectura simplificada pero extensible

**Tu pregunta sobre agregar usuarios a negocios**: ✅ **SÍ está cubierto** por `BusinessUserService` y el sistema de invitaciones actualizado.