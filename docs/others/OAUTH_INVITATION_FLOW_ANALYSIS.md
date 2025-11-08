# Análisis del Flujo de Autenticación OAuth y Sistema de Invitaciones

## Telegram SaaS Platform - Flujo Actual de Usuarios e Invitaciones

**Fecha:** 29 de Octubre, 2025  
**Archivo Analizado:** `app/api/endpoints/auth.py` - Endpoint `/callback/google`  
**Servicios Relacionados:** `AuthService`, `InvitationService`

---

## 🔍 Resumen del Flujo Actual

El sistema maneja **3 tipos de usuarios** que inician sesión OAuth con Google:

1. **👥 Usuarios Existentes:** Ya registrados en la plataforma
2. **📧 Usuarios Nuevos con Invitación:** Llegan via link de invitación
3. **🆕 Usuarios Nuevos sin Invitación:** Registro libre (MVP)

---

## 📋 Flujo Detallado del Endpoint `/callback/google`

### 1. **Validación Inicial OAuth**
```python
# Validaciones básicas
✅ Verificar que no haya error en OAuth
✅ Verificar que existe código de autorización
✅ Intercambiar código por token y obtener user_info
✅ Validar que email esté verificado con Google
```

### 2. **Detección de Invitación Pendiente**
```python
# Buscar token de invitación en sesión
if hasattr(request, 'session'):
    pending_token = request.session.get('pending_invitation_token')
    if pending_token:
        # Validar invitación y obtener business_id
        is_valid, message, invitation = InvitationService.validate_invitation(db, pending_token)
        if is_valid and invitation:
            business_id = invitation.business_id  # ✅ Business ID para nuevo usuario
```

**Estado después de esta fase:**
- `business_id = None` → Usuario sin invitación
- `business_id = X` → Usuario tiene invitación válida para negocio X

### 3. **Determinar Tipo de Usuario**
```python
# Buscar usuario existente por google_id O email
existing_user = db.query(BusinessUser).filter(
    (BusinessUser.google_id == user_info["google_id"]) | 
    (BusinessUser.email == user_info["email"])
).first()
```

**Casos posibles:**
- `existing_user = True` → **Usuario Existente**
- `existing_user = False + business_id = X` → **Usuario Nuevo con Invitación**
- `existing_user = False + business_id = None` → **Usuario Nuevo sin Invitación**

---

## 🚀 Tipos de Usuario y Acciones

### **Caso 1: 👥 Usuario Existente**
```python
if existing_user:
    # ✅ Actualizar información del usuario existente
    user = AuthService.create_or_get_oauth_user(db, user_info)
    # ❌ NO se cambia business_id (mantiene su negocio original)
```

**Características:**
- ✅ Mantiene su `business_id` original
- ✅ Actualiza datos desde Google (nombre, avatar, etc.)
- ✅ Conserva su rol existente
- ⚠️ **LIMITACIÓN:** No puede cambiar de negocio via OAuth

---

### **Caso 2: 📧 Usuario Nuevo con Invitación Válida**
```python
elif business_id:
    # ✅ Crear usuario nuevo asignado al negocio de la invitación
    user = AuthService.create_or_get_oauth_user(db, user_info, business_id)
```

**Características:**
- ✅ Se crea con `business_id` de la invitación
- ✅ Rol inicial: `BusinessRole.OWNER` (default del AuthService)
- ✅ El rol puede ser actualizado después por `InvitationService.accept_invitation()`
- ✅ Platform role: `PlatformRole.BUSINESS_USER`

---

### **Caso 3: 🆕 Usuario Nuevo sin Invitación (MVP)**
```python
else:
    # Pagina de error
    return templates.TemplateResponse(
                "error.html",
                {
                    "request": request,
                    "error": "Para acceder a la plataforma necesitas ser invitado por un administrador. Contacta con el equipo de Lab406 para obtener acceso.",
                    "error_code": 403
                },
                status_code=403
            )
```

**Características:**
- ❌ Actualmente NO se permite registro libre
- ❌ Usuario recibe página de error solicitando invitación

---

## 🔄 Procesamiento Post-Creación de Usuario

### **Generación de Tokens JWT**
```python
# ✅ Crear tokens para cualquier tipo de usuario
token_response = AuthService.create_tokens_for_user(db, user)
```

### **Procesamiento de Invitación Pendiente**
```python
if hasattr(request, 'session'):
    pending_token = request.session.get('pending_invitation_token')
    if pending_token:
        # ✅ Intentar procesar la invitación automáticamente
        success, message, assignment = InvitationService.accept_invitation(
            db, pending_token, user.id
        )
        
        if success:
            # ✅ Redirigir al dashboard del negocio específico
            business_id = assignment.business_id
            next_url = f"/webapp/dashboard?business_id={business_id}&success={message}"
            # ✅ Limpiar token de sesión
            del request.session['pending_invitation_token']
```

**Estados posibles:**
- ✅ **Invitación procesada:** Usuario redirigido al negocio específico
- ❌ **Error en invitación:** Usuario redirigido al dashboard con error

---

## 📨 Flujo de Invitaciones - Endpoint `/invite/accept`

### **Entrada: Usuario Recibe Link de Invitación**
```
GET /api/v1/auth/invite/accept?token=ABC123XYZ
```

### **Validación de Invitación**
```python
# ✅ Validar que la invitación existe y es válida
is_valid, message, invitation = InvitationService.validate_invitation(db, token)

# Estados posibles:
# ❌ "Invitación no encontrada"
# ❌ "Esta invitación ya ha sido utilizada"
# ❌ "Esta invitación ha sido desactivada"
# ❌ "Esta invitación ha expirado"
# ❌ "El negocio asociado a esta invitación ya no existe"
# ✅ "Invitación válida"
```

### **Verificación de Autenticación**
```python
# Buscar usuario autenticado en sesión
user = None
if hasattr(request, 'session'):
    session_token = request.session.get('access_token')
    if session_token:
        # Intentar verificar JWT y obtener usuario
```

**Flujos según estado de autenticación:**

#### **👤 Usuario NO Autenticado**
```python
if not user:
    # ✅ Guardar token en sesión para procesar después
    request.session['pending_invitation_token'] = token
    
    # ✅ Redirigir a login OAuth
    return RedirectResponse(url="/api/v1/auth/login", status_code=302)
```

#### **👤 Usuario YA Autenticado**
```python
# ✅ Procesar invitación inmediatamente
success, message, assignment = InvitationService.accept_invitation(db, token, user.id)

if success:
    # ✅ Redirigir al dashboard del negocio específico
    return RedirectResponse(
        url=f"/webapp/dashboard?business_id={business_id}&success={message}"
    )
else:
    # ❌ Redirigir con error
    return RedirectResponse(url=f"/webapp/dashboard?error={message}")
```

---

## ⚙️ Lógica del `InvitationService.accept_invitation()`

### **Restricción MVP: 1 Usuario = 1 Negocio**
```python
# ✅ Verificar si el usuario ya está en el negocio
if business_user.business_id == invitation.business_id:
    # Caso 1: Mismo negocio - actualizar rol si es diferente
    if business_user.role != invitation.role:
        business_user.role = invitation.role  # ✅ Actualizar rol
        return True, f"Rol actualizado a {invitation.role.value}"
    else:
        return True, f"Ya tienes el rol {invitation.role.value} en este negocio"
else:
    # Caso 2: Diferente negocio - RECHAZAR
    return False, "Ya estás asignado a otro negocio. Un usuario solo puede administrar un negocio."
```

**Importante:** En el MVP actual, un usuario NO puede cambiar de negocio via invitaciones.

---

## 🔧 Flujos de Redirección

### **URLs de Redirección Exitosa**
- **Login normal:** `/webapp/dashboard`
- **Con invitación:** `/webapp/dashboard?business_id={id}&success={message}`
- **Logout:** `/api/v1/welcome`

### **URLs de Redirección con Error**
- **Invitación inválida:** `/api/v1/auth/login?error=invalid_invitation&message={message}`
- **Error OAuth:** `/api/v1/auth/login?error=server_error&message=Error procesando invitación`
- **Error invitación:** `/webapp/dashboard?error={message}`

---

## 🚨 Problemas Identificados

### **2. Inconsistencia en Atributos de Business**
- El código usa `is_active=True` pero el modelo tiene `status=BusinessStatus.ACTIVE`

### **4. Gestión de Sesión Incompleta**
- Se asume que `request.session` existe pero puede no estar disponible
- No hay fallback si la sesión no está configurada

---

## 💡 Recomendaciones para Alineación MVP

### **2. Restricción de 1 Usuario = 1 Negocio**
- ✅ La lógica actual es correcta para MVP
- ✅ Los Platform Admins pueden acceder a múltiples negocios

### **3. Procesamiento de Invitaciones**
- ✅ El flujo de guardar token en sesión es correcto
- ✅ El procesamiento automático post-OAuth es eficiente

### **4. Correcciones Necesarias**
3. Agregar validación de sesión más robusta
4. Considerar logging más detallado para debugging

---

## 📝 Conclusión

**El flujo actual es sólido y funcional para un MVP**, con las siguientes características:

✅ **Fortalezas:**
- Manejo de 3 tipos de usuarios bien definido
- Sistema de invitaciones robusto con validaciones
- Restricción MVP de 1 usuario = 1 negocio bien implementada

⚠️ **Áreas de Mejora:**
- Mejorar gestión de sesiones
- Documentar mejor los flujos de error

**Estado General:** ✅ **Producción Ready con correcciones menores**