# Guía de Usuario: Creación de Productos

Esta guía te ayudará a entender cómo crear y gestionar productos en la plataforma Telegram SaaS usando el bot de tu negocio.

## Índice
1. [Conceptos Básicos](#conceptos-básicos)
2. [Comando para Agregar Productos](#comando-para-agregar-productos)
3. [Estructura de un Producto](#estructura-de-un-producto)
4. [Ejemplos por Tipo de Negocio](#ejemplos-por-tipo-de-negocio)
5. [Campos Opcionales y Avanzados](#campos-opcionales-y-avanzados)
6. [Buenas Prácticas](#buenas-prácticas)
7. [Resolución de Problemas](#resolución-de-problemas)

## Conceptos Básicos

### ¿Qué es un Producto?
Un producto en el sistema puede ser:
- **Producto físico**: Ropa, electrónicos, comida
- **Servicio**: Consultoría, reparaciones, clases
- **Producto digital**: Software, cursos online, contenido

### Permisos Necesarios
Para gestionar productos necesitas tener rol de:
- **Administrador** (`admin`)
- **Gerente** (`manager`)
- **Usuario con permisos específicos** (`manage_products`)

## Comando para Agregar Productos

### Formato Básico
```
/add_product
Nombre: [Nombre del producto]
Precio: [Precio en números]
Descripción: [Descripción detallada]
SKU: [Código único del producto]
Tags: [etiqueta1,etiqueta2,etiqueta3]
Keywords: [palabra1,palabra2,palabra3]
```

### Ejemplo Mínimo
```
/add_product
Nombre: Camiseta Básica
Precio: 25.99
```

### Ejemplo Completo
```
/add_product
Nombre: Camiseta de Algodón Premium
Precio: 35.50
Descripción: Camiseta de algodón 100% orgánico, ideal para uso diario
SKU: CAM-ALG-001
Tags: ropa,casual,algodón,premium
Keywords: camiseta,remera,playera,algodón,básica
```

## Estructura de un Producto

### Campos Obligatorios
| Campo | Descripción | Ejemplo |
|-------|-------------|---------|
| **Nombre** | Nombre descriptivo del producto | `Camiseta Básica` |
| **Precio** | Precio en formato decimal | `25.99` |

### Campos Opcionales
| Campo | Descripción | Ejemplo |
|-------|-------------|---------|
| **Descripción** | Descripción detallada | `Camiseta de algodón 100% para uso diario` |
| **SKU** | Código único de producto | `CAM-001` |
| **Tags** | Etiquetas para categorización | `ropa,casual,algodón` |
| **Keywords** | Palabras clave para búsqueda | `camiseta,remera,playera` |

### Sistema de Estados
Los productos pueden tener estos estados:
- **ACTIVE**: Producto disponible para venta
- **INACTIVE**: Producto no disponible temporalmente  
- **OUT_OF_STOCK**: Producto sin stock

## Ejemplos por Tipo de Negocio

### 🛍️ Tienda de Ropa (Retail)

#### Producto Simple
```
/add_product
Nombre: Camiseta Básica
Precio: 25.99
Descripción: Camiseta de algodón 100% para uso diario
SKU: CAM-BAS-001
Tags: ropa,casual,algodón,unisex
Keywords: camiseta,remera,playera,básica,algodón
```

#### Producto con Variantes (Avanzado)
```
/add_product
Nombre: Camiseta Premium
Precio: 35.99
Descripción: Camiseta premium disponible en múltiples tallas y colores
SKU: CAM-PREM-001
Tags: ropa,premium,algodón,variantes
Keywords: camiseta,premium,colores,tallas
```

**Atributos que se pueden manejar:**
- Tallas: XS, S, M, L, XL, XXL
- Colores: Azul, Rojo, Verde, Negro, Blanco
- Material: Algodón 100%, Poliéster, Mezcla
- Género: Hombre, Mujer, Unisex

### 🍕 Restaurante

#### Pizza
```
/add_product
Nombre: Pizza Margherita
Precio: 18.50
Descripción: Pizza clásica con tomate, mozzarella y albahaca fresca
SKU: PIZ-MAR-001
Tags: pizza,vegetariana,italiana,clásica
Keywords: margherita,margarita,pizza,queso,tomate,albahaca
```

#### Bebida
```
/add_product
Nombre: Coca Cola 500ml
Precio: 3.50
Descripción: Bebida gaseosa refrescante
SKU: BEB-COC-500
Tags: bebida,gaseosa,refrescante
Keywords: coca,cola,gaseosa,refresco,bebida
```

**Atributos comunes en restaurantes:**
- Tamaños: Pequeña, Mediana, Grande, Familiar
- Ingredientes: Lista de ingredientes
- Alérgenos: Gluten, Lactosa, Frutos secos
- Tiempo de preparación: 10-15 minutos
- Calorías: Información nutricional
- Opciones: Vegetariana, Vegana, Sin gluten

### 💼 Servicios Profesionales

#### Consultoría
```
/add_product
Nombre: Consultoría Empresarial
Precio: 150.00
Descripción: Asesoramiento estratégico para empresas de 1-2 horas
SKU: CONS-EMP-001
Tags: servicio,consultoría,estrategia,empresas
Keywords: asesoría,consulta,estrategia,empresa,negocio
```

#### Servicio Técnico
```
/add_product
Nombre: Reparación de PC
Precio: 75.00
Descripción: Diagnóstico y reparación de computadoras de escritorio
SKU: REP-PC-001
Tags: servicio,reparación,tecnología,PC
Keywords: reparación,computadora,PC,técnico,diagnóstico
```

**Atributos comunes en servicios:**
- Duración: 1 hora, 2 horas, Medio día, Día completo
- Modalidad: Presencial, Virtual, Híbrida
- Incluye: Lista de lo que incluye el servicio
- Experiencia requerida: Nivel de experiencia
- Disponibilidad: Horarios disponibles

### 🛒 E-commerce

#### Producto Digital
```
/add_product
Nombre: Curso de Marketing Digital
Precio: 99.99
Descripción: Curso completo de marketing digital con certificación
SKU: CUR-MAR-001
Tags: curso,digital,marketing,educación,certificación
Keywords: curso,marketing,digital,online,certificación
```

#### Producto Físico con Envío
```
/add_product
Nombre: Auriculares Bluetooth
Precio: 85.00
Descripción: Auriculares inalámbricos con cancelación de ruido
SKU: AUR-BT-001
Tags: electrónicos,audio,bluetooth,inalámbrico
Keywords: auriculares,bluetooth,inalámbrico,audio,música
```

## Campos Opcionales y Avanzados

### Tags (Etiquetas)
Las etiquetas ayudan a categorizar productos:
```
Tags: categoría,subcategoría,característica,tipo
```

**Ejemplos:**
- Ropa: `ropa,hombre,casual,algodón`
- Comida: `comida,pizza,vegetariana,italiana`
- Servicios: `servicio,consultoría,empresas,estrategia`

### Keywords (Palabras Clave)
Las palabras clave mejoran la búsqueda del chatbot:
```
Keywords: sinónimo1,sinónimo2,término_relacionado,variación
```

**Ejemplos:**
- Para "Camiseta": `camiseta,remera,playera,polo,básica`
- Para "Pizza": `pizza,pizzeta,italiana,masa,queso`
- Para "Consultoría": `consultoría,asesoría,consulta,consejo`

### SKU (Código de Producto)
El SKU debe ser único y descriptivo:
```
Formato sugerido: [CATEGORÍA]-[SUBCATEGORÍA]-[NÚMERO]
```

**Ejemplos:**
- `CAM-ALG-001` (Camiseta-Algodón-001)
- `PIZ-MAR-001` (Pizza-Margherita-001)
- `CONS-EMP-001` (Consultoría-Empresarial-001)

## Buenas Prácticas

### ✅ Recomendaciones

1. **Nombres Descriptivos**
   ```
   ✅ Correcto: "Camiseta de Algodón Orgánico - Manga Corta"
   ❌ Evitar: "Camiseta 1"
   ```

2. **Precios Claros**
   ```
   ✅ Correcto: 25.99
   ❌ Evitar: $25.99 (no incluir símbolo)
   ```

3. **Descripciones Útiles**
   ```
   ✅ Correcto: "Camiseta de algodón 100% orgánico, corte regular, ideal para uso diario"
   ❌ Evitar: "Camiseta bonita"
   ```

4. **Tags Relevantes**
   ```
   ✅ Correcto: ropa,casual,algodón,unisex
   ❌ Evitar: producto,cosa,artículo,venta
   ```

5. **Keywords Completas**
   ```
   ✅ Correcto: camiseta,remera,playera,polo,básica
   ❌ Evitar: cam,rem,play
   ```

### 📋 Lista de Verificación

Antes de agregar un producto, verifica:
- [ ] Nombre es descriptivo y claro
- [ ] Precio está en formato correcto (solo números y punto decimal)
- [ ] Descripción explica características importantes
- [ ] SKU es único y descriptivo
- [ ] Tags son relevantes para la categorización
- [ ] Keywords incluyen sinónimos y términos relacionados

## Resolución de Problemas

### Error: "Formato incorrecto"
**Causa:** El comando no sigue la estructura correcta.

**Solución:**
```
/add_product
Nombre: Tu producto
Precio: 25.99
```
- Asegúrate de usar dos puntos (:) después de cada campo
- No uses caracteres especiales en el precio
- Cada campo debe estar en una línea separada

### Error: "SKU duplicado"
**Causa:** Ya existe un producto con ese SKU.

**Solución:**
- Cambia el SKU por uno único
- Usa formato: `CATEGORIA-SUBCATEGORIA-NUMERO`
- Ejemplo: `CAM-ALG-002` si `CAM-ALG-001` ya existe

### Error: "No tienes permisos"
**Causa:** Tu usuario no tiene permisos para gestionar productos.

**Solución:**
- Contacta al administrador del negocio
- Solicita rol de administrador o manager
- Pide que te otorguen el permiso `manage_products`

### El bot no responde a comandos
**Soluciones:**
1. Verifica que el bot esté activo
2. Reinicia la conversación con `/start`
3. Contacta al administrador técnico

### Producto no aparece en búsquedas
**Soluciones:**
1. Verifica que el estado sea `ACTIVE`
2. Agrega más keywords relevantes
3. Incluye sinónimos comunes en keywords
4. Revisa que las tags sean apropiadas

## Comandos Adicionales

### Ver Ayuda de Administración
```
/help_admin
```
Muestra todos los comandos disponibles para administradores.

### Listar Productos (Próximamente)
```
/list_products
```

### Editar Producto (Próximamente)
```
/edit_product [ID]
```

## Soporte

Si necesitas ayuda adicional:
1. Usa `/help_admin` para ver comandos disponibles
2. Contacta al administrador de tu negocio
3. Revisa esta documentación
4. Verifica que tengas los permisos necesarios

---

**¿Tienes preguntas?** Contacta al equipo de soporte o consulta la documentación técnica en [docs/](../docs/).