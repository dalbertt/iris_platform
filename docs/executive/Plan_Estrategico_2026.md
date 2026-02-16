# Plan Estratégico - Iris Platform 2026
## Visión de Producto, Flujos de Usuario y Roadmap de Desarrollo

**Fecha**: 16 Feb 2026  
**Estado**: Fase 1 completada - Admin de productos funcional  
**Mercado**: Negocios cubanos (productos, servicios, mixtos)

---

## 1. Análisis Estratégico

### 1.1 Contexto de Mercado

El mercado objetivo es Cuba, donde las regulaciones de EEUU bloquean:
- **WhatsApp Business API**: Sin automatizaciones ni chatbots
- **Catálogos de WhatsApp**: Bloqueados para números cubanos
- **Meta Business Suite**: Inaccesible

Los negocios cubanos hoy resuelven esto con soluciones caseras: links de Google Drive, fotos en estados de WhatsApp, catálogos en PDF. Telegram existe pero tiene mala reputación y se usa más para grupos de intercambio que para comunicación con negocios.

### 1.2 Oportunidad

Todo lo que Cuba perdió con el bloqueo de WhatsApp Business — catálogo profesional + atención automatizada — pero funcionando, y mejor. No competimos contra WhatsApp. Reemplazamos lo que WhatsApp les quitó y agregamos algo que WhatsApp nunca tuvo: un asistente IA que realmente ejecuta acciones (agenda citas, toma pedidos).

### 1.3 Validación Real

- Demanda confirmada en evento hace ~4 semanas: gente se acercó pidiendo la plataforma
- Pain point validado: usan Google Drive para catálogos
- Patrón consistente: la demanda de productos existe desde el inicio del proyecto
- El mercado comercia principalmente productos, no solo servicios
- Leads calientes pendientes de contactar

---

## 2. Propuesta de Valor

> **"Tu catálogo profesional + vendedor IA 24/7. Como WhatsApp Business, pero funciona en Cuba y es mejor."**

### Qué es:
- Catálogo visual de productos/servicios accesible por link
- Asistente IA disponible 24/7 que resuelve dudas, toma pedidos y agenda citas
- Panel de administración para que el negocio gestione todo

### Qué NO es:
- No es un chatbot genérico que solo responde preguntas
- No es una tienda online con carrito de compras y pasarela de pago
- No es una app que el cliente final necesite instalar

### Diferenciador real:
El asistente no solo conversa — **ejecuta acciones reales**: verifica disponibilidad de horarios, agenda citas en la base de datos, captura pedidos completos y notifica al negocio. Esto lo diferencia de cualquier página web estática o catálogo en Google Drive.

---

## 3. Visión del Producto: 3 Capas

La plataforma se compone de 3 capas, cada una resuelve un problema distinto:

### Capa 1: La Vitrina (Catálogo Público)
- Lo que el cliente final VE al entrar al link del negocio
- Productos/servicios con foto, precio, descripción
- **Sin IA, sin tokens, sin complejidad** — es visual y familiar
- Reemplaza Google Drive y catálogos de WhatsApp
- Accesible en `iris.lab406.com/{slug-del-negocio}`

### Capa 2: El Vendedor (Asistente IA)
- Lo que el cliente USA cuando necesita ayuda o quiere comprar/agendar
- Disponible 24/7, siempre visible desde la vitrina
- Para **servicios**: agenda citas reales (funcional hoy)
- Para **productos**: toma pedidos completos (por construir)
- Responde dudas, da recomendaciones, cierra ventas

### Capa 3: La Oficina (Panel Admin)
- Lo que el NEGOCIO usa para administrar su operación
- Gestionar productos, servicios, empleados, horarios
- Ver pedidos entrantes y citas agendadas
- Recibir notificaciones de nuevas ventas/citas
- Configurar su asistente y branding

### Por qué esta separación importa:

| Problema del cliente final | Quién lo resuelve | Por qué |
|---|---|---|
| "¿Qué productos tienen?" | **Catálogo** | Visual, rápido, sin tokens |
| "¿Tienen esto en azul?" | **Asistente** | Conversación natural, respuesta instantánea |
| "Quiero comprar 2 de estos" | **Asistente** | Captura datos, confirma, cierra la venta |
| "¿Tienen turno para mañana?" | **Asistente** | Consulta disponibilidad real, agenda |
| Explorar 20 productos | **Catálogo** | Nadie quiere pedir 20 descripciones por chat |
| Resolver dudas específicas | **Asistente** | Flexibilidad conversacional |

Cuando el cliente navega el catálogo visualmente: **cero tokens**. Cuando habla con el asistente: ~$0.003 por conversación completa de pedido. Son complementarios, no competidores.

---

## 4. Flujos de Usuario

### 4.1 Flujo para Negocio de PRODUCTOS

```
Cliente recibe link → iris.lab406.com/tienda-maria
         │
         ▼
┌─────────────────────────────┐
│  Catálogo visual            │  ← 0 tokens
│  Fotos, precios, categorías │
│                             │
│  Banner: "Asistente         │
│   disponible 24/7"          │
└──────────┬──────────────────┘
           │
     ¿Qué hace el cliente?
           │
     ┌─────┴──────┐
     ▼            ▼
  COMPRAR     PREGUNTAR
     │            │
     ▼            ▼
  Click en    Abre chat
  producto    "¿Tienen en
     │         talla M?"
     ▼            │
  Chat se abre    ▼
  con contexto  Asistente
  "Me interesa  responde
  el Vestido    con info
  Rojo $25"     real
     │            │
     ▼            ▼
  Asistente captura:
  - Cantidad
  - Variante (talla, color)
  - Dirección de entrega
  - Teléfono
  - Confirma pedido
     │
     ▼
  Pedido creado → Negocio notificado
```

### 4.2 Flujo para Negocio de SERVICIOS

```
Cliente recibe link → iris.lab406.com/salon-odalis
         │
         ▼
┌──────────────────────────────┐
│  Servicios disponibles       │  ← 0 tokens
│  Precios, descripciones      │
│                              │
│  Banner: "Agenda tu cita     │
│   con nuestro asistente"     │
└──────────┬───────────────────┘
           │
     Click en servicio o en chat
           │
           ▼
  Chat se abre (con o sin contexto)
  "Quiero una limpieza facial"
           │
           ▼
  Asistente usa herramientas reales:
  - Verifica disponibilidad
  - Ofrece horarios libres
  - Captura datos del cliente
  - Crea la cita en el sistema
           │
           ▼
  Cita creada → Negocio notificado
```

### 4.3 Flujo para Negocio MIXTO

```
Cliente → iris.lab406.com/negocio-mixto
         │
         ▼
  Ve catálogo de productos Y servicios
         │
         ▼
  Click en producto → Flujo de pedido
  Click en servicio → Flujo de cita
  Chat directo → Asistente identifica intención
         │
         ▼
  Mismo asistente maneja ambos flujos
  según lo que el cliente necesite
```

### 4.4 Interacción Catálogo ↔ Chat

La clave es que el catálogo ALIMENTA al chat con contexto:

- Cliente hace click en producto → chat se abre con mensaje pre-cargado: "Me interesa [nombre del producto]"
- El asistente YA sabe de qué producto habla, su precio y variantes
- Reduce la conversación de 10 mensajes a 4-5 (menos tokens, mejor UX)
- Si el cliente abre el chat sin seleccionar producto, el asistente funciona normalmente con RAG

---

## 5. Estado Actual del Proyecto

### Lo que funciona hoy:
- Pipeline RAG completo (IntentAnalyzer → ChromaDB → OpenAI Tools)
- Agendamiento de citas con herramientas determinísticas (check_availability, get_available_slots, create_appointment)
- Sistema de empleados, horarios y slots
- Chat Web en `/chat/{slug}` con mismo pipeline que Telegram
- Análisis de cliente (stage/persona/sentiment) por mensaje
- Panel admin con autenticación, dashboard, gestión de servicios/empleados/conocimiento
- Notificaciones al manager por nuevas citas
- Procesamiento de voz (Whisper)
- Branding personalizable por negocio
- **✅ FASE 1 COMPLETADA**: Panel admin de productos completo:
  - Dashboard con visualización de productos (tabla desktop, cards mobile)
  - CRUD completo (crear, editar, eliminar productos)
  - Upload de imágenes desde dispositivo (almacenamiento en `/uploads/business_{id}/products/`)
  - Gestión de estado (ACTIVE, INACTIVE, OUT_OF_STOCK)
  - Keywords y tags para RAG
  - Marcar productos destacados
  - Auto-sync a ChromaDB en cada cambio
  - Responsive design (desktop/tablet/mobile)

### Lo que existe parcialmente:
- Modelo Product en BD (completo con variantes, atributos, tags)
- CRUD API de productos (funcional, endpoints completos)
- Sync de productos a ChromaDB (embeddings funcionando)
- Modelo Order en BD (order_items, total, delivery_address)

### Lo que NO existe:
- **Tools de productos para el LLM** — APPOINTMENT_TOOLS solo maneja citas, no pedidos
- **Flujo conversacional de pedidos** — el sistema de órdenes fue marcado como DEPRECATED y pivotado a servicios
- **Intenciones de productos en IntentAnalyzer** — solo conoce intenciones de servicios/citas
- **Catálogo público visual** — no hay página pública `/{slug}` con catálogo + chat integrado
- **Integración catálogo → chat** — son mundos separados hoy
- **Templates de prompts por tipo de negocio** — el prompt actual asume salón de belleza

---

## 6. Roadmap de Desarrollo por Prioridad

### ✅ Fase 1: Admin de Productos en Panel Web — COMPLETADA (16 Feb 2026)

**Por qué primero**: El negocio necesita poder configurar productos antes de que el asistente pueda venderlos. Sin interfaz visual, tendríamos que crear productos manualmente por API para probar.

Tareas completadas:
1. ✅ Dashboard de productos por negocio (similar a servicios existente)
2. ✅ CRUD visual: nombre, descripción, precio, imagen, estado
3. ✅ Upload de imágenes desde dispositivo (almacenamiento en `/uploads/business_{id}/products/`)
4. ✅ Gestión de estado (ACTIVE, INACTIVE, OUT_OF_STOCK)
5. ✅ Keywords, tags y productos destacados
6. ✅ Auto-sync a ChromaDB
7. ✅ Diseño responsive (desktop/tablet/mobile)

**Resultado alcanzado**: El negocio puede autogestionar su catálogo completo. Ya hay datos reales para probar el asistente en la siguiente fase.

**Acceso**: `/webapp/products?business_id={id}`

### Fase 2: Habilitar Productos en el Asistente (~1 semana)

**Por qué segundo**: Con productos ya configurables, implementamos la funcionalidad conversacional para que el asistente pueda venderlos.

Tareas:
1. Agregar tools de productos al LLM: `search_products`, `create_order` — mismo patrón que check_availability/create_appointment
2. Agregar intenciones de productos al IntentAnalyzer: `consultar_productos`, `pedir_producto`, `consultar_pedido`
3. Agregar recuperación de productos al RetrievalStrategy: incluir `doc_types: ["product"]` en intenciones relevantes
4. Templates de prompt por tipo de negocio (servicios / productos / mixto) en lugar del prompt hardcodeado de salón de belleza
5. Notificación al negocio cuando se crea un pedido (mismo patrón que citas)

**Resultado**: El asistente puede tomar pedidos por chat, no solo citas. Un negocio de productos funciona igual que uno de servicios.

### Fase 3: Catálogo Público Visual (~1-2 semanas)

**Por qué tercero**: Es la vitrina que complementa al asistente. Ahorra tokens y da una experiencia familiar al usuario.

Tareas:
1. Página pública `iris.lab406.com/{slug}` con catálogo visual de productos/servicios
2. Grid responsive mobile-first con fotos, precios, descripción
3. Filtros por categoría
4. Chat flotante integrado (reutilizar chat web existente)
5. Click en producto/servicio → abre chat con contexto pre-cargado
6. Banner de asistente visible desde el inicio

**Resultado**: Link compartible que el negocio distribuye en sus canales. El cliente explora visualmente y tiene al asistente disponible.

### Fase 4: PWA del Cliente Final (2-3 semanas) — CONDICIONAL

**Solo construir si**: 10+ clientes activos, 500+ visitas/mes a catálogos, feedback pidiendo app instalable.

Tareas:
1. Manifest.json para instalabilidad
2. Notificaciones push (recordatorios de citas, estado de pedidos)
3. Directorio de negocios registrados en la plataforma
4. Historial de pedidos y citas del usuario
5. Perfil del usuario con datos guardados

### Fase 5: PWA Admin (1-2 semanas) — CONDICIONAL

**Solo construir si**: Negocios activos piden notificaciones móviles.

Tareas:
1. Notificaciones push al negocio (nuevo pedido, nueva cita)
2. Vista móvil optimizada del panel admin
3. Gestión rápida de pedidos/citas desde el teléfono

---

## 7. Tipos de Negocio y Configuración

La plataforma soporta 3 tipos de negocio con comportamiento diferenciado:

### SERVICIOS (ej: salón de belleza, consultorio)
- Catálogo muestra servicios con duración y precio
- Asistente agenda citas con verificación de disponibilidad real
- Tools activos: check_availability, get_available_slots, create_appointment
- Requiere: empleados, horarios, slots configurados

### PRODUCTOS (ej: tienda de ropa, accesorios)
- Catálogo muestra productos con fotos, variantes y precio
- Asistente toma pedidos completos (producto, cantidad, dirección, teléfono)
- Tools activos: search_products, create_order
- No gestiona inventario — solo disponible / no disponible

### MIXTO (ej: salón que también vende productos de belleza)
- Catálogo muestra ambos
- Asistente identifica intención y adapta el flujo
- Todos los tools activos
- El prompt del LLM adapta comportamiento según lo que el cliente necesite

---

## 8. Costos Operativos

### Consumo de tokens por tipo de interacción:
- Navegación de catálogo: **$0** (visual, sin IA)
- Conversación completa de pedido (5-8 mensajes): **~$0.003**
- Conversación de agendamiento (4-6 mensajes): **~$0.002**
- Consulta general (2-3 mensajes): **~$0.001**

### Proyección con 20 negocios activos:
- Servidor: $30/mes
- OpenAI API (~50 conversaciones/día): $80-120/mes
- Servicios adicionales: $20-30/mes
- **Total: ~$130-180/mes**

### Break-even: 6-7 clientes a $29/mes

---

## 9. Resumen Ejecutivo

| Pregunta | Respuesta |
|---|---|
| ¿Qué ofrecemos? | Catálogo visual + asistente IA que toma pedidos y agenda citas |
| ¿Para quién? | Negocios cubanos que venden productos, ofrecen servicios, o ambos |
| ¿Por qué nos necesitan? | WhatsApp Business está bloqueado en Cuba. Nosotros reemplazamos eso y lo mejoramos con IA |
| ¿Catálogo o Asistente? | Ambos. Catálogo para explorar (0 tokens), Asistente para comprar/agendar |
| ¿Cuál es el core? | El asistente con capacidad de ejecutar acciones reales — esto diferencia de una web estática |
| ¿Qué construir primero? | ✅ Admin de productos (Fase 1 completada). Ahora: habilitar el asistente para venderlos (Fase 2) |
| ¿PWA ahora? | No. Primero que el producto funcione para productos + servicios. PWA es envoltorio, no funcionalidad |
| ¿Es viable el costo? | Sí. ~$0.003 por conversación completa. El catálogo visual reduce la carga al asistente |
| ¿Pricing? | $99 setup + $29/mes. Break-even con 6-7 clientes |

### Próximo paso concreto:
**Implementar Fase 2**: Habilitar productos en el asistente conversacional. Con el admin ya funcional, ahora el asistente necesita poder vender esos productos:
1. Agregar `search_products` y `create_order` como OpenAI Tools
2. Implementar intenciones de productos en IntentAnalyzer
3. Incluir productos en RetrievalStrategy
4. Templates de prompts por tipo de negocio
5. Notificaciones de nuevos pedidos

---

**Última actualización**: 16 Feb 2026
