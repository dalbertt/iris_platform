# PLAN DE IMPLEMENTACIÓN: Google OAuth Authentication - Telegram SaaS Platform

## 🎯 OBJETIVO PRINCIPAL
Implementar un sistema de autenticación seguro utilizando Google OAuth para que los administradores de negocio puedan acceder de manera segura a la webapp de gestión, manteniendo el aislamiento multi-tenant y la seguridad empresarial.

## 📋 ARQUITECTURA DE SEGURIDAD OBJETIVO
- **Multi-tenant Security**: Cada usuario solo accede a los negocios donde tiene permisos
- **Google OAuth 2.0**: Autenticación delegada sin manejo de contraseñas
- **JWT Sessions**: Tokens seguros con expiración automática
- **Role-Based Access**: OWNER, ADMIN, EMPLOYEE con permisos diferenciados
- **Webapp Protection**: Todas las rutas `/webapp/` protegidas por autenticación

## 🛠️ PLAN DE DESARROLLO ESTRUCTURADO

### **FASE 1: Configuración Google Cloud Console [FOUNDATION]**
**Objetivo**: Configurar proyecto y credenciales OAuth en Google Cloud
**Duración**: 30-45 minutos
**Entregables**:
- [ ] Crear proyecto en Google Cloud Console
- [ ] Habilitar Google OAuth 2.0 API
- [ ] Configurar pantalla de consentimiento OAuth
- [ ] Generar Client ID y Client Secret
- [ ] Configurar URLs de redirect autorizadas
- [ ] Documentar credenciales en .env

**Criterios de Éxito**:
- Proyecto Google Cloud activo con OAuth habilitado
- Credenciales generadas y documentadas
- URLs de redirect configuradas para desarrollo y producción

**🚨 ACCIÓN REQUERIDA EN GOOGLE CLOUD**:
```
1. Ir a https://console.cloud.google.com/
2. Crear nuevo proyecto: "telegram-saas-auth"
3. APIs & Services > Library > Buscar "Google+ API" y habilitar
4. APIs & Services > Credentials > Create OAuth 2.0 Client ID
5. Configure consent screen (Nombre app, email soporte, etc.)
6. Authorized redirect URIs:
   - http://localhost:8000/auth/google/callback (desarrollo)
   - https://tu-dominio.com/auth/google/callback (producción)
```

### **FASE 2: Modelos de Usuario y Permisos [DATABASE SCHEMA]**
**Objetivo**: Extender base de datos para manejar usuarios autenticados y permisos
**Duración**: 2-3 horas
**Entregables**:
- [ ] Extender modelo `User` con campos OAuth (google_id, email, name, avatar_url)
- [ ] Crear modelo `UserBusinessRole` para permisos multi-tenant
- [ ] Crear enum `BusinessRole` (OWNER, ADMIN, EMPLOYEE)
- [ ] Migración Alembic compatible con datos existentes
- [ ] Schemas Pydantic para autenticación

**Criterios de Éxito**:
- Un usuario puede pertenecer a múltiples negocios con diferentes roles
- Datos existentes de usuarios se preservan
- Relación Many-to-Many User-Business funcional

**Archivos a Crear/Modificar**:
```
app/models/
├── user.py                    # Extender con campos OAuth
├── user_business_role.py      # Nuevo modelo para permisos
└── __init__.py               # Agregar nuevos modelos

app/schemas/
├── auth.py                   # Nuevo - schemas de autenticación
└── user.py                   # Extender con campos OAuth

alembic/versions/
└── XXXXX_add_oauth_user_extensions.py  # Nueva migración
```

### **FASE 3: Backend OAuth con FastAPI [AUTHENTICATION CORE]**
**Objetivo**: Implementar flujo OAuth completo en el backend
**Duración**: 4-6 horas
**Entregables**:
- [ ] Instalar dependencias (authlib, python-jose, python-multipart)
- [ ] Servicio `AuthService` para manejar OAuth flow
- [ ] Endpoints de autenticación (`/auth/login`, `/auth/callback`, `/auth/logout`)
- [ ] Middleware de autenticación para proteger rutas
- [ ] Utilidades JWT (generar, validar, refrescar tokens)
- [ ] Manejo de errores OAuth (usuario no autorizado, token expirado)

**Criterios de Éxito**:
- Usuario puede hacer login con Google exitosamente
- JWT se genera y valida correctamente
- Refresh token funciona automáticamente
- Manejo graceful de errores OAuth

**Archivos a Crear**:
```
app/services/
├── auth_service.py           # Nuevo - lógica OAuth y JWT
└── user_business_service.py  # Nuevo - gestión permisos

app/api/endpoints/
├── auth.py                   # Nuevo - endpoints autenticación
└── __init__.py               # Agregar router auth

app/core/
├── security.py               # Nuevo - utilities JWT y middleware
└── oauth.py                  # Nuevo - configuración OAuth client

app/api/dependencies/
└── auth.py                   # Nuevo - dependency injection para auth
```

### **FASE 4: Protección de Rutas Webapp [SECURITY MIDDLEWARE]**
**Objetivo**: Aplicar autenticación a todas las rutas administrativas
**Duración**: 2-3 horas
**Entregables**:
- [ ] Middleware de autenticación aplicado a rutas `/webapp/`
- [ ] Dependency `get_current_user` para validar usuario autenticado
- [ ] Dependency `verify_business_access` para validar permisos por negocio
- [ ] Manejo de redirección a login para usuarios no autenticados
- [ ] Contexto de usuario en templates Jinja2

**Criterios de Éxito**:
- Todas las rutas `/webapp/` requieren autenticación
- Usuario solo accede a negocios donde tiene permisos
- Redirección automática a login si no está autenticado
- Context de usuario disponible en todos los templates

**Modificaciones**:
```
app/api/endpoints/
├── webapp.py                 # Agregar dependency auth
├── webapp_appointments.py    # Agregar dependency auth
└── service_management.py     # Agregar dependency auth

app/templates/
└── base.html                 # Agregar user context y logout
```

### **FASE 5: Frontend de Autenticación [USER INTERFACE]**
**Objetivo**: Crear interfaces de usuario para login y gestión de sesión
**Duración**: 3-4 horas
**Entregables**:
- [ ] Página de login con botón "Sign in with Google"
- [ ] Página de callback para procesar respuesta OAuth
- [ ] Componente de usuario logueado en header (nombre, avatar, logout)
- [ ] Manejo de estados de carga y errores en frontend
- [ ] Página de "Acceso Denegado" para usuarios sin permisos
- [ ] JavaScript para manejar tokens y logout

**Criterios de Éxito**:
- UI intuitiva y profesional para login
- Feedback visual claro durante proceso de autenticación
- Usuario puede hacer logout exitosamente
- Manejo graceful de errores en frontend

**Archivos a Crear**:
```
app/templates/
├── auth/
│   ├── login.html            # Página login con Google
│   ├── callback.html         # Procesamiento OAuth
│   └── access_denied.html    # Sin permisos
└── components/
    └── user_header.html      # Componente usuario logueado

app/static/
├── css/
│   └── auth.css              # Estilos autenticación
└── js/
    └── auth.js               # Lógica frontend auth
```

### **FASE 6: Gestión de Usuarios y Permisos [ADMIN PANEL]**
**Objetivo**: Crear interfaz para que OWNERS gestionen usuarios de su negocio
**Duración**: 4-5 horas
**Entregables**:
- [ ] Página de gestión de usuarios por negocio (solo para OWNERS)
- [ ] Invitación de usuarios via email (sin registro previo)
- [ ] Asignación y modificación de roles (ADMIN, EMPLOYEE)
- [ ] Revocación de acceso a usuarios
- [ ] Lista de usuarios activos con roles y última actividad
- [ ] Endpoints API para gestión de permisos

**Criterios de Éxito**:
- OWNER puede invitar usuarios a su negocio
- Roles se asignan y modifican correctamente
- Usuario puede ser removido de negocio específico
- Auditoría básica de accesos y cambios

**Archivos a Crear**:
```
app/templates/
└── admin/
    ├── users.html            # Gestión usuarios del negocio
    └── invite_user.html      # Invitar nuevo usuario

app/api/endpoints/
└── user_management.py       # Extender con gestión permisos

app/services/
└── invitation_service.py    # Nuevo - invitaciones usuarios
```

### **FASE 7: Testing y Hardening [SECURITY VALIDATION]**
**Objetivo**: Validar seguridad y funcionalidad completa del sistema
**Duración**: 2-3 horas
**Entregables**:
- [ ] Tests de flujo OAuth completo (login → callback → access)
- [ ] Tests de autorización por negocio (acceso denegado si no tiene permisos)
- [ ] Tests de expiración y refresh de tokens
- [ ] Validación de security headers y HTTPS
- [ ] Tests de edge cases (usuario sin negocios, token inválido)
- [ ] Documentación de configuración para producción

**Criterios de Éxito**:
- Flujo completo funciona sin errores
- Intentos de acceso no autorizado se bloquean
- Tokens se renuevan automáticamente
- Sistema maneja errores gracefully

## 🔧 CONFIGURACIÓN TÉCNICA DETALLADA

### **Dependencias a Agregar (pyproject.toml)**:
```toml
[tool.poetry.dependencies]
authlib = "^1.2.1"              # OAuth client
python-jose = "^3.3.0"          # JWT handling
python-multipart = "^0.0.6"     # Form data
httpx = "^0.24.1"               # HTTP client para OAuth
```

### **Variables de Entorno Nuevas (.env)**:
```env
# Google OAuth Configuration
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback

# JWT Configuration
JWT_SECRET_KEY=your-super-secret-jwt-key-minimum-32-characters
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
JWT_REFRESH_TOKEN_EXPIRE_DAYS=7

# Security
WEBAPP_REQUIRE_AUTH=true
```

### **Estructura de JWT Token**:
```json
{
  "sub": "user_id",
  "email": "user@example.com",
  "name": "User Name",
  "businesses": [
    {"business_id": 1, "role": "OWNER"},
    {"business_id": 2, "role": "ADMIN"}
  ],
  "exp": 1234567890,
  "iat": 1234567890
}
```

## 🚨 INSTRUCCIONES CRÍTICAS

### **Para Configuración Google Cloud Console**:
1. **Pantalla de Consentimiento**: Usar tipo "Externo" para usuarios de cualquier Gmail
2. **Scopes Necesarios**: `email`, `profile`, `openid` (básicos)
3. **Test Users**: Agregar tu email para testing durante desarrollo
4. **Verificación**: No necesaria para scopes básicos, pero requerida para producción

### **Consideraciones de Seguridad**:
- **NUNCA** hardcodear Client Secret en código
- **JWT Secret**: Generar random string de mínimo 32 caracteres
- **HTTPS**: Obligatorio en producción para OAuth
- **Token Storage**: Solo en memoria/cookies httpOnly, nunca localStorage
- **Logout**: Invalidar token server-side, no solo client-side

### **Integración con Sistema Actual**:
- **business_id**: Siempre validar que usuario tiene acceso al negocio
- **Telegram Users**: Mantener separados de OAuth users (diferentes propósitos)
- **Multi-tenancy**: Filtrar TODOS los queries por business_id autorizado
- **Backward Compatibility**: Sistema funciona sin auth durante desarrollo

## 🎯 PRIMERA TAREA DETALLADA

**Comenzar con FASE 1: Configuración Google Cloud Console**

### Pasos Específicos:
1. Ir a https://console.cloud.google.com/
2. Crear proyecto "telegram-saas-auth"
3. Habilitar Google+ API
4. Configurar OAuth consent screen
5. Crear OAuth 2.0 Client ID
6. Anotar Client ID y Secret
7. Configurar redirect URIs

### ¿Necesitas Ayuda con Google Cloud?
Te puedo guiar paso a paso con screenshots o videollamada si es tu primera vez configurando OAuth en Google Cloud. Es un proceso de una sola vez pero importante hacerlo bien.

**¿Listo para empezar con la configuración de Google Cloud Console o prefieres que primero revisemos algún aspecto del plan?**