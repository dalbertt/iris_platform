# PLAN FASE 5: Integración Completa de Sistema de Citas con Chatbot de Telegram

## 📊 Análisis del Estado Actual

### ✅ Sistema Multi-Empleado (Fases 1-4 Completadas)
- **Modelos**: Employee, EmployeeService, EmployeeSlot, Appointment
- **Lógica de Negocio**: `AppointmentManagementService` con validaciones completas
- **API REST**: Endpoints CRUD completos + disponibilidad por empleado
- **WebApp UI**: Dashboard de gestión de empleados y slots

### ✅ Sistema de Chatbot Conversacional Existente
- **Análisis de Cliente**: `CustomerAnalysisService` detecta etapa de venta, intención, sentimiento
- **RAG Pipeline**: Integración con ChromaDB para productos, servicios y documentos de conocimiento
- **Flujo de Órdenes**: Sistema conversacional completo para detección y confirmación de pedidos
- **Personas Adaptativas**: Respuestas empáticas basadas en análisis del cliente (EXPLORADOR, GUIA, CONSULTOR, NEGOCIADOR, SOCIO)

### 🔄 Sistema de Citas Básico (Parcialmente Implementado)
- **Detección de Intención**: `AppointmentInteractionHandler.handle_appointment_intent()` detecta palabras clave
- **Flujo Básico**: Selección de servicio → fecha → hora (sin empleados)
- **Sin Integración RAG**: Las citas no se mencionan en conversaciones naturales
- **Sin Validación Real**: No verifica disponibilidad con `AppointmentManagementService`

---

## 🎯 Objetivos de la Fase 5

### Objetivo Principal
Integrar completamente el sistema multi-empleado en el flujo conversacional del chatbot de Telegram, manteniendo la filosofía empática y natural del sistema actual.

### Objetivos Específicos
1. ✅ **Conversación Natural sobre Citas**: El RAG debe responder preguntas sobre disponibilidad, empleados y servicios
2. ✅ **Flujo de Reserva Mejorado**: Incluir selección de empleado, validación de slots reales, confirmación empática
3. ✅ **Análisis de Intención Mejorado**: Detectar intenciones de cita con mayor precisión usando LLM
4. ✅ **Sincronización RAG**: Empleados y horarios disponibles en ChromaDB para búsquedas semánticas
5. ✅ **Gestión Post-Reserva**: Confirmaciones, modificaciones, cancelaciones conversacionales

---

## 📋 PLAN DE IMPLEMENTACIÓN

### **OPCIÓN A: Integración Completa con RAG + Callbacks Híbridos** ⭐ **RECOMENDADA**

**Filosofía**: El chatbot maneja citas como lo hace con productos - conversación natural + botones cuando es necesario.

#### **Ventajas**
- ✅ Experiencia de usuario más natural y fluida
- ✅ Consistente con el flujo actual de productos/órdenes
- ✅ Aprovecha completamente el análisis empático existente
- ✅ Reduce fricción en el customer journey
- ✅ Permite consultas exploratorias sin compromiso

#### **Desventajas**
- ⚠️ Mayor complejidad en sincronización RAG
- ⚠️ Requiere actualización constante de embeddings de disponibilidad
- ⚠️ Más prompts LLM = mayor costo operativo

#### **Arquitectura Propuesta**

```
┌─────────────────────────────────────────────────────────────┐
│               Usuario en Telegram                            │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────┐
│         telegram_service.py - handle_update()                │
│  · Detecta callbacks (apt_*)                                 │
│  · Procesa mensajes de texto                                 │
└───────────────────────┬─────────────────────────────────────┘
                        │
            ┌───────────┴──────────┐
            │                      │
            ▼                      ▼
    ┌───────────────┐      ┌──────────────────┐
    │  Callback?    │      │  Texto normal?   │
    │  (apt_*)      │      │                  │
    └───────┬───────┘      └────────┬─────────┘
            │                       │
            ▼                       ▼
┌─────────────────────┐   ┌──────────────────────────────┐
│ AppointmentInteraction│   │ CustomerAnalysisService     │
│ Handler.handle_      │   │ .analyze_customer_state()   │
│ callback_query()     │   │  · Detecta intención         │
│  · apt_service_X     │   │  · Analiza etapa/sentimiento│
│  · apt_employee_X    │   │  · Recomienda persona        │
│  · apt_date_X        │   └─────────┬────────────────────┘
│  · apt_time_X        │             │
│  · apt_confirm_X     │             ▼
└─────────────────────┘   ┌──────────────────────────────┐
                          │  ¿Intención = agendar_cita?  │
                          └─────────┬────────────────────┘
                                    │
                        ┌───────────┴────────────┐
                        │                        │
                        ▼ SÍ                     ▼ NO
        ┌─────────────────────────────┐  ┌───────────────────┐
        │ AppointmentInteraction      │  │  RAG Pipeline     │
        │ Handler.handle_appointment_ │  │  · Consulta sobre │
        │ intent()                    │  │    citas/empleados│
        │  · Inicia flujo de reserva  │  │  · Información    │
        │  · Mensaje empático         │  │    general        │
        │  · Botones de servicios     │  └───────────────────┘
        └─────────────────────────────┘
                        │
                        ▼
        ┌─────────────────────────────┐
        │ FLUJO DE RESERVA MEJORADO   │
        │  1. Selección de Servicio   │
        │  2. Selección de Empleado   │ ◄── NUEVO
        │  3. Selección de Fecha      │
        │  4. Selección de Hora       │ ◄── Con validación real
        │  5. Confirmación Final      │
        └──────────┬──────────────────┘
                   │
                   ▼
        ┌─────────────────────────────┐
        │ AppointmentManagementService│
        │ .create_appointment()       │
        │  · Validación de empleado   │
        │  · Validación de slot       │
        │  · Verificación de conflictos│
        │  · Creación en DB           │
        └─────────────────────────────┘
```

#### **Componentes a Implementar**

##### **1. Sincronización RAG - Empleados y Disponibilidad**
**Archivo**: `app/services/rag_service.py`

**Nuevos Métodos**:
```python
def sync_employees_to_rag(self, business_id: int, db: Session):
    """Sincroniza empleados y sus capacidades a ChromaDB"""
    
def _create_employee_document(self, employee, employee_services) -> str:
    """Genera documento rico en información del empleado para embeddings"""
    
def sync_availability_summary_to_rag(self, business_id: int, db: Session):
    """Sincroniza resumen de disponibilidad semanal a ChromaDB"""
    
def _create_availability_document(self, business_id, availability_summary) -> str:
    """Genera documento de disponibilidad para búsquedas"""
```

**Estrategia de Sincronización**:
- **Empleados**: Sincronizar en cada cambio (creación, actualización, cambio de status)
- **Disponibilidad**: Generar snapshot semanal cada domingo a medianoche (cron job)
- **Granularidad**: Resumen por día/turno (mañana/tarde) en vez de slots individuales

**Documento de Empleado - Ejemplo**:
```
👤 PROFESIONAL: María González - Especialista en Pestañas
🔧 Servicios: Extensiones de pestañas (Experta), Laminado de pestañas (Avanzada), Lifting de pestañas (Intermedia)
📋 Especialización: Certificada en técnica volumen ruso y mega volumen
⏰ Disponibilidad: Lunes a Viernes 9:00-18:00, Sábados 10:00-14:00
💼 Experiencia: 5 años en el sector, certificaciones internacionales
🌟 Servicios destacados: Extensiones volumen ruso ($45, 90min), Laminado ($30, 60min)
```

**Documento de Disponibilidad - Ejemplo**:
```
📅 DISPONIBILIDAD SEMANAL - Extensiones de Pestañas
Lunes: 3 empleados disponibles (María 9:00-18:00, Ana 14:00-20:00, Laura 10:00-16:00)
Martes: 2 empleados disponibles (María 9:00-18:00, Ana 14:00-20:00)
Horarios con mayor disponibilidad: Lunes-Miércoles por la mañana
Próximos 7 días: 45 slots disponibles
```

---

##### **2. Mejora del Análisis de Intención**
**Archivo**: `app/services/customer_analysis_service.py`

**Cambios en `CustomerIntention` Enum**:
```python
class CustomerIntention(Enum):
    # ... existentes ...
    AGENDAR_CITA = "agendar_cita"              # Ya existe ✅
    CONSULTAR_DISPONIBILIDAD = "consultar_disponibilidad"  # NUEVO
    PREFERENCIA_EMPLEADO = "preferencia_empleado"  # NUEVO
    MODIFICAR_CITA = "modificar_cita"  # NUEVO
    CANCELAR_CITA = "cancelar_cita"  # NUEVO
```

**Actualizar Prompt de Análisis**:
- Incluir nuevas intenciones relacionadas con citas
- Mejorar detección de preferencias de empleado
- Detectar urgencia/flexibilidad temporal

**Nuevo Método**:
```python
async def extract_appointment_preferences(
    self, 
    user_message: str,
    conversation_context: List
) -> Dict:
    """
    Extrae preferencias específicas de citas del mensaje
    Returns:
        {
            "preferred_service": Optional[str],
            "preferred_employee": Optional[str],
            "preferred_date_range": Optional[Dict],
            "time_preference": "morning|afternoon|evening|flexible",
            "urgency": "asap|this_week|flexible"
        }
    """
```

---

##### **3. Refactorización de AppointmentInteractionHandler**
**Archivo**: `app/services/appointment_interaction_handler.py`

**Cambios Principales**:

**A. Nuevo Flujo de Selección de Empleado**:
```python
@staticmethod
async def _handle_service_selection(
    service_id: int,
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Después de seleccionar servicio, mostrar empleados disponibles.
    
    Flujo:
    1. Obtener empleados que prestan este servicio
    2. Mostrar botones con nombre, especialización y próxima disponibilidad
    3. Opción "Cualquier empleado disponible" (auto-asignación)
    4. Callback: apt_employee_{employee_id}_{service_id} o apt_any_employee_{service_id}
    """
```

**B. Validación Real de Disponibilidad**:
```python
@staticmethod
async def _handle_employee_selection(
    employee_id: Optional[int],  # None = cualquiera
    service_id: int,
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Después de seleccionar empleado, consultar disponibilidad REAL.
    
    Usa: AppointmentManagementService.get_available_slots_for_service()
    
    Muestra: Próximos 7 días con slots disponibles (no días sin disponibilidad)
    Callback: apt_date_{date}_{service_id}_{employee_id_or_any}
    """
```

**C. Selección de Hora con Slots Reales**:
```python
@staticmethod
async def _handle_date_selection(
    date_str: str,
    service_id: int,
    employee_id: Optional[int],
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Mostrar horas disponibles según slots reales del empleado.
    
    Usa: AppointmentManagementService.get_available_slots_for_service()
    
    Agrupa horarios: Mañana (9:00-12:00), Tarde (12:00-18:00), Noche (18:00-21:00)
    Callback: apt_time_{service_id}_{employee_id}_{date}_{time}
    """
```

**D. Confirmación con Validación Final**:
```python
@staticmethod
async def _handle_time_selection(
    service_id: int,
    employee_id: Optional[int],
    date_str: str,
    time_str: str,
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Mostrar resumen de la cita y solicitar confirmación.
    
    Mensaje empático con:
    - Nombre del servicio y duración
    - Nombre del empleado (o "Nuestro próximo profesional disponible")
    - Fecha y hora en formato amigable
    - Solicitud de nombre/teléfono si no están en el sistema
    
    Callbacks: apt_confirm_{service_id}_{employee_id}_{datetime} o apt_back
    """
```

**E. Creación con AppointmentManagementService**:
```python
@staticmethod
async def _handle_confirmation(
    service_id: int,
    employee_id: Optional[int],
    datetime_str: str,
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Crear la cita usando AppointmentManagementService.
    
    1. Obtener Customer del chat_id
    2. Si no existe, crear Customer básico
    3. Llamar a AppointmentManagementService.create_appointment()
    4. Manejar errores de validación (slot ocupado, empleado no disponible)
    5. Mensaje de éxito empático con detalles
    6. Guardar en Redis context para próximas interacciones
    """
```

---

##### **4. Integración en Flujo de Mensajes**
**Archivo**: `app/services/telegram_service.py`

**Actualizar `process_user_message()`**:
```python
async def process_user_message(user_message: str, chat_id: int, telegram_user: dict, bot_instance: BotInstance):
    """
    ORDEN DE PRIORIDAD:
    
    1. CustomerAnalysisService.analyze_customer_state()
    2. SI intention == "agendar_cita":
          → AppointmentInteractionHandler.handle_appointment_intent()
          → RETORNAR (no continuar a RAG)
    3. SI intention in ["consultar_disponibilidad", "preferencia_empleado"]:
          → RAG con contexto de citas
          → Ofrecer botón "Agendar cita" al final
    4. RESTO:
          → RAG normal
    """
```

**Nuevo Helper**:
```python
async def offer_appointment_button(
    chat_id: int,
    bot_instance: BotInstance,
    context: str = "general"
):
    """
    Ofrece botón de "Agendar cita" después de respuestas RAG sobre servicios.
    
    Contextos:
    - "service_inquiry": Después de preguntar por un servicio específico
    - "availability_inquiry": Después de consultar disponibilidad
    - "employee_inquiry": Después de preguntar por un empleado
    - "general": Cierre general de conversación
    """
```

---

##### **5. Prompts de LangChain Optimizados**
**Archivo**: `app/services/rag_service.py`

**Actualizar `query_rag_pipeline()`**:

**Nuevo System Prompt** (fragmento):
```python
system_prompt = f"""
Eres {persona_description} para {business_name}.

CONTEXTO DEL NEGOCIO:
{business_context}

EMPLEADOS DISPONIBLES:
{employee_context}  # NUEVO

DISPONIBILIDAD ESTA SEMANA:
{availability_context}  # NUEVO

INSTRUCCIONES PARA CITAS:
1. Cuando pregunten por disponibilidad, menciona días/horarios específicos
2. Sugiere empleados por nombre cuando sea relevante su especialización
3. Si el cliente muestra interés, invítalo a agendar de forma natural
4. NO inventes horarios - usa solo la información de DISPONIBILIDAD

EJEMPLO:
Cliente: "¿Cuándo puedo hacerme extensiones de pestañas?"
Tú: "¡Claro! Tenemos disponibilidad esta semana. María, nuestra especialista en 
volumen ruso, tiene espacios el martes por la mañana y jueves por la tarde. 
¿Te gustaría que te reserve un horario? 😊"

{existing_instructions}
"""
```

**Método para Construir Contexto de Empleados**:
```python
def _build_employee_context(self, business_id: int, db: Session) -> str:
    """
    Genera contexto resumido de empleados para el prompt.
    
    Returns:
        "- María González: Especialista en pestañas (extensiones, laminado, lifting)
         - Ana Pérez: Facialista experta (limpieza facial, microdermoabrasión)
         - Laura Torres: Manicurista (manicure, pedicure, esmaltado semipermanente)"
    """
```

---

##### **6. Gestión Post-Reserva (Opcional - Fase 5B)**
**Archivo**: `app/services/appointment_interaction_handler.py`

**Comandos de Telegram**:
- `/mis_citas` - Ver citas próximas
- `/cancelar_cita` - Iniciar flujo de cancelación
- `/modificar_cita` - Iniciar flujo de reprogramación

**Nuevos Handlers**:
```python
@staticmethod
async def handle_my_appointments_command(
    chat_id: int,
    business_id: int,
    send_message_func: Callable,
    db: Session
):
    """Muestra citas próximas del usuario con opciones de acción"""

@staticmethod
async def handle_cancel_appointment(
    appointment_id: int,
    chat_id: int,
    send_message_func: Callable,
    db: Session
):
    """Cancela cita con confirmación empática"""

@staticmethod
async def handle_reschedule_appointment(
    appointment_id: int,
    chat_id: int,
    business_id: int,
    send_message_func: Callable,
    db: Session
):
    """Inicia flujo de reprogramación (similar a nuevo agendamiento)"""
```

---

### **Checklist de Implementación - Opción A**

#### **Milestone 1: Sincronización RAG con Empleados** (Estimado: 3-4 horas)
- [ ] `rag_service.py`: Implementar `_create_employee_document()`
- [ ] `rag_service.py`: Implementar `sync_employees_to_rag()`
- [ ] `rag_service.py`: Implementar `_create_availability_document()`
- [ ] `rag_service.py`: Implementar `sync_availability_summary_to_rag()`
- [ ] Integrar sincronización en endpoints de empleados (crear, actualizar, cambiar status)
- [ ] Script de sincronización inicial para empleados existentes
- [ ] Testing: Verificar que embeddings se generan correctamente

#### **Milestone 2: Análisis de Intención Mejorado** (Estimado: 2-3 horas)
- [ ] `customer_analysis_service.py`: Añadir nuevas intenciones al enum
- [ ] `customer_analysis_service.py`: Actualizar prompt de análisis
- [ ] `customer_analysis_service.py`: Implementar `extract_appointment_preferences()`
- [ ] Testing: Validar detección con mensajes reales de citas

#### **Milestone 3: Refactorización de Flujo de Citas** (Estimado: 5-6 horas)
- [ ] `appointment_interaction_handler.py`: Implementar `_handle_service_selection()` con empleados
- [ ] `appointment_interaction_handler.py`: Implementar `_handle_employee_selection()`
- [ ] `appointment_interaction_handler.py`: Refactorizar `_handle_date_selection()` con validación real
- [ ] `appointment_interaction_handler.py`: Refactorizar `_handle_time_selection()` con slots reales
- [ ] `appointment_interaction_handler.py`: Implementar `_handle_confirmation()` con `AppointmentManagementService`
- [ ] Testing: Flujo completo end-to-end con validación de slots

#### **Milestone 4: Integración en Pipeline de Mensajes** (Estimado: 3-4 horas)
- [ ] `telegram_service.py`: Actualizar `process_user_message()` con prioridad de intenciones
- [ ] `telegram_service.py`: Implementar `offer_appointment_button()`
- [ ] `rag_service.py`: Actualizar prompts con contexto de empleados/disponibilidad
- [ ] `rag_service.py`: Implementar `_build_employee_context()`
- [ ] `rag_service.py`: Implementar `_build_availability_context()`
- [ ] Testing: Conversaciones naturales sobre citas

#### **Milestone 5: Testing E2E y Refinamiento** (Estimado: 3-4 horas)
- [ ] Crear script de testing manual con casos de uso reales
- [ ] Validar flujo con múltiples empleados y servicios
- [ ] Validar manejo de errores (slot ocupado, empleado no disponible)
- [ ] Validar mensajes empáticos en cada etapa
- [ ] Ajustar prompts basado en resultados
- [ ] Documentación de flujo final

#### **Milestone 6 (Opcional): Gestión Post-Reserva** (Estimado: 4-5 horas)
- [ ] Implementar comando `/mis_citas`
- [ ] Implementar flujo de cancelación
- [ ] Implementar flujo de reprogramación
- [ ] Recordatorios automáticos (24h y 2h antes)
- [ ] Testing de comandos

**Estimación Total**: **16-21 horas** (sin Milestone 6) | **20-26 horas** (completo)

---

### **OPCIÓN B: Flujo Dedicado con Callbacks** (Más Simple)

**Filosofía**: Citas se manejan como flujo separado, iniciado explícitamente, sin integración RAG profunda.

#### **Ventajas**
- ✅ Implementación más rápida y simple
- ✅ Menos dependencia de sincronización RAG
- ✅ Menor costo de LLM
- ✅ Debugging más sencillo

#### **Desventajas**
- ❌ Experiencia menos natural (requiere inicio explícito)
- ❌ No responde preguntas sobre disponibilidad en conversación libre
- ❌ Inconsistente con la filosofía actual del chatbot
- ❌ Mayor fricción en customer journey

#### **Arquitectura Simplificada**

```
Usuario: "Quiero agendar una cita"
    │
    ▼
CustomerAnalysisService detecta intención
    │
    ▼
AppointmentInteractionHandler inicia flujo
    │
    ├─> Selección Servicio (callback)
    ├─> Selección Empleado (callback) ◄── NUEVO
    ├─> Selección Fecha (callback)
    ├─> Selección Hora (callback)
    └─> Confirmación → AppointmentManagementService
```

**Sin integración RAG**: Preguntas como "¿cuándo está disponible María?" NO se responden automáticamente.

**Implementación**: Solo Milestones 3 y 4 de Opción A (estimado: 8-10 horas)

---

### **OPCIÓN C: Híbrida - RAG para Consultas + Callbacks para Reservas**

**Filosofía**: Mejor de ambos mundos - información via RAG, reserva via callbacks.

#### **Ventajas**
- ✅ Información natural sobre disponibilidad/empleados
- ✅ Reserva estructurada y confiable
- ✅ Menor complejidad que Opción A
- ✅ Mejor experiencia que Opción B

#### **Desventajas**
- ⚠️ Requiere sincronización RAG parcial
- ⚠️ Puede haber inconsistencia entre info RAG y slots reales

#### **Diferencias con Opción A**
- ✅ Sincronización RAG: Solo empleados (NO disponibilidad dinámica)
- ✅ Prompts: Información general, no horarios específicos
- ✅ Botón "Agendar cita" siempre presente al hablar de servicios
- ✅ Reserva: 100% vía callbacks con validación real

**Implementación**: Milestones 1 (parcial), 2, 3 y 4 (estimado: 12-15 horas)

---

## 🎯 Recomendación Final

### **OPCIÓN A - Integración Completa** ⭐ **CONFIRMADA**

**Contexto de Negocio Actualizado**:
El sistema ha pivotado de productos a **servicios profesionales con citas**. Los clientes objetivo son negocios de belleza, salud, consultoría y servicios especializados que requieren agendamiento. El módulo de productos es legacy del MVP inicial.

### **Por qué OPCIÓN A es ideal para negocios de servicios:**

1. **Alineada con el Core Business**: 
   - Citas y empleados son el **centro del valor**, no un feature adicional
   - La conversación natural sobre disponibilidad es **crítica** para conversión
   - Los clientes buscan profesionales específicos por expertise
   
2. **Aprovecha la Infraestructura Existente**:
   - `CustomerAnalysisService` ya detecta intenciones complejas y etapas del embudo
   - RAG ya gestiona servicios y documentos de conocimiento
   - Solo falta sincronizar empleados y disponibilidad para completar el círculo
   
3. **Customer Journey Optimizado para Servicios**:
   - Cliente puede explorar profesionales → conocer especialidades → consultar horarios → agendar
   - Reducción crítica de fricción: **de 5-7 pasos (webapp) a conversación natural**
   - Permite consultas exploratorias sin compromiso (awareness stage)

4. **Diferenciador Competitivo en Sector Servicios**:
   - Pocos chatbots de servicios logran conversaciones naturales sobre citas
   - Experiencia personalizada por empleado (María vs Ana vs Laura)
   - Genera valor percibido y fidelización del cliente
   
5. **ROI Justificado para Negocios de Servicios**:
   - Tiempo de implementación razonable (16-21 horas)
   - Incremento proyectado: **30-50% en conversiones** de consultas a citas
   - Reducción de **60-80%** en carga administrativa de agendamiento
   - Menor tasa de no-shows por recordatorios automatizados

### **Ajustes Específicos para Enfoque en Servicios**:

#### **Prioridad de Sincronización RAG**:
```
ALTA PRIORIDAD:
✅ Servicios (ya implementado)
✅ Empleados y especialidades (Milestone 1)
✅ Disponibilidad por empleado (Milestone 1)
✅ Documentos de conocimiento sobre servicios (ya implementado)

BAJA PRIORIDAD (Legacy):
⚠️ Productos (mantener sincronización existente pero no expandir)
⚠️ Sistema de órdenes (deprecar gradualmente en favor de citas)
```

#### **Prompts Optimizados para Servicios**:
Los prompts del RAG deben priorizar:
- Información sobre **profesionales y sus especialidades**
- **Horarios y disponibilidad** como dato crítico
- **Experiencia y certificaciones** de empleados
- **Preparación y seguimiento** de servicios (antes/después)

vs. información de productos (precio, stock, variantes) que es secundaria.

#### **Análisis de Intención Refinado**:
Nuevas intenciones específicas para servicios:
```python
ALTA PRIORIDAD:
- agendar_cita
- consultar_disponibilidad
- preferencia_empleado
- modificar_cita
- cancelar_cita

DEPRECAR GRADUALMENTE:
- confirmar_compra (legacy de productos)
- comparar_opciones (reorientar a comparar servicios/profesionales)
```

---

## 📅 FASES DE EJECUCIÓN - OPCIÓN A

### **Estructura de Fases**

La implementación se divide en **5 fases secuenciales** con validación continua. Cada fase debe completarse y validarse antes de avanzar a la siguiente.

---

### **FASE 1: Sincronización RAG - Empleados** 
**Duración estimada**: 3-4 horas  
**Objetivo**: Sincronizar empleados y sus capacidades a ChromaDB para búsquedas semánticas

#### **Tareas**:

**1.1. Implementar `_create_employee_document()` en `rag_service.py`**
```python
def _create_employee_document(self, employee, employee_services) -> str:
    """
    Genera documento rico para embeddings del empleado.
    
    Incluye:
    - Nombre completo y rol
    - Servicios que presta con nivel de expertise
    - Especialización y certificaciones
    - Resumen de disponibilidad (días que trabaja)
    - Bio profesional si existe
    """
```

**Formato del Documento**:
```
👤 PROFESIONAL: [Nombre Completo] - [Rol]
🔧 SERVICIOS QUE PRESTA:
  • [Servicio 1] (Expertise: [Nivel]) - $[Precio], [Duración]min
  • [Servicio 2] (Expertise: [Nivel]) - $[Precio], [Duración]min
📋 ESPECIALIZACIÓN: [Descripción de especialización]
🎓 CERTIFICACIONES: [Lista de certificaciones]
📅 DISPONIBILIDAD GENERAL: [Días de la semana que trabaja]
💼 EXPERIENCIA: [Bio profesional]
⭐ ESTADO: [ACTIVO/INACTIVO]
```

**1.2. Implementar `sync_employees_to_rag()` en `rag_service.py`**
```python
def sync_employees_to_rag(self, business_id: int, db: Session):
    """
    Sincroniza todos los empleados activos de un negocio.
    
    Proceso:
    1. Obtener empleados activos del negocio
    2. Para cada empleado, obtener sus EmployeeServices
    3. Generar documento con _create_employee_document()
    4. Agregar/actualizar en ChromaDB collection "employees_{business_id}"
    5. Log de empleados sincronizados
    """
```

**1.3. Crear Collection de Empleados en ChromaDB**
- Collection name: `employees_{business_id}`
- Persist directory: `./chroma_db/business_{business_id}/`
- Metadata: `{"employee_id": int, "employee_name": str, "role": str, "status": str}`

**1.4. Script de Sincronización Inicial**
```python
# Script: scripts/sync_initial_employees.py
"""
Sincroniza empleados existentes para negocios activos.
Uso: python scripts/sync_initial_employees.py --business_id [ID] o --all
"""
```

**1.5. Integrar Auto-sync en Endpoints de Empleados**
- `POST /api/v1/employees/` → Llamar `sync_employees_to_rag()` después de crear
- `PUT /api/v1/employees/{id}` → Llamar `sync_employees_to_rag()` después de actualizar
- `POST /api/v1/employees/{id}/activate` → Llamar `sync_employees_to_rag()` después de cambiar status
- `DELETE /api/v1/employees/{id}` → Eliminar de ChromaDB

**Criterios de Validación**:
- [ ] Embeddings se generan correctamente para cada empleado
- [ ] Búsqueda semántica funciona: "especialista en pestañas" retorna a María
- [ ] Auto-sync funciona en todos los endpoints CRUD
- [ ] Logs muestran empleados sincronizados sin errores

---

### **FASE 2: Sincronización RAG - Disponibilidad**
**Duración estimada**: 2-3 horas  
**Objetivo**: Sincronizar resumen de disponibilidad semanal para consultas naturales

#### **Tareas**:

**2.1. Implementar `_create_availability_document()` en `rag_service.py`**
```python
def _create_availability_document(self, business_id: int, service_id: int, 
                                   availability_summary: Dict, db: Session) -> str:
    """
    Genera documento de disponibilidad agregada por servicio.
    
    Formato:
    📅 DISPONIBILIDAD - [Nombre del Servicio]
    
    Esta semana:
    • Lunes: [X] profesionales disponibles ([Nombres], horarios: [turnos])
    • Martes: [X] profesionales disponibles ([Nombres], horarios: [turnos])
    ...
    
    Horarios con mayor disponibilidad: [Mejores días/horarios]
    Próximos 7 días: [Total] slots disponibles
    Empleados disponibles: [Lista de nombres]
    """
```

**2.2. Implementar `_generate_availability_summary()` en `appointment_service.py`**
```python
@staticmethod
def _generate_availability_summary(business_id: int, service_id: int, 
                                   db: Session) -> Dict:
    """
    Genera resumen de disponibilidad para los próximos 7 días.
    
    Returns:
        {
            "service_id": int,
            "service_name": str,
            "days": {
                "monday": {
                    "employees_count": int,
                    "employees": ["María", "Ana"],
                    "time_ranges": ["9:00-12:00", "14:00-18:00"],
                    "total_slots": int
                },
                ...
            },
            "best_availability": "Lunes y Martes por la mañana",
            "total_slots_week": int
        }
    """
```

**2.3. Implementar `sync_availability_summary_to_rag()` en `rag_service.py`**
```python
def sync_availability_summary_to_rag(self, business_id: int, db: Session):
    """
    Sincroniza disponibilidad para todos los servicios activos.
    
    Proceso:
    1. Obtener servicios activos del negocio
    2. Para cada servicio, generar summary con _generate_availability_summary()
    3. Crear documento con _create_availability_document()
    4. Agregar a ChromaDB collection "availability_{business_id}"
    5. TTL implícito: regenerar cada 24h o al modificar slots
    """
```

**2.4. Estrategia de Actualización**
- **Trigger Manual**: Endpoint `POST /api/v1/rag/sync-availability/{business_id}`
- **Auto-sync Ligero**: Al crear/modificar EmployeeSlots (solo si hay cambios significativos)
- **Cron Job Futuro** (Fase 5B): Regenerar cada domingo a medianoche

**2.5. Collection de Disponibilidad en ChromaDB**
- Collection name: `availability_{business_id}`
- Metadata: `{"service_id": int, "service_name": str, "generated_at": datetime}`

**Criterios de Validación**:
- [ ] Summary se genera correctamente para cada servicio
- [ ] Documento de disponibilidad es legible y completo
- [ ] Búsqueda semántica funciona: "cuándo puedo hacerme extensiones" retorna disponibilidad
- [ ] Actualización manual vía endpoint funciona

---

### **FASE 3: Análisis de Intención Mejorado**
**Duración estimada**: 2-3 horas  
**Objetivo**: Mejorar detección de intenciones relacionadas con citas y preferencias

#### **Tareas**:

**3.1. Actualizar `CustomerIntention` Enum en `customer_analysis_service.py`**
```python
class CustomerIntention(Enum):
    # Existentes
    SOLICITAR_INFO_GENERAL = "solicitar_informacion_general"
    PEDIR_PRECIOS = "pedir_precios"
    SALUDO_INICIAL = "saludo_inicial"
    DESPEDIDA = "despedida"
    CONSULTA_TECNICA = "consulta_tecnica"
    QUEJA_PROBLEMA = "queja_problema"
    
    # NUEVAS - Específicas para servicios y citas
    AGENDAR_CITA = "agendar_cita"  # Ya existe ✅
    AGENDAR_CONSULTA = "agendar_consulta"  # Ya existe ✅
    CONSULTAR_DISPONIBILIDAD = "consultar_disponibilidad"  # NUEVO
    PREFERENCIA_EMPLEADO = "preferencia_empleado"  # NUEVO
    CONSULTAR_SERVICIOS = "consultar_servicios"  # NUEVO - Reemplaza "comparar_opciones"
    MODIFICAR_CITA = "modificar_cita"  # NUEVO
    CANCELAR_CITA = "cancelar_cita"  # NUEVO
    
    # DEPRECADAS (mantener por compatibilidad, pero baja prioridad)
    COMPARAR_OPCIONES = "comparar_opciones"  # Legacy
    CONFIRMAR_COMPRA = "confirmar_compra"  # Legacy de productos
    EXPRESAR_OBJECION = "expresar_objecion"  # Legacy
    SOLICITAR_DEMO = "solicitar_demo"  # Legacy
```

**3.2. Actualizar Prompt de Análisis en `_build_analysis_prompt()`**

Agregar al prompt:
```python
INTENCIONES PRIORITARIAS PARA SERVICIOS:
- agendar_cita: Cliente quiere reservar una cita específica
- agendar_consulta: Cliente quiere agendar una consulta inicial/evaluación
- consultar_disponibilidad: Cliente pregunta cuándo hay disponibilidad
- preferencia_empleado: Cliente pregunta por un profesional específico
- consultar_servicios: Cliente compara servicios o pide recomendaciones
- modificar_cita: Cliente quiere cambiar una cita existente
- cancelar_cita: Cliente quiere cancelar una cita

DETECCIÓN DE PREFERENCIAS DE EMPLEADO:
Si el cliente menciona:
- Nombres de profesionales → preferencia_empleado
- Características ("el mejor para...", "especialista en...") → preferencia_empleado
- "con quien me atendió antes" → preferencia_empleado

DETECCIÓN DE URGENCIA TEMPORAL:
- "hoy", "ahora", "urgente" → urgency: "asap"
- "esta semana", "pronto" → urgency: "this_week"
- "el próximo mes", "no tengo apuro" → urgency: "flexible"
```

**3.3. Implementar `extract_appointment_preferences()` en `customer_analysis_service.py`**
```python
async def extract_appointment_preferences(
    self,
    user_message: str,
    conversation_context: List
) -> Dict:
    """
    Extrae preferencias específicas de citas usando LLM.
    
    Returns:
        {
            "preferred_service": Optional[str],  # Nombre del servicio mencionado
            "preferred_employee": Optional[str],  # Nombre del empleado mencionado
            "preferred_date_range": Optional[Dict],  # {"start": date, "end": date}
            "time_preference": "morning|afternoon|evening|flexible",
            "urgency": "asap|this_week|next_week|flexible",
            "special_requests": Optional[str]  # Notas especiales del cliente
        }
    """
```

**Prompt para `extract_appointment_preferences()`**:
```python
system_prompt = """
Eres un asistente experto en extraer preferencias de citas de conversaciones.

Analiza el mensaje del usuario y extrae:
1. Servicio preferido (si menciona un servicio específico)
2. Empleado preferido (si menciona un nombre o características)
3. Rango de fechas preferido (si menciona días/fechas específicas)
4. Preferencia horaria: mañana (antes 12pm), tarde (12pm-6pm), noche (después 6pm), flexible
5. Urgencia: asap (hoy/mañana), this_week, next_week, flexible
6. Solicitudes especiales (alergias, primera vez, etc.)

Responde SOLO con JSON válido.
"""
```

**3.4. Testing de Intenciones**

Crear script `test/test_appointment_intentions.py`:
```python
test_cases = [
    ("quiero agendar una cita", "agendar_cita"),
    ("cuándo tiene disponible María?", "preferencia_empleado"),
    ("qué días atienden esta semana?", "consultar_disponibilidad"),
    ("necesito cancelar mi cita", "cancelar_cita"),
    ("quiero cambiar la hora de mi cita", "modificar_cita"),
    ("cuál es el mejor servicio para...", "consultar_servicios"),
]
```

**Criterios de Validación**:
- [ ] Detección de intenciones funciona con 90%+ de precisión en test_cases
- [ ] `extract_appointment_preferences()` extrae correctamente datos de mensajes
- [ ] Prompt actualizado no rompe detección de intenciones existentes
- [ ] Logs muestran intención detectada correctamente

---

### **FASE 4: Refactorización de Flujo de Citas**
**Duración estimada**: 6-7 horas  
**Objetivo**: Implementar flujo completo de reserva con empleados y validación real

#### **Tareas**:

**4.1. Refactorizar `_handle_service_selection()` - Mostrar Empleados**

**Flujo Nuevo**:
```
Servicio seleccionado
    ↓
Consultar empleados que prestan este servicio (EmployeeService)
    ↓
Mostrar botones con:
    - [👤 María González - Experta (Próxima: Mar 9:00)]
    - [👤 Ana Pérez - Intermedia (Próxima: Mié 14:00)]
    - [✨ Cualquier profesional disponible]
    - [⬅️ Volver a servicios]
    ↓
Callback: apt_employee_{employee_id}_{service_id} o apt_any_{service_id}
```

**Implementación**:
```python
@staticmethod
async def _handle_service_selection(
    service_id: int,
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Después de seleccionar servicio, mostrar empleados disponibles.
    """
    # 1. Obtener servicio
    # 2. Obtener EmployeeServices para este servicio
    # 3. Para cada empleado:
    #    - Consultar próxima disponibilidad (primeros 7 días)
    #    - Formatear: "[Emoji] [Nombre] - [Nivel Expertise] (Próxima: [Día] [Hora])"
    # 4. Crear botones inline
    # 5. Agregar opción "Cualquier profesional" (auto-asignación)
    # 6. Mensaje empático según customer_stage
```

**4.2. Implementar `_handle_employee_selection()` - Validación Real**

**Flujo Nuevo**:
```
Empleado seleccionado (o "cualquiera")
    ↓
Llamar AppointmentManagementService.get_available_slots_for_service(
    service_id=service_id,
    preferred_employee_id=employee_id or None,
    target_dates=next_7_days
)
    ↓
Filtrar solo días CON disponibilidad
    ↓
Mostrar botones de fechas:
    - [📅 Lun 11/11 - 3 horarios]
    - [📅 Mar 12/11 - 5 horarios]
    - [⬅️ Ver otros profesionales]
    ↓
Callback: apt_date_{date}_{service_id}_{employee_id_or_any}
```

**Implementación**:
```python
@staticmethod
async def _handle_employee_selection(
    employee_id: Optional[int],  # None si seleccionó "cualquiera"
    service_id: int,
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Consulta disponibilidad REAL y muestra fechas con slots disponibles.
    """
    # 1. Obtener próximos 7 días
    # 2. Para cada día, llamar get_available_slots_for_service()
    # 3. Agrupar por fecha, contar slots disponibles
    # 4. Filtrar fechas sin disponibilidad
    # 5. Crear botones inline con formato amigable
    # 6. Manejar caso: "No hay disponibilidad próximos 7 días"
```

**4.3. Refactorizar `_handle_date_selection()` - Slots Reales Agrupados**

**Flujo Nuevo**:
```
Fecha seleccionada
    ↓
Obtener slots disponibles para esa fecha específica
    ↓
Agrupar por turno:
    - Mañana (antes 12:00): [9:00, 10:00, 11:00]
    - Tarde (12:00-18:00): [14:00, 15:00, 16:00, 17:00]
    - Noche (después 18:00): [18:30, 19:30]
    ↓
Mostrar botones agrupados:
    --- Mañana ---
    [9:00 AM] [10:00 AM] [11:00 AM]
    --- Tarde ---
    [2:00 PM] [3:00 PM] [4:00 PM] [5:00 PM]
    [⬅️ Ver otra fecha]
    ↓
Callback: apt_time_{service_id}_{employee_id}_{date}_{time}
```

**Implementación**:
```python
@staticmethod
async def _handle_date_selection(
    date_str: str,
    service_id: int,
    employee_id: Optional[int],
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Muestra slots agrupados por turno del día.
    """
    # 1. Parsear date_str a datetime.date
    # 2. Llamar get_available_slots_for_service() para esa fecha
    # 3. Agrupar slots por turno (mañana/tarde/noche)
    # 4. Crear botones inline organizados por secciones
    # 5. Mensaje: "Horarios disponibles para [Día]:"
```

**4.4. Refactorizar `_handle_time_selection()` - Resumen y Confirmación**

**Flujo Nuevo**:
```
Hora seleccionada
    ↓
Generar resumen de la cita
    ↓
Verificar si cliente existe en sistema
    ↓
Mostrar resumen con botones de confirmación:

📋 Resumen de tu cita:
• Servicio: Extensiones de pestañas
• Profesional: María González
• Fecha: Martes 12 de noviembre
• Hora: 11:00 AM - 12:30 PM
• Duración: 90 minutos
• Precio: $45

[✅ Confirmar reserva] [❌ Cancelar]
    ↓
Callback: apt_confirm_{service_id}_{employee_id}_{datetime_iso}
```

**Implementación**:
```python
@staticmethod
async def _handle_time_selection(
    service_id: int,
    employee_id: Optional[int],
    date_str: str,
    time_str: str,
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Genera resumen y solicita confirmación.
    """
    # 1. Obtener datos del servicio
    # 2. Obtener datos del empleado (o "Próximo disponible")
    # 3. Parsear fecha y hora a datetime
    # 4. Calcular hora de finalización (datetime + duration)
    # 5. Formatear mensaje de resumen empático
    # 6. Crear botones de confirmación
    # 7. Codificar datetime en callback_data
```

**4.5. Implementar `_handle_confirmation()` - Creación con Validación**

**Flujo Nuevo**:
```
Confirmación del usuario
    ↓
Obtener o crear Customer
    ↓
Construir AppointmentCreate
    ↓
Llamar AppointmentManagementService.create_appointment()
    ↓
Manejar errores:
    - Slot ocupado → Ofrecer alternativas
    - Empleado no disponible → Ofrecer otros empleados
    - Validación fallida → Mensaje empático + restart
    ↓
Éxito:
    - Guardar en Redis context
    - Mensaje de confirmación empático
    - Instrucciones de /mis_citas
```

**Implementación**:
```python
@staticmethod
async def _handle_confirmation(
    service_id: int,
    employee_id: Optional[int],
    datetime_str: str,  # ISO format
    chat_id: int,
    business_id: int,
    send_message_func: Callable
):
    """
    Crea la cita con AppointmentManagementService.
    """
    # 1. Obtener Customer por telegram_chat_id
    # 2. Si no existe, crear Customer básico
    # 3. Construir AppointmentCreate:
    #    - Usar telegram_user first_name/username para client_name
    #    - employee_id puede ser None (auto-asignación)
    # 4. Try: AppointmentManagementService.create_appointment()
    # 5. Except ValueError as e:
    #    - Parsear tipo de error
    #    - Respuesta empática + acción sugerida
    # 6. Success:
    #    - Guardar appointment_id en Redis context
    #    - Mensaje de éxito con detalles
    #    - Ofrecer comandos útiles (/mis_citas)
```

**4.6. Refactorizar `handle_callback_query()` - Nuevos Callbacks**

Actualizar parsing de callbacks para manejar:
```python
# Formato: apt_employee_{employee_id}_{service_id}
# Formato: apt_any_{service_id}  (cualquier empleado)
# Formato: apt_date_{date_iso}_{service_id}_{employee_id_or_any}
# Formato: apt_time_{service_id}_{employee_id_or_any}_{date_iso}_{time}
# Formato: apt_confirm_{service_id}_{employee_id_or_any}_{datetime_iso}
```

**Criterios de Validación**:
- [ ] Flujo completo funciona de servicio → confirmación
- [ ] Validación real de slots previene doble reserva
- [ ] Auto-asignación de empleado funciona correctamente
- [ ] Mensajes empáticos en cada etapa
- [ ] Manejo de errores muestra alternativas útiles
- [ ] Citas se crean correctamente en DB

---

### **FASE 5: Integración en Pipeline RAG**
**Duración estimada**: 4-5 horas  
**Objetivo**: Integrar contexto de empleados/disponibilidad en conversaciones naturales

#### **Tareas**:

**5.1. Implementar `_build_employee_context()` en `rag_service.py`**
```python
def _build_employee_context(self, business_id: int, db: Session) -> str:
    """
    Genera contexto resumido de empleados para prompts.
    
    Returns ejemplo:
        NUESTRO EQUIPO:
        • María González (Lashista Experta): Extensiones, Laminado, Lifting de pestañas
        • Ana Pérez (Facialista): Limpieza facial, Microdermoabrasión, Peeling
        • Laura Torres (Manicurista): Manicure, Pedicure, Esmaltado semipermanente
    """
    # 1. Consultar empleados activos
    # 2. Para cada empleado, obtener servicios principales (top 3)
    # 3. Formatear en lista legible
    # 4. Máximo 5 empleados para no saturar prompt
```

**5.2. Implementar `_build_availability_context()` en `rag_service.py`**
```python
def _build_availability_context(self, business_id: int, db: Session) -> str:
    """
    Genera contexto de disponibilidad general para esta semana.
    
    Returns ejemplo:
        DISPONIBILIDAD ESTA SEMANA:
        • Alta disponibilidad: Lunes-Miércoles mañanas
        • Disponibilidad moderada: Jueves-Viernes tardes
        • Baja disponibilidad: Sábados
        • Total de profesionales activos: 3
        • Servicios con más slots: Extensiones de pestañas, Limpieza facial
    """
    # 1. Consultar slots totales disponibles próximos 7 días
    # 2. Agrupar por día de semana
    # 3. Identificar días con mayor/menor disponibilidad
    # 4. Listar servicios con más slots
```

**5.3. Actualizar `query_rag_pipeline()` - Nuevos Prompts**

**System Prompt Actualizado**:
```python
system_prompt = f"""
Eres {persona_description} para {business_name}, un negocio especializado en {business_category}.

CONTEXTO DEL NEGOCIO:
{business_context}

{employee_context}  # NUEVO ⭐

{availability_context}  # NUEVO ⭐

SERVICIOS PRINCIPALES:
{services_summary}

INSTRUCCIONES PARA RESPONDER SOBRE CITAS:

1. MENCIONAR PROFESIONALES CUANDO SEA RELEVANTE:
   - Si preguntan por un servicio específico, menciona quién lo presta
   - Si preguntan por especialización, recomienda al experto
   - Usa nombres propios para humanizar la experiencia

2. INFORMAR DISPONIBILIDAD DE FORMA NATURAL:
   - Si preguntan "cuándo", menciona días/turnos con disponibilidad
   - Prioriza mencionar horarios con alta disponibilidad
   - NO inventes horarios específicos - usa SOLO la info de DISPONIBILIDAD
   
3. INVITAR A AGENDAR PROACTIVAMENTE:
   - Si el cliente muestra interés en un servicio, sugiere agendar
   - Frase sugerida: "¿Te gustaría que te reserve un horario?"
   - Mantén tono conversacional y empático

4. NO MENCIONAR SISTEMA DE PRODUCTOS/ÓRDENES:
   - Enfoque 100% en servicios profesionales
   - No sugerir "agregar al carrito" o "confirmar pedido"
   - Usa vocabulario de servicios: "reservar", "agendar", "coordinar cita"

EJEMPLOS DE RESPUESTAS IDEALES:

Cliente: "Necesito hacerme extensiones de pestañas"
Tú: "¡Perfecto! 😊 María González es nuestra especialista en extensiones, certificada 
en técnica volumen ruso. Tenemos buena disponibilidad esta semana, especialmente 
martes y miércoles por la mañana. ¿Te gustaría que te muestre los horarios disponibles?"

Cliente: "¿Quién hace limpiezas faciales?"
Tú: "Ana Pérez es nuestra facialista experta. Tiene más de 5 años de experiencia y 
ofrece limpieza facial profunda, microdermoabrasión y peelings. Esta semana tiene 
espacios disponibles en las tardes. ¿Quieres conocer más sobre algún tratamiento?"

Cliente: "Cuándo tienen disponible?"
Tú: "Tenemos buena disponibilidad esta semana 😊 Los días con más opciones son 
lunes a miércoles, especialmente en las mañanas. ¿Ya sabes qué servicio te interesa? 
Así puedo mostrarte los horarios específicos con el profesional ideal para ti."

{existing_rag_instructions}
"""
```

**5.4. Actualizar `process_user_message()` en `telegram_service.py`**

**Lógica de Prioridad de Intenciones**:
```python
async def process_user_message(user_message: str, chat_id: int, telegram_user: dict, bot_instance: BotInstance):
    """
    Procesamiento de mensajes con prioridad de intenciones.
    """
    
    # 1. Obtener customer_analysis
    customer_analysis = await customer_analysis_service.analyze_customer_state(
        user_message, conversation_context, chat_id, business_context
    )
    
    intention = customer_analysis.intention.value
    
    # 2. PRIORIDAD ALTA: Intenciones de citas directas
    if intention in ["agendar_cita", "agendar_consulta"]:
        await AppointmentInteractionHandler.handle_appointment_intent(
            user_message, chat_id, business_id, send_message_func, customer_analysis
        )
        return  # No continuar a RAG
    
    # 3. PRIORIDAD MEDIA: Consultas sobre disponibilidad/empleados
    elif intention in ["consultar_disponibilidad", "preferencia_empleado"]:
        # Pasar por RAG CON contexto de empleados/disponibilidad
        rag_response = await rag_service.query_rag_pipeline(
            query=user_message,
            business_id=business_id,
            conversation_context=conversation_context,
            customer_analysis=customer_analysis
        )
        
        # Enviar respuesta RAG
        await send_message_func(chat_id, rag_response)
        
        # AGREGAR botón "Agendar cita"
        await offer_appointment_button(chat_id, bot_instance, context="availability_inquiry")
        return
    
    # 4. PRIORIDAD BAJA: Consultas sobre servicios generales
    elif intention == "consultar_servicios":
        rag_response = await rag_service.query_rag_pipeline(...)
        await send_message_func(chat_id, rag_response)
        
        # Botón "Agendar cita" si menciona servicio específico
        if customer_analysis.suggested_search_terms:
            await offer_appointment_button(chat_id, bot_instance, context="service_inquiry")
        return
    
    # 5. RESTO: Flujo RAG normal
    else:
        rag_response = await rag_service.query_rag_pipeline(...)
        await send_message_func(chat_id, rag_response)
```

**5.5. Implementar `offer_appointment_button()` en `telegram_service.py`**
```python
async def offer_appointment_button(
    chat_id: int,
    bot_instance: BotInstance,
    context: str = "general"
):
    """
    Ofrece botón inline para iniciar agendamiento.
    """
    
    messages = {
        "service_inquiry": "¿Te gustaría reservar una cita para este servicio? 😊",
        "availability_inquiry": "¿Quieres que te muestre los horarios disponibles para agendar? 📅",
        "employee_inquiry": "¿Te gustaría agendar una cita con este profesional? 👤",
        "general": "¿Necesitas agendar una cita? Estoy aquí para ayudarte 😊"
    }
    
    keyboard = [[{
        "text": "📅 Agendar cita",
        "callback_data": "apt_start_flow"
    }]]
    
    await send_message_func(
        chat_id,
        messages.get(context, messages["general"]),
        {"inline_keyboard": keyboard}
    )
```

**5.6. Actualizar `handle_callback_query()` - Callback "apt_start_flow"**
```python
# En telegram_service.py
if callback_data == "apt_start_flow":
    await AppointmentInteractionHandler._start_appointment_flow(
        chat_id, business_id, send_message_func
    )
```

**Criterios de Validación**:
- [ ] Conversaciones naturales sobre empleados funcionan
- [ ] RAG menciona nombres de profesionales cuando es relevante
- [ ] Información de disponibilidad aparece en respuestas
- [ ] Botón "Agendar cita" aparece en contextos apropiados
- [ ] Prioridad de intenciones funciona correctamente
- [ ] No se mencionan productos/órdenes en respuestas sobre servicios

---

### **FASE 5B (OPCIONAL): Gestión Post-Reserva**
**Duración estimada**: 4-5 horas  
**Objetivo**: Comandos para ver, modificar y cancelar citas

#### **Tareas**:

**5B.1. Comando `/mis_citas`**
```python
@staticmethod
async def handle_my_appointments_command(
    chat_id: int,
    business_id: int,
    send_message_func: Callable,
    db: Session
):
    """
    Muestra citas próximas del usuario con opciones.
    """
    # 1. Obtener Customer por chat_id
    # 2. Consultar appointments próximas (status PENDING/CONFIRMED)
    # 3. Ordenar por fecha ascendente
    # 4. Formatear cada cita:
    #    📅 [Servicio] con [Empleado]
    #    🕐 [Fecha y hora] ([Duración])
    #    📍 [Estado]
    # 5. Agregar botones inline por cita:
    #    [✏️ Modificar] [❌ Cancelar]
```

**5B.2. Flujo de Cancelación**
```python
@staticmethod
async def handle_cancel_appointment(
    appointment_id: int,
    chat_id: int,
    send_message_func: Callable,
    db: Session
):
    """
    Cancela cita con confirmación.
    """
    # 1. Obtener appointment
    # 2. Verificar que pertenece al usuario
    # 3. Verificar que can_be_cancelled
    # 4. Mostrar confirmación:
    #    "¿Seguro que deseas cancelar tu cita de [Servicio] el [Fecha]?"
    #    [✅ Sí, cancelar] [❌ No, mantener]
    # 5. Al confirmar:
    #    - Actualizar status = CANCELLED
    #    - Mensaje empático: "Entendido, hemos cancelado tu cita..."
    #    - Ofrecer reagendar
```

**5B.3. Flujo de Reprogramación**
```python
@staticmethod
async def handle_reschedule_appointment(
    appointment_id: int,
    chat_id: int,
    business_id: int,
    send_message_func: Callable,
    db: Session
):
    """
    Reprograma cita (similar a nuevo agendamiento).
    """
    # 1. Obtener appointment original
    # 2. Marcar como RESCHEDULED
    # 3. Iniciar flujo de agendamiento CON:
    #    - Mismo servicio pre-seleccionado
    #    - Mismo empleado sugerido (pero puede cambiar)
    #    - original_appointment_id guardado
    # 4. Al confirmar nueva cita:
    #    - Crear nueva cita con original_appointment_id
    #    - Mensaje: "Perfecto, hemos movido tu cita de [Fecha antigua] a [Fecha nueva]"
```

**5B.4. Recordatorios Automáticos (Futuro - Cron Job)**
```python
# Script: scripts/send_appointment_reminders.py
"""
Envía recordatorios automáticos 24h y 2h antes.

Cron schedule:
- Cada hora: Buscar citas próximas en 2h sin reminder_sent_2h
- Cada 6 horas: Buscar citas próximas en 24h sin reminder_sent_24h
"""
```

**Criterios de Validación**:
- [ ] `/mis_citas` muestra citas correctamente
- [ ] Cancelación funciona con confirmación
- [ ] Reprogramación crea nueva cita y marca antigua como rescheduled
- [ ] Mensajes empáticos en todos los flujos

---

## ✅ Criterios de Aceptación por Fase

### **Fase 1 - Completada cuando:**
- [ ] Empleados se sincronizan automáticamente a ChromaDB
- [ ] Búsqueda semántica de empleados funciona
- [ ] Script de sincronización inicial ejecutado exitosamente

### **Fase 2 - Completada cuando:**
- [ ] Resumen de disponibilidad se genera correctamente
- [ ] Disponibilidad se sincroniza a ChromaDB
- [ ] Búsqueda semántica de disponibilidad funciona

### **Fase 3 - Completada cuando:**
- [ ] Nuevas intenciones se detectan con 90%+ precisión
- [ ] `extract_appointment_preferences()` extrae datos correctamente
- [ ] Tests de intenciones pasan

### **Fase 4 - Completada cuando:**
- [ ] Flujo completo de reserva funciona end-to-end
- [ ] Validación real previene conflictos
- [ ] Auto-asignación de empleados funciona
- [ ] Manejo de errores es empático y útil

### **Fase 5 - Completada cuando:**
- [ ] RAG responde preguntas sobre empleados/disponibilidad
- [ ] Contexto de empleados aparece en prompts
- [ ] Botón "Agendar cita" aparece en contextos apropiados
- [ ] Prioridad de intenciones funciona correctamente

### **Fase 5B (Opcional) - Completada cuando:**
- [ ] `/mis_citas` funciona correctamente
- [ ] Cancelación y reprogramación funcionan
- [ ] Mensajes empáticos en todos los casos

---

## 🚀 Próximos Pasos Inmediatos

### **Paso 1: Setup de Desarrollo** (15 min)
```bash
# Crear branch de desarrollo
git checkout -b feature/phase5-chatbot-appointments

# Verificar que Docker está corriendo
docker-compose up -d

# Verificar acceso a DB y Redis
docker-compose logs app

# Crear carpeta para scripts
mkdir -p scripts

# Preparar logging detallado
# Editar: app/config.py → LOG_LEVEL = "DEBUG"
```

### **Paso 2: Validación de Prerequisitos** (30 min)
- [ ] Verificar que modelos de Fases 1-4 están en DB (employees, employee_services, employee_slots)
- [ ] Verificar que existe al menos 1 business con employees configurados
- [ ] Verificar que `AppointmentManagementService` funciona correctamente
- [ ] Verificar acceso a ChromaDB y colecciones existentes

### **Paso 3: Comenzar Fase 1** (3-4 horas)
- [ ] Implementar `_create_employee_document()`
- [ ] Implementar `sync_employees_to_rag()`
- [ ] Testing inicial con búsquedas semánticas
- [ ] Commit: "Phase 5.1: Employee sync to RAG"

### **Paso 4: Checkpoints de Validación**
Después de cada fase:
1. Testing manual vía Swagger UI y Telegram
2. Logging de resultados en `logs/phase5_progress.md`
3. Demo rápida para validación de negocio
4. Git commit con descripción clara

---

## 📊 Métricas de Éxito Final

### **Métricas Técnicas**
- ✅ 100% de citas agendadas vía chatbot validan correctamente (0 conflictos)
- ✅ Tiempo de respuesta < 2 segundos en cada paso del flujo
- ✅ Tasa de error < 1% en flujo completo
- ✅ Cobertura de sincronización RAG: 100% de empleados activos

### **Métricas de Negocio**
- 📈 Incremento de citas agendadas: +30-50% vs webapp
- 📈 Reducción de mensajes administrativos: -60-80%
- 📈 Tasa de conversión consulta → cita: > 40%
- 📈 Tiempo promedio de agendamiento: < 2 minutos

### **Métricas de UX**
- ⏱️ Mensajes promedio para agendar: < 8
- 👍 Tasa de abandono en flujo: < 10%
- ⭐ Satisfacción con flujo de citas: NPS > 50
- 💬 Calidad de respuestas empáticas: Evaluación manual positiva

---

## 📝 Documentación de Progreso

### **Formato de Commits**
```
Phase 5.X: [Descripción breve]

- Implementado: [lista de métodos/archivos]
- Testing: [resultados clave]
- Pendiente: [bloqueadores o next steps]

Closes #[issue] (si aplica)
```

### **Log de Progreso** (`docs/phase5_progress.md`)
```markdown
# Phase 5 Progress Log

## [Fecha] - Fase X Completada
**Duración**: X horas
**Commits**: [hash]

### Implementado:
- ...

### Testing:
- ...

### Issues:
- ...

### Next:
- ...
```

---

## ✅ Conclusión

Este plan de fases proporciona una **hoja de ruta ejecutable** para la Fase 5, con:

1. **5 Fases secuenciales** bien definidas (+ 1 opcional)
2. **Estimaciones realistas** por fase (16-21 horas total)
3. **Criterios de aceptación claros** para cada fase
4. **Checkpoints de validación** continuos
5. **Enfoque en servicios profesionales** (no productos)
6. **Métricas de éxito medibles**

La implementación será **dirigida por IA (GitHub Copilot)** con validación humana en cada checkpoint, asegurando calidad y alineación con requisitos de negocio.

### **Sincronización de Disponibilidad**
- **No actualizar en tiempo real**: Snapshot diario o semanal es suficiente
- **Granularidad**: "mañanas/tardes disponibles" vs "10:30 disponible"
- **Fallback**: Si slot mostrado ya no está disponible, ofrecer alternativa

### **Manejo de Errores Empáticos**
```python
# Slot ocupado mientras usuario reservaba
"😅 ¡Ups! Ese horario acaba de ser reservado por otro cliente. 
Te muestro las próximas opciones disponibles con [Empleado]:"

# Empleado no disponible
"🤔 [Empleado] no tiene disponibilidad esta semana para [Servicio].
¿Te gustaría ver otros profesionales especializados o probar otra fecha?"

# Sin slots para servicio
"😊 En este momento no tenemos espacios disponibles para [Servicio] 
en los próximos 7 días. ¿Quieres que te notifique cuando haya disponibilidad?"
```

### **Performance**
- **Cache de Disponibilidad**: Redis con TTL de 1 hora
- **Lazy Loading de Empleados**: Solo sincronizar activos
- **Índices de DB**: Ya implementados en modelos

### **Testing**
- **Scripts de Testing Manual**: Ver `test/test_appointment_flow.py`
- **Casos de Uso Reales**:
  1. Reserva exitosa con empleado preferido
  2. Reserva con cualquier empleado disponible
  3. Slot ocupado durante reserva
  4. Consulta de disponibilidad sin reservar
  5. Conversación natural sobre empleados

---

## 🚀 Próximos Pasos Inmediatos

### **Paso 1**: Validar Decisión
- Revisar este plan con stakeholders
- Confirmar Opción A como estrategia
- Aprobar estimación de tiempo

### **Paso 2**: Setup de Desarrollo
- Crear branch `feature/phase5-chatbot-appointments`
- Preparar scripts de sincronización inicial
- Configurar logging detallado para debugging

### **Paso 3**: Comenzar Milestone 1
- Implementar sincronización de empleados a RAG
- Validar que embeddings se generan correctamente
- Testing con búsquedas semánticas de empleados

### **Paso 4**: Iteración y Feedback
- Implementar milestones secuencialmente
- Testing continuo en cada milestone
- Ajustar prompts basado en resultados reales

---

## 📝 Consideraciones de Implementación

### **⚠️ IMPORTANTE: Enfoque en Servicios (No Productos)**

El sistema ha **pivotado completamente a servicios profesionales**. Consideraciones críticas:

#### **1. Deprecar Gradualmente Features de Productos**
- **Sistema de Órdenes**: Mantener funcional pero no expandir
- **Detección de Órdenes**: Baja prioridad vs detección de citas
- **Vocabulario**: Eliminar referencias a "carrito", "pedido", "compra" en prompts nuevos
- **Botones de Orden**: No mostrar en flujos relacionados con servicios

#### **2. Vocabulario Consistente para Servicios**
```python
# USAR:
"reservar una cita"
"agendar un horario"
"coordinar una sesión"
"programar tu visita"

# EVITAR:
"comprar el servicio"
"agregar al carrito"
"confirmar pedido"
"finalizar compra"
```

#### **3. Prioridad en Prompts del RAG**
```python
# Alta prioridad en system prompts:
- Información de empleados (quién presta el servicio)
- Disponibilidad y horarios
- Especialización y certificaciones
- Preparación y seguimiento del servicio

# Baja prioridad (legacy):
- Información de productos físicos
- Stock y variantes
- Envíos y entregas
```

#### **4. Refactorización Futura (Post-Fase 5)**
Después de completar esta fase, considerar:
- [ ] Remover completamente módulo de productos (si clientes no lo usan)
- [ ] Migrar sistema de órdenes a "reservas de paquetes de servicios"
- [ ] Actualizar documentación eliminando referencias a productos
- [ ] Limpiar código legacy de detección de órdenes

---

### **Sincronización de Disponibilidad**
- **No actualizar en tiempo real**: Snapshot diario es suficiente para conversaciones naturales
- **Granularidad apropiada**: "mañanas/tardes disponibles" en RAG vs slots exactos en callbacks
- **Fallback elegante**: Si slot mostrado ya no está disponible, ofrecer alternativa sin fricción
- **TTL en Redis**: Cache de disponibilidad con TTL de 1 hora para performance

### **Manejo de Errores Empáticos**

#### **Principios**:
1. **Nunca culpar al cliente**: "Ese horario ya no está disponible" vs "Ese horario ya fue tomado"
2. **Siempre ofrecer alternativa**: No solo informar el error, sino proponer solución
3. **Mantener tono conversacional**: Usar emojis apropiados, lenguaje natural
4. **Preservar contexto**: No reiniciar el flujo, continuar desde donde quedó

#### **Plantillas de Mensajes**:
```python
# Slot ocupado mientras usuario reservaba
"😅 ¡Ups! Ese horario acaba de ser reservado por otro cliente. 
Te muestro las próximas opciones disponibles con {employee_name}:"
[Botones de horarios alternativos]

# Empleado no disponible
"🤔 {employee_name} no tiene disponibilidad esta semana para {service_name}.
¿Te gustaría ver otros profesionales especializados o probar otra fecha?"
[Botón: Ver otros profesionales] [Botón: Ver próxima semana]

# Sin slots para servicio en próximos 7 días
"😊 En este momento no tenemos espacios disponibles para {service_name} 
en los próximos 7 días. ¿Quieres que te notifique cuando haya disponibilidad 
o prefieres ver servicios similares?"
[Botón: Notificarme] [Botón: Ver similares]

# Error de validación (cliente sin teléfono)
"Para confirmar tu cita necesitamos tu número de teléfono 📱
¿Podrías compartirlo? Lo usaremos solo para recordatorios de tu cita."
[Esperar respuesta de texto con número]

# Error inesperado del sistema
"😅 Hubo un problema técnico al procesar tu reserva. 
Nuestro equipo ya fue notificado. ¿Quieres intentar de nuevo o prefieres 
que te contactemos directamente?"
[Botón: Intentar de nuevo] [Botón: Contacto directo]
```

### **Performance y Optimización**
- **Cache de Disponibilidad**: Redis con TTL de 1 hora para disponibilidad general
- **Lazy Loading de Empleados**: Solo sincronizar empleados activos a ChromaDB
- **Índices de DB**: Ya implementados en modelos (verificar en cada query)
- **Batch Operations**: Al sincronizar, procesar en lotes de 50 empleados
- **Logging Selectivo**: DEBUG en desarrollo, INFO en producción

### **Testing Estratégico**

#### **Scripts de Testing Manual** (crear en `test/`):
1. **`test_appointment_intentions.py`**: Validar detección de intenciones
2. **`test_employee_sync.py`**: Validar sincronización RAG de empleados
3. **`test_availability_summary.py`**: Validar generación de resumen
4. **`test_full_appointment_flow.py`**: Flujo end-to-end completo

#### **Casos de Uso Críticos**:
1. ✅ Reserva exitosa con empleado preferido
2. ✅ Reserva con "cualquier empleado disponible" (auto-asignación)
3. ✅ Slot ocupado durante reserva (manejar race condition)
4. ✅ Consulta de disponibilidad sin reservar (solo información)
5. ✅ Conversación natural sobre empleados ("quién hace extensiones?")
6. ✅ Cliente sin datos completos (solicitar teléfono/nombre)
7. ✅ Empleado inactivo (no mostrar en opciones)
8. ✅ Servicio sin empleados asignados (mensaje empático)

---

## 📊 Métricas de Éxito

### **Métricas Técnicas**
- ✅ 100% de citas agendadas vía chatbot validan correctamente
- ✅ 0 conflictos de horarios (doble reserva)
- ✅ Tiempo de respuesta < 2 segundos en cada paso
- ✅ Tasa de error < 1% en flujo completo

### **Métricas de Negocio**
- 📈 Incremento de citas agendadas (vs. formulario web)
- 📈 Reducción de mensajes administrativos manuales
- 📈 Aumento en satisfacción del cliente (NPS)
- 📈 Tasa de conversión de consulta → cita > 40%

### **Métricas de UX**
- ⏱️ Tiempo promedio de agendamiento < 2 minutos
- 👍 Tasa de abandono < 10%
- 💬 Mensajes promedio para agendar < 8
- ⭐ Calidad de respuestas empáticas (evaluación manual)

---

## 🎨 Ejemplo de Conversación Ideal (Opción A)

```
👤 Usuario: Hola, quiero hacerme extensiones de pestañas

🤖 Bot: ¡Hola! 😊 Qué bueno que nos contactas. Te cuento que tenemos 
       especialistas certificadas en extensiones de pestañas. María 
       González es experta en técnica volumen ruso y tiene disponibilidad 
       esta semana. ¿Te gustaría conocer más sobre el servicio o directamente 
       agendar una cita?

👤 Usuario: ¿Cuánto cuesta?

🤖 Bot: Nuestras extensiones de pestañas tienen un costo de $45 y la 
       sesión dura aproximadamente 90 minutos. Incluye diseño personalizado 
       según la forma de tus ojos y cuidado post-tratamiento. 
       [Botón: Agendar cita]

👤 Usuario: Cuándo tiene disponible María?

🤖 Bot: María tiene disponibilidad esta semana:
       • Martes: mañana y tarde
       • Jueves: solo por la tarde
       • Viernes: mañana
       
       ¿Quieres que te muestre los horarios específicos?

👤 Usuario: Sí, dame horarios para el martes

🤖 Bot: [Inicia flujo de callbacks]
       Perfecto! Te muestro los horarios disponibles para el martes 
       con María:
       
       [Botón: 9:00 AM] [Botón: 11:00 AM]
       [Botón: 2:00 PM] [Botón: 4:00 PM]
       [Botón: ⬅️ Ver otro día]

👤 Usuario: [Selecciona 11:00 AM]

🤖 Bot: Excelente! 🎉
       
       📋 Resumen de tu cita:
       • Servicio: Extensiones de pestañas
       • Profesional: María González
       • Fecha: Martes 12 de noviembre
       • Hora: 11:00 AM
       • Duración: 90 minutos
       • Precio: $45
       
       ¿Confirmas tu reserva?
       
       [Botón: ✅ Confirmar] [Botón: ❌ Cancelar]

👤 Usuario: [Confirmar]

🤖 Bot: 🎉 ¡Listo! Tu cita está confirmada.
       
       Te esperamos el martes 12 de noviembre a las 11:00 AM 
       con María González para tus extensiones de pestañas.
       
       📱 Te enviaremos recordatorios:
       • 24 horas antes
       • 2 horas antes
       
       Si necesitas modificar o cancelar, escríbeme /mis_citas
       
       ¿Hay algo más en lo que pueda ayudarte? 😊
```

---

## ✅ Conclusión

Este plan proporciona una hoja de ruta clara para integrar completamente el sistema multi-empleado en el chatbot de Telegram, manteniendo la filosofía conversacional y empática del sistema actual.

**Opción A (Recomendada)** ofrece el mejor balance entre experiencia de usuario, complejidad técnica y retorno de inversión, con una estimación realista de 16-21 horas de desarrollo.

La implementación secuencial por milestones permite validación continua y ajustes basados en resultados reales, minimizando riesgos y maximizando calidad.
