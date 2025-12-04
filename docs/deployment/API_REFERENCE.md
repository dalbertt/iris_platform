# API Reference - Telegram SaaS Platform

Documentación completa de todos los endpoints REST de la plataforma.

**Base URL:** `http://localhost:8000` (desarrollo) | `https://api.tudominio.com` (producción)

**Formato:** JSON

**Autenticación:** JWT Bearer Token (OAuth con Google) para endpoints protegidos

---

## 📋 Tabla de Contenidos

- [Autenticación](#autenticación)
- [Negocios (Business)](#negocios-business)
- [Productos (Products)](#productos-products)
- [Servicios (Services)](#servicios-services)
- [Empleados (Employees)](#empleados-employees)
- [Asignación Empleado-Servicio](#asignación-empleado-servicio-employee-services)
- [Horarios de Empleados](#horarios-de-empleados-employee-slots)
- [Citas (Appointments)](#citas-appointments)
- [Órdenes (Orders)](#órdenes-orders)
- [Documentos de Conocimiento](#documentos-de-conocimiento-knowledge-documents)
- [Telegram Bot Management](#telegram-bot-management)
- [Telegram Webhooks](#telegram-webhooks)
- [Manychat (Instagram)](#manychat-instagram)
- [RAG Testing](#rag-testing)
- [WebApp (Interfaz Web)](#webapp-interfaz-web)
- [Admin (Plataforma)](#admin-plataforma)
- [Metadatos (ENUMs)](#metadatos-enums)
- [Health Checks](#health-checks)

---

## Autenticación

### Login con Google OAuth

```http
GET /api/v1/auth/login
```

**Descripción:** Página de login que inicia el flujo OAuth con Google.

**Query Parameters:**
- `next` (opcional): URL de redirección después del login
- `error` (opcional): Tipo de error si viene de callback fallido
- `message` (opcional): Mensaje de error descriptivo

**Response:** HTML (página de login)

**Ejemplo:**
```bash
curl http://localhost:8000/api/v1/auth/login
```

---

### Iniciar OAuth con Google

```http
GET /api/v1/auth/login/google
```

**Descripción:** Redirige a la página de autorización de Google.

**Response:** Redirección a Google OAuth

**Ejemplo:**
```bash
curl -L http://localhost:8000/api/v1/auth/login/google
```

---

### Callback OAuth (Google)

```http
GET /api/v1/auth/callback/google
```

**Descripción:** Procesa la respuesta de autorización de Google y crea/autentica usuario.

**Query Parameters:**
- `code`: Código de autorización (automático)
- `state`: Token CSRF (automático)
- `error`: Error OAuth si existe

**Response:** Redirección al dashboard con cookies JWT configuradas

**Cookies configuradas:**
- `access_token`: JWT con expiración 30 minutos
- `refresh_token`: JWT con expiración 7 días

---

### Refrescar Access Token

```http
POST /api/v1/auth/refresh
```

**Descripción:** Renueva un access token usando refresh token.

**Headers:**
- `Cookie: refresh_token=<token>` (opcional si se pasa en body)

**Body (opcional):**
```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

**Ejemplo:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Cookie: refresh_token=YOUR_REFRESH_TOKEN"
```

---

### Obtener Usuario Actual

```http
GET /api/v1/auth/me
```

**Descripción:** Información del usuario autenticado.

**Headers:**
- `Authorization: Bearer <access_token>` o
- `Cookie: access_token=<token>`

**Response:**
```json
{
  "user": {
    "id": 1,
    "email": "admin@lab406.com",
    "name": "Admin Lab406",
    "avatar_url": "https://lh3.googleusercontent.com/...",
    "is_verified": true,
    "created_at": "2025-11-15T10:30:00",
    "last_active": "2025-12-03T14:25:00",
    "business_roles": [
      {
        "business_id": 1,
        "business_name": "Lab406 Platform",
        "role": "OWNER",
        "is_active": true,
        "created_at": "2025-11-15T10:30:00"
      }
    ],
    "platform_role": "PLATFORM_ADMIN",
    "is_platform_admin": true,
    "accessible_businesses": [
      {
        "id": 1,
        "name": "Lab406 Platform",
        "is_active": true
      }
    ]
  }
}
```

---

### Logout

```http
GET /api/v1/auth/logout
```

**Descripción:** Cierra sesión eliminando cookies JWT.

**Response:** Redirección a `/welcome`

---

### Aceptar Invitación

```http
GET /api/v1/auth/invite/accept?token=<invitation_token>
```

**Descripción:** Acepta invitación a un negocio. Si no está autenticado, redirige a login.

**Query Parameters:**
- `token`: Token de invitación (requerido)

**Flujo:**
1. Usuario no autenticado → Redirige a login (guarda token en sesión)
2. Usuario autenticado → Procesa invitación y redirige a dashboard

**Response:** Redirección

---

### Bootstrap Platform Admin (Emergencia)

```http
POST /api/v1/auth/bootstrap/platform-admin
```

⚠️ **SOLO PARA SETUP INICIAL O EMERGENCIAS**

**Descripción:** Crea el primer platform admin. Requiere `ALLOW_BOOTSTRAP=true` en ENV.

**Headers:**
- `X-Bootstrap-Key`: Clave secreta configurada en `BOOTSTRAP_SECRET_KEY`

**Body:**
```json
{
  "admin_email": "admin@lab406.com",
  "admin_name": "Admin Lab406",
  "business_name": "Lab406 Platform",
  "business_type": "SERVICE"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Platform admin created successfully",
  "admin": {
    "id": 1,
    "email": "admin@lab406.com",
    "name": "Admin Lab406",
    "platform_role": "PLATFORM_ADMIN",
    "is_verified": false
  },
  "business": {
    "id": 1,
    "name": "Lab406 Platform",
    "type": "SERVICE",
    "status": "ACTIVE"
  },
  "next_steps": [
    "1. 🔐 Login with Google OAuth using the admin email",
    "2. ⚠️ Set ALLOW_BOOTSTRAP=false in environment variables",
    "..."
  ]
}
```

**Ejemplo:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/bootstrap/platform-admin \
  -H "X-Bootstrap-Key: your_secret_key" \
  -H "Content-Type: application/json" \
  -d '{
    "admin_email": "admin@lab406.com",
    "admin_name": "Admin Lab406",
    "business_name": "Lab406 Platform",
    "business_type": "SERVICE"
  }'
```

---

## Negocios (Business)

### Crear Negocio

```http
POST /api/v1/businesses/
```

**Descripción:** Crea un nuevo negocio en la plataforma.

**Body:**
```json
{
  "name": "Café Cubano",
  "business_type": "RESTAURANT",
  "email": "contacto@cafecubano.com",
  "telegram_bot_token": "7891234567:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw",
  "phone": "+53 5 555 1234",
  "address": "Calle 23 #456, La Habana",
  "description": "Café tradicional cubano con repostería artesanal"
}
```

**Response:**
```json
{
  "id": 2,
  "name": "Café Cubano",
  "business_type": "RESTAURANT",
  "email": "contacto@cafecubano.com",
  "phone": "+53 5 555 1234",
  "address": "Calle 23 #456, La Habana",
  "description": "Café tradicional cubano con repostería artesanal",
  "telegram_bot_token": "7891234567:AAH***************",
  "chatbot_enabled": true,
  "auto_order_detection": true,
  "manychat_enabled": false,
  "is_active": true,
  "created_at": "2025-12-03T15:00:00"
}
```

**Status Code:** `201 Created`

---

### Listar Negocios

```http
GET /api/v1/businesses/?skip=0&limit=100
```

**Query Parameters:**
- `skip` (opcional): Offset de paginación (default: 0)
- `limit` (opcional): Cantidad de resultados (default: 100)

**Response:**
```json
[
  {
    "id": 1,
    "name": "Lab406 Platform",
    "business_type": "SERVICE",
    "email": "admin@lab406.com",
    "is_active": true,
    "created_at": "2025-11-15T10:30:00"
  },
  {
    "id": 2,
    "name": "Café Cubano",
    "business_type": "RESTAURANT",
    "email": "contacto@cafecubano.com",
    "is_active": true,
    "created_at": "2025-12-03T15:00:00"
  }
]
```

---

### Obtener Negocio por ID

```http
GET /api/v1/businesses/{business_id}
```

**Path Parameters:**
- `business_id`: ID del negocio

**Response:**
```json
{
  "id": 2,
  "name": "Café Cubano",
  "business_type": "RESTAURANT",
  "email": "contacto@cafecubano.com",
  "phone": "+53 5 555 1234",
  "address": "Calle 23 #456, La Habana",
  "description": "Café tradicional cubano con repostería artesanal",
  "telegram_bot_token": "7891234567:AAH***************",
  "chatbot_enabled": true,
  "auto_order_detection": true,
  "manychat_enabled": false,
  "is_active": true,
  "created_at": "2025-12-03T15:00:00"
}
```

**Status Code:** `200 OK` | `404 Not Found`

---

### Actualizar Negocio

```http
PUT /api/v1/businesses/{business_id}
```

**Body:**
```json
{
  "name": "Café Cubano Premium",
  "description": "Café tradicional cubano con repostería artesanal y especialidades premium",
  "chatbot_enabled": true,
  "manychat_enabled": true
}
```

**Response:** Negocio actualizado (mismo formato que GET)

**Status Code:** `200 OK` | `404 Not Found`

---

### Eliminar Negocio

```http
DELETE /api/v1/businesses/{business_id}
```

**Status Code:** `204 No Content` | `404 Not Found`

---

## Productos (Products)

### Crear Producto

```http
POST /api/v1/products/
```

**Body:**
```json
{
  "business_id": 2,
  "name": "Café Espresso",
  "description": "Café espresso tradicional cubano, fuerte y aromático",
  "price": 2.50,
  "category": "BEBIDAS",
  "stock_quantity": 100,
  "is_available": true,
  "image_url": "https://example.com/espresso.jpg",
  "attributes": {
    "tamaño": "60ml",
    "intensidad": "fuerte",
    "origen": "cubano"
  },
  "tags": ["café", "espresso", "cubano", "tradicional"],
  "keywords": ["café", "espresso", "fuerte", "aromático"]
}
```

**Response:**
```json
{
  "id": 1,
  "business_id": 2,
  "name": "Café Espresso",
  "description": "Café espresso tradicional cubano, fuerte y aromático",
  "price": 2.50,
  "category": "BEBIDAS",
  "stock_quantity": 100,
  "is_available": true,
  "status": "ACTIVE",
  "image_url": "https://example.com/espresso.jpg",
  "attributes": {
    "tamaño": "60ml",
    "intensidad": "fuerte",
    "origen": "cubano"
  },
  "tags": ["café", "espresso", "cubano", "tradicional"],
  "keywords": ["café", "espresso", "fuerte", "aromático"],
  "created_at": "2025-12-03T15:30:00"
}
```

**Status Code:** `201 Created`

**Nota:** El producto se sincroniza automáticamente a ChromaDB para búsqueda RAG.

---

### Listar Productos de un Negocio

```http
GET /api/v1/products/business/{business_id}
```

**Response:**
```json
[
  {
    "id": 1,
    "business_id": 2,
    "name": "Café Espresso",
    "price": 2.50,
    "category": "BEBIDAS",
    "is_available": true,
    "stock_quantity": 100
  },
  {
    "id": 2,
    "business_id": 2,
    "name": "Pastelito de Guayaba",
    "price": 1.75,
    "category": "REPOSTERIA",
    "is_available": true,
    "stock_quantity": 50
  }
]
```

---

### Obtener Producto por ID

```http
GET /api/v1/products/{product_id}
```

**Status Code:** `200 OK` | `404 Not Found`

---

### Actualizar Producto

```http
PUT /api/v1/products/{product_id}
```

**Body:** (campos opcionales)
```json
{
  "price": 3.00,
  "stock_quantity": 150,
  "is_available": true
}
```

**Nota:** Sincroniza automáticamente cambios a ChromaDB.

---

### Eliminar Producto

```http
DELETE /api/v1/products/{product_id}
```

**Status Code:** `204 No Content`

**Nota:** Elimina también del vector store ChromaDB.

---

## Servicios (Services)

### Crear Servicio

```http
POST /api/v1/services/
```

**Body:**
```json
{
  "business_id": 1,
  "name": "Extensiones de Pestañas Clásicas",
  "description": "Aplicación de extensiones pelo a pelo para look natural",
  "category": "BEAUTY",
  "service_type": "INDIVIDUAL",
  "duration_minutes": 120,
  "price": 85.00,
  "requires_appointment": true,
  "is_available": true,
  "attributes": {
    "técnica": "pelo a pelo",
    "material": "sintético premium",
    "duración_efecto": "3-4 semanas"
  }
}
```

**Response:**
```json
{
  "id": 1,
  "business_id": 1,
  "name": "Extensiones de Pestañas Clásicas",
  "description": "Aplicación de extensiones pelo a pelo para look natural",
  "category": "BEAUTY",
  "service_type": "INDIVIDUAL",
  "duration_minutes": 120,
  "price": 85.00,
  "requires_appointment": true,
  "is_available": true,
  "status": "ACTIVE",
  "created_at": "2025-12-03T16:00:00"
}
```

**Status Code:** `201 Created`

**Categorías disponibles:** `BEAUTY`, `HAIR`, `NAILS`, `SPA`, `MASSAGE`, `FITNESS`, `HEALTH`, `CONSULTING`, `THERAPY`, `EDUCATION`, `OTHER`

**Tipos de servicio:** `INDIVIDUAL`, `GROUP`, `PACKAGE`, `SUBSCRIPTION`

---

### Listar Servicios

```http
GET /api/v1/services/?business_id=1&category=BEAUTY&is_available=true
```

**Query Parameters:**
- `business_id` (opcional): Filtrar por negocio
- `category` (opcional): Filtrar por categoría
- `service_type` (opcional): Filtrar por tipo
- `is_available` (opcional): Filtrar por disponibilidad
- `requires_appointment` (opcional): Solo servicios con citas
- `skip` (opcional): Offset de paginación
- `limit` (opcional): Cantidad de resultados

**Response:**
```json
{
  "services": [
    {
      "id": 1,
      "name": "Extensiones de Pestañas Clásicas",
      "category": "BEAUTY",
      "price": 85.00,
      "duration_minutes": 120,
      "is_available": true
    }
  ],
  "total": 1,
  "skip": 0,
  "limit": 100
}
```

---

### Obtener Servicio por ID

```http
GET /api/v1/services/{service_id}
```

**Status Code:** `200 OK` | `404 Not Found`

---

### Actualizar Servicio

```http
PUT /api/v1/services/{service_id}
```

**Body:**
```json
{
  "price": 90.00,
  "duration_minutes": 150,
  "is_available": true
}
```

**Nota:** Sincroniza automáticamente a ChromaDB.

---

### Eliminar Servicio

```http
DELETE /api/v1/services/{service_id}
```

**Status Code:** `204 No Content`

---

### Actualización Masiva de Estado

```http
PUT /api/v1/services/bulk/status
```

**Body:**
```json
{
  "service_ids": [1, 2, 3],
  "status": "ACTIVE"
}
```

**Response:**
```json
{
  "updated_count": 3,
  "failed_count": 0,
  "details": [
    {
      "service_id": 1,
      "success": true
    },
    {
      "service_id": 2,
      "success": true
    },
    {
      "service_id": 3,
      "success": true
    }
  ]
}
```

---

### Eliminación Masiva

```http
DELETE /api/v1/services/bulk
```

**Body:**
```json
{
  "service_ids": [4, 5]
}
```

---

### Estadísticas de Servicios

```http
GET /api/v1/services/stats?business_id=1
```

**Response:**
```json
{
  "total_services": 15,
  "active_services": 12,
  "inactive_services": 3,
  "by_category": {
    "BEAUTY": 8,
    "HAIR": 4,
    "NAILS": 3
  },
  "by_type": {
    "INDIVIDUAL": 13,
    "PACKAGE": 2
  },
  "avg_price": 75.50,
  "avg_duration_minutes": 90
}
```

---

## Empleados (Employees)

### Crear Empleado

```http
POST /api/v1/employees/
```

**Body:**
```json
{
  "business_id": 1,
  "first_name": "María",
  "last_name": "González",
  "email": "maria.gonzalez@lab406.com",
  "phone": "+53 5 555 6789",
  "role": "LASHIST",
  "specialization": "Extensiones de pestañas clásicas y volumen",
  "bio": "Especialista certificada con 5 años de experiencia",
  "avatar_url": "https://example.com/maria.jpg",
  "buffer_time_minutes": 15
}
```

**Response:**
```json
{
  "id": 1,
  "business_id": 1,
  "first_name": "María",
  "last_name": "González",
  "full_name": "María González",
  "email": "maria.gonzalez@lab406.com",
  "phone": "+53 5 555 6789",
  "role": "LASHIST",
  "specialization": "Extensiones de pestañas clásicas y volumen",
  "bio": "Especialista certificada con 5 años de experiencia",
  "avatar_url": "https://example.com/maria.jpg",
  "buffer_time_minutes": 15,
  "status": "ACTIVE",
  "created_at": "2025-12-03T16:30:00"
}
```

**Status Code:** `201 Created`

**Roles disponibles:** `LASHIST`, `FACIALIST`, `HAIRSTYLIST`, `NAIL_TECH`, `MASSAGE_THERAPIST`, `CONSULTANT`, `THERAPIST`, `TRAINER`, `OTHER`

**Nota:** Se sincroniza automáticamente a ChromaDB para búsqueda RAG.

---

### Listar Empleados

```http
GET /api/v1/employees/?business_id=1&status=ACTIVE&role=LASHIST
```

**Query Parameters:**
- `business_id` (opcional): Filtrar por negocio
- `status` (opcional): ACTIVE, INACTIVE, ON_LEAVE
- `role` (opcional): Filtrar por rol
- `skip`, `limit`: Paginación

**Response:**
```json
{
  "employees": [
    {
      "id": 1,
      "full_name": "María González",
      "role": "LASHIST",
      "status": "ACTIVE"
    }
  ],
  "total": 1
}
```

---

### Obtener Empleado por ID

```http
GET /api/v1/employees/{employee_id}?business_id=1
```

**Status Code:** `200 OK` | `404 Not Found`

---

### Actualizar Empleado

```http
PUT /api/v1/employees/{employee_id}
```

**Body:**
```json
{
  "phone": "+53 5 555 9999",
  "buffer_time_minutes": 20,
  "bio": "Especialista certificada con 6 años de experiencia"
}
```

**Nota:** Sincroniza cambios a ChromaDB.

---

### Eliminar Empleado

```http
DELETE /api/v1/employees/{employee_id}
```

**Status Code:** `204 No Content`

**Nota:** Soft delete - cambia status a INACTIVE.

---

### Activar Empleado

```http
POST /api/v1/employees/{employee_id}/activate
```

**Response:** Empleado con `status: "ACTIVE"`

---

## Asignación Empleado-Servicio (Employee Services)

### Asignar Servicio a Empleado

```http
POST /api/v1/employee-services/
```

**Body:**
```json
{
  "employee_id": 1,
  "service_id": 1,
  "custom_price": 90.00,
  "custom_duration_minutes": 150,
  "notes": "María es especialista senior en esta técnica"
}
```

**Response:**
```json
{
  "id": 1,
  "employee_id": 1,
  "service_id": 1,
  "custom_price": 90.00,
  "custom_duration_minutes": 150,
  "notes": "María es especialista senior en esta técnica",
  "is_active": true,
  "employee": {
    "id": 1,
    "full_name": "María González"
  },
  "service": {
    "id": 1,
    "name": "Extensiones de Pestañas Clásicas"
  },
  "created_at": "2025-12-03T17:00:00"
}
```

**Status Code:** `201 Created`

---

### Listar Asignaciones

```http
GET /api/v1/employee-services/?employee_id=1&service_id=1&is_active=true
```

**Query Parameters:**
- `employee_id` (opcional)
- `service_id` (opcional)
- `business_id` (opcional)
- `is_active` (opcional)

---

### Servicios de un Empleado

```http
GET /api/v1/employee-services/employee/{employee_id}/services
```

**Response:**
```json
[
  {
    "id": 1,
    "service": {
      "id": 1,
      "name": "Extensiones de Pestañas Clásicas",
      "category": "BEAUTY"
    },
    "custom_price": 90.00,
    "custom_duration_minutes": 150
  }
]
```

---

### Empleados de un Servicio

```http
GET /api/v1/employee-services/service/{service_id}/employees
```

**Response:** Lista de empleados asignados al servicio

---

### Actualizar Asignación

```http
PUT /api/v1/employee-services/{assignment_id}
```

**Body:**
```json
{
  "custom_price": 95.00,
  "is_active": true
}
```

---

### Eliminar Asignación

```http
DELETE /api/v1/employee-services/{assignment_id}
```

**Status Code:** `204 No Content`

---

## Horarios de Empleados (Employee Slots)

### Crear Horario

```http
POST /api/v1/employee-slots/
```

**Body:**
```json
{
  "employee_id": 1,
  "day_of_week": "MONDAY",
  "start_time": "09:00:00",
  "end_time": "17:00:00",
  "is_active": true
}
```

**Response:**
```json
{
  "id": 1,
  "employee_id": 1,
  "day_of_week": "MONDAY",
  "start_time": "09:00:00",
  "end_time": "17:00:00",
  "is_active": true,
  "employee": {
    "id": 1,
    "full_name": "María González"
  },
  "created_at": "2025-12-03T17:30:00"
}
```

**Status Code:** `201 Created`

**Días disponibles:** `MONDAY`, `TUESDAY`, `WEDNESDAY`, `THURSDAY`, `FRIDAY`, `SATURDAY`, `SUNDAY`

---

### Creación Masiva de Horarios

```http
POST /api/v1/employee-slots/bulk
```

**Body:**
```json
{
  "employee_id": 1,
  "slots": [
    {
      "day_of_week": "MONDAY",
      "start_time": "09:00:00",
      "end_time": "17:00:00"
    },
    {
      "day_of_week": "TUESDAY",
      "start_time": "09:00:00",
      "end_time": "17:00:00"
    },
    {
      "day_of_week": "WEDNESDAY",
      "start_time": "09:00:00",
      "end_time": "17:00:00"
    }
  ]
}
```

**Response:**
```json
[
  {
    "id": 1,
    "day_of_week": "MONDAY",
    "start_time": "09:00:00",
    "end_time": "17:00:00"
  },
  {
    "id": 2,
    "day_of_week": "TUESDAY",
    "start_time": "09:00:00",
    "end_time": "17:00:00"
  }
]
```

---

### Listar Horarios

```http
GET /api/v1/employee-slots/?employee_id=1&day_of_week=MONDAY&is_active=true
```

**Query Parameters:**
- `employee_id` (opcional)
- `business_id` (opcional)
- `day_of_week` (opcional)
- `is_active` (opcional)

---

### Horario de un Empleado

```http
GET /api/v1/employee-slots/employee/{employee_id}/schedule
```

**Response:**
```json
[
  {
    "id": 1,
    "day_of_week": "MONDAY",
    "start_time": "09:00:00",
    "end_time": "17:00:00",
    "is_active": true
  },
  {
    "id": 2,
    "day_of_week": "TUESDAY",
    "start_time": "09:00:00",
    "end_time": "17:00:00",
    "is_active": true
  }
]
```

---

### Actualizar Horario

```http
PUT /api/v1/employee-slots/{slot_id}
```

**Body:**
```json
{
  "start_time": "10:00:00",
  "end_time": "18:00:00"
}
```

---

### Eliminar Horario

```http
DELETE /api/v1/employee-slots/{slot_id}
```

**Status Code:** `204 No Content`

---

### Activar Horario

```http
POST /api/v1/employee-slots/{slot_id}/activate
```

---

## Citas (Appointments)

### Crear Cita

```http
POST /api/v1/appointments/
```

**Body:**
```json
{
  "business_id": 1,
  "service_id": 1,
  "employee_id": 1,
  "appointment_datetime": "2025-12-05T10:00:00",
  "duration_minutes": 120,
  "client_name": "Ana Rodríguez",
  "client_phone": "+53 5 555 1111",
  "client_email": "ana@example.com",
  "client_notes": "Primera vez con extensiones de pestañas"
}
```

**Response:**
```json
{
  "id": 1,
  "business_id": 1,
  "service_id": 1,
  "employee_id": 1,
  "user_id": null,
  "appointment_datetime": "2025-12-05T10:00:00",
  "duration_minutes": 120,
  "status": "PENDING",
  "client_name": "Ana Rodríguez",
  "client_phone": "+53 5 555 1111",
  "client_email": "ana@example.com",
  "client_notes": "Primera vez con extensiones de pestañas",
  "service": {
    "id": 1,
    "name": "Extensiones de Pestañas Clásicas"
  },
  "employee": {
    "id": 1,
    "full_name": "María González"
  },
  "created_at": "2025-12-03T18:00:00"
}
```

**Status Code:** `201 Created`

**Estados:** `PENDING`, `CONFIRMED`, `CANCELLED`, `COMPLETED`, `NO_SHOW`, `RESCHEDULED`

---

### Verificar Disponibilidad por Empleado

```http
GET /api/v1/appointments/availability-by-employee?employee_id=1&date_from=2025-12-05&date_to=2025-12-05&duration_minutes=120
```

**Query Parameters:**
- `employee_id`: ID del empleado (requerido)
- `date_from`: Fecha inicio (YYYY-MM-DD)
- `date_to`: Fecha fin (YYYY-MM-DD)
- `duration_minutes`: Duración del servicio

**Response:**
```json
{
  "employee_id": 1,
  "employee_name": "María González",
  "available_slots": [
    {
      "date": "2025-12-05",
      "start_time": "09:00:00",
      "end_time": "11:00:00",
      "is_available": true
    },
    {
      "date": "2025-12-05",
      "start_time": "14:00:00",
      "end_time": "16:00:00",
      "is_available": true
    }
  ]
}
```

---

### Listar Citas

```http
GET /api/v1/appointments/?business_id=1&status=CONFIRMED&date_from=2025-12-01&date_to=2025-12-31
```

**Query Parameters:**
- `business_id` (requerido)
- `status` (opcional)
- `service_id` (opcional)
- `employee_id` (opcional)
- `date_from` (opcional)
- `date_to` (opcional)
- `skip`, `limit`: Paginación

**Response:**
```json
{
  "appointments": [
    {
      "id": 1,
      "appointment_datetime": "2025-12-05T10:00:00",
      "status": "CONFIRMED",
      "client_name": "Ana Rodríguez",
      "service": {
        "name": "Extensiones de Pestañas Clásicas"
      },
      "employee": {
        "full_name": "María González"
      }
    }
  ],
  "total": 1
}
```

---

### Obtener Cita por ID

```http
GET /api/v1/appointments/{appointment_id}
```

**Status Code:** `200 OK` | `404 Not Found`

---

### Actualizar Cita

```http
PUT /api/v1/appointments/{appointment_id}
```

**Body:**
```json
{
  "status": "CONFIRMED",
  "appointment_datetime": "2025-12-05T11:00:00",
  "admin_notes": "Cliente confirmó por teléfono"
}
```

---

### Eliminar Cita

```http
DELETE /api/v1/appointments/{appointment_id}
```

**Status Code:** `204 No Content`

---

### Verificar Disponibilidad General

```http
POST /api/v1/appointments/availability
```

**Body:**
```json
{
  "business_id": 1,
  "service_id": 1,
  "date_from": "2025-12-05",
  "date_to": "2025-12-05"
}
```

**Response:**
```json
[
  {
    "date": "2025-12-05",
    "time_slots": [
      {
        "start_time": "09:00:00",
        "end_time": "11:00:00",
        "is_available": true,
        "available_employees": [
          {
            "employee_id": 1,
            "employee_name": "María González"
          }
        ]
      }
    ]
  }
]
```

---

### Estadísticas de Citas

```http
GET /api/v1/appointments/stats/{business_id}
```

**Response:**
```json
{
  "business_id": 1,
  "total_appointments": 45,
  "pending": 5,
  "confirmed": 30,
  "completed": 8,
  "cancelled": 2,
  "no_show": 0,
  "this_week": 12,
  "this_month": 45,
  "avg_per_day": 2.5
}
```

---

### Actualización Masiva de Estado

```http
PUT /api/v1/appointments/bulk/status
```

**Body:**
```json
{
  "appointment_ids": [1, 2, 3],
  "new_status": "CONFIRMED"
}
```

---

### Próximas Citas de un Negocio

```http
GET /api/v1/appointments/business/{business_id}/upcoming
```

**Response:** Lista de citas futuras ordenadas cronológicamente

---

## Órdenes (Orders)

### Listar Órdenes

```http
GET /api/v1/orders/?business_id=1&status=PENDING
```

**Query Parameters:**
- `business_id` (opcional)
- `status` (opcional): PENDING, CONFIRMED, COMPLETED, CANCELLED

**Response:**
```json
[
  {
    "id": 1,
    "business_id": 1,
    "user_id": 5,
    "order_items": [
      {
        "product_id": 1,
        "product_name": "Café Espresso",
        "quantity": 2,
        "unit_price": 2.50,
        "total": 5.00
      }
    ],
    "total_amount": 5.00,
    "status": "PENDING",
    "created_at": "2025-12-03T19:00:00"
  }
]
```

---

### Actualizar Estado de Orden

```http
PUT /api/v1/orders/{order_id}/status
```

**Body:**
```json
{
  "status": "CONFIRMED"
}
```

**Response:**
```json
{
  "id": 1,
  "status": "CONFIRMED",
  "updated_at": "2025-12-03T19:30:00"
}
```

---

## Documentos de Conocimiento (Knowledge Documents)

### Crear Documento

```http
POST /api/v1/knowledge/
```

**Body:**
```json
{
  "business_id": 1,
  "title": "Política de Cancelaciones",
  "content": "Los clientes pueden cancelar citas con hasta 24 horas de anticipación sin penalidad. Cancelaciones con menos de 24 horas: cargo del 50%.",
  "category": "POLICIES",
  "tags": ["cancelaciones", "políticas", "citas"]
}
```

**Response:**
```json
{
  "id": 1,
  "business_id": 1,
  "title": "Política de Cancelaciones",
  "content": "Los clientes pueden cancelar citas con hasta 24 horas...",
  "category": "POLICIES",
  "tags": ["cancelaciones", "políticas", "citas"],
  "is_active": true,
  "created_at": "2025-12-03T20:00:00"
}
```

**Status Code:** `201 Created`

**Categorías:** `FAQ`, `POLICIES`, `SERVICES`, `GENERAL`

**Nota:** Se sincroniza automáticamente a ChromaDB para RAG.

---

### Listar Documentos de un Negocio

```http
GET /api/v1/knowledge/{business_id}
```

**Response:**
```json
[
  {
    "id": 1,
    "title": "Política de Cancelaciones",
    "category": "POLICIES",
    "is_active": true
  }
]
```

---

### Actualizar Documento

```http
PUT /api/v1/knowledge/{document_id}
```

**Body:**
```json
{
  "content": "Contenido actualizado...",
  "is_active": true
}
```

**Nota:** Sincroniza cambios a ChromaDB.

---

### Eliminar Documento

```http
DELETE /api/v1/knowledge/{document_id}
```

**Status Code:** `204 No Content`

---

### Sincronizar Documentos a RAG

```http
POST /api/v1/knowledge/sync/{business_id}
```

**Descripción:** Fuerza resincronización de todos los documentos del negocio a ChromaDB.

**Response:**
```json
{
  "message": "Knowledge documents synced successfully",
  "business_id": 1,
  "synced_count": 5
}
```

---

## Telegram Bot Management

### Estado de Bots Activos

```http
GET /api/v1/bots/status
```

**Response:**
```json
{
  "active_bots": [
    {
      "business_id": 1,
      "bot_username": "lab406_bot",
      "mode": "webhooks",
      "chatbot_enabled": true
    }
  ],
  "total_active": 1
}
```

---

### Recargar Configuración de Bots

```http
POST /api/v1/bots/reload
```

**Descripción:** Recarga configuración de todos los bots desde base de datos.

**Response:**
```json
{
  "message": "Bots reloaded successfully",
  "reloaded_count": 3
}
```

---

### Eliminar Contexto de Conversación

```http
DELETE /api/v1/telegram/context/{business_id}/{chat_id}
```

**Path Parameters:**
- `business_id`: ID del negocio
- `chat_id`: ID del chat de Telegram

**Response:**
```json
{
  "message": "Context cleared successfully",
  "business_id": 1,
  "chat_id": 123456789
}
```

---

### Obtener Contexto de Conversación

```http
GET /api/v1/telegram/context/{business_id}/{chat_id}
```

**Response:**
```json
{
  "business_id": 1,
  "chat_id": 123456789,
  "context": [
    {
      "role": "user",
      "content": "Quiero agendar una cita",
      "timestamp": "2025-12-03T21:00:00"
    },
    {
      "role": "assistant",
      "content": "¡Perfecto! ¿Para qué servicio te gustaría agendar?",
      "timestamp": "2025-12-03T21:00:05"
    }
  ],
  "message_count": 2
}
```

---

### Limpiar Todos los Contextos de un Negocio

```http
DELETE /api/v1/telegram/context/{business_id}
```

---

## Telegram Webhooks

### Webhook para Updates de Telegram

```http
POST /api/v1/telegram/webhook/{business_id}
```

**Descripción:** Endpoint dinámico que recibe updates de Telegram. Configurado automáticamente por el sistema.

**Path Parameters:**
- `business_id`: ID del negocio

**Body:** Update object de Telegram (JSON)

**Response:** `{"ok": true}` (siempre 200 OK para Telegram)

---

### Configurar Webhooks

```http
POST /api/v1/telegram/setup-webhooks
```

**Body:**
```json
{
  "business_ids": [1, 2, 3]
}
```

**Response:**
```json
{
  "results": [
    {
      "business_id": 1,
      "success": true,
      "webhook_url": "https://api.tudominio.com/api/v1/telegram/webhook/1"
    },
    {
      "business_id": 2,
      "success": true,
      "webhook_url": "https://api.tudominio.com/api/v1/telegram/webhook/2"
    }
  ]
}
```

---

### Remover Webhooks

```http
POST /api/v1/telegram/remove-webhooks
```

**Body:**
```json
{
  "business_ids": [1]
}
```

---

### Estado de Webhooks

```http
GET /api/v1/telegram/webhook-status
```

**Response:**
```json
{
  "webhooks": [
    {
      "business_id": 1,
      "bot_username": "lab406_bot",
      "webhook_configured": true,
      "webhook_url": "https://api.tudominio.com/api/v1/telegram/webhook/1"
    }
  ]
}
```

---

## Manychat (Instagram)

### Webhook para Instagram (vía Manychat)

```http
POST /api/v1/manychat/webhook/{business_id}
```

**Descripción:** Procesa mensajes de Instagram a través de Manychat.

**Path Parameters:**
- `business_id`: ID del negocio

**Headers:**
- `X-Manychat-Signature`: Firma de Manychat (opcional para validación)

**Body:**
```json
{
  "subscriber": {
    "id": "instagram_user_123",
    "first_name": "Ana",
    "last_name": "Rodríguez"
  },
  "message": {
    "text": "Hola, quiero información sobre extensiones de pestañas"
  }
}
```

**Response:**
```json
{
  "response": "¡Hola Ana! Ofrecemos extensiones de pestañas clásicas y volumen...",
  "success": true
}
```

---

### Test Endpoint Manychat

```http
GET /api/v1/manychat/test/{business_id}
```

**Descripción:** Endpoint de prueba para verificar integración.

---

### Eliminar Contexto Manychat

```http
DELETE /api/v1/manychat/context/{business_id}/{user_id}
```

---

### Obtener Contexto Manychat

```http
GET /api/v1/manychat/context/{business_id}/{user_id}
```

---

## RAG Testing

### Query RAG Pipeline

```http
POST /api/v1/rag/query
```

**Descripción:** Testear el pipeline RAG directamente.

**Body:**
```json
{
  "business_id": 1,
  "query": "¿Cuánto cuestan las extensiones de pestañas?",
  "chat_id": 123456789
}
```

**Response:**
```json
{
  "query": "¿Cuánto cuestan las extensiones de pestañas?",
  "response": "Las extensiones de pestañas clásicas tienen un costo de $85.00 con duración de 120 minutos. María González es especialista en esta técnica.",
  "retrieved_documents": [
    {
      "type": "service",
      "name": "Extensiones de Pestañas Clásicas",
      "relevance_score": 0.95
    }
  ],
  "processing_time_ms": 850
}
```

---

## WebApp (Interfaz Web)

### Dashboard Principal

```http
GET /webapp/dashboard?business_id=1
```

**Response:** HTML (dashboard administrativo)

---

### Listado de Productos (WebApp)

```http
GET /webapp/products?business_id=1
```

**Response:** HTML (gestión de productos)

---

### Listado de Servicios (WebApp)

```http
GET /webapp/services?business_id=1
```

**Response:** HTML (gestión de servicios)

---

### Configuración de Negocio

```http
GET /webapp/business/settings/{business_id}
```

**Response:** HTML (configuración)

---

### Dashboard de Empleados

```http
GET /webapp/employees/dashboard/{business_id}
```

**Response:** HTML (gestión de empleados)

---

### Formulario Crear Empleado

```http
GET /webapp/employees/form/{business_id}
```

**Response:** HTML (formulario de creación)

---

### Formulario Editar Empleado

```http
GET /webapp/employees/form/{business_id}/{employee_id}
```

**Response:** HTML (formulario de edición)

---

### Servicios de Empleado

```http
GET /webapp/employees/{employee_id}/services
```

**Response:** HTML (asignación de servicios)

---

### Horario de Empleado

```http
GET /webapp/employees/{employee_id}/schedule
```

**Response:** HTML (gestión de horarios)

---

### Dashboard de Citas

```http
GET /webapp/appointments/dashboard/{business_id}
```

**Response:** HTML (gestión de citas)

---

### Calendario de Citas

```http
GET /webapp/appointments/calendar/{business_id}
```

**Response:** HTML (vista calendario)

---

### Configuración de Citas

```http
GET /webapp/appointments/settings/{business_id}
```

**Response:** HTML (horarios y configuración)

---

## Admin (Plataforma)

### Crear Invitación

```http
POST /api/v1/admin/invitations
```

**Requiere:** Platform Admin

**Body:**
```json
{
  "business_id": 1,
  "email": "nuevo.usuario@example.com",
  "role": "ADMIN",
  "inviter_notes": "Nuevo administrador del negocio"
}
```

**Response:**
```json
{
  "id": 1,
  "business_id": 1,
  "email": "nuevo.usuario@example.com",
  "role": "ADMIN",
  "token": "inv_abc123xyz789",
  "invitation_url": "https://api.tudominio.com/api/v1/auth/invite/accept?token=inv_abc123xyz789",
  "status": "PENDING",
  "expires_at": "2025-12-10T20:00:00",
  "created_at": "2025-12-03T20:00:00"
}
```

**Roles disponibles:** `OWNER`, `ADMIN`, `STAFF`, `VIEWER`

---

### Listar Invitaciones

```http
GET /api/v1/admin/invitations?business_id=1&status=PENDING
```

**Query Parameters:**
- `business_id` (opcional)
- `email` (opcional)
- `status` (opcional): PENDING, ACCEPTED, EXPIRED, REVOKED

---

### Revocar Invitación

```http
DELETE /api/v1/admin/invitations/{invitation_id}
```

---

## Metadatos (ENUMs)

### Obtener Todos los Metadatos

```http
GET /api/v1/metadata/
```

**Response:**
```json
{
  "employee_roles": [
    {"value": "LASHIST", "label": "Lash Artist"},
    {"value": "FACIALIST", "label": "Facialist"}
  ],
  "employee_statuses": [
    {"value": "ACTIVE", "label": "Activo"},
    {"value": "INACTIVE", "label": "Inactivo"}
  ],
  "service_categories": [
    {"value": "BEAUTY", "label": "Belleza"},
    {"value": "HAIR", "label": "Cabello"}
  ],
  "service_types": [
    {"value": "INDIVIDUAL", "label": "Individual"},
    {"value": "GROUP", "label": "Grupal"}
  ],
  "appointment_statuses": [
    {"value": "PENDING", "label": "Pendiente"},
    {"value": "CONFIRMED", "label": "Confirmada"}
  ],
  "days_of_week": [
    {"value": "MONDAY", "label": "Lunes"},
    {"value": "TUESDAY", "label": "Martes"}
  ]
}
```

---

### Roles de Empleados

```http
GET /api/v1/metadata/employee/roles
```

---

### Estados de Empleados

```http
GET /api/v1/metadata/employee/statuses
```

---

### Categorías de Servicios

```http
GET /api/v1/metadata/service/categories
```

---

### Tipos de Servicios

```http
GET /api/v1/metadata/service/types
```

---

### Estados de Citas

```http
GET /api/v1/metadata/appointment/statuses
```

---

### Días de la Semana

```http
GET /api/v1/metadata/schedule/days
```

---

## Health Checks

### Health Check Básico

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "mode": "webhooks",
  "webhook_url": "https://api.tudominio.com"
}
```

---

### Health Check Detallado

```http
GET /api/v1/health
```

**Response:**
```json
{
  "status": "healthy",
  "mode": "webhooks",
  "webhook_url": "https://api.tudominio.com",
  "services": {
    "database": "connected",
    "redis": "connected",
    "chromadb": "initialized"
  },
  "active_bots": 3,
  "uptime_seconds": 86400
}
```

---

## Códigos de Estado HTTP

| Código | Significado | Cuándo se usa |
|--------|-------------|---------------|
| `200 OK` | Éxito | GET, PUT exitosos |
| `201 Created` | Recurso creado | POST exitoso |
| `204 No Content` | Éxito sin contenido | DELETE exitoso |
| `400 Bad Request` | Request inválido | Validación falla |
| `401 Unauthorized` | No autenticado | Token inválido/expirado |
| `403 Forbidden` | Sin permisos | Usuario sin acceso |
| `404 Not Found` | Recurso no existe | ID inválido |
| `422 Unprocessable Entity` | Entidad inválida | Error de validación Pydantic |
| `500 Internal Server Error` | Error del servidor | Excepción no manejada |

---

## Autenticación en Requests

### Usando Cookies (Navegador)

Las cookies `access_token` y `refresh_token` se configuran automáticamente después del login OAuth.

```bash
curl http://localhost:8000/api/v1/auth/me \
  --cookie "access_token=YOUR_TOKEN"
```

---

### Usando Bearer Token (API)

```bash
curl http://localhost:8000/api/v1/businesses/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

---

### Refrescando Token Expirado

```bash
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Cookie: refresh_token=YOUR_REFRESH_TOKEN"
```

---

## Ejemplos de Flujos Completos

### Flujo 1: Crear Negocio y Configurar Bot

```bash
# 1. Crear negocio
curl -X POST http://localhost:8000/api/v1/businesses/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "name": "Mi Salón de Belleza",
    "business_type": "BEAUTY",
    "email": "info@misalon.com",
    "telegram_bot_token": "YOUR_BOT_TOKEN"
  }'

# 2. Configurar webhook
curl -X POST http://localhost:8000/api/v1/telegram/setup-webhooks \
  -H "Content-Type: application/json" \
  -d '{"business_ids": [2]}'

# 3. Verificar estado
curl http://localhost:8000/api/v1/telegram/webhook-status
```

---

### Flujo 2: Gestión Completa de Empleado

```bash
# 1. Crear empleado
EMPLOYEE_ID=$(curl -X POST http://localhost:8000/api/v1/employees/ \
  -H "Content-Type: application/json" \
  -d '{
    "business_id": 1,
    "first_name": "María",
    "last_name": "González",
    "role": "LASHIST"
  }' | jq -r '.id')

# 2. Crear servicios del empleado
curl -X POST http://localhost:8000/api/v1/employee-services/ \
  -H "Content-Type: application/json" \
  -d '{
    "employee_id": '$EMPLOYEE_ID',
    "service_id": 1,
    "custom_price": 90.00
  }'

# 3. Configurar horarios (bulk)
curl -X POST http://localhost:8000/api/v1/employee-slots/bulk \
  -H "Content-Type: application/json" \
  -d '{
    "employee_id": '$EMPLOYEE_ID',
    "slots": [
      {"day_of_week": "MONDAY", "start_time": "09:00:00", "end_time": "17:00:00"},
      {"day_of_week": "TUESDAY", "start_time": "09:00:00", "end_time": "17:00:00"}
    ]
  }'
```

---

### Flujo 3: Agendar Cita con Validación

```bash
# 1. Verificar disponibilidad
curl "http://localhost:8000/api/v1/appointments/availability-by-employee?employee_id=1&date_from=2025-12-05&date_to=2025-12-05&duration_minutes=120"

# 2. Crear cita
curl -X POST http://localhost:8000/api/v1/appointments/ \
  -H "Content-Type: application/json" \
  -d '{
    "business_id": 1,
    "service_id": 1,
    "employee_id": 1,
    "appointment_datetime": "2025-12-05T10:00:00",
    "duration_minutes": 120,
    "client_name": "Ana Rodríguez",
    "client_phone": "+53 5 555 1111"
  }'

# 3. Confirmar cita
curl -X PUT http://localhost:8000/api/v1/appointments/1 \
  -H "Content-Type: application/json" \
  -d '{"status": "CONFIRMED"}'
```

---

## Rate Limiting (Recomendado para Producción)

Configurar Nginx con rate limiting:

```nginx
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;

server {
    location /api/ {
        limit_req zone=api_limit burst=20 nodelay;
        proxy_pass http://localhost:8000;
    }
}
```

---

## Documentación Interactiva

**Swagger UI:** `http://localhost:8000/docs`

**ReDoc:** `http://localhost:8000/redoc`

---

**Última actualización:** Diciembre 2025  
**Versión API:** v1  
**Total Endpoints:** 100+
