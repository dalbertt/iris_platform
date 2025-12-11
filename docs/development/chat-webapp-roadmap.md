# Chat WebApp - Plan de Desarrollo

## Contexto del Proyecto

### Problema Identificado
- **Instagram/Facebook**: Manychat no permite respuestas asíncronas vía Send API (error 3041 "Channel is disabled")
- **WhatsApp Business API**: Bloqueado para números cubanos (principal mercado objetivo)
- **Necesidad**: Canal de conversación controlado para clientes que no usan Telegram

### Solución Estratégica
Crear WebApp de chat propia que permita:
1. **Corto plazo**: Chat funcional básico para atender clientes desde Instagram/Facebook
2. **Mediano plazo**: Branding personalizado por negocio
3. **Largo plazo**: PWA instalable con gestión de citas y multi-negocio

---

## Arquitectura del Sistema

### Stack Tecnológico

#### Fase 1 (MVP)
```
Frontend:
- HTML5 semántico
- Tailwind CSS (vía CDN, sin build process)
- Vanilla JavaScript
- LocalStorage para sesiones

Backend:
- FastAPI (existente)
- Jinja2 templates (ya configurado)
- Endpoints REST
- Integración con RAG existente (OpenAI + ChromaDB)

Estado:
- Redis (contexto conversacional)
- PostgreSQL (historial persistente)
- LocalStorage (sesión del navegador)
```

#### Fase 3 (PWA)
```
Adicional:
- manifest.json
- Service Worker (Workbox)
- Push Notifications API
- IndexedDB (caché offline)
```

### Flujo de Usuario

```
Instagram/Facebook (Manychat)
         ↓
"Hola! Chatea aquí:"
         ↓
Botones:
  [💬 Chat Web] → tu-dominio.com/chat/nombre-negocio
  [📱 Telegram] → t.me/nombre_bot
         ↓
WebApp Chat (nuestra plataforma)
         ↓
Conversación completa con IA
```

### Arquitectura Técnica

```
Usuario → www.tu-dominio.com/chat/peluqueria-maria
    ↓
FastAPI (Jinja2) → Renderiza template con datos del negocio
    ↓
HTML carga → JavaScript inicia sesión (LocalStorage)
    ↓
Usuario escribe mensaje
    ↓
POST /api/v1/chat/send
  {
    business_id: 1,
    session_id: "sess_xyz123",
    message: "Quiero agendar una cita"
  }
    ↓
Backend procesa (mismo flujo que Telegram):
  - Contexto de Redis
  - Análisis de intención
  - Retrieval RAG
  - OpenAI Tools
  - Respuesta
    ↓
Response JSON: {"response": "Perfecto! ¿Qué día prefieres?"}
    ↓
JavaScript muestra respuesta en UI
```

---

## Plan de Desarrollo por Fases

### FASE 1: Chat Simple MVP (1-2 días)
**Objetivo**: Solución inmediata funcional para clientes

**Tiempo estimado**: 10-12 horas

#### Características
- ✅ Chat funcional (enviar/recibir mensajes)
- ✅ Historial de conversación (últimos 20 mensajes)
- ✅ Responsive (mobile-first)
- ✅ URL única por negocio: `tu-dominio.com/chat/nombre-negocio`
- ✅ Sesión anónima (no requiere registro)
- ✅ Conectado a RAG existente

#### Estructura de Archivos
```
app/
├── static/
│   └── chat/
│       ├── index.html          # UI del chat
│       ├── styles.css          # Estilos personalizables
│       └── chat.js             # Lógica de mensajería
├── templates/
│   └── chat_wrapper.html       # Jinja2 template con datos del negocio
├── api/endpoints/
│   └── webapp_chat.py          # Nuevos endpoints
└── schemas/
    └── chat.py                 # Schemas para mensajes
```

#### Desglose de Tareas
| Tarea | Tiempo | Descripción |
|-------|--------|-------------|
| Template HTML/CSS | 3h | UI básica responsive tipo WhatsApp |
| JavaScript chat | 3h | Lógica de envío/recepción mensajes |
| Endpoints backend | 2h | `/chat/{slug}` y `/api/v1/chat/send` |
| Integración RAG | 2h | Conectar a pipeline existente |
| Testing | 2h | Validación flujo completo |

#### Vista Previa UI
```
┌─────────────────────────────────────┐
│  [Logo] Peluquería María      [⋮]  │
├─────────────────────────────────────┤
│                                     │
│  Hola! 👋                           │
│  Soy Iris, tu asistente virtual    │
│  ¿En qué puedo ayudarte?           │
│  [Bot - 10:30]                      │
│                                     │
│              Hola, quiero agendar  │
│              una cita para corte   │
│              [Tú - 10:31]          │
│                                     │
│  Perfecto! Te muestro...           │
│  [Bot - 10:31]                      │
│                                     │
├─────────────────────────────────────┤
│ [Escribe un mensaje...]      [📎] │
└─────────────────────────────────────┘
```

---

### FASE 2: Multi-tenancy y Branding (2-3 días)
**Objetivo**: Personalización por negocio

**Tiempo estimado**: 16-20 horas

#### Nuevas Características
- ✅ Colores personalizados por negocio (primario, secundario)
- ✅ Logo del negocio en header
- ✅ Mensaje de bienvenida custom
- ✅ Botones de acción rápida configurables
- ✅ Slug amigable: `/chat/peluqueria-maria`

#### Modelo de Base de Datos
```python
# Agregar a Business model
class Business:
    # ... campos existentes
    
    # Chat WebApp configuration
    chat_enabled: bool = Column(Boolean, default=True)
    chat_slug: str = Column(String(100), unique=True, index=True)
    chat_primary_color: str = Column(String(7), default="#25D366")
    chat_secondary_color: str = Column(String(7), default="#128C7E")
    chat_welcome_message: str = Column(Text, nullable=True)
    chat_logo_url: str = Column(String(500), nullable=True)
    chat_show_business_hours: bool = Column(Boolean, default=True)
    chat_quick_replies: JSONB = Column(JSONB, nullable=True)
    # Ejemplo: ["Ver servicios", "Agendar cita", "Precios"]
```

#### Migración Alembic
```python
"""add_chat_webapp_configuration

Revision ID: <generated>
Revises: <previous>
Create Date: 2025-12-10
"""

def upgrade():
    op.add_column('businesses', sa.Column('chat_enabled', sa.Boolean(), default=True))
    op.add_column('businesses', sa.Column('chat_slug', sa.String(100), unique=True))
    op.add_column('businesses', sa.Column('chat_primary_color', sa.String(7), default='#25D366'))
    op.add_column('businesses', sa.Column('chat_secondary_color', sa.String(7), default='#128C7E'))
    op.add_column('businesses', sa.Column('chat_welcome_message', sa.Text()))
    op.add_column('businesses', sa.Column('chat_logo_url', sa.String(500)))
    op.add_column('businesses', sa.Column('chat_show_business_hours', sa.Boolean(), default=True))
    op.add_column('businesses', sa.Column('chat_quick_replies', JSONB()))
    
    op.create_index('ix_businesses_chat_slug', 'businesses', ['chat_slug'])

def downgrade():
    # ... reverses
```

---

### FASE 3: PWA + Funcionalidades Avanzadas (1 semana)
**Objetivo**: App instalable con funcionalidades completas

**Tiempo estimado**: 40-50 horas

#### Características PWA
- ✅ `manifest.json` (nombre, iconos, colores)
- ✅ Service Worker (funciona offline)
- ✅ Instalable en home screen (iOS/Android)
- ✅ Notificaciones push (nuevos mensajes)
- ✅ Caché de mensajes offline

#### Funcionalidades Adicionales
- ✅ Login opcional (ver historial en múltiples dispositivos)
- ✅ Panel de citas (ver/cancelar/reagendar)
- ✅ Historial completo de conversaciones
- ✅ Envío de imágenes (productos, comprobantes)
- ✅ Botones de pago integrados
- ✅ Multi-negocio (usuario chatea con varios negocios)

#### manifest.json
```json
{
  "name": "Peluquería María - Asistente Virtual",
  "short_name": "Peluquería María",
  "description": "Chatea con nosotros, agenda citas y más",
  "start_url": "/chat/peluqueria-maria",
  "display": "standalone",
  "background_color": "#ffffff",
  "theme_color": "#25D366",
  "icons": [
    {
      "src": "/static/icons/icon-192.png",
      "sizes": "192x192",
      "type": "image/png"
    },
    {
      "src": "/static/icons/icon-512.png",
      "sizes": "512x512",
      "type": "image/png"
    }
  ]
}
```

#### Service Worker (básico)
```javascript
// sw.js
const CACHE_NAME = 'chat-v1';
const urlsToCache = [
  '/chat/',
  '/static/chat/styles.css',
  '/static/chat/chat.js'
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.addAll(urlsToCache))
  );
});

self.addEventListener('fetch', event => {
  event.respondWith(
    caches.match(event.request)
      .then(response => response || fetch(event.request))
  );
});
```

---

## Roadmap de Implementación

### Mes 1: MVP (Lo que implementamos ahora)
- Chat funcional
- Multi-negocio básico (slug por URL)
- Sin login
- Responsive mobile

### Mes 2: Branding y UX
- Personalización visual completa
- Logo, colores por negocio
- Mensajes de bienvenida customizables
- Quick replies configurables
- Panel de administración para configurar chat

### Mes 3: PWA Base
- manifest.json
- Service Worker básico
- Instalable como app
- Funciona offline (caché básico)

### Mes 4: Features Avanzadas
- Sistema de login/registro opcional
- Panel de usuario (historial, perfil)
- Gestión de citas desde la app
- Notificaciones push
- Multi-negocio con switching
- Envío de imágenes
- Integración de pagos

---

## Estimación de Costos de Desarrollo

| Fase | Horas | Días (8h/día) | Complejidad |
|------|-------|---------------|-------------|
| Fase 1 (MVP) | 10-12h | 1-2 días | Baja ⭐ |
| Fase 2 (Branding) | 16-20h | 2-3 días | Media ⭐⭐ |
| Fase 3 (PWA) | 40-50h | 5-7 días | Alta ⭐⭐⭐ |
| **TOTAL** | **66-82h** | **8-12 días** | Gradual |

---

## Endpoints Backend (Fase 1)

### GET `/chat/{business_slug}`
Renderiza la interfaz de chat para un negocio específico.

**Parámetros:**
- `business_slug`: Identificador único del negocio (ej: "peluqueria-maria")

**Response:**
- HTML (Jinja2 template) con datos del negocio inyectados

**Ejemplo:**
```
GET /chat/peluqueria-maria
→ Renderiza chat_wrapper.html con:
  - business_id: 1
  - business_name: "Peluquería María"
  - logo_url: "/static/logos/peluqueria.png"
  - primary_color: "#25D366"
```

### POST `/api/v1/chat/send`
Envía mensaje del usuario y obtiene respuesta del asistente.

**Request Body:**
```json
{
  "business_id": 1,
  "session_id": "sess_1733876543_abc123",
  "message": "Quiero agendar una cita para mañana"
}
```

**Response:**
```json
{
  "response": "¡Perfecto! ¿Para qué servicio deseas agendar?",
  "timestamp": "2025-12-10T15:30:00Z",
  "message_id": "msg_xyz789"
}
```

**Integración:**
```python
# Reutiliza el pipeline existente de Telegram:
# 1. Obtener contexto de Redis
# 2. Análisis de intención (intent_analyzer)
# 3. Retrieval RAG (rag_service)
# 4. Procesamiento con OpenAI Tools (unified_conversation_with_tools)
# 5. Formatear respuesta para web (sin markdown complejo)
```

### GET `/api/v1/chat/history/{session_id}`
Obtiene historial de conversación (opcional para Fase 2).

**Response:**
```json
{
  "messages": [
    {
      "role": "user",
      "content": "Hola",
      "timestamp": "2025-12-10T15:00:00Z"
    },
    {
      "role": "assistant",
      "content": "¡Hola! ¿En qué puedo ayudarte?",
      "timestamp": "2025-12-10T15:00:01Z"
    }
  ]
}
```

---

## Consideraciones de Seguridad

### Fase 1 (MVP)
- ✅ Rate limiting por sesión (10 mensajes/minuto)
- ✅ Validación de business_id existente
- ✅ Sanitización de input del usuario
- ✅ CORS configurado correctamente

### Fase 2
- ✅ CSRF tokens para sesiones autenticadas
- ✅ Validación de slug único
- ✅ Sanitización HTML en mensajes customizables

### Fase 3 (PWA)
- ✅ HTTPS obligatorio (requisito de Service Workers)
- ✅ Tokens JWT para usuarios autenticados
- ✅ Validación de permisos por negocio
- ✅ Encriptación de mensajes sensibles (opcional)

---

## Integración con Servicios Existentes

### RAG Service
```python
# El chat web usa el mismo pipeline que Telegram:

chat_id = f"webapp_{session_id}_{business_id}"
context = conversation_context_service.get_context(chat_id)

response = await unified_conversation_with_tools.process_message_with_tools(
    user_message=message,
    conversation_context=context,
    business_id=business_id,
    chat_id=chat_id,
    db=db,
    retrieved_documents=documents,
    intent_analysis=intent
)
```

### Appointment System
- El chat puede detectar intenciones de agendamiento
- Muestra calendario inline (Fase 3)
- Confirmación de citas vía chat

### Product Catalog
- Buscar productos vía chat
- Mostrar imágenes en tarjetas (Fase 2+)
- Agregar a carrito (Fase 3+)

---

## Ventajas Estratégicas del Negocio

### Control Total
- ✅ No dependes de Manychat, Meta, o terceros
- ✅ Datos de conversaciones son tuyos
- ✅ Analytics completos del comportamiento

### Escalabilidad
- ✅ Un código sirve para infinitos negocios
- ✅ Personalización automática por business_id
- ✅ PWA = experiencia nativa sin App Stores

### Monetización
- ✅ Chat básico: incluido en plan base
- ✅ Chat personalizado: upgrade a plan premium
- ✅ PWA instalable: feature de plan enterprise
- ✅ White-label para agencias

### Diferenciación
- ✅ Competencia usa herramientas genéricas
- ✅ Tú ofreces experiencia branded
- ✅ Integración perfecta con tu IA

---

## Alternativas Descartadas

### WhatsApp Business API
- ❌ Bloqueado para números cubanos
- ❌ Costos por mensaje ($0.005-0.01)
- ❌ Requiere proveedores (Twilio, 360Dialog)

### Instagram/Facebook directo vía Manychat
- ❌ Send API bloqueado (error 3041 "Channel is disabled")
- ❌ Ventana de 24 horas restrictiva
- ❌ Dependencia de políticas cambiantes de Meta

### Widget embebible en webs de clientes
- ❌ Solo 20-30% de clientes tienen web propia
- ❌ Plataformas de catálogos no permiten scripts custom
- ❌ Requiere coordinación con webmasters

### Telegram embebido
- ❌ Requiere cuenta de Telegram
- ❌ Login cada vez que entra
- ❌ Mejor enviar directo a bot de Telegram

---

## Próximos Pasos

### Inmediato (Hoy)
1. Crear estructura de archivos (Fase 1)
2. Implementar template HTML básico
3. JavaScript de mensajería
4. Endpoints backend mínimos
5. Testing con un negocio de prueba

### Esta Semana
1. Refinar UI según feedback
2. Agregar campos a modelo Business
3. Migración Alembic
4. Documentación de API

### Próximas Semanas
1. Implementar Fase 2 (branding)
2. Panel de administración para configurar chat
3. Planificar Fase 3 (PWA)

---

## Conclusión

El Chat WebApp es la **solución estratégica correcta** para el negocio:

1. **Resuelve el problema inmediato**: Clientes que no usan Telegram
2. **Control total**: Plataforma propia sin dependencias externas
3. **Escalable**: De MVP a PWA completa de forma gradual
4. **Monetizable**: Feature diferenciador de planes premium
5. **Viable**: 1-2 días para tener algo funcional

La implementación por fases permite:
- ✅ Validar con clientes reales rápidamente (Fase 1)
- ✅ Iterar según feedback (Fase 2)
- ✅ Invertir en PWA solo si tiene tracción (Fase 3)

---

**Fecha de creación**: 10 de diciembre, 2025
**Última actualización**: 10 de diciembre, 2025
**Estado**: Planificación completada, pendiente de implementación
