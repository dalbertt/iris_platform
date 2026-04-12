# 0005 — Ícono monocromo para notificaciones en barra de estado Android

**Estado:** Completado — 12 de abril de 2026

## Contexto

En Android, el ícono que aparece en la **barra de estado** (la franja superior del teléfono) cuando llega una notificación push se renderiza usando solo el canal alfa de la imagen — todo pixel opaco se convierte en blanco. El resultado es un cuadro blanco en vez de la silueta del logo de Iris.

El ícono del **panel de notificaciones expandido** (cuando se desliza hacia abajo) sí muestra el logo a color correctamente — eso usa la propiedad `icon`. El problema es exclusivamente con la propiedad `badge`, que controla la miniatura de la barra de estado.

## Cambios requeridos

### Asset: `app/static/img/Lab406_icono_96_badge.png` ✅ creado

PNG de **96×96px**, color type RGBA, fondo transparente, silueta blanca. Verificado.

### Frontend: `app/static/service-worker.js`

Cambiar el badge por defecto:

```javascript
// Antes
const defaultBadge = "/static/img/Lab406_icono_96.png";

// Después
const defaultBadge = "/static/img/Lab406_icono_96_badge.png";
```

### Backend: `app/services/notification_service.py`

El payload de push para admin (línea ~304) no incluye `badge` — el service worker usa el default, así que solo con el cambio del SW queda cubierto.

El payload de push para clientes (línea ~493) tampoco incluye `badge` — mismo caso, cubierto por el default del SW.

No se requieren cambios en el backend.

## Notas

- El `icon` (logo a color, 192px) se mantiene sin cambios — ese se muestra correctamente en el panel expandido y en la notificación completa.
- Para generar el ícono monocromo: abrir `Lab406_icono_96.png` en cualquier editor de imágenes, convertir todos los píxeles no-transparentes a blanco puro, exportar como PNG con transparencia.
- Solo afecta Android. iOS no usa `badge` de la misma manera.
