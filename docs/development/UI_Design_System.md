# Sistema de Diseño Lab406 - Documentación Base
## Guía de Diseño Visual y Arquitectura

**Versión:** 1.0  
**Última actualización:** 16 de Enero, 2026  
**Propósito:** Documentación estática del sistema de diseño (base de referencia)

> **Nota**: Para información sobre el **progreso de implementación**, fases actuales, changelog y tareas pendientes, consultar [UI_Redesign_Plan.md](./UI_Redesign_Plan.md)

---

## 📋 Tabla de Contenidos
1. [Análisis del Estado Actual](#análisis-del-estado-actual)
2. [Objetivos de Diseño](#objetivos-de-diseño)
3. [Sistema de Diseño](#sistema-de-diseño)
4. [Estrategia Mobile-First](#estrategia-mobile-first)
5. [Sistema de Imágenes de Negocio](#sistema-de-imágenes-de-negocio)
6. [Componentes Reutilizables](#componentes-reutilizables)
7. [Paleta de Colores y Tipografía](#paleta-de-colores-y-tipografía)
8. [Estándares de Código](#estándares-de-código)
9. [Métricas de Éxito](#métricas-de-éxito)
10. [Recursos y Referencias](#recursos-y-referencias)

---

## 🔍 Análisis del Estado Actual

### Estado Actual de la UI
- **Base técnica**: Telegram Web App + HTMX + CSS vanilla
- **Estructura**: `base.html` minimalista con bloques de contenido
- **Estilos**: Inline CSS en cada template (no hay sistema centralizado)
- **Inconsistencias detectadas**:
  - Colores hardcodeados diferentes en cada template
  - Gradientes variados (#667eea → #764ba2 en algunos, otros colores en otros)
  - No hay sistema de spacing/sizing consistente
  - Botones con estilos diferentes en cada página
  - No hay manejo de estados responsive documentado
  - Uso excesivo de emojis como iconografía

### Limitaciones Actuales
1. **Sin sistema de diseño unificado**: Cada template define sus propios estilos
2. **No hay gestión de assets de negocio**: El modelo `Business` no tiene campos para logo/imágenes
3. **Responsive incompleto**: Media queries básicas, no hay enfoque mobile-first
4. **Iconografía inconsistente**: Mezcla de emojis y sin sistema de iconos profesional
5. **Sin documentación visual**: No hay guía de componentes reutilizables

### Fortalezas a Mantener
- ✅ Integración con Telegram Web App
- ✅ Sistema de autenticación funcional
- ✅ HTMX para interactividad sin frameworks pesados
- ✅ Estructura de templates con Jinja2
- ✅ Token manager para JWT

---

## 🎯 Objetivos de Diseño

### Objetivo Principal
**Crear una interfaz moderna, profesional y responsive que genere confianza inmediata y facilite la adopción de la plataforma, permitiendo a cada negocio proyectar su identidad visual.**

### Objetivos Específicos
1. **Primera Impresión Profesional**
   - Diseño limpio y moderno que inspire confianza
   - Animaciones sutiles y transiciones fluidas
   - Jerarquía visual clara y consistente

2. **Identidad por Negocio**
   - Sistema de logos/imágenes personalizadas por business
   - Paleta de colores adaptable (con Lab406 como base)
   - Espacio para branding del cliente

3. **Experiencia Mobile-First**
   - Diseño optimizado para móviles primero
   - Navegación touch-friendly
   - Rendimiento en conexiones lentas

4. **Consistencia y Escalabilidad**
   - Sistema de componentes reutilizables
   - Variables CSS globales
   - Guía de estilos documentada

5. **Accesibilidad y Usabilidad**
   - Contraste adecuado (WCAG AA mínimo)
   - Tamaños de fuente escalables
   - Feedback visual claro de acciones

---

## 🎨 Sistema de Diseño

### Principios de Diseño

#### 1. **Claridad sobre Complejidad**
- Interfaces limpias con información jerárquica
- Máximo 3 niveles de profundidad visual
- Espaciado generoso entre elementos

#### 2. **Consistencia Primero**
- Mismo componente, mismo comportamiento en toda la app
- Paleta de colores limitada y predecible
- Tipografía con máximo 3 variantes de peso

#### 3. **Feedback Inmediato**
- Estados hover/active/disabled claros
- Animaciones de 200-300ms
- Mensajes de carga y éxito visibles

#### 4. **Progresivo Enhancement**
- Funcional sin JavaScript
- Mejoras visuales con HTMX
- Animaciones opcionales

---

## 📱 Estrategia Mobile-First

### Breakpoints Definidos
```css
/* Mobile: base (320px - 767px) */
/* Tablet: 768px - 1023px */
/* Desktop: 1024px+ */
/* Wide: 1440px+ */
```

### Enfoque de Implementación
1. **Diseñar para 375px primero** (iPhone estándar)
2. **Testear en 320px** (dispositivos pequeños)
3. **Expandir a tablet** (768px+)
4. **Optimizar desktop** (1024px+)

### Patrones Mobile-First

#### Navegación
- **Mobile**: Hamburger menu o tab bar fijo inferior
- **Desktop**: Sidebar o top navigation

#### Grids
- **Mobile**: Single column, stack vertical
- **Tablet**: 2 columnas
- **Desktop**: 3-4 columnas

#### Formularios
- **Mobile**: Full-width, stack labels arriba
- **Desktop**: Inline labels, multi-columna cuando sea apropiado

#### Tablas
- **Mobile**: Cards apiladas o scroll horizontal
- **Desktop**: Tabla tradicional

### Tamaños Touch-Friendly
- **Botones principales**: mínimo 48x48px
- **Links/botones secundarios**: mínimo 40x40px
- **Spacing entre elementos interactivos**: mínimo 8px
- **Form inputs**: altura mínima 44px

### Optimización de Performance Mobile
- **Imágenes**: Lazy loading, WebP con fallback
- **CSS**: Critical CSS inline, resto async
- **Fonts**: System fonts primero, Web fonts opcionales
- **Animaciones**: `will-change` con cuidado, `transform` sobre `position`

---

## 🖼️ Sistema de Imágenes de Negocio

### Modelo de Base de Datos

#### Campos en Business Model
```python
# app/models/business.py

# Imágenes y branding
logo_url = Column(String(500), nullable=True)  # URL del logo principal
logo_small_url = Column(String(500), nullable=True)  # Logo para favicon/small spaces
banner_image_url = Column(String(500), nullable=True)  # Banner para headers
brand_color_primary = Column(String(7), nullable=True)  # Hex color: #3163B4
brand_color_secondary = Column(String(7), nullable=True)  # Hex color secundario
brand_color_accent = Column(String(7), nullable=True)  # Color de acento

# Personalización adicional
custom_css_url = Column(String(500), nullable=True)  # CSS personalizado opcional
favicon_url = Column(String(500), nullable=True)  # Favicon personalizado
```

### Sistema de Almacenamiento

#### Opción 1: Almacenamiento Local (MVP - Implementado)
```
app/static/uploads/
  ├── business_1/
  │   ├── logo.png
  │   ├── logo_small.png
  │   ├── banner.jpg
  │   └── favicon.ico
  ├── business_2/
  │   └── ...
```

**Pros**: Simple, sin dependencias externas  
**Cons**: No escalable, problemas con múltiples instancias

#### Opción 2: Cloud Storage (Producción Recomendada)
- **AWS S3** o **Cloudflare R2** o **DigitalOcean Spaces**
- URLs firmadas para seguridad
- CDN integrado
- Gestión de caché automática

**Estructura recomendada:**
```
bucket: lab406-business-assets/
  ├── business_1/logo.png
  ├── business_1/banner.jpg
  └── ...
```

### Especificaciones de Imágenes

#### Logo Principal
- **Tamaños**: 512x512px (original), 256x256px, 128x128px
- **Formato**: PNG con transparencia
- **Peso máximo**: 200KB
- **Uso**: Header, dashboard principal, modales

#### Logo Pequeño
- **Tamaño**: 64x64px, 32x32px
- **Formato**: PNG con transparencia
- **Peso máximo**: 20KB
- **Uso**: Favicon, navegación mobile, badges

#### Banner
- **Tamaños**: 1920x400px (desktop), 768x200px (mobile)
- **Formato**: JPG o WebP
- **Peso máximo**: 300KB
- **Uso**: Headers de páginas principales

### Fallbacks y Defaults

#### Sistema de Cascada
```css
/* 1. Logo del negocio (si existe) */
/* 2. Iniciales del negocio en círculo con brand_color */
/* 3. Logo Lab406 genérico */
```

#### Implementación de Fallback
```html
<!-- Logo con fallback -->
<div class="business-logo">
  {% if business.logo_url %}
    <img src="{{ business.logo_url }}" 
         alt="{{ business.name }}"
         onerror="this.parentElement.innerHTML='{{ business.name[0] }}';">
  {% else %}
    <div class="logo-fallback" style="background: {{ business.brand_color_primary or '#3163B4' }}">
      {{ business.name[0] }}
    </div>
  {% endif %}
</div>
```

### Endpoints de Gestión de Imágenes

#### API Endpoints (Implementados)
```python
# app/api/endpoints/business_assets.py

POST   /businesses/{business_id}/assets/logo
POST   /businesses/{business_id}/assets/logo-small
POST   /businesses/{business_id}/assets/banner
POST   /businesses/{business_id}/assets/favicon
DELETE /businesses/{business_id}/assets/{asset_type}
GET    /businesses/{business_id}/assets
PATCH  /businesses/{business_id}/branding
```

---

## 🧩 Componentes Reutilizables

### Arquitectura de Componentes

#### Estructura de Archivos CSS (Implementada)
```
app/static/css/
  ├── core/
  │   ├── reset.css          # Normalize + reset básico
  │   ├── variables.css      # Variables CSS globales
  │   ├── typography.css     # Fuentes y estilos de texto
  │   └── utilities.css      # Clases utilitarias
  ├── components/
  │   ├── buttons.css        # Sistema de botones
  │   ├── cards.css          # Cards y containers
  │   ├── forms.css          # Inputs, selects, etc.
  │   ├── navigation.css     # Menus y navegación
  │   ├── modals.css         # Modales y overlays
  │   ├── tables.css         # Tablas responsive
  │   └── badges.css         # Tags y badges
  ├── layouts/
  │   ├── grid.css           # Sistema de grid
  │   ├── header.css         # Headers de página
  │   └── sidebar.css        # Sidebars
  └── themes/
      ├── lab406.css         # Tema por defecto Lab406
      └── business.css       # Overrides por negocio
```

### Sistema de Variables CSS

#### variables.css (Implementado)
```css
:root {
  /* ===== COLORES LAB406 (DEFAULT) ===== */
  --color-primary: #3163B4;
  --color-primary-dark: #11275E;
  --color-secondary: #5B68DB;
  --color-accent: #38A8D3;
  --color-white: #ffffff;
  
  /* Grises */
  --color-gray-50: #F9FAFB;
  --color-gray-100: #F3F4F6;
  --color-gray-200: #E5E7EB;
  --color-gray-300: #D1D5DB;
  --color-gray-400: #9CA3AF;
  --color-gray-500: #6B7280;
  --color-gray-600: #4B5563;
  --color-gray-700: #374151;
  --color-gray-800: #1F2937;
  --color-gray-900: #111827;
  
  /* Estados */
  --color-success: #10B981;
  --color-warning: #F59E0B;
  --color-error: #EF4444;
  --color-info: #3B82F6;
  
  /* ===== SPACING ===== */
  --space-xs: 4px;
  --space-sm: 8px;
  --space-md: 16px;
  --space-lg: 24px;
  --space-xl: 32px;
  --space-2xl: 48px;
  --space-3xl: 64px;
  
  /* ===== TYPOGRAPHY ===== */
  --font-family-serif: 'DM Serif Display', Georgia, serif;
  --font-family-sans: 'Montserrat', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  --font-family-system: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  
  --font-size-xs: 0.75rem;    /* 12px */
  --font-size-sm: 0.875rem;   /* 14px */
  --font-size-base: 1rem;     /* 16px */
  --font-size-lg: 1.125rem;   /* 18px */
  --font-size-xl: 1.25rem;    /* 20px */
  --font-size-2xl: 1.5rem;    /* 24px */
  --font-size-3xl: 1.875rem;  /* 30px */
  --font-size-4xl: 2.25rem;   /* 36px */
  
  --font-weight-normal: 400;
  --font-weight-medium: 500;
  --font-weight-semibold: 600;
  --font-weight-bold: 700;
  
  --line-height-tight: 1.25;
  --line-height-normal: 1.5;
  --line-height-relaxed: 1.75;
  
  /* ===== BORDER RADIUS ===== */
  --radius-sm: 4px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --radius-xl: 16px;
  --radius-full: 9999px;
  
  /* ===== SHADOWS ===== */
  --shadow-sm: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
  --shadow-md: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
  --shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
  --shadow-xl: 0 20px 25px -5px rgba(0, 0, 0, 0.1);
  
  /* ===== TRANSITIONS ===== */
  --transition-fast: 150ms ease;
  --transition-base: 250ms ease;
  --transition-slow: 350ms ease;
  
  /* ===== BREAKPOINTS (para uso en JS) ===== */
  --breakpoint-mobile: 320px;
  --breakpoint-tablet: 768px;
  --breakpoint-desktop: 1024px;
  --breakpoint-wide: 1440px;
  
  /* ===== Z-INDEX SCALE ===== */
  --z-dropdown: 1000;
  --z-sticky: 1020;
  --z-fixed: 1030;
  --z-modal-backdrop: 1040;
  --z-modal: 1050;
  --z-popover: 1060;
  --z-tooltip: 1070;
}

/* Variables dinámicas por negocio (inyectadas inline o via JS) */
[data-business-theme] {
  --color-primary: var(--business-primary, #3163B4);
  --color-secondary: var(--business-secondary, #5B68DB);
  --color-accent: var(--business-accent, #38A8D3);
}
```

### Patrones de Componentes Clave

Para ejemplos detallados de código de cada componente (botones, cards, forms, navigation, modals, tables), consultar los archivos CSS implementados en `app/static/css/components/`.

**Componentes implementados:**
1. **Sistema de Botones** - `buttons.css`
   - Variantes: primary, secondary, ghost, danger
   - Tamaños: sm, base, lg
   - Estados: hover, active, disabled, focus
   
2. **Cards System** - `cards.css`
   - Variantes: default, interactive, highlighted
   - Secciones: header, body, footer

3. **Forms System** - `forms.css`
   - Elementos: input, select, textarea, checkbox, radio
   - Estados: focus, disabled, error, valid
   - Helpers: labels, error messages, help text

4. **Navigation** - `navigation.css`
   - Header sticky responsive
   - Mobile bottom nav (< 767px)
   - Desktop sidebar (> 1024px)

5. **Modal System** - `modals.css`
   - Pattern: `.modal-overlay` + `.is-open`
   - Secciones: header, body, footer
   - Animaciones: fadeIn, slideUp

6. **Tables** - `tables.css`
   - Desktop: tabla tradicional
   - Mobile: cards apiladas (< 767px)

---

## 🎨 Paleta de Colores y Tipografía

### Paleta de Colores Lab406

#### Colores Principales
```css
/* Basado en Guia_Visual_Lab406.md */
--color-primary: #3163B4;      /* Azul principal */
--color-primary-dark: #11275E; /* Azul negro */
--color-secondary: #5B68DB;     /* Azul secundario */
--color-accent: #38A8D3;        /* Celeste */
--color-white: #ffffff;         /* Blanco */
```

#### Aplicación de Colores

**Primario (#3163B4)**
- Botones principales
- Links
- Headers de secciones importantes
- Iconos principales

**Primario Oscuro (#11275E)**
- Hover states en botones primarios
- Texto de títulos importantes
- Fondos de headers

**Secundario (#5B68DB)**
- Botones secundarios
- Badges y tags
- Highlights

**Acento (#38A8D3)**
- Estados de información
- Loading states
- Elementos interactivos secundarios

#### Sistema de Colores Semánticos
```css
--color-success: #10B981;  /* Verde - confirmaciones */
--color-warning: #F59E0B;  /* Amarillo - advertencias */
--color-error: #EF4444;    /* Rojo - errores */
--color-info: #3B82F6;     /* Azul claro - información */
```

### Tipografía

#### Fuentes Web (Google Fonts - Implementadas)
```html
<!-- En base.html <head> -->
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=Montserrat:wght@400;500;600;700&display=swap" rel="stylesheet">
```

#### Jerarquía Tipográfica

**DM Serif Display** - Títulos y Encabezados
```css
h1, .h1 {
  font-family: var(--font-family-serif);
  font-size: var(--font-size-4xl); /* 36px */
  font-weight: var(--font-weight-normal);
  line-height: var(--line-height-tight);
  color: var(--color-primary-dark);
}

h2, .h2 {
  font-family: var(--font-family-serif);
  font-size: var(--font-size-3xl); /* 30px */
  font-weight: var(--font-weight-normal);
  line-height: var(--line-height-tight);
}

h3, .h3 {
  font-family: var(--font-family-serif);
  font-size: var(--font-size-2xl); /* 24px */
  font-weight: var(--font-weight-normal);
  line-height: var(--line-height-tight);
}
```

**Montserrat** - Cuerpo y UI
```css
body {
  font-family: var(--font-family-sans);
  font-size: var(--font-size-base); /* 16px */
  font-weight: var(--font-weight-normal);
  line-height: var(--line-height-normal);
  color: var(--color-gray-900);
}
```

#### Responsive Typography
```css
/* Ajustar tamaños en mobile */
@media (max-width: 767px) {
  h1, .h1 { font-size: var(--font-size-3xl); }
  h2, .h2 { font-size: var(--font-size-2xl); }
  h3, .h3 { font-size: var(--font-size-xl); }
}
```

### Iconografía

#### Sistema de Iconos: Lucide Icons (Implementado)
- Modern, clean, open-source
- SVG inline para performance
- Tamaño configurable vía CSS

```html
<script src="https://unpkg.com/lucide@latest"></script>
<i data-lucide="calendar"></i>
<script>lucide.createIcons();</script>
```

**Reemplazo de Emojis**
```
❌ 🚀 → ✅ <i data-lucide="rocket"></i>
❌ 📅 → ✅ <i data-lucide="calendar"></i>
❌ 👥 → ✅ <i data-lucide="users"></i>
❌ 📊 → ✅ <i data-lucide="bar-chart"></i>
```

---

## 📐 Estándares de Código

### Convenciones CSS

#### Naming Convention (BEM simplificado)
```css
/* Bloques */
.card { }
.button { }
.modal { }

/* Elementos */
.card-header { }
.card-body { }
.button-icon { }

/* Modificadores */
.card--highlighted { }
.button--large { }
.modal--fullscreen { }

/* Estados */
.button.is-loading { }
.card.is-active { }
```

#### Orden de Propiedades
```css
.selector {
  /* Positioning */
  position: relative;
  top: 0;
  z-index: 1;
  
  /* Display & Box Model */
  display: flex;
  width: 100%;
  padding: 1rem;
  margin: 0 auto;
  
  /* Typography */
  font-family: sans-serif;
  font-size: 1rem;
  line-height: 1.5;
  
  /* Visual */
  background: white;
  border: 1px solid;
  border-radius: 4px;
  box-shadow: 0 2px 4px;
  
  /* Animation */
  transition: all 0.3s;
  
  /* Misc */
  cursor: pointer;
}
```

#### Variables sobre Valores Hardcoded
```css
/* ❌ MAL */
.card {
  padding: 16px;
  border-radius: 8px;
  color: #3163B4;
}

/* ✅ BIEN */
.card {
  padding: var(--space-md);
  border-radius: var(--radius-md);
  color: var(--color-primary);
}
```

#### Mobile-First Media Queries
```css
/* ✅ Estilo base: mobile */
.grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: var(--space-md);
}

/* Tablet y superior */
@media (min-width: 768px) {
  .grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

/* Desktop y superior */
@media (min-width: 1024px) {
  .grid {
    grid-template-columns: repeat(3, 1fr);
  }
}
```

### Convenciones HTML

#### Estructura Semántica
```html
<!-- ✅ BIEN -->
<header class="app-header">
  <nav class="header-nav">
    <ul class="nav-list">
      <li class="nav-item">...</li>
    </ul>
  </nav>
</header>

<main class="main-content">
  <section class="dashboard-section">
    <h1 class="section-title">Dashboard</h1>
    <article class="stat-card">...</article>
  </section>
</main>

<footer class="app-footer">...</footer>
```

#### Accesibilidad
```html
<!-- Botones -->
<button 
  type="button"
  class="btn btn-primary"
  aria-label="Agregar nuevo servicio"
  aria-pressed="false">
  <i data-lucide="plus" aria-hidden="true"></i>
  Agregar
</button>

<!-- Forms -->
<div class="form-group">
  <label for="service-name" class="form-label required">
    Nombre del Servicio
  </label>
  <input 
    type="text"
    id="service-name"
    name="name"
    class="form-input"
    aria-required="true"
    aria-describedby="service-name-help">
  <p id="service-name-help" class="form-help">
    Mínimo 3 caracteres
  </p>
</div>

<!-- Modales -->
<div 
  class="modal"
  role="dialog"
  aria-labelledby="modal-title"
  aria-describedby="modal-description"
  aria-modal="true">
  <header class="modal-header">
    <h2 id="modal-title">Título del Modal</h2>
  </header>
  <div class="modal-body">
    <p id="modal-description">Descripción...</p>
  </div>
</div>
```

#### Data Attributes para JS
```html
<!-- Usar data-* para hooks de JavaScript -->
<button 
  class="btn btn-danger"
  data-action="delete"
  data-service-id="123"
  data-confirm="¿Eliminar este servicio?">
  Eliminar
</button>
```

### Convenciones Jinja2

#### Bloques de Template
```jinja
{% extends "base.html" %}

{% block title %}{{ business.name }} - Dashboard{% endblock %}

{% block head %}
  {# CSS específico de página #}
  <style>
    .page-specific { }
  </style>
{% endblock %}

{% block content %}
  {# Contenido principal #}
{% endblock %}

{% block scripts %}
  {# JS específico de página #}
  <script>
    // JavaScript here
  </script>
{% endblock %}
```

#### Variables de Negocio
```jinja
{# Siempre verificar existencia antes de usar #}
{% if business.logo_url %}
  <img src="{{ business.logo_url }}" alt="{{ business.name }}">
{% else %}
  <div class="logo-fallback">{{ business.name[0] }}</div>
{% endif %}

{# Colores personalizados #}
<style>
  :root {
    --business-primary: {{ business.brand_color_primary or '#3163B4' }};
    --business-secondary: {{ business.brand_color_secondary or '#5B68DB' }};
  }
</style>
```

### Performance Guidelines

#### CSS
- Evitar selectores demasiado específicos
- Minimizar `!important`
- Usar `will-change` solo cuando necesario
- Preferir `transform` y `opacity` para animaciones

#### Imágenes
- Formato WebP con fallback JPG/PNG
- Lazy loading: `loading="lazy"`
- Dimensiones definidas para evitar layout shift
- Usar srcset para responsive images

#### JavaScript
- Defer scripts no críticos
- Event delegation en lugar de múltiples listeners
- Debounce en scroll/resize handlers

---

## 🎯 Métricas de Éxito

### KPIs de Diseño

#### Performance
- **Lighthouse Score**: > 90
- **First Contentful Paint**: < 1.5s
- **Time to Interactive**: < 3s
- **Cumulative Layout Shift**: < 0.1

#### Accesibilidad
- **Lighthouse Accessibility**: > 95
- **WCAG 2.1 Level**: AA completo
- **Keyboard Navigation**: 100% funcional

#### Usabilidad
- **Mobile Navigation**: < 3 taps para funciones principales
- **Form Completion Rate**: > 85%
- **Time to Complete Task**: Reducción del 30%

### Testing Checklist

#### Visual Testing
- [ ] Chrome Desktop (Windows)
- [ ] Chrome Mobile (Android)
- [ ] Safari Desktop (macOS)
- [ ] Safari Mobile (iOS - Telegram WebApp)
- [ ] Firefox Desktop
- [ ] Edge Desktop

#### Functional Testing
- [ ] Todas las páginas cargan sin errores
- [ ] Forms funcionan correctamente
- [ ] Navegación entre páginas
- [ ] Upload de imágenes
- [ ] Modales abren y cierran
- [ ] Responsive breakpoints

#### Accessibility Testing
- [ ] Screen reader (NVDA/JAWS)
- [ ] Keyboard-only navigation
- [ ] Color contrast checker
- [ ] Focus indicators visibles
- [ ] ARIA labels correctos

---

## 📚 Recursos y Referencias

### Herramientas de Desarrollo
- **Chrome DevTools**: Testing responsive
- **Lighthouse**: Performance audit
- **axe DevTools**: Accessibility testing
- **Wave**: Accessibility checker
- **Sizzy**: Multi-device testing

### Inspiración de Diseño
- **Dribbble**: Dashboard designs
- **Behance**: SaaS platforms
- **Mobbin**: Mobile UI patterns
- **UI Movement**: Micro-interactions

### Documentación
- **MDN Web Docs**: HTML/CSS reference
- **Can I Use**: Browser compatibility
- **CSS Tricks**: CSS techniques
- **A11y Project**: Accessibility guidelines

---

## 📝 Referencias Cruzadas

**Ver también**:
- [UI_Redesign_Plan.md](./UI_Redesign_Plan.md) - Plan de implementación y progreso actualizado
- [.github/copilot-instructions.md](../../.github/copilot-instructions.md) - Instrucciones del proyecto

**Uso de este documento**:
Este documento define la **base estática** del sistema de diseño Lab406. Para información sobre el **progreso de implementación**, fases actuales, changelog y tareas pendientes, consultar `UI_Redesign_Plan.md`.

---

**Autor**: GitHub Copilot  
**Última revisión**: 16 Enero 2026  
**Mantenedor**: Equipo Lab406  
**Estado**: Documento base de referencia (actualización poco frecuente)
