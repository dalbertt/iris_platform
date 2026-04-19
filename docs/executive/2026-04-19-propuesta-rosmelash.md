# Propuesta Comercial: RosmeLash — 19 de abril de 2026

## Contexto del cliente

**RosmeLash** es uno de los salones de belleza más establecidos en Cuba, con enfoque en formación profesional para lashistas. La dueña ha ocupado puestos de jueza y representante de Cuba en eventos internacionales de belleza. Tiene su propia marca de productos (pinzas para extensiones de pestañas, shampoo lash, kits completos) y un website informativo en [rosmelash.com](https://rosmelash.com/).

### Relación actual con Lab406
- **Servicio**: Gestión de Manychat (campañas de cursos, códigos de descuento)
- **Pago**: $35 USD/mes
- **Canal**: Instagram → Manychat
- **Relación**: Buena estima, consulta frecuente sobre soluciones de IA para su negocio

### Necesidades expresadas
1. **Gestión de inventario** (solicitado dos veces): Seguimiento de cantidades de su marca de productos. Algo simple — ella lo describió como "un Excel que me ayude a organizar el inventario"
2. **Gestión de cursos**: Su negocio principal son los cursos de formación profesional, y actualmente la información se envía manualmente vía Manychat

## Propuesta: Integración a Iris Platform

### ¿Por qué tiene sentido?

1. **Cliente existente con confianza establecida** — ya paga y valora nuestra relación
2. **Perfil ideal** — profesional establecida, con poder adquisitivo, múltiples líneas de negocio
3. **Esfuerzo técnico mínimo** — los campos de inventario (`stock_quantity`, `track_inventory`) ya existen en el modelo de BD, solo están deshabilitados en los schemas de la API
4. **Alineación con roadmap** — inventario y cursos son features que otros clientes también necesitarán
5. **Pipeline conversacional de productos ya funcional** — intenciones, tools, creación de pedidos, gestión de entregas y precios por zona ya están implementados. El asistente puede responder preguntas sobre productos y tomar pedidos

### ¿Qué le ofrecemos?

| Funcionalidad | Descripción | Estado técnico |
|---------------|-------------|----------------|
| Panel de inventario | CRUD de productos + stock tracking + ajuste manual de cantidades | Modelo listo, schemas por habilitar, UI por construir |
| Asistente embebido en rosmelash.com | Chat conversacional que responde sobre productos y cursos | Pipeline de productos funcional, embed ya soportado vía `/chat/{slug}` |
| Gestión de cursos vía asistente | Info de próximos cursos, fechas, precios, inscripción | Aprovecha pipeline existente de servicios/citas |

## Pricing

### Estructura recomendada: servicios separados

| Servicio | Precio | Justificación |
|----------|--------|---------------|
| Manychat (gestión activa) | $35/mes | Se mantiene como está — trabajo operativo recurrente |
| Iris Platform (inventario + asistente) | $30/mes | Precio de lanzamiento para cliente existente (tier normal: $50) |
| **Total** | **$65/mes** | |

### ¿Por qué separar?
- Si deja Manychat o contrata a otro para gestionarlo, no se pierde Iris (y viceversa)
- Le da claridad sobre qué paga por cada cosa
- Permite subir el componente Iris cuando se agregue más valor (cursos, catálogo público)

### Alternativa mínima
Si $65 es agresivo: $50 total desglosado como $35 Manychat + $15 Iris (precio de lanzamiento). Escalar el componente Iris a $25-30 cuando se active el asistente en su web.

## Plan de entrega

### Fase 1 — Inventario (1 semana)

Entrega: Panel de gestión de inventario en Iris Platform.

| Tarea | Detalle |
|-------|---------|
| Habilitar stock en API | Descomentar `stock_quantity` y `track_inventory` en schemas |
| Endpoints de ajuste de stock | `POST /products/{id}/stock/adjust` con cantidad y razón |
| Vista de inventario en admin panel | Tabla de productos con columna de stock, filtros por estado |
| Ajuste rápido de stock | Modal +/- cantidad con motivo (venta externa, reposición, ajuste) |
| Sync stock a ChromaDB | Incluir disponibilidad en los documentos del RAG |

**Resultado**: RosmeLash puede gestionar su inventario desde el admin panel. CRUD de productos + seguimiento de cantidades + ajustes manuales.

### Fase 2 — Asistente en su web (1-2 semanas después)

Entrega: Chat embebido en rosmelash.com que responde sobre productos y cursos.

| Tarea | Detalle |
|-------|---------|
| Configurar negocio en Iris | Crear business, cargar productos y cursos en ChromaDB |
| Personalizar prompt por tipo de negocio | Adaptar system prompt para marca de productos + academia |
| Embed del chat en rosmelash.com | Iframe o script del widget de chat (`/chat/{slug}`) |
| Cargar base de conocimiento | Info de cursos, fechas, precios, FAQs como knowledge documents |

**Resultado**: Visitantes de rosmelash.com pueden preguntar por productos (disponibilidad, precios) y cursos (fechas, contenido, inscripción) directamente al asistente. Reduce la carga operativa de responder las mismas preguntas en Instagram/Manychat.

### Fase 3 — Cursos como feature (futuro)

Oportunidad identificada previamente en [pricing strategy](2026-04-06-pricing-strategy.md#lo-de-los-cursos-oportunidad-escondida): los cursos generan $100-200 vs $15-20 por servicio individual. El asistente puede gestionar inscripciones igual que citas:

> "¿Cuándo es el próximo curso de lashes?" → "Tenemos uno el sábado 12, quedan 3 cupos. ¿Quieres reservar?"

Esto es un upsell natural después de que Fase 1 y 2 estén operativas.

## Riesgos y mitigaciones

| Riesgo | Mitigación |
|--------|------------|
| Prometer demasiado y tardar en entregar | Entregar Fase 1 rápido (1 semana), ganar confianza, luego expandir |
| Manychat e Iris son independientes (no se reemplaza Manychat) | Comunicar claramente que son servicios complementarios, no sustitutos |
| Subvalorar el servicio ($50 por todo) | Separar precios por servicio desde el inicio |
| Asistente no responde bien sobre productos/cursos | Cargar knowledge base completa antes de activar el embed |

## Valor estratégico

RosmeLash es la mejor candidata para convertirse en **caso de éxito completo** de la plataforma:
- Negocio establecido con reputación nacional/internacional
- Múltiples líneas (servicios, productos, cursos) que ejercitan toda la plataforma
- Potencial referral a su red de lashistas profesionales (estudiantes de sus cursos)
- Validación real de inventario como feature → replicable a otros clientes con productos

## Decisión

**Confirmado.** Propuesta formal preparada → [2026-04-19-propuesta-formal-rosmelash.md](2026-04-19-propuesta-formal-rosmelash.md). Pricing: $35 Manychat + $15 Iris = $50/mes. Escalar Iris a $25-30 con asistente (Fase 2).
