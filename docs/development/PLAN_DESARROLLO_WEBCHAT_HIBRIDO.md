# Plan de Desarrollo: Migración a Web Chat + Sistema Híbrido Productos/Servicios

**Fecha de creación:** 27 de enero de 2026  
**Versión:** 1.0  
**Estado:** Documento de planificación activo

---

## 📊 CONTEXTO ESTRATÉGICO

### Decisión de Canal Principal
**Web Chat** = Canal único viable y profesional
- ✅ Mayor profesionalismo percibido
- ✅ Fácil adopción (no requiere apps adicionales)
- ✅ Control total del frontend/backend
- ❌ Telegram: reputación/seguridad/complejidad
- ❌ Manychat/Instagram: limitaciones técnicas (timeout)
- ❌ WhatsApp: regulaciones USA

### Demanda Real Validada (6 meses)
- **Productos >> Servicios** (mayoría de leads)
- Servicios mantiene 2 clientes early adopters (salones belleza)
- Mercado pide sistema simple para productos (sin inventory complejo)

---

## 🎯 OBJETIVO TÉCNICO

**Sistema híbrido (productos + servicios) con Web Chat como interfaz única**

Arquitectura actual a mantener:
```
FastAPI Backend (mantener 100%)
├── RAG Pipeline (ChromaDB multi-collection) ✅
├── OpenAI Tools (función calling) ✅
├── Customer Analysis (stage/persona) ✅
└── Multi-tenant (Business model) ✅

Canales de comunicación:
├── ❌ Telegram (deprecar gradualmente)
├── ❌ Manychat (eliminar)
└── ✅ Web Chat (prioridad máxima)
```

---

## 📋 PLAN DE ACCIÓN (4 FASES)

### **FASE 1: Web Chat MVP Funcional** [Prioridad CRÍTICA - 2 semanas]

**Objetivo:** Chat embebible que reemplace Telegram/Manychat

**Tareas core:**
1. WebSocket Server en FastAPI (`/ws/chat/{business_id}`)
2. Frontend React/Vue embebible (`<iframe>` o widget)
3. Conectar Web Chat → RAG Pipeline existente (reusar lógica actual)
4. Customer context persistence (Redis - ya existe)
5. Widget embed code para clientes (`<script src="chat.js">`)

**Arquitectura técnica:**
```python
# Nuevo endpoint WebSocket
@app.websocket("/ws/chat/{business_id}/{session_id}")
async def websocket_chat_endpoint(websocket, business_id, session_id):
    # Reutilizar:
    - handle_normal_conversation() (ya existe)
    - unified_conversation_with_tools (ya existe)
    - conversation_context_service (ya existe)
```

**Entregables:**
- [ ] WebSocket backend funcional
- [ ] Widget de chat responsive (mobile + desktop)
- [ ] Sistema de sesiones (anónimas + autenticadas)
- [ ] Embed code para negocios

**NO incluir:** Telegram, Manychat, webhooks externos

---

### **FASE 2: Sistema Híbrido (Productos + Servicios)** [2 semanas]

**Objetivo:** Adaptar backend para ambos verticales via Web Chat

**Tareas core:**
1. Migración Alembic: `Business.vertical` (PRODUCTS/SERVICES/HYBRID)
2. Prompts dinámicos según vertical (ya diseñado - implementar)
3. OpenAI Tools para productos (`search_products`, `create_order`)
4. Retrieval strategy por vertical (modificar `retrieval_strategy.py`)
5. Product sync a ChromaDB (método existe, mejorar metadata)

**Reutilización masiva:**
- RAG Service: sin cambios (collections separadas ya soportan)
- Customer Analysis: sin cambios
- Redis Context: sin cambios
- Intent Analyzer: agregar intenciones de productos

**Entregables:**
- [ ] Business model con `vertical` enum
- [ ] Prompts específicos (productos vs servicios)
- [ ] Tools para e-commerce conversacional
- [ ] Testing flows: productos vs servicios

---

### **FASE 3: Features Web Chat Avanzadas** [2 semanas]

**Objetivo:** Paridad con chats profesionales

**Priorización por impacto:**
1. **Rich messages** (productos con imagen, botones de acción)
2. **Quick replies** (opciones predefinidas para UX rápida)
3. **Typing indicators** (percepción de IA natural)
4. **File uploads** (clientes envían imágenes/PDFs)
5. **Chat history** (persistencia entre sesiones)
6. **Proactive messages** (recordatorios de citas, ofertas)

**Arquitectura:**
```
WebSocket Protocol:
{
  "type": "message" | "rich_card" | "quick_replies" | "typing",
  "content": {...},
  "metadata": {...}
}
```

**Entregables:**
- [ ] UI components para rich messages
- [ ] File upload + audio transcription (Whisper ya existe)
- [ ] Historial de chat (DB + Redis)
- [ ] Widget personalizable (branding del negocio)

---

### **FASE 4: Deprecación Telegram/Manychat** [1 semana]

**Objetivo:** Limpieza técnica, reducir deuda técnica

**Estrategia:**
- **NO eliminar código aún** (clientes existentes en Telegram)
- Feature flag: `telegram_enabled` = False por defecto
- Migraciones graduales de clientes existentes
- Documentar endpoints legacy

**Tareas:**
1. Crear migration plan para 2 salones actuales (Telegram → Web Chat)
2. Feature flags en Business model
3. Deprecation warnings en docs/API
4. Mantener código read-only (sin nuevas features)

**Eliminación futura (Fase 5):**
- Cuando todos los clientes migren → eliminar `telegram_service.py`, `manychat.py`

---

## 🏗️ ARQUITECTURA OBJETIVO

```
┌─────────────────────────────────────────────┐
│         CLIENTES (Web Browsers)             │
└───────────────┬─────────────────────────────┘
                │ WebSocket
┌───────────────▼─────────────────────────────┐
│         FastAPI + WebSocket Server          │
│  (Reutiliza lógica actual sin Telegram)     │
└───────────────┬─────────────────────────────┘
                │
    ┌───────────┴────────────┐
    ▼                        ▼
┌─────────────┐      ┌──────────────┐
│ RAG Service │      │ OpenAI Tools │
│ (ChromaDB)  │      │ (Products +  │
│             │      │  Services)   │
└─────────────┘      └──────────────┘
    │                        │
    └────────┬───────────────┘
             ▼
    ┌─────────────────┐
    │ PostgreSQL + Redis │
    │ (Multi-tenant DB) │
    └─────────────────┘
```

**Cambios vs arquitectura actual:**
- ❌ `telegram_service.py`, `telegram_webhook.py`, `manychat.py`
- ✅ `websocket_service.py` (nuevo)
- ✅ `web_chat_widget/` (frontend nuevo)
- ♻️ Todo lo demás se reutiliza sin cambios

---

## 📊 MÉTRICAS DE ÉXITO

**Fase 1 (Web Chat MVP):**
- [ ] 3 negocios pilotos usando chat embebido
- [ ] Latencia < 500ms por mensaje
- [ ] Uptime > 99% (WebSocket estable)

**Fase 2 (Híbrido):**
- [ ] 10 negocios productos onboarded
- [ ] 2 salones servicios migrados a Web Chat
- [ ] Conversión lead → cliente > 30%

**Fase 3 (Features avanzadas):**
- [ ] Satisfacción UX > 8/10
- [ ] Engagement: 5+ mensajes/sesión promedio

---

## 🚨 RIESGOS TÉCNICOS

| Riesgo | Mitigación |
|--------|------------|
| WebSocket inestable en producción | Implementar reconnect logic + fallback HTTP polling |
| Latencia RAG con ChromaDB | Cache de productos frecuentes en Redis |
| Escalabilidad (>100 negocios) | Considerar Redis Pub/Sub para broadcast |
| Telegram legacy bloqueando desarrollo | Feature flags + deprecation gradual (no eliminar código) |

---

## 💡 DECISIONES ARQUITECTÓNICAS CLAVE

1. **WebSocket vs Server-Sent Events (SSE):**
   - ✅ WebSocket (bidireccional, mejor para chat)
   - Fallback a HTTP long-polling si WS falla

2. **Frontend del widget:**
   - ✅ Vanilla JS + Preact (lightweight, <50KB)
   - NO React/Vue completo (sobrecarga para widget)

3. **Persistencia de sesiones:**
   - ✅ Redis (sessions anónimas, 7 días TTL)
   - ✅ PostgreSQL (chat history autenticado, permanente)

4. **Manejo de archivos:**
   - ✅ Reutilizar `audio_service.py` (Whisper ya funciona)
   - ✅ Imágenes → S3/Cloudinary (no filesystem)

5. **Código Telegram/Manychat:**
   - ✅ Mantener (no eliminar)
   - ✅ Feature flag `channels_enabled: ["webchat"]`
   - ✅ Migración gradual de clientes

---

## 📝 PRÓXIMOS PASOS INMEDIATOS

**Antes de cualquier código:**
1. ✅ **Este documento** (contexto para futuros sprints)
2. Decidir stack frontend widget (Vanilla JS vs Preact vs Svelte)
3. Diseñar protocolo WebSocket (message types, payloads)
4. Wireframes UI del chat widget (mobile + desktop)

**Primera implementación (Fase 1 - Día 1):**
1. Crear endpoint WebSocket en `main.py`
2. Stub frontend básico (HTML + JS vanilla)
3. Conectar WebSocket → `handle_normal_conversation()`
4. Testing manual con Postman/wscat

---

## 🎓 PRINCIPIOS DE ESTE PLAN

- **Reutilización > Reescritura** (70% código existente se mantiene)
- **Incremental > Big Bang** (fases independientes deployables)
- **Data-driven > Assumptions** (validado con 6 meses de mercado)
- **Simplicidad > Perfección** (MVP rápido, iterar después)

---

## 📌 HISTORIAL DE CAMBIOS

| Fecha | Versión | Cambios |
|-------|---------|---------|
| 2026-01-27 | 1.0 | Documento inicial - Plan completo 4 fases |

---

**Documento vivo:** Actualizar después de cada fase completada.
