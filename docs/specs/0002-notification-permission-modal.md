# 0002 — Modal personalizado de permisos de notificación

**Estado**: Completado - 16 de abril de 2026

## Contexto

Actualmente el permiso de notificaciones se solicita con el prompt nativo del navegador ("Este sitio quiere enviarte notificaciones") cuando el usuario abre el chat por primera vez. La mayoría de usuarios bloquean este prompt por instinto — parece spam. Una vez bloqueado, el navegador no vuelve a preguntar.

El objetivo es mostrar un modal propio **antes** del prompt del navegador, explicando con lenguaje amigable por qué las notificaciones son útiles (avisos de citas, ofertas del negocio). Esto aumenta la tasa de aceptación porque el usuario entiende el valor antes de que aparezca el diálogo del sistema.

## Cambios requeridos

### Frontend: `app/templates/catalog/catalog.html`

Agregar el HTML del modal de notificaciones. Estructura:

```html
<!-- NOTIFICATION PERMISSION MODAL -->
<div id="notification-modal" class="notification-modal" style="display:none">
    <div class="notification-modal-overlay"></div>
    <div class="notification-modal-card">
        <!-- Logo del negocio -->
        <!-- Icono de campana -->
        <!-- Título: "Recibe avisos de {business_name}" -->
        <!-- Cuerpo: beneficios concretos -->
        <!-- Checkbox: "No volver a mostrar" -->
        <!-- Botones: Activar / Ahora no -->
    </div>
</div>
```

**Copy del modal** (ingeniería social — enfocado en valor, no en permiso):
- Título: `"Recibe avisos de {business_name}"`
- Cuerpo (3 bullets):
  - `🔔 Confirmaciones y cambios de estado de tus citas`
  - `📅 Turnos disponibles en la semana`
  - `🎁 Ofertas y novedades del negocio`
- Nota sutil: `"Solo recibirás avisos relevantes de este negocio"`
- Botón principal: `"Activar avisos"` (verde, prominente)
- Botón secundario: `"Ahora no"` (texto plano, discreto)
- Checkbox al fondo: `"No volver a preguntar"`

**Caso `denied`**: Si el usuario ya bloqueó las notificaciones previamente (`Notification.permission === 'denied'`), el modal muestra un mensaje alternativo con instrucciones breves de cómo reactivar desde la configuración del navegador (icono del candado → permisos del sitio → notificaciones → permitir).

### Frontend: `app/static/catalog/styles.css`

Estilos del modal siguiendo el design system existente (variables CSS del catálogo):
- Overlay semitransparente
- Card centrada, max-width ~340px, border-radius `var(--radius-lg)`
- Animación fade-in + slide-up
- Botón principal usa `var(--brand-primary)`
- Mobile-first: card ocupa casi todo el ancho en móvil

### Frontend: `app/static/catalog/catalog.js`

Nueva función `setupNotificationModal()` que se ejecuta al cargar el catálogo:

```
1. ¿Soporta notificaciones el navegador? → Si no, salir
2. ¿permission === 'granted'? → No mostrar modal, registrar push silenciosamente
3. ¿localStorage tiene flag 'notif_dismissed_{businessId}'? → No mostrar
4. Mostrar modal
5. Click "Activar avisos":
   - Llamar Notification.requestPermission()
   - Si concede → ejecutar setupCustomerPush() existente
   - Cerrar modal
6. Click "Ahora no":
   - Si checkbox "No volver a preguntar" está marcado → guardar flag en localStorage
   - Cerrar modal
```

### Frontend: `app/templates/catalog/catalog.html` (sección script push)

Modificar el bloque de push existente (líneas ~375-447):
- Eliminar el listener `catalog-chat-opened` que disparaba `setupCustomerPush()` directamente
- El modal ahora controla cuándo se llama `Notification.requestPermission()`
- `setupCustomerPush()` se mantiene pero sin la línea de `requestPermission()` — el permiso ya se obtuvo desde el modal

## Flujo (revisado — v2, mayo 2026)

```
Usuario agenda cita/pedido en el chat embebido
  → chat.js llama addCopyableMessageToUI (tarjeta post-booking)
  → chat.js emite postMessage({ type: 'BOOKING_CONFIRMED' }) al catálogo padre
  → catalog.js recibe el evento y llama showNotificationModal()
  → JS verifica Notification.permission
  → Si 'granted': push silencioso (sin modal)
  → Si 'default': ¿flag localStorage?
      → Sí: no mostrar
      → No: mostrar modal
          → "Activar": requestPermission() → subscribe → cerrar
          → "Ahora no" + checkbox: guardar flag → cerrar
          → "Ahora no" sin checkbox: cerrar (se muestra en próxima visita)
  → Si 'denied': ¿flag localStorage?
      → No: mostrar modal con instrucciones de desbloqueo
      → Sí: no mostrar
```

**Flujo anterior (v1, eliminado):** El modal se mostraba automáticamente a los 2.5s de la carga de página, antes de que el usuario hubiera recibido ningún valor. Generaba baja tasa de aceptación y era el primer elemento que el usuario veía.

## Notas

- El trigger es `postMessage({ type: 'BOOKING_CONFIRMED' })` emitido por `chat.js` dentro de `addCopyableMessageToUI` — solo cuando está en contexto iframe (`window.parent !== window`). Inocuo en chat directo.
- El flag de localStorage es `notif_dismissed_{businessId}` — por negocio.
- No se requieren cambios de backend. Toda la lógica es frontend + localStorage.
- La suscripción push backend (`/api/v1/customer-notifications/push/subscribe`) ya existe y se reutiliza sin cambios.
- En el catálogo al cargar: si `Notification.permission === 'granted'`, se ejecuta `setupCustomerPush()` silenciosamente (sin modal).
