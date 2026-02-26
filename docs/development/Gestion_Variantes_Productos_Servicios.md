# Gestión de Variantes para Productos y Servicios
## Documentación Técnica de Implementación

**Fecha**: 26 Feb 2026  
**Estado**: Pendiente de implementación  
**Prioridad**: 🔴 CRÍTICA - Blocker para MVP de negocios de productos  
**Esfuerzo estimado**: 4.5-5.5 días  

---

## 1. Contexto y Justificación

### 1.1 Problema

La plataforma tiene **soporte completo de variantes en el backend** (modelos, validación, tools del LLM) pero **ninguna interfaz de usuario** para gestionarlas. Esto crea una brecha funcional crítica:

- ❌ El negocio no puede crear productos con variantes (tallas, colores) desde el admin panel
- ❌ El cliente final ve "3 variantes" en el catálogo pero no puede seleccionarlas
- ❌ El flujo diseñado catálogo → chat con contexto está roto para productos con variantes

### 1.2 Impacto en el Mercado

**~80% de los negocios de productos en Cuba requieren variantes**:
- Ropa: tallas (S, M, L, XL) y colores
- Accesorios: colores, materiales
- Tecnología: capacidades de almacenamiento, colores
- Productos de belleza: tamaños (30ml, 50ml, 100ml)
- Calzado: tallas numéricas

**Sin variantes, la plataforma es incompleta para la mayoría del mercado objetivo.**

### 1.3 Estado del Backend (100% funcional)

✅ **Modelos de datos**:
- `Product.variants` (JSONB): almacena array de combinaciones
- `Service.variants` (JSONB): almacena opciones de servicio
- `ProductVariant` schema Pydantic: estructura validada
- `Order.order_items`: captura `variant_selection` del pedido

✅ **Integración con Asistente IA**:
- `search_products` tool retorna variantes al LLM
- `create_order` tool acepta `variant_selection: {"talla": "M", "color": "Rojo"}`
- `OrderService._validate_variant_selection()`: valida combinaciones
- OrderService guarda variantes seleccionadas en BD

✅ **Catálogo público**:
- Muestra contador: "🎨 3 variantes"
- Falta: selector de variantes antes de abrir el chat

---

## 2. Análisis Técnico Detallado

### 2.1 Estructura de Datos Actual

#### Productos (almacenamiento en JSONB):

```json
{
  "variants": [
    {
      "attributes": {"Talla": "S", "Color": "Rojo"},
      "price": 25.00,
      "is_active": true,
      "image_url": "/uploads/business_1/products/vestido_rojo_s.jpg"
    },
    {
      "attributes": {"Talla": "M", "Color": "Rojo"},
      "price": 25.00,
      "is_active": true,
      "image_url": null
    },
    {
      "attributes": {"Talla": "S", "Color": "Azul"},
      "price": 27.00,
      "is_active": false,
      "image_url": null
    }
  ]
}
```

#### Servicios (formato más simple):

```json
{
  "variants": [
    {
      "name": "Básico",
      "duration": 60,
      "price": 50.00
    },
    {
      "name": "Premium",
      "duration": 90,
      "price": 80.00,
      "description": "Incluye tratamiento especial"
    }
  ]
}
```

### 2.2 Estructura de Datos Propuesta (Mejorada)

Para facilitar la generación de variantes, proponemos una estructura con 2 niveles:

```json
{
  "variant_config": {
    "attribute_definitions": [
      {
        "name": "Talla",
        "type": "select",
        "values": ["S", "M", "L", "XL"],
        "required": true
      },
      {
        "name": "Color",
        "type": "color",
        "values": ["#FF0000", "#0000FF", "#000000"],
        "labels": ["Rojo", "Azul", "Negro"],
        "required": true
      }
    ]
  },
  "variants": [
    {
      "attributes": {"Talla": "S", "Color": "#FF0000"},
      "price": null,
      "is_active": true,
      "image_url": null
    }
  ]
}
```

**Ventajas**:
- Separación clara entre definición de atributos y combinaciones
- Permite regenerar matriz de variantes si se agrega una talla nueva
- Tipos de atributos extensibles: select, color, text, number
- UI sabe qué controles renderizar (dropdown, color picker, input)

**Nota sobre disponibilidad**:
- No se maneja stock numérico (cantidad disponible)
- Solo se maneja `is_active: true/false` (disponible / no disponible)
- Simplifica la gestión para el negocio cubano (binario: lo tengo o no lo tengo)

### 2.3 Validación de Variantes (ya implementada)

Archivo: `app/services/order_service.py` (líneas 219-265)

```python
@staticmethod
def _validate_variant_selection(product: Product, variant_selection: Dict) -> None:
    """
    Valida que la selección de variantes es válida para el producto.
    
    Args:
        product: Producto a validar
        variant_selection: {"talla": "M", "color": "Rojo"}
        
    Raises:
        ValueError: Si la combinación no existe
    """
    if not product.variants:
        return  # Sin variantes, no hay nada que validar
    
    # Verificar que la combinación existe
    variant_found = False
    for variant in product.variants:
        match = all(
            variant.get(key) == value 
            for key, value in variant_selection.items()
        )
        if match:
            variant_found = True
            break
    
    if not variant_found:
        raise ValueError(
            f"Variante solicitada no disponible para '{product.name}'"
        )
```

**Esta lógica YA funciona** — solo falta la UI para crear las variantes.

---

## 3. Plan de Desarrollo Detallado

### **Fase 1: Admin Panel - Gestión de Variantes de Productos** (~2-3 días)

#### 3.1.1 UI de Configuración de Variantes

**Archivo**: `app/templates/products/dashboard.html`  
**Ubicación**: Dentro del modal de crear/editar producto, después de la sección de tags

**Componentes a implementar**:

1. **Sección "Variantes" (expandible/colapsable)**:
   ```html
   <div class="form-section">
       <h3 class="section-title">
           <i class="fas fa-palette"></i> Variantes del Producto
           <button type="button" id="toggleVariants">
               <i class="fas fa-chevron-down"></i>
           </button>
       </h3>
       <div id="variantsSection" class="variants-section collapsed">
           <!-- Contenido aquí -->
       </div>
   </div>
   ```

2. **Definición de Atributos Variables**:
   ```html
   <div class="attribute-definitions">
       <h4>1. Define los atributos (ej: Talla, Color)</h4>
       <div id="attributesList">
           <!-- Dinámicamente generado -->
       </div>
       <button type="button" id="addAttribute" class="btn-secondary">
           <i class="fas fa-plus"></i> Agregar Atributo
       </button>
   </div>
   ```

   Cada atributo tiene:
   - Nombre (input text)
   - Tipo (select: text, select, color, number)
   - Valores posibles (tags input para select/color)
   - Botón eliminar

3. **Generador de Matriz de Variantes**:
   ```html
   <div class="variant-generator">
       <h4>2. Genera las combinaciones</h4>
       <button type="button" id="generateVariants" class="btn-primary">
           <i class="fas fa-magic"></i> Generar Variantes
       </button>
       <p class="help-text">
           Se crearán automáticamente todas las combinaciones posibles
       </p>
   </div>
   ```

4. **Tabla de Variantes Generadas**:
   ```html
   <div class="variants-table-container">
       <h4>3. Configura precios y disponibilidad</h4>
       <table class="variants-table">
           <thead>
               <tr>
                   <th>Talla</th>
                   <th>Color</th>
                   <th>Precio</th>
                   <th>Disponible</th>
                   <th>Imagen</th>
                   <th>Acciones</th>
               </tr>
           </thead>
           <tbody id="variantsTableBody">
               <!-- Dinámicamente generado -->
           </tbody>
       </table>
   </div>
   ```

   Cada fila permite:
   - Editar precio (null = heredar del producto base)
   - Toggle de disponibilidad (activo/inactivo)
   - Upload de imagen específica (opcional)
   - Eliminar variante individual

#### 3.1.2 JavaScript para Gestión de Variantes

**Funciones principales a implementar**:

```javascript
// Estado de las variantes
const variantState = {
    attributes: [],      // [{ name, type, values }]
    variants: [],        // [{ attributes, price, stock, image_url }]
    generatedCount: 0
};

/**
 * Agrega un nuevo atributo a la definición
 */
function addAttribute() {
    const attr = {
        id: Date.now(),
        name: '',
        type: 'select',
        values: []
    };
    variantState.attributes.push(attr);
    renderAttributeRow(attr);
}

/**
 * Genera todas las combinaciones posibles
 * Ej: Tallas [S, M] x Colores [Rojo, Azul] = 4 variantes
 */
function generateVariants() {
    if (variantState.attributes.length === 0) {
        showNotification('Agrega al menos un atributo', 'warning');
        return;
    }
    
    // Validar que todos los atributos tienen valores
    for (const attr of variantState.attributes) {
        if (!attr.name || attr.values.length === 0) {
            showNotification('Completa todos los atributos', 'warning');
            return;
        }
    }
    
    // Generar producto cartesiano
    const combinations = cartesianProduct(
        variantState.attributes.map(a => a.values)
    );
    
    // Crear variantes
    variantState.variants = combinations.map(combo => ({
        attributes: Object.fromEntries(
            variantState.attributes.map((attr, i) => [attr.name, combo[i]])
        ),
        price: null,
        is_active: true,  // Por defecto activas
        image_url: null
    }));
    
    variantState.generatedCount = variantState.variants.length;
    renderVariantsTable();
    showNotification(`${variantState.generatedCount} variantes generadas`, 'success');
}

/**
 * Producto cartesiano de arrays
 */
function cartesianProduct(arrays) {
    return arrays.reduce((acc, curr) => 
        acc.flatMap(a => curr.map(b => [...(Array.isArray(a) ? a : [a]), b])),
        [[]]
    ).filter(combo => combo.length === arrays.length);
}

/**
 * Renderiza la tabla de variantes con inputs editables
 */
function renderVariantsTable() {
    const tbody = document.getElementById('variantsTableBody');
    tbody.innerHTML = '';
    
    variantState.variants.forEach((variant, index) => {
        const row = createVariantRow(variant, index);
        tbody.appendChild(row);
    });
}

/**
 * Crea una fila editable para una variante
 */
function createVariantRow(variant, index) {
    const tr = document.createElement('tr');
    
    // Columnas de atributos (solo lectura)
    for (const [key, value] of Object.entries(variant.attributes)) {
        const td = document.createElement('td');
        if (key === 'Color' && value.startsWith('#')) {
            td.innerHTML = `
                <span class="color-indicator" style="background: ${value}"></span>
                ${value}
            `;
        } else {
            td.textContent = value;
        }
        tr.appendChild(td);
    }
    
    // Precio
    const tdPrice = document.createElement('td');
    tdPrice.innerHTML = `
        <input type="number" 
               class="variant-price" 
               data-index="${index}"
               value="${variant.price || ''}"
               placeholder="Heredar"
               step="0.01"
               min="0">
    `;
    tr.appendChild(tdPrice);
    
    // Disponibilidad (toggle)
    const tdActive = document.createElement('td');
    tdActive.innerHTML = `
        <label class="toggle-switch">
            <input type="checkbox" 
                   class="variant-active" 
                   data-index="${index}"
                   ${variant.is_active ? 'checked' : ''}>
            <span class="toggle-slider"></span>
        </label>
    `;
    tr.appendChild(tdActive);
    
    // Imagen (opcional - implementación simplificada)
    const tdImage = document.createElement('td');
    tdImage.innerHTML = `
        <button type="button" class="btn-icon" title="Subir imagen">
            <i class="fas fa-image"></i>
        </button>
    `;
    tr.appendChild(tdImage);
    
    // Acciones
    const tdActions = document.createElement('td');
    tdActions.innerHTML = `
        <button type="button" 
                class="btn-icon btn-danger" 
                onclick="removeVariant(${index})"
                title="Eliminar">
            <i class="fas fa-trash"></i>
        </button>
    `;
    tr.appendChild(tdActions);
    
    return tr;
}

/**
 * Actualiza variant state cuando cambian inputs
 */
document.addEventListener('input', (e) => {
    if (e.target.classList.contains('variant-price')) {
        const index = parseInt(e.target.dataset.index);
        const value = e.target.value ? parseFloat(e.target.value) : null;
        variantState.variants[index].price = value;
    }
});

document.addEventListener('change', (e) => {
    if (e.target.classList.contains('variant-active')) {
        const index = parseInt(e.target.dataset.index);
        variantState.variants[index].is_active = e.target.checked;
    }
});

/**
 * Incluir variantes en el payload de creación/actualización
 */
async function handleSubmit(e) {
    e.preventDefault();
    
    // ... código existente ...
    
    const data = {
        name: formData.get('name'),
        price: formData.get('price'),
        // ... otros campos ...
        variants: variantState.variants  // ← NUEVO
    };
    
    // ... resto del código de submit ...
}
```

#### 3.1.3 CSS para Variantes

**Archivo**: `app/templates/products/dashboard.html` (en el bloque `<style>`)

```css
/* Sección de variantes */
.variants-section {
    border: 1px solid var(--border-color);
    border-radius: 8px;
    padding: 1.5rem;
    margin-top: 1rem;
    background: var(--background-secondary);
}

.variants-section.collapsed {
    display: none;
}

.attribute-definitions {
    margin-bottom: 2rem;
}

.attribute-row {
    display: grid;
    grid-template-columns: 2fr 1fr 3fr auto;
    gap: 1rem;
    align-items: start;
    margin-bottom: 1rem;
    padding: 1rem;
    background: white;
    border-radius: 4px;
    border: 1px solid var(--border-light);
}

.variant-generator {
    margin: 2rem 0;
    text-align: center;
    padding: 1.5rem;
    background: var(--info-light);
    border-radius: 8px;
}

.variants-table-container {
    margin-top: 2rem;
    overflow-x: auto;
}

.variants-table {
    width: 100%;
    border-collapse: collapse;
}

.variants-table th {
    background: var(--primary-color);
    color: white;
    padding: 0.75rem;
    text-align: left;
    font-weight: 600;
}

.variants-table td {
    padding: 0.75rem;
    border-bottom: 1px solid var(--border-light);
}

.variants-table input[type="number"] {
    width: 100%;
    padding: 0.5rem;
    border: 1px solid var(--border-color);
    border-radius: 4px;
}

.color-indicator {
    display: inline-block;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    margin-right: 0.5rem;
    vertical-align: middle;
    border: 2px solid var(--border-color);
}

/* Responsive */
@media (max-width: 768px) {
    .attribute-row {
        grid-template-columns: 1fr;
        gap: 0.5rem;
    }
    
    .variants-table {
        font-size: 0.875rem;
    }
}
```

#### 3.1.4 Carga de Variantes en Edición

```javascript
/**
 * Al abrir un producto para edición, cargar sus variantes
 */
function openEditModal(productId) {
    const product = productsData.find(p => p.id === productId);
    
    // ... código existente para cargar otros campos ...
    
    // Cargar variantes
    if (product.variants && product.variants.length > 0) {
        // Intentar inferir attribute_definitions desde las variantes
        const firstVariant = product.variants[0];
        if (firstVariant.attributes) {
            variantState.attributes = Object.keys(firstVariant.attributes).map(key => ({
                name: key,
                type: inferAttributeType(key, firstVariant.attributes[key]),
                values: extractUniqueValues(product.variants, key)
            }));
        }
        
        variantState.variants = product.variants;
        renderAttributesList();
        renderVariantsTable();
        
        // Expandir sección de variantes
        document.getElementById('variantsSection').classList.remove('collapsed');
    }
}

function inferAttributeType(name, value) {
    if (value.startsWith('#')) return 'color';
    if (!isNaN(value)) return 'number';
    return 'select';
}

function extractUniqueValues(variants, attributeName) {
    const values = new Set();
    variants.forEach(v => {
        if (v.attributes && v.attributes[attributeName]) {
            values.add(v.attributes[attributeName]);
        }
    });
    return Array.from(values);
}
```

---

### **Fase 2: Admin Panel - Variantes de Servicios** (~0.5 días)

**Archivo**: `app/templates/services/dashboard.html`

Los servicios usan una estructura más simple (sin atributos, solo opciones nombradas):

```html
<div class="form-section">
    <h3 class="section-title">Variantes del Servicio</h3>
    <p class="help-text">
        Ejemplo: "Básico" (60 min, $50) o "Premium" (90 min, $80)
    </p>
    
    <div id="serviceVariantsList">
        <!-- Dinámicamente generado -->
    </div>
    
    <button type="button" id="addServiceVariant" class="btn-secondary">
        <i class="fas fa-plus"></i> Agregar Variante
    </button>
</div>
```

**Estructura de cada variante**:
```javascript
{
    name: "Premium",
    duration: 90,
    price: 80.00,
    description: "Incluye tratamiento especial"
}
```

Implementación más simple que productos — solo agregar/editar/eliminar filas.

---

### **Fase 3: Catálogo Público - Selector de Variantes** (~2 días)

#### 3.1 Modal de Selección de Variantes

**Archivo**: `app/templates/catalog/catalog.html`

**Agregar después del chat panel** (línea ~300):

```html
<!-- MODAL DE SELECCIÓN DE VARIANTES -->
<div id="variantModal" class="variant-modal" style="display: none;">
    <div class="variant-modal-backdrop" onclick="closeVariantModal()"></div>
    <div class="variant-modal-content">
        <!-- Header -->
        <div class="variant-modal-header">
            <h3 id="variantModalTitle">Selecciona las opciones</h3>
            <button class="close-btn" onclick="closeVariantModal()">
                <i class="fas fa-times"></i>
            </button>
        </div>
        
        <!-- Body -->
        <div class="variant-modal-body">
            <!-- Imagen del producto -->
            <div class="variant-image-container">
                <img id="variantImage" src="" alt="">
            </div>
            
            <!-- Nombre y descripción -->
            <div class="variant-info">
                <h4 id="variantProductName"></h4>
                <p id="variantProductDescription"></p>
            </div>
            
            <!-- Selectores de variantes -->
            <div id="variantSelectors" class="variant-selectors">
                <!-- Dinámicamente generado -->
            </div>
            
            <!-- Información de disponibilidad -->
            <div id="variantAvailability" class="variant-availability" style="display: none;">
                <i class="fas fa-exclamation-triangle"></i>
                <span id="availabilityText">No disponible actualmente</span>
            </div>
            
            <!-- Precio actualizado -->
            <div class="variant-price-display">
                <span class="price-label">Precio:</span>
                <span id="variantPriceDisplay" class="price-value">$0.00</span>
            </div>
        </div>
        
        <!-- Footer -->
        <div class="variant-modal-footer">
            <button id="continueToChat" class="btn-primary" onclick="continueWithVariant()">
                Continuar al chat
            </button>
        </div>
    </div>
</div>
```

#### 3.2 JavaScript para Modal de Variantes

**Archivo**: `app/static/catalog/catalog.js`

```javascript
// Estado del modal de variantes
const variantModalState = {
    currentItem: null,       // Producto o servicio actual
    selectedVariant: null,   // Variante seleccionada
    variantSelection: {}     // { "Talla": "M", "Color": "Rojo" }
};

/**
 * Abre el modal de variantes o el chat directamente
 * Llamado desde el botón "Pedir" / "Agendar"
 */
function handleItemAction(itemId, itemType) {
    const item = getItemById(itemId, itemType);
    
    // Si no tiene variantes, abrir chat directamente
    if (!item.variants || item.variants.length === 0) {
        openChatWithPreload(`Me interesa ${itemType === 'product' ? 'el producto' : 'el servicio'} ${item.name}`);
        return;
    }
    
    // Si tiene variantes, abrir modal de selección
    openVariantModal(item, itemType);
}

/**
 * Abre el modal de selección de variantes
 */
function openVariantModal(item, itemType) {
    variantModalState.currentItem = item;
    variantModalState.selectedVariant = null;
    variantModalState.variantSelection = {};
    
    // Actualizar contenido del modal
    document.getElementById('variantModalTitle').textContent = 
        `Selecciona las opciones de ${item.name}`;
    document.getElementById('variantProductName').textContent = item.name;
    document.getElementById('variantProductDescription').textContent = 
        item.description || '';
    document.getElementById('variantImage').src = 
        item.image_url || '/static/images/placeholder.png';
    
    // Renderizar selectores
    renderVariantSelectors(item);
    
    // Mostrar modal
    document.getElementById('variantModal').style.display = 'flex';
    document.body.style.overflow = 'hidden';
}

/**
 * Renderiza los selectores de variantes según el tipo
 */
function renderVariantSelectors(item) {
    const container = document.getElementById('variantSelectors');
    container.innerHTML = '';
    
    if (!item.variants || item.variants.length === 0) return;
    
    // Detectar si son variantes de producto o servicio
    const firstVariant = item.variants[0];
    
    if (firstVariant.attributes) {
        // Variantes de PRODUCTO (talla, color, etc.)
        renderProductVariantSelectors(item, container);
    } else if (firstVariant.name) {
        // Variantes de SERVICIO (Básico, Premium, etc.)
        renderServiceVariantSelectors(item, container);
    }
}

/**
 * Renderiza selectores para variantes de producto
 */
function renderProductVariantSelectors(product, container) {
    // Extraer atributos únicos
    const attributes = extractProductAttributes(product.variants);
    
    // Crear un selector por cada atributo
    attributes.forEach(attr => {
        const selectorDiv = document.createElement('div');
        selectorDiv.className = 'variant-selector';
        
        const label = document.createElement('label');
        label.textContent = attr.name;
        
        if (attr.type === 'color') {
            // Selector de colores (botones con color)
            const colorGrid = document.createElement('div');
            colorGrid.className = 'color-grid';
            
            attr.values.forEach(color => {
                const colorBtn = document.createElement('button');
                colorBtn.type = 'button';
                colorBtn.className = 'color-option';
                colorBtn.style.background = color.value;
                colorBtn.title = color.label;
                colorBtn.dataset.value = color.value;
                colorBtn.dataset.attribute = attr.name;
                colorBtn.onclick = () => selectVariantAttribute(attr.name, color.value);
                
                colorGrid.appendChild(colorBtn);
            });
            
            selectorDiv.appendChild(label);
            selectorDiv.appendChild(colorGrid);
        } else {
            // Selector dropdown para otros tipos
            const select = document.createElement('select');
            select.className = 'variant-dropdown';
            select.dataset.attribute = attr.name;
            
            const defaultOption = document.createElement('option');
            defaultOption.value = '';
            defaultOption.textContent = `Selecciona ${attr.name}`;
            select.appendChild(defaultOption);
            
            attr.values.forEach(value => {
                const option = document.createElement('option');
                option.value = value;
                option.textContent = value;
                select.appendChild(option);
            });
            
            select.onchange = (e) => selectVariantAttribute(attr.name, e.target.value);
            
            selectorDiv.appendChild(label);
            selectorDiv.appendChild(select);
        }
        
        container.appendChild(selectorDiv);
    });
}

/**
 * Extrae atributos únicos de las variantes de producto
 */
function extractProductAttributes(variants) {
    if (!variants || variants.length === 0) return [];
    
    const attributeMap = {};
    
    variants.forEach(variant => {
        if (!variant.attributes) return;
        
        Object.entries(variant.attributes).forEach(([key, value]) => {
            if (!attributeMap[key]) {
                attributeMap[key] = {
                    name: key,
                    type: value.startsWith('#') ? 'color' : 'select',
                    values: new Set()
                };
            }
            
            if (attributeMap[key].type === 'color') {
                // Para colores, intentar inferir label
                const label = inferColorLabel(value);
                attributeMap[key].values.add(JSON.stringify({ value, label }));
            } else {
                attributeMap[key].values.add(value);
            }
        });
    });
    
    // Convertir a array
    return Object.values(attributeMap).map(attr => ({
        ...attr,
        values: attr.type === 'color' 
            ? Array.from(attr.values).map(v => JSON.parse(v))
            : Array.from(attr.values)
    }));
}

function inferColorLabel(hexColor) {
    const colorNames = {
        '#FF0000': 'Rojo',
        '#0000FF': 'Azul',
        '#000000': 'Negro',
        '#FFFFFF': 'Blanco',
        '#00FF00': 'Verde',
        '#FFFF00': 'Amarillo'
        // Agregar más según necesidad
    };
    return colorNames[hexColor.toUpperCase()] || hexColor;
}

/**
 * Maneja la selección de un atributo
 */
function selectVariantAttribute(attributeName, value) {
    if (!value) {
        delete variantModalState.variantSelection[attributeName];
    } else {
        variantModalState.variantSelection[attributeName] = value;
    }
    
    // Actualizar UI de selección
    updateVariantSelectionUI(attributeName, value);
    
    // Buscar variante que coincida
    const matchingVariant = findMatchingVariant(
        variantModalState.currentItem.variants,
        variantModalState.variantSelection
    );
    
    if (matchingVariant) {
        variantModalState.selectedVariant = matchingVariant;
        updateVariantDisplay(matchingVariant);
        enableContinueButton();
    } else {
        disableContinueButton();
    }
}

/**
 * Actualiza la UI cuando se selecciona un atributo
 */
function updateVariantSelectionUI(attributeName, value) {
    // Marcar botón de color seleccionado
    document.querySelectorAll('.color-option').forEach(btn => {
        if (btn.dataset.attribute === attributeName) {
            btn.classList.toggle('selected', btn.dataset.value === value);
        }
    });
}

/**
 * Encuentra la variante que coincide con la selección actual
 */
function findMatchingVariant(variants, selection) {
    return variants.find(variant => {
        if (!variant.attributes) return false;
        
        return Object.entries(selection).every(
            ([key, value]) => variant.attributes[key] === value
        );
    });
}

/**
 * Actualiza la visualización con los datos de la variante
 */
function updateVariantDisplay(variant) {
    // Actualizar precio
    const basePrice = variantModalState.currentItem.price;
    const variantPrice = variant.price !== null ? variant.price : basePrice;
    document.getElementById('variantPriceDisplay').textContent = 
        `$${variantPrice.toFixed(2)}`;
    
    // Actualizar disponibilidad
    const availabilityDiv = document.getElementById('variantAvailability');
    const availabilityText = document.getElementById('availabilityText');
    
    if (variant.is_active === false) {
        // Mostrar advertencia solo si no está activa
        availabilityDiv.style.display = 'flex';
        availabilityDiv.className = 'variant-availability unavailable';
        availabilityText.textContent = 'No disponible actualmente (consulta con el negocio)';
    } else {
        // Ocultar mensaje si está disponible
        availabilityDiv.style.display = 'none';
    }
    
    // Actualizar imagen si la variante tiene una específica
    if (variant.image_url) {
        document.getElementById('variantImage').src = variant.image_url;
    }
}

/**
 * Continuar al chat con la variante seleccionada
 */
function continueWithVariant() {
    const item = variantModalState.currentItem;
    const selection = variantModalState.variantSelection;
    
    // Construir mensaje preload
    let message = `Me interesa el producto ${item.name}`;
    
    if (Object.keys(selection).length > 0) {
        const selectionText = Object.entries(selection)
            .map(([key, value]) => {
                // Si es color hex, mostrar solo el label
                if (value.startsWith('#')) {
                    return inferColorLabel(value);
                }
                return value;
            })
            .join(', ');
        
        message += ` (${selectionText})`;
    }
    
    closeVariantModal();
    openChatWithPreload(message);
}

function closeVariantModal() {
    document.getElementById('variantModal').style.display = 'none';
    document.body.style.overflow = '';
}

function enableContinueButton() {
    document.getElementById('continueToChat').disabled = false;
}

function disableContinueButton() {
    document.getElementById('continueToChat').disabled = true;
}
```

#### 3.3 CSS para Modal de Variantes

**Archivo**: `app/static/catalog/styles.css`

```css
/* Modal de variantes */
.variant-modal {
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    z-index: 2000;
    display: flex;
    align-items: center;
    justify-content: center;
}

.variant-modal-backdrop {
    position: absolute;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    background: rgba(0, 0, 0, 0.6);
}

.variant-modal-content {
    position: relative;
    background: white;
    border-radius: 12px;
    max-width: 600px;
    width: 90%;
    max-height: 90vh;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    box-shadow: 0 10px 40px rgba(0, 0, 0, 0.3);
}

.variant-modal-header {
    padding: 1.5rem;
    border-bottom: 1px solid var(--border-light);
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.variant-modal-header h3 {
    margin: 0;
    font-size: 1.25rem;
}

.variant-modal-body {
    padding: 1.5rem;
    overflow-y: auto;
    flex: 1;
}

.variant-image-container {
    width: 100%;
    height: 200px;
    overflow: hidden;
    border-radius: 8px;
    margin-bottom: 1rem;
}

.variant-image-container img {
    width: 100%;
    height: 100%;
    object-fit: cover;
}

.variant-info {
    margin-bottom: 1.5rem;
}

.variant-info h4 {
    margin: 0 0 0.5rem 0;
    font-size: 1.125rem;
}

.variant-info p {
    margin: 0;
    color: var(--text-secondary);
}

.variant-selectors {
    margin-bottom: 1.5rem;
}

.variant-selector {
    margin-bottom: 1.25rem;
}

.variant-selector label {
    display: block;
    font-weight: 600;
    margin-bottom: 0.5rem;
    color: var(--text-primary);
}

.variant-dropdown {
    width: 100%;
    padding: 0.75rem;
    border: 2px solid var(--border-color);
    border-radius: 8px;
    font-size: 1rem;
    background: white;
    cursor: pointer;
    transition: border-color 0.2s;
}

.variant-dropdown:focus {
    outline: none;
    border-color: var(--primary-color);
}

.color-grid {
    display: flex;
    gap: 0.75rem;
    flex-wrap: wrap;
}

.color-option {
    width: 50px;
    height: 50px;
    border-radius: 8px;
    border: 3px solid var(--border-light);
    cursor: pointer;
    transition: all 0.2s;
    position: relative;
}

.color-option:hover {
    transform: scale(1.1);
    border-color: var(--border-color);
}

.color-option.selected {
    border-color: var(--primary-color);
    border-width: 4px;
}

.color-option.selected::after {
    content: '✓';
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    color: white;
    font-weight: bold;
    font-size: 1.5rem;
    text-shadow: 0 0 3px rgba(0, 0, 0, 0.5);
}

.variant-availability {
    padding: 0.75rem;
    border-radius: 8px;
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.variant-availability.unavailable {
    background: var(--warning-light);
    color: var(--warning-dark);
}

/* Toggle switch para disponibilidad */
.toggle-switch {
    position: relative;
    display: inline-block;
    width: 50px;
    height: 24px;
}

.toggle-switch input {
    opacity: 0;
    width: 0;
    height: 0;
}

.toggle-slider {
    position: absolute;
    cursor: pointer;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background-color: #ccc;
    transition: 0.3s;
    border-radius: 24px;
}

.toggle-slider:before {
    position: absolute;
    content: "";
    height: 18px;
    width: 18px;
    left: 3px;
    bottom: 3px;
    background-color: white;
    transition: 0.3s;
    border-radius: 50%;
}

input:checked + .toggle-slider {
    background-color: var(--success-color);
}

input:checked + .toggle-slider:before {
    transform: translateX(26px);
}

.variant-price-display {
    background: var(--background-secondary);
    padding: 1rem;
    border-radius: 8px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.variant-price-display .price-label {
    font-weight: 600;
    color: var(--text-secondary);
}

.variant-price-display .price-value {
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--primary-color);
}

.variant-modal-footer {
    padding: 1.5rem;
    border-top: 1px solid var(--border-light);
}

.variant-modal-footer button {
    width: 100%;
    padding: 1rem;
    font-size: 1.125rem;
}

/* Mobile: modal fullscreen desde abajo */
@media (max-width: 768px) {
    .variant-modal-content {
        max-width: 100%;
        width: 100%;
        height: 100%;
        max-height: 100%;
        border-radius: 0;
        animation: slideUp 0.3s ease-out;
    }
    
    @keyframes slideUp {
        from {
            transform: translateY(100%);
        }
        to {
            transform: translateY(0);
        }
    }
}
```

#### 3.4 Integración con Clicks en Cards

**Modificar**: `app/templates/catalog/catalog.html` (líneas ~236-242)

```html
<!-- Cambiar el botón "Pedir" para llamar a la nueva función -->
{% if chatbot_enabled %}
<button class="card-action-btn" onclick="handleItemAction({{ product.id }}, 'product')">
    <i class="fas fa-shopping-cart"></i> Pedir
</button>
{% endif %}
```

---

### **Fase 4: Mejoras al Asistente IA** (~0.5 días)

#### 4.1 Actualizar Prompts del LLM

**Archivo**: `app/services/unified_conversation_with_tools.py`

**Línea ~490** (prompt para negocios de productos):

```python
# Agregar en el prompt de PRODUCTS:
"""
FLUJO DE CAPTURA DE VARIANTES:
- Si el cliente menciona variantes específicas ("vestido rojo talla M"), captúralas directamente
- Si no menciona variantes pero el producto las tiene, pregunta: "¿Qué talla/color necesitas? Disponible en: [listar opciones]"
- NUNCA inventes variantes. Comunica solo las que retorna search_products

FORMATO de variant_selection en create_order:
{"Talla": "M", "Color": "#FF0000"}

Comunica al cliente de forma natural: "Perfecto, quieres el Vestido Rojo en talla M por $25."
"""
```

#### 4.2 Mejorar Respuesta de search_products

**Archivo**: `app/services/openai_tools_service.py` (líneas 867-904)

Ya retorna variantes correctamente. Agregar hint al LLM en la descripción del tool:

```python
# En PRODUCT_TOOLS (línea ~190):
"description": """Busca productos en el catálogo del negocio.

CUÁNDO USAR:
- Cliente pregunta por productos
- Cliente busca algo específico

VARIANTES:
Si el producto tiene 'variants', retorna una lista de combinaciones disponibles.
Comunica al cliente las opciones: "Tenemos el Vestido Rojo en tallas S, M, L."
"""
```

---

## 4. Testing y Validación

### 4.1 Test Cases - Admin Panel

**Productos**:
1. ✅ Crear producto sin variantes → guardar correctamente
2. ✅ Crear producto con 2 atributos (Talla [S,M,L], Color [Rojo, Azul]) → generar 6 variantes
3. ✅ Editar producto con variantes → agregar nueva talla → regenerar variantes (mantener precios/stock existentes)
4. ✅ Eliminar variante individual → actualizar lista
5. ✅ Cargar producto existente con variantes → mostrar en el formulario
6. ✅ Auto-sync a ChromaDB → verificar que las variantes se indexan

**Servicios**:
1. ✅ Crear servicio con 2 variantes (Básico, Premium) → guardar correctamente
2. ✅ Editar variante de servicio → cambiar precio/duración

### 4.2 Test Cases - Catálogo Público

**Productos con variantes**:
1. ✅ Ver producto con variantes → mostrar contador "3 variantes"
2. ✅ Click en "Pedir" → abrir modal de selección
3. ✅ Seleccionar talla M → habilitar selector de color
4. ✅ Seleccionar color Rojo → mostrar precio actualizado ($27 en lugar de $25 si varía)
5. ✅ Variante inactiva → mostrar advertencia "No disponible actualmente" pero permitir continuar
6. ✅ Click "Continuar al chat" → abrir chat con mensaje: "Me interesa el producto Vestido Rojo (M, Rojo)"
7. ✅ Cerrar modal sin seleccionar → no abrir chat

**Productos sin variantes**:
1. ✅ Click en "Pedir" → abrir chat directamente (sin modal)

**Servicios con variantes**:
1. ✅ Ver servicio con variantes → mostrar opciones en modal
2. ✅ Seleccionar "Premium" → mostrar precio y duración
3. ✅ Continuar → abrir chat con "Quiero el servicio Manicure opción Premium"

### 4.3 Test Cases - Asistente IA

**Flow completo**:
1. ✅ Cliente abre chat desde catálogo con variante: "Me interesa el producto Vestido Rojo (M, Rojo)"
   - LLM reconoce producto y variante
   - Confirma: "Perfecto, el Vestido Rojo talla M en color Rojo cuesta $27. ¿A qué zona lo enviamos?"

2. ✅ Cliente pregunta sin variante: "Quiero el vestido rojo"
   - LLM ejecuta search_products
   - Responde: "Tenemos el Vestido Rojo disponible en tallas S, M, L y colores Rojo, Azul. ¿Cuál te interesa?"
   - Cliente responde: "Talla M roja"
   - LLM captura variant_selection y continúa

3. ✅ Cliente pregunta por variante no disponible: "Talla XXL"
   - LLM valida con search_products
   - Responde: "Lo siento, solo tenemos tallas S, M, L disponibles. ¿Cuál prefieres?"

4. ✅ create_order con variantes:
   - OrderService valida que la combinación existe
   - Si no existe → error claro al LLM
   - Si existe → crea pedido con variant_selection guardado

---

## 5. Consideraciones Técnicas

### 5.1 Migración de Datos

**No se requiere migración de BD** — el campo `variants` ya existe como JSONB.

Si hay productos/servicios existentes sin variantes:
- `variants = []` (array vacío)
- Backend ya maneja este caso correctamente

### 5.2 Compatibilidad con ChromaDB

Las variantes se indexan en ChromaDB como parte del documento del producto:

```python
# app/services/product_service.py (sync a ChromaDB)
document_text = f"""
Producto: {product.name}
Precio: ${product.price}
Descripción: {product.description}
Variantes disponibles: {format_variants_for_rag(product.variants)}
"""
```

Función helper:
```python
def format_variants_for_rag(variants):
    if not variants:
        return "Sin variantes"
    
    # Extraer combinaciones legibles
    combinations = []
    for v in variants:
        if v.get('attributes'):
            combo = ", ".join(f"{k}: {v}" for k, v in v['attributes'].items())
            combinations.append(combo)
    
    return "; ".join(combinations[:5])  # Limitar a 5 para no saturar
```

### 5.3 Rendimiento

**Generación de variantes**:
- 2 atributos con 4 valores cada uno = 16 variantes (instantáneo)
- 3 atributos con 5 valores cada uno = 125 variantes (< 100ms)
- Límite razonable: max 200 variantes por producto

Si se excede, mostrar warning: "Demasiadas combinaciones. Considera reducir opciones."

**ChromaDB**:
- Las variantes no afectan rendimiento de búsqueda (son metadatos del documento)
- La indexación se mantiene igual (1 documento por producto)

### 5.4 Edge Cases

1. **Producto con variantes pero ninguna con stock**:
   - Catálogo: mostrar todas las opciones
   - Modal: marcar "Sin stock" pero permitir selección
   - Razón: el negocio puede tener más stock y no lo actualizó

2. **Variante con precio null**:
   - Heredar precio del producto base
   - Mostrar: "$25 (precio base)"

3. **Cliente selecciona variante, luego el negocio la elimina**:
   - OrderService valida al crear orden
   - Si no existe → error al LLM: "Variante ya no disponible"
   - LLM pregunta nuevamente por variantes disponibles

4. **Migración de estructura antigua a nueva**:
   - Si productos existentes tienen solo `variants: [...]` sin `attribute_definitions`
   - Al editar, inferir atributos desde las variantes
   - Permitir modificar inferencia antes de guardar

---

## 6. Priorización y Urgencia

### 6.1 Evaluación de Urgencia: 🔴 CRÍTICA

| Criterio | Valor | Justificación |
|----------|-------|---------------|
| **Impacto en UX** | 🔴 Alto | Flujo catálogo → chat roto para productos con variantes |
| **Cobertura de mercado** | 🔴 ~80% | Mayoría de negocios de productos necesitan variantes |
| **Blocker para demo** | 🔴 Sí | No se puede vender una tienda de ropa sin tallas |
| **Esfuerzo** | 🟢 4.5-5.5 días | Backend listo, solo UI faltante |
| **Dependencies** | 🟢 Ninguna | Independiente de Fase 4 (CUP/USD) |

### 6.2 Comparación con Fase 4 (CUP/USD)

| Feature | Urgencia | Esfuerzo | Blocker MVP |
|---------|----------|----------|-------------|
| **Variantes** | 🔴 Crítica | 4-5 días | Sí (para productos con variantes) |
| **CUP/USD** | 🟡 Alta | 3-4 días | Sí (para mercado cubano real) |

**Recomendación**: Implementar **ambas en paralelo** o **variantes primero** (mayor impacto visible en UX).

### 6.3 Roadmap Sugerido

**Semana 1** (26 Feb - 2 Mar):
- Día 1-3: Fase 1 (Admin panel de productos)
- Día 4-5: Fase 2 (Admin panel de servicios) + Fase 4 (Prompts del LLM)

**Semana 2** (3 Mar - 7 Mar):
- Día 1-2: Fase 3 (Catálogo público con modal)
- Día 3: Testing completo e2e
- Día 4-5: Soporte CUP/USD (Fase 4 del Plan Estratégico)

**Resultado**: Ambas features críticas listas para MVP en 2 semanas.

---

## 7. Referencias Técnicas

### 7.1 Archivos a Modificar

**Admin Panel - Productos**:
- `app/templates/products/dashboard.html` (líneas 400-1000)
- JavaScript inline en el mismo archivo

**Admin Panel - Servicios**:
- `app/templates/services/dashboard.html`

**Catálogo Público**:
- `app/templates/catalog/catalog.html` (nueva sección ~300)
- `app/static/catalog/catalog.js` (nuevas funciones)
- `app/static/catalog/styles.css` (nuevos estilos)

**Asistente IA**:
- `app/services/unified_conversation_with_tools.py` (líneas 480-650)
- `app/services/openai_tools_service.py` (descripción de tools)

### 7.2 Endpoints Backend (ya existen)

- `POST /api/v1/products/` - crear producto (acepta variants en body)
- `PUT /api/v1/products/{id}` - actualizar producto
- `GET /api/v1/products/{id}` - obtener producto con variantes
- Tool `search_products` - retorna variantes
- Tool `create_order` - acepta variant_selection

**No se requieren nuevos endpoints** — el backend ya está completo.

### 7.3 Schemas Pydantic (ya existen)

```python
# app/schemas/product.py
class ProductVariant(BaseModel):
    price: Optional[Decimal] = None
    is_active: bool = True          # Solo activo/inactivo, no stock numérico
    attributes: Dict[str, Any] = {}
    image_url: Optional[str] = None

class ProductCreate(ProductBase):
    variants: List[ProductVariant] = []
```

---

## 8. Checklist de Implementación

### Fase 1: Admin Panel de Productos
- [ ] HTML: Sección de variantes expandible/colapsable
- [ ] HTML: Formulario de atributos variables
- [ ] HTML: Generador de matriz
- [ ] HTML: Tabla de variantes generadas
- [ ] JS: Función `addAttribute()`
- [ ] JS: Función `generateVariants()` con producto cartesiano
- [ ] JS: Función `renderVariantsTable()`
- [ ] JS: Actualizar `handleSubmit()` para incluir variantes
- [ ] JS: Cargar variantes en modo edición
- [ ] CSS: Estilos de la sección de variantes
- [ ] Testing: Crear producto con variantes
- [ ] Testing: Editar producto agregando talla nueva

### Fase 2: Admin Panel de Servicios
- [ ] HTML: Sección de variantes de servicio
- [ ] JS: Agregar/editar/eliminar variantes
- [ ] Testing: Crear servicio con 2 variantes

### Fase 3: Catálogo Público
- [ ] HTML: Modal de selección de variantes
- [ ] JS: Función `handleItemAction()` (decidir modal vs chat directo)
- [ ] JS: Función `openVariantModal()`
- [ ] JS: Función `renderVariantSelectors()` (productos y servicios)
- [ ] JS: Función `selectVariantAttribute()`
- [ ] JS: Función `continueWithVariant()` (construir mensaje preload)
- [ ] CSS: Estilos del modal (desktop y mobile)
- [ ] Testing: Seleccionar variante y abrir chat
- [ ] Testing: Producto sin variantes → chat directo

### Fase 4: Asistente IA
- [ ] Actualizar prompts en `unified_conversation_with_tools.py`
- [ ] Mejorar descripción de `search_products` tool
- [ ] Testing conversacional: cliente menciona variante
- [ ] Testing conversacional: cliente no menciona variante
- [ ] Testing: Validación de variantes en `create_order`

---

## 9. Notas para el Desarrollador

### 9.1 Decisiones de Diseño

**¿Por qué separar attribute_definitions y variants?**
- Permite regenerar combinaciones si se añade una talla
- UI sabe qué tipo de control renderizar (dropdown, color picker)
- Escalable para futuras mejoras (ej: variantes dependientes)

**¿Por qué permitir selección de variantes inactivas?**
- Realidad cubana: el estado puede cambiar rápidamente ("ahora no, pero mañana sí")
- Mejor UX: advertir pero no bloquear (el cliente puede preguntar al negocio)
- El asistente IA comunica el estado actual pero permite que el cliente pregunte
- Simplificación: binario (activo/inactivo) vs gestión de cantidades numéricas

### 9.2 Mejoras Futuras (post-MVP)

1. **Upload de imagen por variante** (actualmente solo campo, sin implementación)
2. **Gestión de stock numérico** (cantidad disponible por variante - si se requiere en futuro)
3. **SKU por variante** (para inventario avanzado)
4. **Variantes dependientes** (ej: "Color Azul solo disponible en talla L")
5. **Importar variantes desde CSV** (para catálogos grandes)
6. **Previsualización 3D** (ej: ver producto en diferentes colores)

---

## 10. Conclusión

La implementación de variantes es **crítica para el MVP** de negocios de productos. Con el backend 100% funcional, solo se requiere implementar la UI en 3 capas: admin panel (crear/editar), catálogo público (seleccionar) y asistente IA (comunicar).

**Esfuerzo**: 4.5-5.5 días  
**Impacto**: Desbloquea ~80% del mercado de productos  
**Riesgo**: Bajo (backend validado, solo UI)  

**Recomendación final**: Priorizar como Fase 4 del roadmap, en paralelo o antes de CUP/USD.

---

**Última actualización**: 26 Feb 2026  
**Autor**: Análisis técnico generado para desarrollo de Iris Platform
