# Bootstrap Platform Admin - Guía de Uso

## 🚨 Endpoint de Emergencia: Crear Primer Platform Admin

**Fecha:** 30 de Octubre, 2025  
**Endpoint:** `POST /api/v1/auth/bootstrap/platform-admin`  
**Propósito:** Crear el primer platform admin cuando el sistema está completamente vacío

---

## ⚠️ IMPORTANTE - SOLO PARA EMERGENCIAS

Este endpoint es **EXCLUSIVAMENTE** para:
- ✅ Inicializar proyecto completamente nuevo
- ✅ Recuperar acceso perdido en emergencias
- ❌ **NO** para uso regular

---

## 🔧 Configuración Requerida

### Variables de Entorno:

```bash
# .env
ALLOW_BOOTSTRAP=true                           # Habilita el endpoint
BOOTSTRAP_SECRET_KEY=your_ultra_secret_key     # Clave de seguridad
```

### ⚠️ Configuración de Seguridad:

```bash
# Para máxima seguridad, usar claves largas y aleatorias
BOOTSTRAP_SECRET_KEY=$(openssl rand -hex 32)   # Genera clave de 64 caracteres
```

---

## 📖 Uso del Endpoint

### Ejemplo cURL:

```bash
curl -X POST http://localhost:8000/api/v1/auth/bootstrap/platform-admin \
  -H "X-Bootstrap-Key: your_ultra_secret_key" \
  -H "Content-Type: application/json" \
  -d '{
    "admin_email": "admin@lab406.com",
    "admin_name": "Administrador Lab406",
    "business_name": "Lab406 Platform",
    "business_type": "SERVICE"
  }'
```

### Ejemplo JavaScript/Fetch:

```javascript
const response = await fetch('http://localhost:8000/api/v1/auth/bootstrap/platform-admin', {
  method: 'POST',
  headers: {
    'X-Bootstrap-Key': 'your_ultra_secret_key',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    admin_email: 'admin@lab406.com',
    admin_name: 'Administrador Lab406',
    business_name: 'Lab406 Platform',
    business_type: 'SERVICE'
  })
});

const result = await response.json();
console.log(result);
```

### Ejemplo Python:

```python
import requests

url = "http://localhost:8000/api/v1/auth/bootstrap/platform-admin"
headers = {
    "X-Bootstrap-Key": "your_ultra_secret_key",
    "Content-Type": "application/json"
}
data = {
    "admin_email": "admin@lab406.com",
    "admin_name": "Administrador Lab406", 
    "business_name": "Lab406 Platform",
    "business_type": "SERVICE"
}

response = requests.post(url, headers=headers, json=data)
print(response.json())
```

---

## 📋 Parámetros

| Campo | Tipo | Requerido | Descripción |
|-------|------|-----------|-------------|
| `X-Bootstrap-Key` | Header | ✅ | Clave secreta de bootstrap |
| `admin_email` | String | ✅ | Email válido para OAuth Google |
| `admin_name` | String | ✅ | Nombre completo del administrador |
| `business_name` | String | ✅ | Nombre del negocio inicial |
| `business_type` | String | ❌ | Tipo: RESTAURANT, RETAIL, SERVICE, ECOMMERCE, OTHER |

---

## ✅ Respuesta Exitosa

```json
{
  "success": true,
  "message": "Platform admin created successfully",
  "admin": {
    "id": 1,
    "email": "admin@lab406.com",
    "name": "Administrador Lab406",
    "platform_role": "platform_admin",
    "is_verified": false
  },
  "business": {
    "id": 1,
    "name": "Lab406 Platform",
    "type": "service",
    "status": "active"
  },
  "next_steps": [
    "1. 🔐 Login with Google OAuth using the admin email",
    "2. ⚠️ Set ALLOW_BOOTSTRAP=false in environment variables", 
    "3. 🗑️ Remove BOOTSTRAP_SECRET_KEY from environment (optional)",
    "4. ✅ Platform admin can now create invitations for other users",
    "5. 📊 Access dashboard at /api/v1/webapp/dashboard"
  ],
  "security_notes": [
    "⚠️ This endpoint should be disabled after first use",
    "🔒 Bootstrap key should be kept secret and removed after setup",
    "📝 All bootstrap attempts are logged for security auditing"
  ]
}
```

---

## ❌ Errores Comunes

### 1. Bootstrap Deshabilitado
```json
{
  "detail": "Bootstrap is disabled. Set ALLOW_BOOTSTRAP=true in environment to enable."
}
```
**Solución:** Agregar `ALLOW_BOOTSTRAP=true` al .env

### 2. Clave Secreta Incorrecta
```json
{
  "detail": "Invalid or missing bootstrap key"
}
```
**Solución:** Verificar que `X-Bootstrap-Key` coincida con `BOOTSTRAP_SECRET_KEY`

### 3. Platform Admin Ya Existe
```json
{
  "detail": "Platform admin already exists. Bootstrap not allowed."
}
```
**Solución:** El sistema ya tiene un platform admin, usar invitaciones normales

### 4. Email Inválido
```json
{
  "detail": "Invalid email format"
}
```
**Solución:** Usar formato de email válido: `usuario@dominio.com`

---

## 🔄 Flujo Completo de Setup

### 1. **Configurar Variables:**
```bash
# .env
ALLOW_BOOTSTRAP=true
BOOTSTRAP_SECRET_KEY=mi_clave_ultra_secreta_de_64_caracteres_minimo
```

### 2. **Ejecutar Bootstrap:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/bootstrap/platform-admin \
  -H "X-Bootstrap-Key: mi_clave_ultra_secreta_de_64_caracteres_minimo" \
  -H "Content-Type: application/json" \
  -d '{
    "admin_email": "admin@miempresa.com",
    "admin_name": "Admin Principal",
    "business_name": "Mi Empresa",
    "business_type": "SERVICE"
  }'
```

### 3. **Login OAuth:**
- Ir a: `http://localhost:8000/api/v1/auth/login`
- Login con Google usando el email del admin
- El sistema actualizará automáticamente el usuario con datos OAuth

### 4. **Deshabilitar Bootstrap:**
```bash
# .env
ALLOW_BOOTSTRAP=false
# BOOTSTRAP_SECRET_KEY=  # Opcional: remover clave
```

### 5. **Usar Sistema Normal:**
- Crear invitaciones desde `/api/v1/admin/create-invite`
- Gestionar negocios desde dashboard
- Invitar usuarios normales

---

## 🔒 Consideraciones de Seguridad

### ✅ **Medidas Implementadas:**
- ✅ Clave secreta obligatoria en header
- ✅ Solo funciona si NO hay platform admins
- ✅ Desactivable por variable de entorno
- ✅ Logs críticos para auditoría
- ✅ Validación de formato de email
- ✅ Rate limiting implícito (solo una vez)

### ⚠️ **Recomendaciones:**
- 🔐 Usar claves secretas largas y aleatorias
- 🚫 Deshabilitar después del primer uso
- 🗑️ Eliminar clave del entorno después del setup
- 📝 Monitorear logs por intentos no autorizados
- 🌐 Solo exponer en entornos controlados

### 🚨 **Para Producción:**
```bash
# Configuración recomendada para producción
ALLOW_BOOTSTRAP=false              # Siempre false en producción
# BOOTSTRAP_SECRET_KEY no debe existir en producción
```

---

## 📊 Casos de Uso

### **Caso 1: Proyecto Nuevo**
1. Deploy inicial de la aplicación
2. Base de datos completamente vacía
3. Usar bootstrap para crear primer admin
4. Deshabilitar bootstrap inmediatamente

### **Caso 2: Recuperación de Emergencia**
1. Se perdió acceso a todos los platform admins
2. Habilitar temporalmente bootstrap
3. Crear nuevo platform admin
4. Deshabilitar bootstrap nuevamente
5. Investigar causa de pérdida de acceso

### **Caso 3: Migración de Entorno**
1. Migrar de dev → staging → production
2. Base de datos nueva sin usuarios
3. Bootstrap para establecer admin inicial
4. Importar usuarios desde entorno anterior

---

## ⚡ Scripts de Automatización

### Bash Script para Setup Rápido:

```bash
#!/bin/bash
# bootstrap_admin.sh

BOOTSTRAP_KEY="your_secret_key_here"
API_URL="http://localhost:8000"

echo "🚀 Iniciando bootstrap de platform admin..."

# Configurar variables de entorno
export ALLOW_BOOTSTRAP=true
export BOOTSTRAP_SECRET_KEY="$BOOTSTRAP_KEY"

# Ejecutar bootstrap
response=$(curl -s -X POST "$API_URL/api/v1/auth/bootstrap/platform-admin" \
  -H "X-Bootstrap-Key: $BOOTSTRAP_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "admin_email": "admin@lab406.com",
    "admin_name": "Admin Lab406",
    "business_name": "Lab406 Platform",
    "business_type": "SERVICE"
  }')

echo "📋 Respuesta:"
echo "$response" | jq '.'

# Deshabilitar bootstrap
export ALLOW_BOOTSTRAP=false
echo "🔒 Bootstrap deshabilitado"

echo "✅ Setup completado. Próximos pasos:"
echo "1. Login con Google OAuth: $API_URL/api/v1/auth/login"
echo "2. Acceder dashboard: $API_URL/api/v1/webapp/dashboard"
```

---

**⚠️ RECORDATORIO FINAL:** Este endpoint debe usarse UNA SOLA VEZ por proyecto y luego deshabilitarse por seguridad.