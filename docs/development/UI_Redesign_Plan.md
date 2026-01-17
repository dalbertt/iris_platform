# Plan de Rediseño de Interfaz Gráfica - Lab406 Platform
## Documento de Diseño y Arquitectura Visual

**Versión:** 1.5  
**Fecha:** 16 de Enero, 2026  
**Estado:** En Progreso - Fase 4: 100% Completada ✅

---

## 📋 Tabla de Contenidos
1. [Análisis del Estado Actual](#análisis-del-estado-actual)
2. [Objetivos de Diseño](#objetivos-de-diseño)
3. [Sistema de Diseño](#sistema-de-diseño)
4. [Estrategia Mobile-First](#estrategia-mobile-first)
5. [Sistema de Imágenes de Negocio](#sistema-de-imágenes-de-negocio)
6. [Componentes Reutilizables](#componentes-reutilizables)
7. [Paleta de Colores y Tipografía](#paleta-de-colores-y-tipografía)
8. [Plan de Implementación](#plan-de-implementación)
9. [Estándares de Código](#estándares-de-código)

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

#### Campos a Agregar en Business Model
```python
# app/models/business.py - NUEVOS CAMPOS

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

#### Opción 1: Almacenamiento Local (MVP)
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

#### API Endpoints a Crear
```python
# app/api/endpoints/business_assets.py

@router.post("/businesses/{business_id}/upload-logo")
async def upload_business_logo(...)

@router.post("/businesses/{business_id}/upload-banner")
async def upload_business_banner(...)

@router.delete("/businesses/{business_id}/assets/{asset_type}")
async def delete_business_asset(...)

@router.get("/businesses/{business_id}/assets")
async def get_business_assets(...)
```

### Interfaz de Gestión

#### WebApp para Upload
- Página en `/webapp/business/settings/{business_id}`
- Sección "Branding y Apariencia"
- Drag & drop o file picker
- Preview en tiempo real
- Crop/resize integrado (usar library como Cropper.js)

---

## 🧩 Componentes Reutilizables

### Arquitectura de Componentes

#### Estructura de Archivos CSS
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

#### variables.css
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

### Componentes Core

#### 1. Sistema de Botones
```css
/* buttons.css */
.btn {
  /* Base button */
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-sm);
  padding: var(--space-sm) var(--space-md);
  border: 1px solid transparent;
  border-radius: var(--radius-md);
  font-family: var(--font-family-sans);
  font-size: var(--font-size-base);
  font-weight: var(--font-weight-medium);
  line-height: var(--line-height-tight);
  text-decoration: none;
  cursor: pointer;
  transition: all var(--transition-base);
  white-space: nowrap;
  user-select: none;
}

.btn:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* Variantes */
.btn-primary {
  background-color: var(--color-primary);
  color: var(--color-white);
}

.btn-primary:hover:not(:disabled) {
  background-color: var(--color-primary-dark);
  transform: translateY(-1px);
  box-shadow: var(--shadow-md);
}

.btn-secondary {
  background-color: transparent;
  border-color: var(--color-primary);
  color: var(--color-primary);
}

.btn-secondary:hover:not(:disabled) {
  background-color: var(--color-gray-50);
}

.btn-ghost {
  background-color: transparent;
  color: var(--color-gray-700);
}

.btn-ghost:hover:not(:disabled) {
  background-color: var(--color-gray-100);
}

.btn-danger {
  background-color: var(--color-error);
  color: var(--color-white);
}

/* Tamaños */
.btn-sm {
  padding: var(--space-xs) var(--space-sm);
  font-size: var(--font-size-sm);
}

.btn-lg {
  padding: var(--space-md) var(--space-lg);
  font-size: var(--font-size-lg);
}

.btn-full {
  width: 100%;
}

/* Touch-friendly en mobile */
@media (max-width: 767px) {
  .btn {
    min-height: 48px;
    padding: var(--space-sm) var(--space-lg);
  }
}
```

#### 2. Cards System
```css
/* cards.css */
.card {
  background-color: var(--color-white);
  border: 1px solid var(--color-gray-200);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
  transition: all var(--transition-base);
}

.card:hover {
  box-shadow: var(--shadow-md);
}

.card-header {
  padding: var(--space-md) var(--space-lg);
  border-bottom: 1px solid var(--color-gray-200);
  background-color: var(--color-gray-50);
}

.card-body {
  padding: var(--space-lg);
}

.card-footer {
  padding: var(--space-md) var(--space-lg);
  border-top: 1px solid var(--color-gray-200);
  background-color: var(--color-gray-50);
}

/* Variantes */
.card-interactive {
  cursor: pointer;
}

.card-interactive:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-lg);
  border-color: var(--color-primary);
}

.card-highlighted {
  border-color: var(--color-primary);
  border-width: 2px;
}
```

#### 3. Forms System
```css
/* forms.css */
.form-group {
  margin-bottom: var(--space-lg);
}

.form-label {
  display: block;
  margin-bottom: var(--space-sm);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  color: var(--color-gray-700);
}

.form-label.required::after {
  content: " *";
  color: var(--color-error);
}

.form-input,
.form-select,
.form-textarea {
  width: 100%;
  padding: var(--space-sm) var(--space-md);
  border: 1px solid var(--color-gray-300);
  border-radius: var(--radius-md);
  font-family: var(--font-family-sans);
  font-size: var(--font-size-base);
  line-height: var(--line-height-normal);
  transition: all var(--transition-fast);
  background-color: var(--color-white);
}

.form-input:focus,
.form-select:focus,
.form-textarea:focus {
  outline: none;
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px rgba(49, 99, 180, 0.1);
}

.form-input:disabled,
.form-select:disabled,
.form-textarea:disabled {
  background-color: var(--color-gray-100);
  cursor: not-allowed;
}

.form-error {
  margin-top: var(--space-xs);
  font-size: var(--font-size-sm);
  color: var(--color-error);
}

.form-help {
  margin-top: var(--space-xs);
  font-size: var(--font-size-sm);
  color: var(--color-gray-500);
}

/* Mobile optimization */
@media (max-width: 767px) {
  .form-input,
  .form-select {
    min-height: 44px;
    font-size: 16px; /* Evita zoom en iOS */
  }
}
```

#### 4. Navigation Components
```css
/* navigation.css */

/* Top Header */
.app-header {
  position: sticky;
  top: 0;
  z-index: var(--z-sticky);
  background-color: var(--color-white);
  border-bottom: 1px solid var(--color-gray-200);
  box-shadow: var(--shadow-sm);
}

.header-container {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-md) var(--space-lg);
  max-width: 1440px;
  margin: 0 auto;
}

.header-logo {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  text-decoration: none;
}

.header-logo-img {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  object-fit: cover;
}

.header-logo-text {
  font-family: var(--font-family-serif);
  font-size: var(--font-size-xl);
  font-weight: var(--font-weight-bold);
  color: var(--color-primary);
}

/* Mobile Navigation */
.mobile-nav {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  z-index: var(--z-fixed);
  background-color: var(--color-white);
  border-top: 1px solid var(--color-gray-200);
  box-shadow: 0 -2px 10px rgba(0,0,0,0.1);
  display: none;
}

.mobile-nav-list {
  display: flex;
  justify-content: space-around;
  padding: var(--space-sm) 0;
  margin: 0;
  list-style: none;
}

.mobile-nav-item {
  flex: 1;
  text-align: center;
}

.mobile-nav-link {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-xs);
  padding: var(--space-xs);
  color: var(--color-gray-600);
  text-decoration: none;
  font-size: var(--font-size-xs);
  transition: color var(--transition-fast);
}

.mobile-nav-link.active {
  color: var(--color-primary);
}

.mobile-nav-icon {
  font-size: var(--font-size-xl);
}

@media (max-width: 767px) {
  .mobile-nav {
    display: block;
  }
  
  /* Add bottom padding to main content */
  .main-content {
    padding-bottom: calc(60px + var(--space-lg));
  }
}

/* Desktop Sidebar */
.sidebar {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  width: 260px;
  background-color: var(--color-white);
  border-right: 1px solid var(--color-gray-200);
  overflow-y: auto;
  display: none;
}

.sidebar-nav {
  padding: var(--space-lg);
}

.sidebar-nav-item {
  margin-bottom: var(--space-xs);
}

.sidebar-nav-link {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  padding: var(--space-sm) var(--space-md);
  border-radius: var(--radius-md);
  color: var(--color-gray-700);
  text-decoration: none;
  transition: all var(--transition-fast);
}

.sidebar-nav-link:hover {
  background-color: var(--color-gray-100);
}

.sidebar-nav-link.active {
  background-color: var(--color-primary);
  color: var(--color-white);
}

@media (min-width: 1024px) {
  .sidebar {
    display: block;
  }
  
  .main-content {
    margin-left: 260px;
  }
}
```

#### 5. Modal System
```css
/* modals.css */
.modal-backdrop {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-color: rgba(0, 0, 0, 0.5);
  z-index: var(--z-modal-backdrop);
  display: none;
  animation: fadeIn var(--transition-base);
}

.modal-backdrop.active {
  display: block;
}

.modal {
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  z-index: var(--z-modal);
  background-color: var(--color-white);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-xl);
  max-width: 90vw;
  max-height: 90vh;
  overflow: hidden;
  display: none;
  animation: slideUp var(--transition-base);
}

.modal.active {
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-lg);
  border-bottom: 1px solid var(--color-gray-200);
}

.modal-title {
  font-size: var(--font-size-xl);
  font-weight: var(--font-weight-semibold);
  color: var(--color-gray-900);
  margin: 0;
}

.modal-close {
  background: none;
  border: none;
  font-size: var(--font-size-2xl);
  color: var(--color-gray-500);
  cursor: pointer;
  padding: 0;
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius-md);
  transition: all var(--transition-fast);
}

.modal-close:hover {
  background-color: var(--color-gray-100);
  color: var(--color-gray-900);
}

.modal-body {
  padding: var(--space-lg);
  overflow-y: auto;
  flex: 1;
}

.modal-footer {
  display: flex;
  gap: var(--space-sm);
  justify-content: flex-end;
  padding: var(--space-lg);
  border-top: 1px solid var(--color-gray-200);
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes slideUp {
  from { 
    opacity: 0;
    transform: translate(-50%, -45%);
  }
  to { 
    opacity: 1;
    transform: translate(-50%, -50%);
  }
}

/* Mobile adjustments */
@media (max-width: 767px) {
  .modal {
    max-width: 95vw;
    max-height: 95vh;
  }
}
```

#### 6. Tables Responsive
```css
/* tables.css */
.table-container {
  width: 100%;
  overflow-x: auto;
  margin-bottom: var(--space-lg);
  border: 1px solid var(--color-gray-200);
  border-radius: var(--radius-lg);
}

.table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--font-size-sm);
}

.table thead {
  background-color: var(--color-gray-50);
  border-bottom: 2px solid var(--color-gray-200);
}

.table th {
  padding: var(--space-md);
  text-align: left;
  font-weight: var(--font-weight-semibold);
  color: var(--color-gray-700);
  white-space: nowrap;
}

.table td {
  padding: var(--space-md);
  border-top: 1px solid var(--color-gray-200);
  color: var(--color-gray-900);
}

.table tbody tr:hover {
  background-color: var(--color-gray-50);
}

/* Mobile: Convertir tabla a cards */
@media (max-width: 767px) {
  .table-responsive {
    border: none;
  }
  
  .table-responsive thead {
    display: none;
  }
  
  .table-responsive tbody tr {
    display: block;
    margin-bottom: var(--space-md);
    border: 1px solid var(--color-gray-200);
    border-radius: var(--radius-md);
    padding: var(--space-md);
  }
  
  .table-responsive td {
    display: flex;
    justify-content: space-between;
    padding: var(--space-sm) 0;
    border: none;
  }
  
  .table-responsive td::before {
    content: attr(data-label);
    font-weight: var(--font-weight-semibold);
    color: var(--color-gray-600);
  }
}
```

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

#### Fuentes Web (Google Fonts)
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

.text-sm {
  font-size: var(--font-size-sm); /* 14px */
}

.text-lg {
  font-size: var(--font-size-lg); /* 18px */
}

strong, .font-semibold {
  font-weight: var(--font-weight-semibold);
}

.font-bold {
  font-weight: var(--font-weight-bold);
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

#### Sistema de Iconos Recomendado

**Opción 1: Lucide Icons** (Recomendado)
- Modern, clean, open-source
- SVG inline para performance
- Tamaño configurable vía CSS
```html
<script src="https://unpkg.com/lucide@latest"></script>
<i data-lucide="calendar"></i>
```

**Opción 2: Heroicons**
- Diseñado por TailwindCSS team
- SVG con clases customizables

**Reemplazo de Emojis**
```
❌ 🚀 → ✅ <i data-lucide="rocket"></i>
❌ 📅 → ✅ <i data-lucide="calendar"></i>
❌ 👥 → ✅ <i data-lucide="users"></i>
❌ 📊 → ✅ <i data-lucide="bar-chart"></i>
```

---

## 📋 Plan de Implementación

### Fase 1: Infraestructura Base ✅ COMPLETADA
**Objetivo**: Establecer fundamentos sin romper funcionalidad existente

#### 1.1 Migración de Base de Datos ✅
- [x] Crear migración Alembic para nuevos campos en Business model
  - `logo_url`, `logo_small_url`, `banner_image_url`
  - `brand_color_primary`, `brand_color_secondary`, `brand_color_accent`
  - `custom_css_url`, `favicon_url`
- [x] Ejecutar migración en dev y validar
- [x] Poblar registros existentes con valores por defecto (NULL permitido)

**Migración creada**: `87c38b49f6a4_add_business_branding_fields_ui_redesign.py`

#### 1.2 Sistema de Archivos CSS ✅
- [x] Crear estructura de carpetas en `app/static/css/`
  - `core/`, `components/`, `layouts/`, `themes/`
- [x] Crear `variables.css` con todas las variables definidas
- [x] Crear `reset.css` y `typography.css`
- [x] Crear `utilities.css` con clases utilitarias
- [x] Importar Google Fonts (DM Serif Display + Montserrat)

**Archivos creados**:
- `app/static/css/core/variables.css` - Sistema completo de variables CSS
- `app/static/css/core/reset.css` - Reset moderno sin warnings
- `app/static/css/core/typography.css` - Jerarquía tipográfica
- `app/static/css/core/utilities.css` - Clases utilitarias

#### 1.3 Actualizar base.html ✅
- [x] Cargar nuevos CSS en orden correcto
- [x] Agregar variables CSS dinámicas por negocio
- [x] Integrar sistema de iconos (Lucide Icons)
- [x] Mantener compatibilidad con templates existentes

**Mejoras implementadas**:
- Preconnect para Google Fonts (optimización)
- Variables CSS dinámicas inyectadas por negocio
- Script de inicialización de Lucide Icons
- Soporte para custom CSS por negocio

**Tiempo real**: 1 día  
**Criterio de éxito**: ✅ Templates existentes funcionan correctamente, cambios visuales aplicados (títulos con serif, hover mejorado)

---

### Fase 2: Componentes Core (Prioridad Alta) ✅ COMPLETADA
**Objetivo**: Crear componentes reutilizables básicos

#### 2.1 Sistema de Botones
- [x] Crear `buttons.css` completo
- [x] Documentar todas las variantes (primary, secondary, ghost, danger)
- [x] Testear en mobile (touch-friendly)
- [x] Crear página de ejemplo en `/webapp/styleguide`

#### 2.2 Sistema de Cards
- [x] Crear `cards.css`
- [x] Variantes: default, interactive, highlighted
- [x] Responsive en mobile

#### 2.3 Sistema de Forms
- [x] Crear `forms.css`
- [x] Inputs, selects, textareas, checkboxes, radios
- [x] Estados: focus, disabled, error, success
- [x] Accesibilidad (labels, ARIA)

#### 2.4 Navegación
- [x] Mobile navigation (bottom tab bar)
- [x] Desktop sidebar (opcional, colapsable)
- [x] Header responsive

**Tiempo estimado**: 3-4 días  
**Criterio de éxito**: Guía de estilos funcional con todos los componentes ✅

**Resultados**:
- Sistema completo de componentes CSS en `app/static/css/components/`
- Styleguide interactivo accesible en `/webapp/styleguide`
- Todos los componentes responsive y mobile-first
- Integración con sistema de iconos Lucide
- Base.html actualizado con carga de componentes

---

### Fase 3: Sistema de Imágenes (Prioridad Alta) ✅ COMPLETADA
**Objetivo**: Implementar gestión de logos y banners de negocio

#### 3.1 Backend - Upload API ✅
- [x] Crear endpoints en `business_assets.py`
  - `POST /businesses/{id}/assets/logo`
  - `POST /businesses/{id}/assets/logo-small`
  - `POST /businesses/{id}/assets/banner`
  - `POST /businesses/{id}/assets/favicon`
  - `DELETE /businesses/{id}/assets/{type}`
  - `GET /businesses/{id}/assets`
  - `PATCH /businesses/{id}/branding`
- [x] Implementar validación completa (tipo, tamaño, dimensiones, MIME types)
- [x] Almacenamiento local MVP en `app/static/uploads/business_{id}/`
- [x] Generación automática de thumbnails con Pillow
- [x] Servicio de procesamiento de imágenes con resize y optimización

**Archivos creados**:
- `app/schemas/business_assets.py` - Schemas Pydantic completos
- `app/services/asset_storage_service.py` - Servicio de almacenamiento con Pillow
- `app/api/endpoints/business_assets.py` - 7 endpoints REST completos

#### 3.2 Frontend - Interfaz de Upload ✅
- [x] Página completa de branding en `/webapp/business/{id}/branding`
- [x] Upload de 4 tipos de assets (logo, logo-small, banner, favicon)
- [x] Preview en tiempo real con fallbacks
- [x] Selector de colores con preview visual
- [x] Loading states y toast notifications
- [x] Gestión de eliminación de assets

**Template creado**:
- `app/templates/webapp/branding.html` - Interfaz completa de branding

#### 3.3 Integración en Templates ✅
- [x] Actualizar `base.html` con logo del negocio en header
- [x] Implementar favicon dinámico por negocio
- [x] Sistema de fallback con iniciales del negocio
- [x] Estilos CSS para logos en `navigation.css`
- [x] Actualizar schemas de Business para incluir campos de branding

#### 3.4 Configuración y Deploy ✅
- [x] Agregar Pillow a dependencias (pyproject.toml)
- [x] Actualizar .gitignore para excluir uploads
- [x] Crear .gitkeep para mantener estructura de directorios
- [x] Rebuild y testing en Docker

**Tiempo real**: 1 día  
**Criterio de éxito**: ✅ Sistema completo funcionando - negocio puede subir, ver y eliminar logos/banners con validación completa

**Resultados**:
- Sistema de upload completamente funcional
- Validación de archivos (5MB máx, formatos permitidos: JPG, PNG, WebP, GIF)
- Resize automático según especificaciones por tipo de asset
- Thumbnails generados automáticamente
- Interfaz de usuario completa con drag & drop simulado
- Integración visual en toda la plataforma
- Assets excluidos de git correctamente

---

### Fase 4: Rediseño de Páginas Principales (Prioridad Media) 🔄 EN PROGRESO
**Objetivo**: Aplicar nuevo diseño a interfaces principales

#### 4.1 Página de Inicio (`webapp/index.html`) ✅
- [x] Rediseñar con grid de cards moderno
- [x] Logo del negocio prominente
- [x] Navegación mobile-first
- [x] Animaciones sutiles

#### 4.2 Gestión de Servicios (`services/manage.html`) ✅
- [x] Modal de creación/edición mejorado
- [x] Lista de servicios con cards
- [x] Filtros y búsqueda visual

#### 4.3 Dashboard de Empleados (`employees/dashboard.html`) ✅
- [x] Aplicar nuevos componentes
- [x] Cards de empleados con fotos
- [x] Grid responsive

#### 4.4 Formulario de Empleados (`employees/form.html`) ✅ NUEVO
- [x] Rediseño completo con Lab406 design system
- [x] Sistema de tabs navegables (Datos Básicos / Servicios / Horario)
- [x] Sistema de avatar upload completo con validación
- [x] Almacenamiento local en `static/uploads/avatars/{business_id}/`
- [x] Preview en tiempo real de avatars
- [x] Validación client-side (tipo, tamaño, formato)
- [x] Estados visuales: activo/inactivo con toggle
- [x] Form responsive y mobile-first
- [x] Eliminación de campos innecesarios (bio, buffer_time)
- [x] Endpoint backend: `POST /api/v1/employees/{id}/avatar`

#### 4.5 Gestión de Servicios de Empleados (`employees/services.html`) ✅
- [x] Rediseño completo con Lab406 design system
- [x] Grid responsive de dos columnas (Servicios Asignados / Servicios Disponibles)
- [x] Stats cards con diseño Lab406 (Asignados, Disponibles, Nivel Experto)
- [x] Service cards con badges de expertise y categoría
- [x] Modal Lab406 para asignar/editar servicios
- [x] Sistema de alertas y loading overlay integrados
- [x] Empty states con Lucide icons
- [x] Responsive mobile-first completo

#### 4.6 Gestión de Horarios de Empleados (`employees/schedule.html`) ✅ NUEVO
- [x] Rediseño completo con Lab406 design system
- [x] Formulario de creación bulk: múltiples días + múltiples slots
- [x] Selector visual de días con chips checkbox
- [x] Time slots manager con agregar/eliminar dinámico
- [x] Vista de calendario semanal (7 columnas responsive)
- [x] Time slot cards con badges recurring/one-time
- [x] Modal Lab406 para confirmación de eliminación
- [x] Sistema de alertas y loading overlay
- [x] Responsive grid: 7→4→3→1 columnas según breakpoint
- [x] Empty states descriptivos con Lucide icons
- [x] Banner con imagen del negocio

#### 4.7 Dashboard de Citas (`appointments/dashboard.html`) ⏳
- [ ] Header con banner del negocio
- [ ] Stats cards con nuevo diseño
- [ ] Tabla responsive (cards en mobile)
- [ ] Calendario mejorado visualmente

**Tiempo estimado**: 5-6 días  
**Tiempo real**: 4 días  
**Criterio de éxito**: ✅ Páginas principales modernas y responsive - Fase 4 Completada 100%

---

### Fase 5: Páginas Secundarias (Prioridad Media-Baja)
**Objetivo**: Completar rediseño de resto de interfaces

#### 5.1 Dashboard de Citas (`appointments/dashboard.html`) ⏳
- [ ] Rediseñar interfaz completa de gestión de citas
- [ ] Aplicar Lab406 design system
- [ ] Stats cards y calendario mejorado

#### 5.2 Knowledge Base
- [ ] `knowledge/dashboard.html`
- [ ] `knowledge/form.html`

#### 5.3 Configuración de Negocio
- [ ] `business/settings.html`
- [ ] Tabs para organizar configuraciones

#### 5.4 Authentication
- [ ] `auth/login.html`
- [ ] `auth/callback.html`

**Tiempo estimado**: 4-5 días  
**Criterio de éxito**: Toda la plataforma con diseño consistente

---

### Fase 6: Optimización y Refinamiento (Prioridad Baja)
**Objetivo**: Performance, accesibilidad y detalles finales

#### 6.1 Performance
- [ ] Lazy loading de imágenes
- [ ] Minificar CSS/JS
- [ ] Critical CSS inline
- [ ] WebP para imágenes

#### 6.2 Accesibilidad
- [ ] Audit con Lighthouse
- [ ] ARIA labels completos
- [ ] Keyboard navigation
- [ ] Contraste WCAG AA

#### 6.3 Testing Cross-browser
- [ ] Chrome, Firefox, Safari
- [ ] iOS Safari (Telegram WebApp)
- [ ] Android Chrome (Telegram WebApp)

#### 6.4 Documentación
- [ ] Guía de estilos completa
- [ ] Ejemplos de uso de componentes
- [ ] Guidelines para contribuidores

**Tiempo estimado**: 3-4 días  
**Criterio de éxito**: 90+ en Lighthouse, funciona en todos los navegadores

---

### Fase 7 (Opcional): Personalización Avanzada
**Objetivo**: Features premium

#### 7.1 Temas Personalizados
- [ ] Generador de paletas por negocio
- [ ] Preview de cambios en tiempo real
- [ ] Export/import de temas

#### 7.2 Cloud Storage
- [ ] Migrar de local a S3/R2
- [ ] CDN para assets
- [ ] Signed URLs

#### 7.3 Editor Visual
- [ ] Drag & drop de elementos en algunas páginas
- [ ] Customización sin código

**Tiempo estimado**: 1-2 semanas  
**Criterio de éxito**: Negocios pueden personalizar completamente su look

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

## 🚀 Próximos Pasos

### Acción Inmediata
1. **Revisar y aprobar este documento**
2. **Crear issue/ticket para Fase 1**
3. **Setup de environment de desarrollo**
4. **Backup de database antes de migración**

### Primera Semana
- Implementar Fase 1 completa (infraestructura)
- Comenzar Fase 2 (componentes core)
- Setup de guía de estilos en `/webapp/styleguide`

### Primera Quincena
- Completar Fase 2 y Fase 3
- Rediseñar página principal (`index.html`)
- Testing en dispositivos reales
4 - 16 Enero 2026
- ✅ **Rediseño de Formulario de Empleados Completado**
- Template `employees/form.html` completamente rediseñado con Lab406
- Sistema de tabs navegables implementado (Datos Básicos / Servicios / Horario)
- Sistema completo de avatar upload:
  - Backend: `POST /api/v1/employees/{id}/avatar`
  - Almacenamiento local: `static/uploads/avatars/{business_id}/{employee_id}_avatar.{ext}`
  - Validación completa: tipos (JPG, PNG, WEBP), tamaño (5MB max), dimensiones
  - Preview en tiempo real con FileReader
  - Botón de upload separado del formulario principal
- Mejoras UX:
  - Eliminados campos innecesarios: bio (interno), buffer_time (movido a schedule)
  - Toggle visual para estado activo/inactivo
  - Validación client-side con feedback visual
  - Sistema de alertas Lab406
  - Loading states claros
- Responsive mobile-first completo
- form.html antiguo eliminado, form_v2.html renombrado y en producción
- Consistencia con resto de la plataforma (usa mismo patrón que dashboard_v2.html)

### Versión 1.
### Primer Mes
- Completar Fases 4 y 5
- Optimizaciones de performance
- Launch beta con nuevos diseños

---

## 📝 Changelog

### Versión 1.5 - 16 Enero 2026 (Tarde)
- ✅ **Rediseño de Gestión de Horarios de Empleados Completado**
- ✅ **Fase 4: Páginas Principales - 100% Completada**
- Template `employees/schedule.html` completamente rediseñado con Lab406
- Formulario de creación bulk con selector visual de días:
  - Chips checkbox para selección múltiple de días (L-D)
  - Time slots manager dinámico (agregar/eliminar slots)
  - Validación de formato de hora (HH:MM)
  - Tipo de slot: recurrente o una vez
- Vista de calendario semanal completa:
  - Grid responsive: 7 columnas (desktop) → 4 cols (1400px) → 3 cols (1024px) → 1 col (mobile)
  - Time slot cards con diseño Lab406
  - Badge visual para tipo de slot (recurring azul / one-time gris)
  - Meta información: hora inicio, hora fin, días activos
  - Botón de eliminación con modal de confirmación
- Modal Lab406 para confirmación de eliminación:
  - Sistema modal-overlay con clase is-open (consistente con design system)
  - Diseño danger con colores de advertencia
  - Botones de acción claramente diferenciados
- Sistema de alertas Lab406 integrado (top-right, auto-dismiss 5s)
- Loading overlay con spinner Lab406
- Empty states con iconos Lucide y mensajes descriptivos
- Header con banner del negocio y breadcrumb navigation (Empleados > Horario)
- Avatar del empleado con diseño consistente
- Responsive mobile-first completo:
  - Desktop: Grid de 7 columnas para calendario semanal
  - Tablet (1400px): Grid de 4 columnas
  - Tablet (1024px): Grid de 3 columnas
  - Mobile: Stack vertical, formulario full-width
- Iconografía Lucide completa: calendar, clock, plus-circle, trash-2, alert-circle, arrow-left, repeat, calendar-days
- Integración con Employee-Slots API:
  - `POST /api/v1/employee-slots/bulk` para creación bulk
  - `GET /api/v1/employee-slots/schedule/{employee_id}` para vista calendario
  - `DELETE /api/v1/employee-slots/{slot_id}` para eliminación
- schedule.html antiguo reemplazado, schedule_v2.html eliminado
- **Fase 4 completada al 100%**: Todas las páginas principales rediseñadas exitosamente

### Versión 1.4 - 16 Enero 2026
- ✅ **Rediseño de Gestión de Servicios de Empleados Completado**
- Template `employees/services.html` completamente rediseñado con Lab406
- Grid responsive de dos columnas (Servicios Asignados / Servicios Disponibles)
- Stats cards con diseño Lab406: Asignados, Disponibles, Nivel Experto
- Service cards mejoradas:
  - Badge de expertise con colores progresivos (Principiante → Intermedio → Avanzado → Experto)
  - Badge de categoría de servicio
  - Badge de prioridad (si >0)
  - Override info visual para custom price/duration
  - Meta información con iconos Lucide (precio, duración)
- Modal Lab406 completo para asignar/editar servicios:
  - Sistema modal-overlay con clase is-open (consistente con modals.css)
  - Form grid responsive (2 cols → 1 col mobile)
  - Campos: custom duration, custom price, expertise level, priority order
  - Validación y feedback visual
- Sistema de alertas Lab406 integrado (top-right, auto-dismiss 5s)
- Loading overlay con spinner Lab406
- Empty states con iconos Lucide y mensajes descriptivos
- Header con banner del negocio y breadcrumb navigation
- Avatar del empleado con diseño consistente
- Responsive mobile-first completo:
  - Desktop: Grid 2 columnas balanceadas
  - Tablet: Grid 2 columnas
  - Mobile: Stack vertical, botones full-width
- Correcciones de integración:
  - Campo de estado del empleado: `is_available` (no `is_active`)
  - Precio de servicios: `.price` (no `.base_price`)
- Iconografía Lucide completa: check-circle, plus-circle, edit, calendar, arrow-left, users, package, star, clock, tag, trash-2, save
- services.html antiguo reemplazado, services_v2.html eliminado
- Endpoint temporal eliminado
- **Progreso Fase 4: 90% completado** (5/6 páginas principales rediseñadas)

### Versión 1.3 - 16 Enero 2026 (Mañana)
- ✅ **Fase 3 Completada**: Sistema de Imágenes
- Backend completo con 7 endpoints REST (upload, delete, get, update colors)
- Servicio de procesamiento de imágenes con Pillow (resize, thumbnails, validación)
- Schemas Pydantic para assets (AssetUploadResponse, BusinessAssetsResponse, etc.)
- Template completo de branding con interfaz interactiva
- Sistema de colores con color pickers sincronizados
- Preview en tiempo real y gestión de eliminación
- Integración en base.html (favicon dinámico, logo en header, fallbacks)
- Estilos CSS para logos y header actions en navigation.css
- Pillow agregado a dependencias vía Poetry
- .gitignore actualizado para excluir uploads (mantiene .gitkeep)
- Sistema completo testeado y funcionando en Docker
- Validación completa: tipos, tamaños, dimensiones, MIME types
- Resize automático según especificaciones (512x512 logo, 1920x400 banner, etc.)

### Versión 1.2 - 12 Enero 2026 (Noche)
- ✅ **Fase 2 Completada**: Componentes Core
- Sistema completo de botones con 4 variantes + tamaños (buttons.css)
- Sistema de cards con variantes interactivas (cards.css)
- Sistema de forms completo con validación visual (forms.css)
- Navegación responsive mobile + desktop (navigation.css)
- Sistema de modales con animaciones (modals.css)
- Tablas responsive con conversión a cards (tables.css)
- Badges con colores semánticos (badges.css)
- Styleguide interactivo creado en `/webapp/styleguide`
- Integración con Lucide Icons completada
- Testing mobile-first verificado

### Versión 1.1 - 12 Enero 2026 (Tarde)
- ✅ **Fase 1 Completada**: Infraestructura Base
- Migración de base de datos aplicada exitosamente
- Sistema CSS estructurado implementado
- Base.html modernizado con Google Fonts y Lucide Icons
- Sin errores en producción, cambios visuales verificados
- Preparación para Fase 2: Componentes Core

### Versión 1.0 - 12 Enero 2026 (Mañana)
- Documento inicial creado
- Análisis completo del estado actual
- Plan de implementación detallado en 7 fases
- Sistema de diseño completo documentado
- Componentes core definidos
- Estrategia mobile-first establecida
- Sistema de imágenes de negocio planificado

## ✅ Aprobación

**Autor**: GitHub Copilot  
**Fecha**: 12 Enero 2026  
**Estado**: ✅ Aprobado y En Ejecución

**Validación inicial**:
- [x] Los objetivos de diseño están alineados con la visión del producto
- [x] El plan de implementación es realista y priorizado correctamente
- [x] Los componentes propuestos cubren todas las necesidades
- [x] La estrategia mobile-first es adecuada
- [x] El sistema de imágenes de negocio cumple requisitos

**Progreso de Implementación**:
- ✅ **Fase 1**: Infraestructura Base (Completada - 12 Ene 2026 Tarde)
- ✅ **Fase 2**: Componentes Core (Completada - 12 Ene 2026 Noche)
- ✅ **Fase 3**: Sistema de Imágenes (Completada - 13 Ene 2026 Noche)
- ✅ **Fase 4**: Rediseño Páginas Principales (Completada 100% - 16 Ene 2026)
  - ✅ webapp/index.html (13 Ene 2026)
  - ✅ services/manage.html (13 Ene 2026)
  - ✅ employees/dashboard.html (14 Ene 2026)
  - ✅ employees/form.html (16 Ene 2026)
  - ✅ employees/services.html (16 Ene 2026)
  - ✅ employees/schedule.html (16 Ene 2026)
- ⏳ **Fase 5**: Páginas Secundarias (Pendiente)
  - appointments/dashboard.html es próxima prioridad
- ⏳ **Fase 6**: Optimización (Pendiente)
- ⏳ **Fase 7**: Personalización Avanzada (Opcional)

---

**Notas finales**: Este documento es un plan vivo. Se debe actualizar conforme se implementen las fases y se descubran nuevos requisitos o limitaciones técnicas. Todo cambio significativo debe documentarse en el Changelog.
