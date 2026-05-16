# 0012 — Catalog UX: Chat Discovery (FAB + Welcome Bubble)

## Contexto

El catálogo público presenta el botón flotante de chat (FAB) de forma completamente estática. Un usuario que llega por primera vez no recibe ninguna señal visual de que hay un asistente interactivo disponible para agendar citas o hacer pedidos. La funcionalidad diferenciadora queda invisible.

El objetivo es adoptar el patrón "WhatsApp Business widget" — familiar para el mercado objetivo — que combina:
1. **Animación de atención** en el FAB al cargar la página (anillos ripple expansivos).
2. **Burbuja de bienvenida** posicionada junto al FAB, con mensaje contextual según el tipo de negocio.

Esto comunica inmediatamente que el catálogo no es estático: hay un asistente que puede tomar acciones reales.

## Cambios requeridos

### Frontend: `app/static/catalog/styles.css`

**Animación de atención (ripple rings):**

```css
@keyframes fab-pulse-ring {
    0%   { transform: scale(1);   opacity: 0.6; }
    100% { transform: scale(2.2); opacity: 0; }
}

.fab-chat--attention::before,
.fab-chat--attention::after {
    content: '';
    position: absolute;
    inset: 0;
    border-radius: 50%;
    background: var(--primary-color);
    animation: fab-pulse-ring 1.8s cubic-bezier(0.4, 0, 0.6, 1) infinite;
    pointer-events: none;
}
.fab-chat--attention::after { animation-delay: 0.6s; }
```

**Burbuja de bienvenida:**
- Posicionada encima y alineada a la derecha del FAB
- Triángulo `::after` apuntando hacia el FAB
- Entrada animada (slide-up + fade)
- Clase `.visible` controla visibilidad (transición CSS)
- Respeta `prefers-reduced-motion`

### Frontend: `app/templates/catalog/catalog.html`

Agregar `<div class="fab-welcome-bubble" id="fabWelcomeBubble">` inmediatamente después del botón FAB.

Texto según `business_type`:
- `SERVICE` → `"👋 ¿Quieres agendar una cita?"`
- `PRODUCTS` → `"👋 ¿Buscas algo en especial?"`
- `MIXED` → `"👋 ¿Cómo puedo ayudarte hoy?"`

### Frontend: `app/static/catalog/catalog.js`

Nueva función `setupWelcomeBubble()`:

```
1. Si chat no está habilitado → salir
2. Agregar clase .fab-chat--attention al FAB
3. A los 3s → mostrar burbuja (.visible) + badge "1" en el FAB
4. A los 11s (3+8) → ocultar burbuja + badge + quitar .fab-chat--attention
5. A los 4s → quitar .fab-chat--attention (independientemente de la burbuja)
6. Click en burbuja → openChat(null) → dismissWelcomeBubble()
```

`openChat()` llama a `dismissWelcomeBubble()` al abrirse, asegurando que badge y burbuja desaparezcan.

## Flujo

```
Usuario abre /{slug}
  → FAB aparece con anillos ripple (~4s)
  → A los 3s: burbuja "👋 ¿Quieres agendar una cita?" + badge "1"
  → A los 11s: burbuja se cierra sola
  → Si el usuario hace click en burbuja o FAB → chat se abre, burbuja desaparece
```

## Notas

- No requiere cambios de backend.
- El badge "1" ya existía en el HTML (`<span class="fab-badge">`) pero siempre estuvo oculto — ahora se usa.
- La animación de atención se quita a los 4s para no ser molesta en visitas largas.
- En `prefers-reduced-motion`, los pseudo-elementos de ripple tienen `animation: none`.
