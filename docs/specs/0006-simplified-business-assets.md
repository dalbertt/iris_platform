# 0006 — Simplificación de assets de negocio + auto-generación

**Estado**: Completado - 18 de abril de 2026

## Contexto

Actualmente el sistema de branding requiere que el dueño del negocio suba 4 imágenes por separado: logo (512×512), logo pequeño (64×64), banner (1920×400) y favicon (32×32). En la práctica, los negocios solo suben el logo principal y dejan el resto vacío. Esto causa que favicons, PWA icons y notificaciones push usen fallbacks genéricos de Lab406.

Además, el spec [0003](0003-og-meta-tags.md) requiere una imagen de 1200×630 para OG meta tags (preview en WhatsApp). El banner actual (1920×400) no sirve para esto por su aspect ratio ultra-wide.

La industria (Shopify, Squarespace, Wix) resuelve esto con un enfoque estándar: **un solo upload de logo → el servidor genera automáticamente todas las variantes necesarias** (favicon, PWA icons, thumbnails). Para la imagen de portada se solicita un upload separado con dimensiones OG-friendly (1200×630).

### Objetivo

Reducir de 4 uploads manuales a 2, con auto-generación de variantes:

| Antes (4 uploads) | Después (2 uploads) |
|---|---|
| Logo (512×512) | **Logo** (cuadrado, ≤10MB) |
| Logo Small (64×64) | *(auto-generado del logo)* |
| Favicon (32×32) | *(auto-generado del logo)* |
| Banner (1920×400) | **Imagen de portada** (≥1200×630 landscape) |

## Cambios requeridos

### Backend: `app/services/asset_storage_service.py`

#### Nuevas constantes de variantes de logo

```python
LOGO_VARIANTS = {
    # Variantes PNG — preservan transparencia (canal alfa)
    "main": {"size": 512, "format": "png"},        # logo principal guardado en DB
    "pwa_512": {"size": 512, "format": "png"},
    "pwa_192": {"size": 192, "format": "png"},
    "apple_touch": {"size": 180, "format": "png"},
    "small": {"size": 128, "format": "png"},
    "favicon_png": {"size": 32, "format": "png"},
    # Favicon ICO — fondo blanco (formato no soporta alfa bien)
    "favicon_ico": {"sizes": [(16, 16), (32, 32), (48, 48)], "format": "ico"},
}

# Límite de almacenamiento: reducir a 2048px si la imagen es más grande
LOGO_MAX_STORAGE_PX = 2048
```

#### Nueva función `_generate_logo_variants()`

Al subir el logo principal:

1. Validar peso ≤ 10MB y que sea imagen válida
2. Validar que sea cuadrado (o casi cuadrado, ratio ≤ 1.5:1) — error claro si no cumple
3. Si la imagen supera 2048px en cualquier dimensión, reducir a 2048px preservando aspect ratio (cap de almacenamiento, no error)
4. Generar todas las variantes con Pillow desde la imagen reducida:
   - `logo_<uuid>.png` → 512×512 (principal)
   - `logo_pwa512_<uuid>.png` → 512×512
   - `logo_pwa192_<uuid>.png` → 192×192
   - `logo_apple_<uuid>.png` → 180×180
   - `logo_small_<uuid>.png` → 128×128
   - `logo_favicon_<uuid>.png` → 32×32
   - `logo_favicon_<uuid>.ico` → multi-resolución (16, 32, 48)
4. Retornar diccionario con URLs de todas las variantes

```python
@staticmethod
def _generate_logo_variants(image: Image.Image, business_id: int) -> dict:
    """Genera todas las variantes del logo desde la imagen original."""
    business_dir = AssetStorageService._ensure_upload_directory(business_id)
    unique_id = uuid.uuid4().hex[:8]
    urls = {}

    # Convertir modo P (paleta) a RGBA para preservar transparencia
    if image.mode == "P":
        image = image.convert("RGBA")

    # Cap de almacenamiento: reducir a 2048px si es más grande
    if max(image.size) > LOGO_MAX_STORAGE_PX:
        image.thumbnail((LOGO_MAX_STORAGE_PX, LOGO_MAX_STORAGE_PX), Image.Resampling.LANCZOS)

    # Variantes PNG — preservar canal alfa si existe (logos con fondo transparente)
    for name, size in [("main", 512), ("pwa512", 512), ("pwa192", 192), ("apple", 180), ("small", 128), ("favicon", 32)]:
        variant = image.copy()
        variant.thumbnail((size, size), Image.Resampling.LANCZOS)
        fname = f"logo_{name}_{unique_id}.png"
        variant.save(business_dir / fname, "PNG", optimize=True)
        urls[name] = f"/uploads/business_{business_id}/{fname}"

    urls["logo"] = urls.pop("main")  # alias para claridad

    # Favicon ICO — aplanar a fondo blanco (ICO no soporta alfa bien en todos los OS)
    ico_base = image.copy()
    if ico_base.mode == "RGBA":
        background = Image.new("RGB", ico_base.size, (255, 255, 255))
        background.paste(ico_base, mask=ico_base.split()[3])
        ico_base = background
    elif ico_base.mode != "RGB":
        ico_base = ico_base.convert("RGB")

    ico_path = business_dir / f"favicon_{unique_id}.ico"
    ico_base.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    urls["favicon_ico"] = f"/uploads/business_{business_id}/favicon_{unique_id}.ico"

    return urls
```

#### Actualizar `ASSET_SPECS`

```python
ASSET_SPECS = {
    "logo": {
        # Validación de entrada (errores que bloquean el upload)
        "max_file_size_mb": 10,
        "max_aspect_ratio": 1.5,     # ancho/alto ≤ 1.5 (logo cuadrado o casi)
        # Cap de almacenamiento (no es error, se reduce silenciosamente)
        "max_storage_px": 2048,
        "description": "Logo del negocio (cuadrado, ≤10MB)"
    },
    "cover": {
        # Validación de entrada
        "max_file_size_mb": 10,
        "min_width": 1200,           # mínimo para OG image
        "min_height": 630,           # mínimo para OG image
        # Cap de almacenamiento
        "max_storage_width": 1920,
        "description": "Imagen de portada (≥1200×630px, paisaje)"
    }
}
```

#### Nuevo endpoint para cover en lugar de banner

Reutilizar el endpoint de banner pero con las nuevas specs. El campo `banner_image_url` en la DB se repurposa para almacenar la imagen de portada (cover).

### Backend: `app/api/endpoints/business_assets.py`

#### Modificar `upload_logo()`

Después de guardar el logo principal, llamar a `_generate_logo_variants()` y actualizar los campos derivados automáticamente:

```python
# Guardar logo y generar variantes
urls = AssetStorageService.generate_logo_with_variants(business_id, file)

# Actualizar todos los campos derivados
business.logo_url = urls["logo"]
business.logo_small_url = urls["small"]
business.favicon_url = urls["favicon"]  # PNG 32×32 (el .ico queda disponible)
db.commit()
```

#### Eliminar endpoints `upload_logo_small()` y `upload_favicon()`

Estos ya no son necesarios porque se auto-generan.

#### Renombrar `upload_banner()` → `upload_cover()`

Cambiar la ruta de `/{business_id}/assets/banner` a `/{business_id}/assets/cover`. Actualizar las specs de validación para exigir mínimo 1200×630.

#### Actualizar `delete_asset()`

Al eliminar el logo, también eliminar todas las variantes generadas. Al eliminar, limpiar los campos derivados (`logo_small_url`, `favicon_url`).

Los asset_types válidos quedan: `logo`, `cover` (en vez de `logo`, `logo_small`, `banner`, `favicon`).

### Backend: `app/api/endpoints/catalog.py`

#### Actualizar `catalog_manifest()`

Usar las variantes específicas generadas en vez de la misma URL para todos los tamaños:

```python
# Las variantes ya existen en el filesystem con naming predecible
base = f"/uploads/business_{business.id}"
logo_id = _extract_logo_id(business.logo_url)  # extraer uuid del filename

icons = [
    {"src": f"{base}/logo_pwa192_{logo_id}.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
    {"src": f"{base}/logo_pwa512_{logo_id}.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
    {"src": f"{base}/logo_pwa512_{logo_id}.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
]
```

**Alternativa más simple**: guardar las URLs de las variantes PWA en campos adicionales del modelo, o en un JSON column. Evaluar en implementación qué es más limpio — probablemente basta con derivar las URLs del `logo_url` por convención de naming.

#### Implementar OG meta tags (spec 0003)

En `public_catalog()`, agregar `og_image_url` al contexto:

```python
og_image_url = business.banner_image_url  # ahora es la imagen de portada 1200×630
if not og_image_url:
    og_image_url = "/static/img/og-default-cover.png"  # fallback al cover de Iris
if og_image_url and not og_image_url.startswith("http"):
    og_image_url = str(request.base_url).rstrip("/") + og_image_url
```

### Frontend: `app/templates/webapp/branding.html`

Simplificar la UI de branding a 2 cards:

1. **Logo** — Upload card con texto "Logo del negocio (cuadrado, mínimo 512×512px). Se generarán automáticamente las versiones para favicon, PWA y notificaciones."
2. **Imagen de portada** — Upload card con texto "Imagen de portada (mínimo 1200×630px). Se usará como header del catálogo y preview en WhatsApp."

Eliminar las cards de "Logo pequeño" y "Favicon".

### Frontend: `app/templates/catalog/catalog.html`

#### Agregar OG meta tags en `<head>`

```html
<!-- Open Graph / WhatsApp / Social -->
<meta property="og:type" content="website">
<meta property="og:title" content="{{ business_name }}">
<meta property="og:description" content="{{ business_description or 'Ver catálogo y agendar citas' }}">
<meta property="og:url" content="{{ request.url }}">
{% if og_image_url %}
<meta property="og:image" content="{{ og_image_url }}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
{% endif %}
<meta property="og:locale" content="es_ES">
<meta property="og:site_name" content="Iris">

<!-- Twitter Card -->
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{{ business_name }}">
<meta name="twitter:description" content="{{ business_description or 'Ver catálogo y agendar citas' }}">
{% if og_image_url %}
<meta name="twitter:image" content="{{ og_image_url }}">
{% endif %}
```

#### Actualizar favicon reference

```html
{% if business.favicon_url %}
<link rel="icon" type="image/png" href="{{ business.favicon_url }}">
{% elif business.logo_url %}
<link rel="icon" type="image/png" href="{{ business.logo_url }}">
{% else %}
<link rel="icon" type="image/x-icon" href="/static/images/favicon.ico">
{% endif %}
```

#### Actualizar `header-banner` para usar cover image

El `banner_image_url` ahora es la portada (1200×630), por lo que se muestra con `object-fit: cover` en el header — funciona bien en landscape.

### Frontend: `app/templates/chat/chat_wrapper.html`

Actualizar favicon reference con la misma lógica simplificada (favicon_url → logo_url → default).

### Migración de datos

No se necesita migración de DB. Los campos existentes se reúsan:
- `logo_url` → sigue siendo el logo principal
- `logo_small_url` → se auto-popula al subir logo
- `favicon_url` → se auto-popula al subir logo
- `banner_image_url` → se repurposa como imagen de portada (cover)

Para negocios existentes que ya tienen logo subido: crear un script de migración one-time que regenere las variantes desde el `logo_url` existente.

## Flujo

### Subida de logo

```
Dueño sube logo (1 archivo) →
  Validaciones (errores que bloquean):
    - Peso > 10MB → error
    - No es imagen válida → error
    - Aspect ratio > 1.5:1 → error con mensaje claro
  Reducción silenciosa:
    - Si > 2048px → reducir a 2048px preservando aspect ratio
  Genera variantes con Pillow (preservando transparencia en PNG):
    - logo_main.png (512×512) ← guardado en business.logo_url
    - logo_pwa512.png (512×512)
    - logo_pwa192.png (192×192)
    - logo_apple.png (180×180)
    - logo_small.png (128×128) ← guardado en business.logo_small_url
    - logo_favicon.png (32×32) ← guardado en business.favicon_url
    - favicon.ico (16+32+48, fondo blanco)
  → Response con URL principal
```

### Subida de portada

```
Dueño sube imagen de portada (1 archivo) →
  Valida: ≥1200×630, landscape →
  Redimensiona si > 1920px de ancho →
  Guarda como cover_<uuid>.png →
  Actualiza business.banner_image_url →
  Se usa automáticamente como og:image en el catálogo
```

## Notas

- Los campos `logo_small_url` y `favicon_url` siguen existiendo en el modelo de Business pero ya no se exponen como uploads independientes al usuario. Son campos "derivados" que se auto-populan.
- El campo `banner_image_url` cambia su semántica de "banner 1920×400" a "imagen de portada ≥1200×630". No necesita rename de columna porque es solo semántico.
- Para la generación de `.ico` multi-resolución, Pillow lo soporta nativamente con `image.save("favicon.ico", format="ICO", sizes=[(16,16), (32,32), (48,48)])`.
- Validación de aspect ratio: aceptar ratio ≤ 1.5:1 (más permisivo que 1.2 para evitar fricción). Ej: 500×750 es aceptable (ratio 1.5), 500×900 no (ratio 1.8). El mensaje de error debe ser claro: "El logo debe ser cuadrado o casi cuadrado (máximo 1.5:1)".
- El tamaño máximo del archivo sube a 10MB (logos de agencias/diseñadores suelen ser grandes).
- Logos con fondo transparente (PNG RGBA): las variantes PNG preservan el canal alfa. Solo el favicon ICO aplana a fondo blanco porque el formato ICO tiene soporte de alfa inconsistente entre sistemas operativos.
- El spec 0003 queda subsumido en este spec — las OG meta tags se implementan como parte de este cambio.
- WhatsApp cachea agresivamente las previews. Después de desplegar, usar [https://developers.facebook.com/tools/debug/](https://developers.facebook.com/tools/debug/) para forzar re-scrape.
