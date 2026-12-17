# 0014 — Prompt Routing por Intención

**Estado:** Completado — 17 de mayo de 2026

## Contexto

El pipeline de conversación (`unified_conversation_with_tools.py`) construye el system prompt en bloques fijos por `BusinessType` (`SERVICE`, `PRODUCTS`, `MIXED`). El resultado es que el LLM siempre recibe:

- La descripción completa de **todas** las herramientas disponibles, aunque la intención actual no las requiera
- Toda la información del negocio (servicios + empleados + productos + knowledge), aunque solo parte sea relevante
- Un bloque `response_style` genérico que explica todos los flujos posibles (citas Y pedidos), creando ruido de instrucciones

Esto genera dos problemas observados en producción:

1. **El modelo no llama tools cuando debería**: con `tool_choice="auto"`, el modelo elige el camino de menor resistencia (generar texto) cuando las instrucciones son genéricas o contradictorias.
2. **Respuestas fuera de contexto**: el modelo recibe instrucciones sobre pedidos cuando el usuario está intentando agendar una cita, y viceversa.

La solución ya aplicada parcialmente (`_build_special_section` por intent) valida el enfoque: instrucciones específicas producen comportamiento correcto. Este spec formaliza ese patrón a todos los bloques del prompt.

---

## Diseño propuesto

### Grupos de intención

Las 20+ intenciones del `IntentAnalyzer` se agrupan en 4 rutas de prompt:

| Grupo | Intenciones | Tools expuestas | Info incluida |
|-------|------------|-----------------|---------------|
| `BOOKING` | `agendar_cita`, `consultar_disponibilidad`, `preferencia_empleado` | `check_availability`, `get_available_slots`, `create_appointment` | servicios + empleados |
| `SERVICE_INFO` | `consultar_servicios`, `solicitar_info_servicio`, `comparar_opciones`, `pregunta_precio` | ninguna | servicios + employees (sin tools) |
| `ORDERING` | `pedir_producto`, `consultar_productos`, `consultar_catalogo`, `consultar_pedido` | `search_products`, `create_order` | productos |
| `GENERAL` | `consultar_politicas`, `pregunta_general`, `saludo_inicial`, `despedida`, `objecion`, `modificar_cita`, `cancelar_cita`, _default_ | ninguna | knowledge |

> **Nota MIXED**: para negocios `MIXED`, la asignación al grupo depende de la intención detectada, no del tipo de negocio. Un cliente de negocio MIXED con `agendar_cita` entra a `BOOKING` y no ve nada de productos.
---

### Cambios en los métodos existentes

#### `_build_tools_section(business_type)` → `_build_tools_section(intent_group)`

**Antes**: recibe `BusinessType`, devuelve descripción de 3 o 5 tools siempre.

**Después**: recibe el `intent_group` calculado, devuelve:
- `BOOKING` → solo las 3 tools de citas, con instrucciones de cuándo usar cada una
- `ORDERING` → solo las 2 tools de pedidos
- `SERVICE_INFO` / `GENERAL` → string vacío (sin sección de tools)

Impacto: el modelo de un saludo o consulta de precio no ve `create_appointment` ni `create_order`. Imposible crear una cita por accidente.

---

#### `_build_info_section(business_type, ...)` → `_build_info_section(intent_group, ...)`

**Antes**: MIXED siempre incluye servicios + empleados + productos + knowledge + business_info.

**Después**:
- `BOOKING` → servicios + empleados + business_info
- `SERVICE_INFO` → servicios + business_info
- `ORDERING` → productos + business_info
- `GENERAL` → knowledge + business_info

Beneficio doble: prompt más corto + contexto RAG más señal y menos ruido.

---

#### `_build_response_style(business_type)` → `_build_response_style(intent_group, persona)`

**Antes**: MIXED tiene un bloque que explica el flujo de citas Y el flujo de pedidos.

**Después**: cada grupo tiene su propio bloque de estilo enfocado:

- `BOOKING`: flujo de disponibilidad → confirmación → agendamiento. Adaptación por persona (`facilitadora` → va directo a slots, `coordinadora` → confirma cada dato).
- `ORDERING`: flujo search → recopilación de datos → confirmación de precio → create_order.
- `SERVICE_INFO`: respuesta informativa sin acciones. Invita a agendar si aplica.
- `GENERAL`: conversacional puro. No menciona tools ni flujos de acción.

---

#### `_build_special_section` → absorbe la lógica en `_build_response_style`

Con el routing por grupo, la `_build_special_section` pierde sentido como parche sobre un prompt genérico. Su lógica (instrucciones específicas por intent dentro de un grupo) migra al bloque de `response_style` de cada grupo.

`_build_special_section` puede eliminarse o quedar como fallback para intenciones no cubiertas.

---

#### Nueva función auxiliar: `_get_intent_group(intention, business_type)`

```python
def _get_intent_group(self, intention: str, business_type: BusinessType) -> str:
    """Mapea intención + tipo de negocio al grupo de prompt correspondiente."""
    BOOKING_INTENTS = {"agendar_cita", "consultar_disponibilidad", "preferencia_empleado"}
    SERVICE_INFO_INTENTS = {"consultar_servicios", "solicitar_info_servicio", "comparar_opciones", "pregunta_precio"}
    ORDERING_INTENTS = {"pedir_producto", "consultar_productos", "consultar_catalogo", "consultar_pedido"}

    if business_type == BusinessType.PRODUCTS:
        # negocio de productos: intenciones de servicios caen a GENERAL
        if intention in ORDERING_INTENTS:
            return "ORDERING"
        return "GENERAL"

    if business_type == BusinessType.SERVICE:
        # negocio de servicios: intenciones de productos caen a GENERAL
        if intention in BOOKING_INTENTS:
            return "BOOKING"
        if intention in SERVICE_INFO_INTENTS:
            return "SERVICE_INFO"
        return "GENERAL"

    # MIXED: la intención decide el grupo
    if intention in BOOKING_INTENTS:
        return "BOOKING"
    if intention in SERVICE_INFO_INTENTS:
        return "SERVICE_INFO"
    if intention in ORDERING_INTENTS:
        return "ORDERING"
    return "GENERAL"
```

---

### Flujo del orquestador tras el cambio

```
_build_conversation_prompt(customer_analysis, retrieved_documents, business_id, db)
    │
    ├── intent_group = _get_intent_group(intention, business_type)
    │
    ├── tools_section    = _build_tools_section(intent_group)
    ├── info_section     = _build_info_section(intent_group, ...)
    ├── response_style   = _build_response_style(intent_group, persona, temporal_preference)
    ├── temporal_context = _get_temporal_context()
    └── f-string final   (igual que ahora, sin cambios de estructura)
```

El f-string del prompt final no cambia. Solo cambia qué texto genera cada método.

---

## Efecto esperado en el prompt

**Antes** — intent `agendar_cita` en negocio MIXED (~950 tokens de instrucciones):
```
HERRAMIENTAS: check_availability, get_available_slots, create_appointment,
              search_products, create_order (con todas las reglas de pedidos)
INFO: servicios + empleados + productos + knowledge
ESTILO: "si quiere cita → ... / si quiere pedido → ..."
ESPECIAL: instrucción específica para agendar_cita
```

**Después** — mismo caso (~450 tokens de instrucciones):
```
HERRAMIENTAS: check_availability, get_available_slots, create_appointment
INFO: servicios + empleados
ESTILO: flujo de booking con adaptación por persona (facilitadora, coordinadora)
```

---

## Cambios requeridos

### Backend — `app/services/unified_conversation_with_tools.py`

1. Agregar `_get_intent_group(intention, business_type) -> str`
2. Modificar `_build_conversation_prompt` para calcular `intent_group` y pasarlo a los métodos
3. Refactorizar `_build_tools_section` para aceptar `intent_group` en lugar de `business_type`
4. Refactorizar `_build_info_section` para filtrar por `intent_group`
5. Refactorizar `_build_response_style` para aceptar `intent_group` + `persona` + `temporal_preference`
6. Absorber lógica de `_build_special_section` en `_build_response_style` o eliminarla

### Sin cambios

- `intent_analyzer.py` — sin tocar
- `retrieval_strategy.py` — sin tocar
- `openai_tools_service.py` — sin tocar
- Endpoints, schemas, modelos — sin tocar
- El f-string final del system prompt — estructura idéntica

---

## Riesgos y mitigación

| Riesgo | Probabilidad | Mitigación |
|--------|-------------|------------|
| Intent mal clasificado → grupo incorrecto → tool faltante | Media | El fallback `GENERAL` es seguro (sin tools). Si el grupo está mal, el modelo responde conversacionalmente en lugar de hacer algo incorrecto. |
| Regresión en intents ya funcionando | Baja | Los bloques de texto por grupo son equivalentes a los actuales para cada caso — la diferencia es que no se mezclan. |
| Negocio MIXED con intención ambigua | Media | Si el IntentAnalyzer devuelve `consultar_catalogo` en un negocio MIXED, entra a `ORDERING`. Aceptable — el catálogo en MIXED es principalmente productos. |

---

## Estado de implementación

**Implementado** — todos los cambios aplicados a `app/services/unified_conversation_with_tools.py`.

### Cambios realizados

1. ✅ `_get_intent_group(intention, business_type) -> str` — método añadido
2. ✅ `_build_conversation_prompt` — calcula `intent_group`, simplifica RAG, pasa `intent_group` a todos los métodos, `tools_block` condicional
3. ✅ `_build_tools_section(intent_group)` — BOOKING → 3 herramientas, ORDERING → 2 herramientas, SERVICE_INFO/GENERAL → `""`
4. ✅ `_build_info_section(intent_group, ...)` — BOOKING → servicios+empleados+negocio, SERVICE_INFO → servicios+negocio, ORDERING → productos+negocio, GENERAL → knowledge+negocio+nota de políticas
5. ✅ `_build_response_style(intent_group, persona, temporal_preference)` — flujo completo por grupo, con ACCIÓN OBLIGATORIA para BOOKING
6. ✅ `_build_special_section` — eliminado; lógica absorbida en `_build_response_style`

### Cambio de comportamiento notable

Para `consultar_disponibilidad` sin fecha: el comportamiento anterior pedía la fecha al usuario. El nuevo comportamiento llama a `get_available_slots` proactivamente para los próximos 7 días sin pedir la fecha, mostrando disponibilidad inmediatamente.

