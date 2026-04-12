# 0003 — OG Meta Tags para preview en WhatsApp

## Contexto

Cuando un dueño de negocio comparte el link del catálogo (`iris.lab406.com/salon-odalis`) por WhatsApp, el link aparece como texto plano sin preview. WhatsApp (y Telegram, Facebook, etc.) leen las Open Graph meta tags para generar una tarjeta de preview con imagen, título y descripción. Sin estas tags, la tasa de apertura del link es significativamente menor.

Actualmente `catalog.html` solo tiene `<meta name="description">` y `<title>` — no tiene ningún tag OG ni Twitter Card.

## Cambios requeridos

### Frontend: `app/templates/catalog/catalog.html`

Agregar en el `<head>`, después del `<title>`:

```html
<!-- Open Graph / WhatsApp / Social -->
<meta property="og:type" content="website">
<meta property="og:title" content="{{ business_name }}">
<meta property="og:description" content="{{ business_description or 'Ver catálogo y agendar citas' }}">
<meta property="og:url" content="{{ request.url }}">
<meta property="og:image" content="{{ og_image_url }}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="es_ES">
<meta property="og:site_name" content="Iris">

<!-- Twitter Card (fallback para otros servicios) -->
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{{ business_name }}">
<meta name="twitter:description" content="{{ business_description or 'Ver catálogo y agendar citas' }}">
<meta name="twitter:image" content="{{ og_image_url }}">
```

### Backend: `app/api/endpoints/catalog.py`

En la función `public_catalog()`, agregar `og_image_url` al contexto del template:

```python
# Prioridad de imagen para OG
og_image_url = (
    business.banner_image_url
    or business.logo_url
    or business.logo_small_url
    or "/static/img/og-default.png"
)
# Convertir a URL absoluta si es relativa
if og_image_url and not og_image_url.startswith("http"):
    og_image_url = str(request.base_url).rstrip("/") + og_image_url
```

Agregar al diccionario `context`:
```python
"og_image_url": og_image_url,
```

### Asset: `app/static/img/og-default.png`

Crear una imagen genérica de fallback (1200×630px) con branding de Iris para negocios que no tienen logo ni banner subido. Puede ser el logo de Iris sobre un fondo con el color primario.

## Notas

- WhatsApp cachea agresivamente las previews. Después de desplegar, usar [https://developers.facebook.com/tools/debug/](https://developers.facebook.com/tools/debug/) para forzar re-scrape de una URL.
- La imagen OG debe ser ≥200×200px mínimo, pero 1200×630 es el estándar para que se vea bien en todas las plataformas.
- `og:url` usa `request.url` de Starlette, que ya incluye scheme + host + path.
- Si el negocio tiene `banner_image_url`, ese es el mejor candidato porque ya tiene aspect ratio paisaje. El logo suele ser cuadrado y se ve pequeño en la preview.
