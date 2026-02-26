# Plan Estratégico - Iris Platform 2026
## Visión de Producto, Flujos de Usuario y Roadmap de Desarrollo

**Fecha**: 25 Feb 2026  
**Estado**: Fase 3 completada - Próximo: Soporte de Dualidad Monetaria (Fase 4, blocker MVP)  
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
  - Zona de entrega (ej: "Vedado")
  - Dirección exacta
  - Teléfono
  - Calcula total: productos + costo entrega
  - Confirma pedido con precio final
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
- **✅ FASE 2.1 COMPLETADA**: Infraestructura de entregas y órdenes:
  - Sistema de zonas de entrega con precios fijos por zona
  - Modelo DeliveryZone en BD (business_id, zone_name, delivery_cost, is_active)
  - Modelo Order actualizado (delivery_zone_id, delivery_cost, requires_delivery)
  - CRUD API completo de zonas de entrega (/api/v1/delivery-zones)
  - Admin dashboard para gestionar zonas y costos
  - Service layer con cálculo automático de costos de entrega
  - Accesible desde panel admin con navegación integrada
- **✅ FASE 2.2 COMPLETADA**: Tools de productos para el LLM:
  - Tool `search_products`: busca productos activos en catálogo (SQL por nombre/descripción)
  - Tool `create_order`: crea pedidos completos con validaciones, cálculo de totales y código de confirmación
  - 5 tools disponibles para el LLM (3 de citas + 2 de productos)
  - Integración completa en UnifiedConversationWithTools
  - OrderService con lógica completa de creación y validación
  - Testing funcional validado
- **✅ FASE 3 COMPLETADA**: Catálogo público visual:
  - Página pública `/{slug}` (ej: `/salon-odalis`) sin autenticación
  - Grid responsive mobile-first: 2 col móvil → 3 tablet → 4 desktop
  - Soporte para tipos SERVICE, PRODUCTS y MIXED
  - Filtros por categoría con toggle (seleccionar/limpiar)
  - Banner de asistente IA visible desde el inicio
  - Chat flotante integrado (drawer mobile, sidebar desktop)
  - Click en producto/servicio → abre chat con mensaje pre-cargado
  - Integración catálogo → chat via `?preload=` + postMessage
  - Branding dinámico: logo, banner, colores de marca
  - Enrutador registrado al final para no sombrar rutas del sistema

### Lo que existe parcialmente:
- Modelo Product en BD (completo con variantes, atributos, tags)
- CRUD API de productos (funcional, endpoints completos)
- Sync de productos a ChromaDB (embeddings funcionando)

### Lo que NO existe:
- **Notificación al negocio en create_order** — función existe pero no se llama
- **Búsqueda de productos por ChromaDB** — actualmente usa SQL LIKE (mejora pendiente)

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

### Fase 2: Habilitar Productos en el Asistente (~1-2 semanas)

**Por qué segundo**: Con productos ya configurables, implementamos la funcionalidad conversacional para que el asistente pueda venderlos.

**Desafío crítico**: Los pedidos requieren gestión de entrega. Sin eso, el asistente no puede dar un precio total real al cliente.

#### ✅ Fase 2.1: Infraestructura de Entregas y Órdenes — COMPLETADA (17 Feb 2026)

**Objetivo**: Habilitar gestión de zonas de entrega por negocio y preparar el modelo Order completo.

Tareas completadas:
1. ✅ **Modelo y migración de `delivery_zones`**:
   - `business_id`, `zone_name` (ej: "Vedado", "Centro Habana"), `delivery_cost`, `is_active`
   - Tabla aislada por negocio (cada negocio define sus zonas)
   - Migración aplicada: `ea89d3036a3f_add_delivery_zones_table_and_update_order.py`
2. ✅ **Actualizar modelo `Order`**:
   - Agregado: `delivery_zone_id` (FK nullable), `delivery_cost` (snapshot), `requires_delivery` (boolean)
   - Mantenido: `delivery_address` (dirección exacta del cliente)
3. ✅ **Schemas Pydantic** para delivery_zones (Create, Update, Response, List)
4. ✅ **CRUD API** de zonas de entrega (`/api/v1/delivery-zones`): 6 endpoints funcionales
5. ✅ **Service layer**: `delivery_zone_service.py` con validación, cálculo de costos, búsqueda de zonas
6. ✅ **Admin panel**: Dashboard en `/webapp/delivery-zones` siguiendo diseño del sistema
7. ✅ **Navegación integrada**: Link accesible desde dashboard principal del admin

**Resultado alcanzado**: El negocio puede configurar zonas de entrega con precios fijos. El modelo Order está listo para capturar entregas completas con cálculo automático de costos.

---

#### ✅ Fase 2.2: Tools de Productos para el LLM — COMPLETADA (18 Feb 2026)

**Objetivo**: El asistente puede buscar productos y crear órdenes con el LLM.

Tareas completadas:
1. ✅ **Implementar `search_products` tool**:
   - Búsqueda SQL por nombre y descripción (ChromaDB pendiente como mejora)
   - Retorna productos activos con precio, variantes, disponibilidad, imagen
   - Manejo correcto de campos JSONB (tags, keywords)
2. ✅ **Implementar `create_order` tool**:
   - Captura: productos, cantidades, zona de entrega, dirección exacta, teléfono
   - Calcula: subtotal + delivery_cost = total
   - Crea Order en BD usando OrderService
   - Genera código de confirmación (ORD-000001)
   - Validaciones completas de datos obligatorios
3. ✅ **Registrar tools** en `unified_conversation_with_tools.py` (mismo patrón que APPOINTMENT_TOOLS)
4. ✅ **Service layer**: `order_service.py` con lógica de creación, validación y notificación (completado en Fase 2.1)

**Resultado alcanzado**: El LLM tiene acceso determinístico a 5 tools (3 de citas + 2 de productos). Puede buscar productos y ejecutar pedidos reales en BD.

**Testing realizado**:
- ✅ Imports y definiciones validadas
- ✅ Métodos implementados confirmados
- ✅ Búsqueda funcional testeada

**Pendientes menores**:
- ⚠️ Integrar notificación al negocio después de crear orden
- 🔄 Mejorar búsqueda con ChromaDB (actualmente usa SQL LIKE)

---

#### ✅ Fase 2.3: Pipeline Conversacional de Productos — COMPLETADA (19 Feb 2026)

**Objetivo**: El asistente entiende intenciones de productos y recupera contexto relevante.

Tareas completadas:
1. ✅ **Actualizar IntentAnalyzer**:
   - Intenciones agregadas: `consultar_productos`, `pedir_producto`, `consultar_pedido`, `consultar_catalogo`
   - Prompts del analizador actualizados para distinguir productos vs servicios
2. ✅ **Actualizar RetrievalStrategy**:
   - `doc_types: ["product"]` incluido en intenciones de productos
   - Estrategia `consultar_catalogo`: recupera productos destacados
3. ✅ **Templates de prompt por tipo de negocio** en `unified_conversation_with_tools.py`:
   - SERVICE: identidad, tools (3 de citas), flujo y estilo específico para agendamiento
   - PRODUCTS: identidad de tienda, tools (2 de pedidos), flujo completo de captura de pedido
   - MIXED: identidad mixta, todos los tools (5), guía de cuándo usar cada grupo
4. ✅ **Selección dinámica de tools** según `business_type` (evita exponer tools irrelevantes al LLM)
5. ✅ **Secciones de docs condicionales**: productos/servicios/empleados filtrados según tipo de negocio
6. ✅ **Mapeo de intenciones de productos** en `_get_analysis_from_intent_only`:
   - `consultar_productos` / `consultar_catalogo` → stage `discovery`
   - `pedir_producto` → stage `intent`
   - `consultar_pedido` → stage `post_booking`
7. ✅ **Enum `BusinessType` actualizado**: añadidos `PRODUCTS` y `MIXED`; legacy types marcados para deprecación futura
8. ✅ **Migración Alembic**: `a1b2c3d4e5f6` — `ALTER TYPE businesstype ADD VALUE` aplicada

**Resultado**: El asistente conversacional completo funciona para productos igual que para servicios. Un negocio de productos es funcional end-to-end. La identidad del asistente, los documentos recuperados, las tools disponibles y el flujo de respuesta se adaptan automáticamente al tipo de negocio configurado.

---

**Resultado de Fase 2 completa**: El asistente puede tomar pedidos por chat con gestión de entregas incluida. Un negocio de productos funciona igual que uno de servicios.

### ✅ Fase 3: Catálogo Público Visual — COMPLETADA (19 Feb 2026)

**Por qué tercero**: Es la vitrina que complementa al asistente. Ahorra tokens y da una experiencia familiar al usuario.

Tareas completadas:
1. ✅ **Página pública `/{slug}`**: accesible en `iris.lab406.com/salon-odalis` sin autenticación
2. ✅ **Grid responsive mobile-first**: 2 col móvil → 3 tablet → 4 desktop, con fotos, precios y descripción
3. ✅ **Filtros por categoría**: pills con toggle (seleccionar categoría / limpiar para ver todos)
4. ✅ **Chat flotante integrado**: drawer desde abajo en mobile, sidebar en desktop — reutiliza pipeline RAG existente
5. ✅ **Click en producto/servicio → chat con contexto**: mensaje pre-cargado vía `?preload=` + postMessage
6. ✅ **Banner de asistente** visible desde el inicio con CTA directo al chat
7. ✅ **Soporte por tipo de negocio**: SERVICE (solo servicios), PRODUCTS (solo productos), MIXED (ambos con filtro de tipo)
8. ✅ **Branding dinámico**: logo, banner, colores de marca aplicados desde configuración del negocio

**Archivos creados**:
- `app/api/endpoints/catalog.py` — endpoint público `GET /{slug}`
- `app/templates/catalog/catalog.html` — template Jinja2
- `app/static/catalog/styles.css` — estilos mobile-first consistentes con el chat
- `app/static/catalog/catalog.js` — filtros, panel de chat, integración preload

**Resultado alcanzado**: Link compartible `iris.lab406.com/{slug}` que el negocio distribuye en sus canales. El cliente explora el catálogo visualmente (0 tokens) y tiene al asistente disponible en todo momento. Al hacer click en un item, el chat se abre con el contexto ya cargado, reduciendo la conversación de 10 mensajes a 4-5.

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
- Asistente toma pedidos completos (producto, cantidad, zona/dirección entrega, teléfono)
- Gestión de zonas de entrega con precios fijos por zona (ej: "Vedado $5", "Playa $8")
- **Soporte de dualidad monetaria**: Productos en USD o CUP, entregas típicamente en CUP
- Cálculo automático con conversión: subtotal productos + costo entrega = total en moneda preferida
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
| ¿Qué construir primero? | ✅ Fase 1 (admin), ✅ Fase 2 completa (tools + pipeline), ✅ Fase 3 (catálogo público). Próximo: **Fase 4 (CUP/USD) — BLOCKER CRÍTICO** |
| ¿PWA ahora? | No. Primero que el producto funcione para productos + servicios. PWA es envoltorio, no funcionalidad |
| ¿Es viable el costo? | Sí. ~$0.003 por conversación completa. El catálogo visual reduce la carga al asistente |
| ¿Pricing? | $99 setup + $29/mes. Break-even con 6-7 clientes |

### Próximo paso concreto:
**Continuar Fase 2**: Con la infraestructura de productos, entregas y tools del LLM completos (Fases 1, 2.1 y 2.2), el asistente ahora necesita entender intenciones de productos:

**✅ Fase 2.1 - Infraestructura** (COMPLETADA 17 Feb):
- ✅ Sistema de zonas de entrega con precios por zona
- ✅ Actualizar modelo Order para capturar entregas completas
- ✅ Admin panel para gestionar zonas

**✅ Fase 2.2 - Tools del LLM** (COMPLETADA 18 Feb):
- ✅ `search_products` tool: búsqueda SQL por nombre/descripción (ChromaDB como mejora futura)
- ✅ `create_order` tool: captura productos, zona, dirección, calcula total (subtotal + entrega)
- ✅ Registrado en `unified_conversation_with_tools.py`
- ✅ `order_service.py` completo con validaciones

**✅ Fase 2.3 - Pipeline Conversacional** (COMPLETADA 19 Feb):
- ✅ Intenciones de productos en IntentAnalyzer (`consultar_productos`, `pedir_producto`, `consultar_pedido`, `consultar_catalogo`)
- ✅ Recuperación de productos en RetrievalStrategy (`doc_types: ["product"]`)
- ✅ Prompts diferenciados por tipo de negocio (SERVICE / PRODUCTS / MIXED)
- ✅ Selección dinámica de tools según `business_type`
- ✅ Enum `BusinessType` + migración Alembic aplicada

**✅ Fase 3 — Catálogo Público Visual** (COMPLETADA 19 Feb):
- ✅ Página pública `/{slug}` — accesible sin autenticación
- ✅ Grid responsive mobile-first (2/3/4 col) con fotos, precios, descripción
- ✅ Filtros por categoría con toggle de limpieza
- ✅ Chat flotante integrado (drawer mobile / sidebar desktop)
- ✅ Click en producto/servicio → abre chat con mensaje pre-cargado
- ✅ Banner de asistente IA visible desde el inicio
- ✅ Soporte SERVICE / PRODUCTS / MIXED con filtro de tipo

### Fase 4: Soporte de Dualidad Monetaria CUP/USD (~3-4 días) — BLOCKER CRÍTICO

**Por qué es crítico**: El mercado cubano opera con USD (productos/servicios) y CUP (entregas). Sin esto, el asistente no puede comunicar precios correctamente ni calcular totales de pedidos mixtos. Es un requisito funcional básico, no una optimización.

**Ver documentación completa**: [`docs/architecture/Soporte_Dual_Moneda_CUP_USD.md`](../architecture/Soporte_Dual_Moneda_CUP_USD.md)

Tareas:
1. **Backend** (1-2 días):
   - ✅ Enum `Currency` (USD, CUP)
   - ✅ Migración: agregar campos `currency` a products/services/delivery_zones
   - ✅ Migración: agregar `default_currency`, `exchange_rate_cup_per_usd` a businesses
   - ✅ Migración: snapshots de moneda en orders
   - ✅ `CurrencyService.convert()`: función simple de conversión
   - ✅ Actualizar `OrderService` para calcular totales con conversión automática
   - ✅ Endpoint `PATCH /api/v1/businesses/{id}/exchange-rate`

2. **Admin Panel** (1 día):
   - ✅ Dashboard de configuración: moneda preferida + tasa de cambio
   - ✅ Selectores de moneda en formularios (productos, servicios, zonas)
   - ✅ Vista de orden con desglose de conversión

3. **Catálogo y Chat** (1 día):
   - ✅ Mostrar precios con símbolo de moneda correcto
   - ✅ Actualizar prompts del asistente para comunicar monedas
   - ✅ Tool `create_order` calcula y comunica total convertido

**Resultado**: El negocio puede configurar su tasa de cambio, definir precios en USD o CUP según prefiera, y el sistema calcula totales unificados automáticamente. El asistente comunica: _"Vestido Rojo $25 USD + entrega Vedado 500 CUP ($3.70 a tasa 135) = Total $28.70 USD"_

**Alcance MVP**:
- Solo CUP y USD (no EUR ni otras monedas)
- Tasa de cambio manual por negocio (no API automática)
- Conversión simple en tiempo de pedido (no historial de tasas)

---

**🎯 Próximo paso real: Fase 4 - Soporte de Dualidad Monetaria**

Esta funcionalidad es **bloqueante para MVP** — sin ella, la plataforma no es funcional en el mercado cubano real.

Mejoras menores pendientes (pueden esperar):
- ⚠️ Notificación al negocio tras `create_order` (función existe, falta llamarla)
- 🔄 Búsqueda de productos con ChromaDB (actualmente SQL LIKE)
- 🔄 SEO básico del catálogo público (meta tags OG para compartir en redes)

### Fase 5: PWA del Cliente Final (2-3 semanas) — CONDICIONAL

**Solo construir si**: 10+ clientes activos, 500+ visitas/mes a catálogos, feedback pidiendo app instalable.

Tareas:
1. Manifest.json para instalabilidad
2. Notificaciones push (recordatorios de citas, estado de pedidos)
3. Directorio de negocios registrados en la plataforma
4. Historial de pedidos y citas del usuario
5. Perfil del usuario con datos guardados

### Fase 6: PWA Admin (1-2 semanas) — CONDICIONAL

**Solo construir si**: Negocios activos piden notificaciones móviles.

Tareas:
1. Notificaciones push al negocio (nuevo pedido, nueva cita)
2. Vista móvil optimizada del panel admin
3. Gestión rápida de pedidos/citas desde el teléfono

---

**Última actualización**: 25 Feb 2026 - **Fase 3 completada.** Próximo: **Soporte de Dualidad Monetaria (CUP/USD) — Fase 4, requisito crítico pre-MVP identificado.**
