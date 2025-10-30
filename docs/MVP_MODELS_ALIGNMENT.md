# Directivas para Alineación de Modelos MVP

## Telegram SaaS Platform - Estructura Simplificada de Modelos

**Fecha:** 29 de Octubre, 2025  
**Propósito:** Definir directivas claras para mantener la consistencia y simplicidad en los modelos `Business`, `BusinessUser` y `Customer` según los principios del MVP.

---

## Principios Fundamentales del MVP

### 1. Separación Clara de Responsabilidades

**CUSTOMER (Clientes de Telegram):**
- **Propósito:** Usuarios finales que interactúan ÚNICAMENTE vía Telegram Bot
- **Acceso:** NINGÚN acceso a WebApp o funciones administrativas
- **Alcance:** Solo conversaciones, consultas y uso del bot para el negocio específico

**BUSINESS_USER (Administradores de WebApp):**
- **Propósito:** Gestores del negocio que administran desde la WebApp
- **Acceso:** WebApp completa para gestión del negocio asignado
- **Alcance:** Un usuario = un negocio (excepto Platform Admins)

**BUSINESS (Entidad Central):**
- **Propósito:** Contenedor de toda la lógica y datos del negocio
- **Relaciones:** Hub central que conecta customers, business_users, productos, servicios, etc.

---

## Estructura Actual vs. Objetivo MVP

### Business Model - ✅ CORRECTO
```python
class Business(Base):
    # Información básica del negocio
    # Configuración de bots (Telegram/Instagram)
    # Configuración de notificaciones
    # Relaciones con: products, services, schedules, users, orders, appointments, customers
```

**Estado:** El modelo Business está correctamente estructurado como hub central.

### BusinessUser Model - ✅ MAYORMENTE CORRECTO
```python
class BusinessUser(Base):
    # OAuth Google únicamente
    # business_id (FK) - UN negocio por usuario
    # role: BusinessRole (owner/admin/employee)
    # platform_role: PlatformRole (platform_admin/business_user)
```

**Estado:** Estructura correcta, pero requiere validación de relaciones.

### Customer Model - ⚠️ REQUIERE ALINEACIÓN
```python
class Customer(Base):
    # Información de Telegram
    # business_id (FK) - Pertenece a UN negocio
    # NO debe tener roles de negocio
    # NO debe tener acceso a WebApp
```

**Estado:** Falta relación en Business model y posibles campos innecesarios.

---

## Directivas de Alineación

### 1. Modelo Business

#### ✅ Mantener Como Está:
- Todas las configuraciones actuales
- Relaciones existentes con productos, servicios, citas, etc.

#### ✅ Ajustes Requeridos:
- **AGREGAR:** Relación con `customers`
- **RENOMBRAR:** `users` → `business_users` para claridad
- **VALIDAR:** Todas las relaciones back_populates

```python
# Business.py - Ajustes en relaciones:
business_users = relationship("BusinessUser", back_populates="business", cascade="all, delete-orphan")
customers = relationship("Customer", back_populates="business", cascade="all, delete-orphan")
```

### 2. Modelo BusinessUser

#### ✅ Mantener Como Está:
- Estructura OAuth Google
- business_id (FK) - Un usuario = un negocio
- BusinessRole y PlatformRole
- Métodos de verificación de permisos

#### ✅ Ajustes Requeridos:
- **VALIDAR:** back_populates debe ser `business_users` (no `users`)
- **MANTENER:** Lógica de roles simplificada para MVP
- **ASEGURAR:** Un BusinessUser solo puede administrar UN negocio (excepto Platform Admins)

```python
# BusinessUser.py - Validar relación:
business = relationship("Business", back_populates="business_users")
```

### 3. Modelo Customer

#### ✅ Mantener Como Está:
- Información básica de Telegram (telegram_user_id, username, names)
- business_id (FK) - Pertenece a UN negocio
- Constraint unique (business_id, telegram_user_id)
- Información de contacto opcional (phone, email)

#### ⚠️ Ajustes Requeridos:
- **AGREGAR:** back_populates correcto en Business
- **EVALUAR:** Si `conversation_state` y `last_message_id` son necesarios (pueden manejarse en Redis)
- **MANTENER:** Sin roles de negocio (solo customers que usan el bot)

```python
# Customer.py - Validar relación:
business = relationship("Business", back_populates="customers")
```

---

## Reglas de Negocio MVP

### 1. Acceso y Permisos

#### Customers (Telegram):
- **PUEDEN:** Usar bot, hacer consultas, agendar citas, hacer pedidos
- **NO PUEDEN:** Acceder a WebApp, administrar nada, ver otros customers

#### BusinessUsers (WebApp):
- **BUSINESS_USER + BusinessRole.OWNER/ADMIN:** Administración completa de SU negocio
- **BUSINESS_USER + BusinessRole.EMPLOYEE:** Acceso limitado a SU negocio
- **PLATFORM_ADMIN:** Acceso a TODOS los negocios + gestión de plataforma

### 2. Relaciones Uno-a-Muchos

```
Business (1) ←→ (N) Customers     # Un negocio tiene muchos clientes Telegram
Business (1) ←→ (N) BusinessUsers # Un negocio tiene varios administradores WebApp
Business (1) ←→ (N) Products      # Un negocio tiene muchos productos
Business (1) ←→ (N) Services      # Un negocio tiene muchos servicios
Business (1) ←→ (N) Appointments  # Un negocio tiene muchas citas
```

### 3. Constraints Importantes

#### Customer Constraints:
- `UNIQUE(business_id, telegram_user_id)` - Un cliente Telegram por negocio
- `customer.business_id` - Siempre debe existir

#### BusinessUser Constraints:
- `UNIQUE(google_id)` - Un usuario OAuth único en toda la plataforma
- `UNIQUE(email)` - Un email único en toda la plataforma
- `business_id` - Siempre debe existir (excepto Platform Admins que pueden acceder a todos)

---

## Acciones Requeridas para Alineación

### 1. Inmediatas (Modelos)
- [ ] Agregar relación `customers` en Business model
- [ ] Renombrar `users` → `business_users` en Business model
- [ ] Validar todas las relaciones back_populates
- [ ] Verificar que Customer no tenga lógica de roles administrativos

### 2. Validación (Servicios)
- [ ] Asegurar que Customer services NO permiten operaciones administrativas
- [ ] Verificar que BusinessUser services validen business_id correcto
- [ ] Confirmar que Platform Admins pueden acceder a cualquier negocio

### 3. API Endpoints
- [ ] Customer endpoints: Solo lectura de datos propios
- [ ] BusinessUser endpoints: Solo gestión de su negocio asignado
- [ ] Platform Admin endpoints: Acceso total según platform_role

### 4. Frontend (WebApp)
- [ ] Solo BusinessUsers pueden acceder a WebApp
- [ ] Customers NO deben tener rutas de WebApp
- [ ] Platform Admins ven selector de negocios

---

## Validaciones de Integridad

### Migraciones de Base de Datos
- [ ] Migración para agregar relación `customers` en Business
- [ ] Migración para renombrar `users` → `business_users` si es necesario
- [ ] Validar que todas las FKs existen y son consistentes

### Tests de Validación
- [ ] Test: Customer no puede acceder a funciones administrativas
- [ ] Test: BusinessUser solo puede gestionar su negocio asignado
- [ ] Test: Platform Admin puede acceder a cualquier negocio
- [ ] Test: Relaciones back_populates funcionan correctamente

---

## Resultado Esperado

### Estructura Final MVP:
1. **Business:** Hub central con todas las relaciones correctas
2. **Customer:** Usuarios finales de Telegram, sin permisos administrativos
3. **BusinessUser:** Administradores WebApp con acceso a un negocio específico
4. **Platform Admin:** Super-usuarios con acceso total

### Beneficios de la Alineación:
- **Simplicidad:** Roles y permisos claros
- **Seguridad:** Separación total entre customers y business_users
- **Escalabilidad:** Estructura preparada para crecer sin complexity
- **Mantenibilidad:** Código limpio y predecible

---

**IMPORTANTE:** Este documento debe ser implementado gradualmente, validando cada cambio en development antes de production. La prioridad es mantener la funcionalidad actual mientras se simplifica la estructura.