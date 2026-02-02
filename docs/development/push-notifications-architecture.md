# Push Notifications Architecture - Lab406 Platform

**Fecha:** Febrero 2026  
**Estado:** Planificación técnica  
**Versión:** 1.0

## 📋 Resumen Ejecutivo

Documento técnico para implementación de notificaciones push web mediante PWA (Progressive Web App) para la plataforma Lab406. Cubre dos casos de uso principales:

1. **Plataforma de Administración**: Notificaciones para dueños/admins de negocio
2. **Chat de Clientes**: Notificaciones para clientes finales de cada negocio

---

## 🏗️ Arquitectura General

### Componentes Requeridos

#### Backend
- **Modelo de datos**: Tabla `push_subscriptions` para almacenar tokens de usuario
- **Endpoints API**: Registro/eliminación de subscripciones
- **Servicio de envío**: Implementación de Web Push Protocol
- **Librería Python**: `pywebpush` para envío de notificaciones
- **VAPID Keys**: Par de llaves pública/privada (generadas una vez)

#### Frontend
- **Service Worker**: Archivo JS que corre en background para recibir notificaciones
- **Manifest.json**: Configuración de la PWA (nombre, íconos, colores)
- **Push API**: Registro de subscripciones del navegador
- **Notifications API**: Mostrar notificaciones al usuario

#### Infraestructura
- **HTTPS**: Obligatorio (ya implementado con Nginx)
- **SSL/TLS**: Certificado válido para todos los subdominios

---

## 1️⃣ Plataforma de Administración (`iris.lab406.com`)

### Arquitectura: PWA Única

**Dominio:** `iris.lab406.com`

### Características
- Una sola PWA para todos los dueños de negocio
- Manifest.json con branding de "Lab406"
- Notificaciones agregadas de todos los negocios del usuario

### Limitaciones
- Solo una PWA instalable por dominio
- Todos los admins comparten la misma app instalada

### Casos de Uso de Notificaciones

#### Eventos Notificables
- Nueva cita agendada
- Cita cancelada por cliente
- Cita confirmada
- Nueva orden desde Telegram
- Cliente esperando respuesta
- Recordatorio de citas próximas
- Resumen diario de métricas/ventas

#### Estructura de Notificación
```
Título: "Nueva cita - [Nombre del Negocio]"
Cuerpo: "[Cliente] agendó [Servicio] para [Fecha/Hora]"
Icono: Logo del negocio o Lab406
Acción: Click → Abre vista de citas en el negocio específico
```

### Implementación Técnica

#### Tabla de Base de Datos
```
push_subscriptions:
- id (PK)
- user_id (FK → business_users)
- business_id (FK → businesses) [NULL para admin general]
- subscription_data (JSON) → Token del navegador
- device_info (JSON, opcional)
- is_active (boolean)
- created_at, updated_at
```

#### Endpoints API
- `POST /api/v1/admin/push/subscribe` → Registrar subscription
- `DELETE /api/v1/admin/push/unsubscribe` → Eliminar subscription
- `GET /api/v1/admin/push/subscriptions` → Listar subscriptions del usuario

#### Manifest.json (Estático)
```json
{
  "name": "Lab406 Business Manager",
  "short_name": "Lab406",
  "start_url": "/webapp",
  "display": "standalone",
  "background_color": "#ffffff",
  "theme_color": "#2E5CB8",
  "icons": [...]
}
```

---

## 2️⃣ Chat de Clientes (Multitenancy)

### Opción A: Dominio Único (No Recomendado)

**Dominio:** `iris.lab406.com/chat/{business_slug}`

#### Características
- Una sola PWA para todos los negocios
- Manifest.json dinámico que cambia según el negocio visitado
- Cliente ve nombre del negocio al instalar

#### Limitación Crítica
- Cliente solo puede instalar UNA PWA en su dispositivo
- Si instala PWA del "Negocio A" y luego "Negocio B", la segunda reemplaza la primera
- No pueden coexistir múltiples PWAs de diferentes negocios

#### Solución en este escenario
- PWA genérica que agrupa todos los chats del cliente
- Notificaciones llegan de todos los negocios donde es cliente
- Similar a la app de Telegram/WhatsApp: una app, múltiples chats

---

### Opción B: Subdominios (✅ RECOMENDADO)

**Arquitectura:** `{business_slug}.lab406.com`

#### Características
- Cada negocio tiene su propia PWA independiente
- Cliente puede instalar múltiples PWAs (una por negocio)
- Branding completo e independiente por negocio
- PWAs coexisten en el home screen del dispositivo

#### Ventajas
- Experiencia nativa: Cada PWA se siente como app independiente
- Branding profesional: Logo, colores, nombre del negocio
- Notificaciones separadas por negocio
- URLs limpias: `salon-iris.lab406.com`, `gym-fitness.lab406.com`
- Escalabilidad: Soporta cientos de negocios
- Marketing: URLs fáciles de compartir

#### Casos de Uso de Notificaciones

##### Eventos Notificables
- Confirmación de cita agendada
- Cancelación de cita (por negocio)
- Recordatorio pre-cita (ej: "Tu cita es en 1 hora")
- Cambio/reprogramación de cita
- Nueva promoción disponible
- Mensaje del negocio
- Orden lista para recoger

##### Estructura de Notificación
```
Título: "Recordatorio de Cita"
Cuerpo: "Tu cita en [Negocio] es en 1 hora"
Icono: Logo del negocio específico
Badge: Número de notificaciones pendientes
Acción: Click → Abre chat del negocio
```

#### Implementación Técnica

##### Tabla de Base de Datos
```
push_subscriptions_clients:
- id (PK)
- telegram_user_id (FK → users) → Identificador del cliente
- business_id (FK → businesses) → Negocio específico
- subscription_data (JSON) → Token del navegador
- device_info (JSON, opcional)
- is_active (boolean)
- created_at, updated_at

UNIQUE INDEX: (telegram_user_id, business_id, device_info)
```

##### Endpoints API
- `POST /api/v1/chat/{business_slug}/push/subscribe` → Registrar subscription
- `DELETE /api/v1/chat/{business_slug}/push/unsubscribe` → Eliminar subscription
- `GET /api/v1/chat/{business_slug}/push/status` → Estado de notificaciones

##### Manifest.json Dinámico
```
Endpoint: /chat/{business_slug}/manifest.json

Response (generado dinámicamente):
{
  "name": "[Nombre del Negocio]",
  "short_name": "[Nombre Corto]",
  "start_url": "/chat/{business_slug}",
  "display": "standalone",
  "background_color": "[business.brand_color_primary]",
  "theme_color": "[business.brand_color_primary]",
  "icons": [
    {
      "src": "[business.logo_url]",
      "sizes": "512x512",
      "type": "image/png",
      "purpose": "any maskable"
    }
  ]
}
```

##### Configuración Nginx (Wildcard)
```nginx
server {
    server_name *.lab406.com;
    
    # Detectar business_slug desde subdominio
    # Proxy pass al backend con slug
    
    ssl_certificate /path/to/wildcard-cert.pem;
    ssl_certificate_key /path/to/wildcard-key.pem;
}
```

##### Detección de Negocio en Backend
```python
# Método 1: Por subdominio
hostname = request.headers.get('host')
slug = hostname.split('.')[0]  # salon-iris.lab406.com → salon-iris

# Método 2: Por query param (fallback)
slug = request.args.get('business_slug')

# Buscar negocio por slug
business = db.query(Business).filter(Business.slug == slug).first()
```

---

## 🔧 Componentes Técnicos Compartidos

### VAPID Keys (Generación única)
```bash
# Generar par de llaves (ejecutar una vez)
python -c "from py_vapid import Vapid; v = Vapid(); v.generate_keys(); print(v.private_pem()); print(v.public_key())"

# Guardar en variables de entorno
VAPID_PRIVATE_KEY=<private_key>
VAPID_PUBLIC_KEY=<public_key>
VAPID_CLAIMS_EMAIL=admin@lab406.com
```

### Service Worker (Base genérica)
```javascript
// Ubicación: /static/sw.js (admin) o /static/chat/sw.js (clientes)

self.addEventListener('push', function(event) {
  const data = event.data.json();
  self.registration.showNotification(data.title, {
    body: data.body,
    icon: data.icon,
    badge: data.badge,
    data: data.url,
    actions: data.actions
  });
});

self.addEventListener('notificationclick', function(event) {
  event.notification.close();
  event.waitUntil(clients.openWindow(event.notification.data));
});
```

### Envío de Notificaciones (Backend)
```python
from pywebpush import webpush, WebPushException

def send_push_notification(subscription_info, message_data):
    try:
        webpush(
            subscription_info=subscription_info,
            data=json.dumps(message_data),
            vapid_private_key=VAPID_PRIVATE_KEY,
            vapid_claims={
                "sub": f"mailto:{VAPID_CLAIMS_EMAIL}"
            }
        )
        return True
    except WebPushException as e:
        # Manejar errores (subscription expirada, etc.)
        return False
```

---

## 📊 Comparación de Opciones

| Característica | Admin (Único) | Chat (Único) | Chat (Subdominios) |
|----------------|---------------|--------------|---------------------|
| **Múltiples PWAs** | N/A (solo admins) | ❌ Solo 1 | ✅ Ilimitadas |
| **Branding independiente** | Lab406 | ⚠️ Limitado | ✅ Completo |
| **URLs limpias** | ✅ | ⚠️ | ✅ |
| **Coexistencia de apps** | N/A | ❌ | ✅ |
| **Complejidad Nginx** | Baja | Baja | Media |
| **Complejidad Backend** | Baja | Baja | Media |
| **Escalabilidad** | Alta | Baja | Alta |
| **Experiencia profesional** | ⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |

---

## ✅ Decisión Técnica Recomendada

### Para Administración (`iris.lab406.com`)
- **Opción:** PWA única con manifest estático
- **Justificación:** Dueños de negocio solo necesitan una app para gestionar

### Para Chat de Clientes
- **Opción:** Subdominios con PWAs independientes
- **Justificación:** 
  - Clientes pueden interactuar con múltiples negocios
  - Branding profesional e independiente
  - Mejor experiencia de usuario
  - Escalable a largo plazo

---

## 🚀 Plan de Implementación Sugerido

### Fase 1: Admin PWA + Infraestructura Base (1 semana)
1. Configurar VAPID keys
2. Crear modelo `push_subscriptions`
3. Implementar endpoints de registro
4. Service Worker para admin
5. Manifest.json estático para Lab406
6. Integración básica con pywebpush

### Fase 2: Chat PWA con Subdominios (1-2 semanas)
1. Configurar Nginx wildcard SSL
2. Lógica de detección de business por subdominio
3. Endpoint de manifest.json dinámico
4. Service Worker para chat
5. Modelo `push_subscriptions_clients`
6. Endpoints de registro por negocio

### Fase 3: Notificaciones Inteligentes (1 semana)
1. Triggers de eventos (citas, órdenes)
2. Lógica de envío contextual
3. Templates de notificaciones
4. Rate limiting
5. UI para gestionar preferencias

---

## ⚠️ Consideraciones Importantes

### Limitaciones Técnicas
- **iOS requiere instalación**: En iPhone, usuario DEBE "Agregar a Inicio" para recibir notificaciones
- **Confiabilidad**: Delays de segundos/minutos son normales
- **Permisos revocables**: Usuario puede desactivar en cualquier momento
- **Batería**: Notificaciones frecuentes impactan batería del dispositivo

### Seguridad
- HTTPS obligatorio (ya implementado)
- VAPID keys aseguran autenticidad del servidor
- Subscriptions encriptadas end-to-end
- Validar origen de requests en backend

### Rate Limiting
- Máximo 5 notificaciones por usuario por hora (configurable)
- Agrupar notificaciones similares (ej: "3 nuevas citas")
- Respetar horarios de descanso (22:00 - 08:00)

---

## 📚 Referencias Técnicas

- **Web Push Protocol**: RFC 8030
- **VAPID**: RFC 8292
- **Push API**: W3C Standard
- **Service Workers**: W3C Standard
- **Librería Python**: `pywebpush` (https://github.com/web-push-libs/pywebpush)

---

## 🔄 Mantenimiento y Monitoreo

### Métricas a Rastrear
- Tasa de conversión de instalación PWA
- Tasa de aceptación de permisos de notificación
- Tasa de apertura de notificaciones
- Subscriptions activas vs inactivas
- Errores de envío (subscriptions expiradas)

### Limpieza Automática
- Eliminar subscriptions inactivas (>90 días)
- Detectar subscriptions expiradas en envío
- Logs de errores de push para debugging

---

**Documento preparado para:** Lab406 Platform  
**Última actualización:** Febrero 2026  
**Contacto técnico:** Equipo de desarrollo Lab406
