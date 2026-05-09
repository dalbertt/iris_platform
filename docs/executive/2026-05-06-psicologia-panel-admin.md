# Aplicación de Principios Psicológicos al Panel Admin (Dueño de Negocio)

**Fecha**: 6 mayo 2026  
**Contexto**: Panel de administración interno (`/webapp/`) usado por el dueño del negocio para configurar y operar su asistente IA en la plataforma Iris. Audiencia: dueños y administradores de negocio.  
**Referencia**: Principios del documento `Psicologia_detras_apps_exitosas.md` (Lab406)

---

## Objetivo

El dueño actual abre el panel cuando *tiene algo que hacer* — agregar un producto, revisar citas. El objetivo es que el panel **se convierta en su primera pantalla de decisiones de negocio**: que entre cada mañana porque encuentra valor nuevo cada vez, y que perciba el costo de no entrar.

Esto acelera la adopción de features, mejora la calidad de la configuración del asistente y reduce el churn.

---

## 1. Hook Model — El ciclo no está cerrado

El modelo de 4 etapas está incompleto:

| Etapa | Estado | Detalle |
|---|---|---|
| **Trigger externo** | ⚠️ Parcial | Solo entra cuando tiene una tarea pendiente. No hay disparadores proactivos desde la plataforma |
| **Acción** | ✅ Funciona | Navegar módulos, editar datos, publicar cambios |
| **Recompensa variable** | ❌ Ausente | El dashboard siempre muestra lo mismo — 8 módulos estáticos |
| **Inversión** | ✅ Alta | Fotos, descripciones, horarios, precios. Es costoso abandonar la plataforma |

**Gap crítico: la inversión del dueño no se le devuelve visualmente.**

Cuando el dueño sube una foto de producto y escribe una descripción, esa configuración empieza a ser usada por el asistente — pero el dueño nunca lo ve. No hay cierre de loop.

**Propuesta**: Mostrar en el dashboard el ROI directo de la configuración:
- *"Tu catálogo generó 14 consultas esta semana"*
- *"El asistente mencionó 'kit de pestañas' en 6 conversaciones hoy"*

Requiere: contador de RAG queries por `business_id` (actualmente el pipeline ChromaDB no registra este dato — hay que agregar logging al `RetrievalStrategy`).

**Propuesta de trigger proactivo**: extender las notificaciones push existentes para que también apunten al panel, no solo al teléfono del manager:
- *"Nuevo pedido recibido — revísalo en el panel"*
- *"3 citas pendientes de confirmar"*

---

## 2. Recompensas Variables — El dashboard es un directorio estático

El `index.html` del dashboard es un grid de 8 módulos que nunca cambia. No hay ningún motivo para verlo más de una vez — sirve solo como menú de navegación.

**Propuesta: stat destacada del día en el encabezado del dashboard**

Una sección pequeña arriba del grid de módulos que muestre un dato diferente cada día:
- Lunes: resumen de citas de la semana pasada
- Miércoles: producto más consultado en el chat
- Viernes: nueva reseña o feedback de cliente (si se implementa)
- Siempre: conteo de conversaciones activas hoy

No todos los días habrá datos interesantes — eso es exactamente la recompensa variable. El dueño no sabe qué va a encontrar, y eso genera el hábito de abrir.

**Propuesta: "Última pregunta al asistente"**

Mostrar un preview de la última conversación real en el dashboard: *`"Un cliente preguntó: ¿Tienen disponibilidad esta semana para micropigmentación?"`*. Esto hace al dueño consciente de lo que sus clientes quieren y le da información de negocio gratuita.

---

## 3. Efecto Zeigarnik — El perfil nunca se siente completo

El negocio tiene múltiples dimensiones configurables: logo, colores de marca, descripción, horarios de empleados, zonas de entrega, knowledge documents, servicios, productos. El dueño configura lo básico y para. No sabe qué le falta porque no hay ningún indicador.

**Propuesta: barra de completitud del perfil en el dashboard**

Calculada en el backend al cargar `GET /webapp/`:

```
Completitud del asistente: [██████████░░░░░░] 62%
```

Items evaluados (ponderados por impacto en la calidad del asistente):
- ✅ Tiene logo
- ✅ Tiene al menos 1 servicio activo
- ✅ Tiene al menos 1 empleado con horario
- ❌ No tiene knowledge documents (el asistente no tiene contexto de negocio)
- ❌ No tiene zona de entrega configurada
- ❌ Menos de 3 productos con foto

Cada ítem incompleto es un link directo al módulo correspondiente. Al llegar a 100%, la barra se reemplaza por un indicador de salud: *"Todo configurado. Última actualización: hace 14 días"* — que a su vez activa el siguiente principio.

**Beneficio secundario**: funciona como guía de adopción. El dueño descubre que existe el módulo de Knowledge Documents solo porque la barra le dice que le falta.

---

## 4. Aversión a la Pérdida — El dueño no percibe el costo de no optimizar

Actualmente no hay consecuencia visible de dejar un producto sin foto, un servicio sin descripción, o un knowledge document vacío. El asistente funciona peor, pero el dueño no lo sabe.

**Propuesta: badges de advertencia en módulos del dashboard**

Indicadores visuales discretos (no bloqueantes) en las tarjetas de módulo:

- En **Productos**: `"3 productos sin foto"` → el asistente no puede describirlos visualmente
- En **Servicios**: `"2 servicios sin precio"` → los clientes no pueden solicitarlos
- En **Knowledge**: `"Sin documentos"` → el asistente responde sin contexto del negocio
- En **Empleados**: `"1 empleado sin horario asignado"` → los clientes no pueden reservar con él

El texto de la advertencia debe enmarcar el problema en términos de impacto en el cliente, no en términos técnicos. No *"campo vacío"* sino *"el asistente no puede..."*.

**Propuesta: degradación visible con tiempo**

Si el negocio no actualiza el catálogo en más de 30 días, mostrar una advertencia sutil: *"Tu catálogo tiene 30+ días sin actualizarse. Los clientes pueden estar viendo información desactualizada."*

---

## 5. Prueba Social — El dueño no sabe si está usando bien la plataforma

Sin benchmarks, el dueño no puede saber si tener 2 knowledge documents es suficiente o insuficiente. No tiene referencia externa.

**Propuesta: comparativas anónimas agregadas** (viable cuando haya ≥ 5 negocios activos)

Mensajes de contexto en el panel, no como alertas sino como sugerencias:
- *"Negocios similares tienen en promedio 4 Knowledge Documents. Tú tienes 1."*
- *"El asistente responde con más precisión cuando tiene más de 5 documentos de contexto."*

No expone datos individuales de otros negocios — es un promedio calculado en backend y mostrado como orientación. Requiere una query de agregación simple sobre la tabla `knowledge_documents`.

---

## 6. Ley de Hick — Bien aplicada en el dashboard, mal aplicada en formularios

El grid de 8 módulos con iconos claros está bien diseñado. El problema está en los formularios de creación internos.

Crear un producto o servicio presenta todos los campos simultáneamente (nombre, descripción larga, precio, variantes, keywords, tags, imagen, estado, categoría...). Para un dueño nuevo, esto es parálisis por exceso de opciones.

**Propuesta: formularios en dos etapas**

**Etapa 1 — Publicar rápido** (campos mínimos para que el asistente pueda usar el item):
- Nombre
- Precio
- Estado (activo/inactivo)
- Categoría

El item queda activo y visible al asistente con esto.

**Etapa 2 — Mejorar** (colapsado con label: `"Optimizar para el asistente +"`):
- Descripción larga
- Imagen
- Keywords y tags
- Variantes

El dueño puede publicar rápido y volver a optimizar después. Reduce la fricción de la primera vez y sube la tasa de completion de formularios.

---

## Priorización por impacto vs esfuerzo

| # | Propuesta | Principio | Esfuerzo | Impacto |
|---|---|---|---|---|
| 1 | Barra de completitud del perfil en dashboard | Zeigarnik | Bajo | Alto |
| 2 | Badges de advertencia en módulos (sin foto, sin precio, sin docs) | Aversión a pérdida | Bajo | Alto |
| 3 | Formularios en dos etapas (publicar rápido / optimizar) | Ley de Hick | Medio | Medio-alto |
| 4 | Stat/insight del día en dashboard | Recompensa variable | Medio | Alto |
| 5 | "Última pregunta al asistente" en dashboard | Recompensa variable + Hook | Medio | Alto |
| 6 | Trigger proactivo (notificaciones → panel) | Hook | Bajo | Medio |
| 7 | ROI de configuración visible (consultas RAG por negocio) | Inversión visible (Hook) | Alto | Alto |
| 8 | Benchmarks anónimos entre negocios | Prueba social | Alto | Medio |

Los items 1 y 2 se implementan con los datos que ya existen en la BD, sin nueva infraestructura. Son las dos acciones de mayor ROI para aumentar la retención y la calidad de configuración de los negocios.

---

## Relación con el roadmap existente

- **Barra de completitud + badges**: implementable ahora, no está en el roadmap actual — se puede agregar como mejora al dashboard existente.
- **Formularios en dos etapas**: afecta `products/form.html` y `services/form.html` — requiere planificación de UX.
- **Stat del día + "última pregunta"**: requiere logging de queries RAG por `business_id` — cambio de infraestructura en `RetrievalStrategy`.
- **Notificaciones al panel**: extensión de la infraestructura de notificaciones push ya existente.
