# CONTEXTO DEL PROYECTO: Telegram SaaS Platform - Sistema de Gestión de Citas

## 🎯 OBJETIVO PRINCIPAL
Implementar un sistema completo de gestión de citas que se integre con el análisis de embudo de ventas existente, permitiendo a los admins gestionar horarios disponibles vía webapp y a los clientes solicitar citas a través de conversaciones inteligentes sin modificar los prompts de análisis del cliente que ya funcionan exitosamente.

## 📋 ARQUITECTURA ACTUAL QUE SE MANTIENE
- **Sistema de análisis del cliente**: CustomerAnalysisService y prompts NO se modifican
- **Embudo de ventas**: Etapas (AWARENESS → EDUCATION → EVALUATION → NEGOTIATION → ACTION) se mantienen
- **Personas del asistente**: (EXPLORADOR → GUIA → CONSULTOR → NEGOCIADOR → SOCIO) se conservan
- **RAG Pipeline**: Se extiende para incluir información de disponibilidad de citas
- **Multi-tenancy**: Aislamiento por business_id se mantiene

## 🛠️ PLAN DE DESARROLLO ESTRUCTURADO

### **FASE 1: Modelos de Citas con Herencia de Horarios [FOUNDATION]**
**Objetivo**: Crear base sólida para gestión de citas con configuración simplificada
**Entregables**:
- [ ] Modelo `Appointment` (id, business_id, service_id, user_id, datetime, status, notes)
- [ ] Modelo `ServiceSchedule` OPCIONAL (hereda de BusinessSchedule por defecto)
- [ ] Modelo `AppointmentStatus` enum (PENDING, CONFIRMED, CANCELLED, COMPLETED, NO_SHOW)
- [ ] Sistema de auto-generación de slots basado en duración del servicio
- [ ] Migración Alembic compatible con datos existentes

**Criterios de Éxito**:
- Servicios heredan horarios del negocio automáticamente
- Solo servicios especiales requieren configuración custom
- Sistema existente de servicios NO se afecta
- Multi-tenancy funciona (business_id en todas las operaciones)

### **FASE 2: Extensión Mínima del Sistema de Análisis [CUSTOMER ANALYSIS]**
**Objetivo**: Agregar detección de citas manteniendo empatía del sistema actual
**Entregables**:
- [ ] Agregar `AGENDAR_CITA` a CustomerIntention enum (única modificación)
- [ ] Extender prompt de análisis con 2-3 líneas sobre detección de citas
- [ ] Mantener TODAS las etapas y personas existentes sin cambios
- [ ] Testing para confirmar que análisis empático se preserva

**Criterios de Éxito**:
- Sistema detecta intención de citas SIN cambiar análisis de embudo
- Empatía y progresión natural del cliente se mantienen
- Confidence scores y risk factors funcionan igual que antes

### **FASE 3: Integración RAG para Disponibilidad [RAG ENHANCEMENT]**
**Objetivo**: Sincronizar información de disponibilidad automáticamente
**Entregables**:
- [ ] Método `_create_availability_document()` en rag_service.py
- [ ] Extensión de `_create_service_document()` para incluir disponibilidad
- [ ] Auto-sync de disponibilidad cuando se crean/cancelan citas
- [ ] Respuestas contextuales por persona (EXPLORADOR empático, SOCIO directo)

**Criterios de Éxito**:
- Queries como "¿cuándo tienen disponible?" retornan horarios reales
- Información se actualiza automáticamente sin intervención manual
- Respuestas de disponibilidad varían según etapa del embudo

### **FASE 4: WebApp de Gestión Simplificada [ADMIN INTERFACE]**
**Objetivo**: Interfaz admin intuitiva con configuración mínima
**Entregables**:
- [ ] Template `appointments/manage.html` con calendario visual
- [ ] Configuración simple: "Usar horarios del negocio" vs "Horarios específicos"
- [ ] Vista de citas pendientes/confirmadas con acciones rápidas
- [ ] Auto-generación de slots disponibles basada en duración
- [ ] Gestión de excepciones (días no laborables, vacaciones)

**Criterios de Éxito**:
- Admin configura horarios en menos de 5 minutos
- Cambios se reflejan inmediatamente en conversaciones bot
- UI intuitiva siguiendo patrones de webapp existente

### **FASE 5: API REST para Citas [BACKEND COMPLETO]**
**Objetivo**: Endpoints robustos para operaciones de citas
**Entregables**:
- [ ] `/api/v1/appointments/` CRUD completo con validaciones
- [ ] `/api/v1/appointments/availability/{service_id}` para consultar slots
- [ ] `/api/v1/appointments/book` para confirmar citas desde conversación
- [ ] Validación automática de conflictos y doble booking
- [ ] Notificaciones automáticas via Telegram (confirmación, recordatorios)

**Criterios de Éxito**:
- API permite gestión completa manteniendo multi-tenancy
- Validaciones previenen conflictos automáticamente
- Integración fluida con flujo de conversación

### **FASE 6: Integración Flujo de Ventas Empático [SALES OPTIMIZATION]**
**Objetivo**: Optimizar conversión manteniendo naturalidad del proceso
**Entregables**:
- [ ] Botón "Agendar Cita" solo en respuestas de persona SOCIO
- [ ] Información de disponibilidad contextual para todas las personas
- [ ] Recordatorios automáticos 24h antes de cita
- [ ] Post-cita: seguimiento empático para servicios adicionales
- [ ] Métricas de conversión de conversación → cita → servicio

**Criterios de Éxito**:
- Sistema de citas aumenta conversión sin forzar ventas
- Flujo natural desde intención hasta cita confirmada
- Cliente se siente acompañado, no presionado

## 🔧 CONSIDERACIONES TÉCNICAS CLAVE

### **Principios de Diseño**:
- **ZERO CHANGES to CustomerAnalysisService**: Análisis del cliente se mantiene intacto
- **Extension Pattern**: Nuevas funcionalidades extienden, no modifican
- **RAG Enhancement**: Información de citas se integra a contexto existente
- **Separation of Concerns**: AppointmentIntentService separado de customer analysis

### **Archivos Principales a Crear/Modificar**:
```
app/models/
├── appointment.py                   # Nuevo
├── service_schedule.py             # Nuevo (opcional, herencia)
└── [existing models]               # Sin cambios

app/services/
├── appointment_service.py          # Nuevo - lógica de negocio citas
├── rag_service.py                  # Extender - availability sync
└── customer_analysis_service.py    # CAMBIO MÍNIMO - agregar 1 intención

app/api/endpoints/
├── appointments.py                 # Nuevo
└── [existing endpoints]            # Sin cambios

app/templates/
├── appointments/                   # Nuevo directorio
│   ├── manage.html                # Gestión simplificada
│   └── calendar.html              # Vista calendario
└── [existing templates]           # Sin cambios
```

### **Integración con Sistema Existente**:
- **CustomerStage.ACTION + AssistantPersona.SOCIO**: Momento ideal para mostrar botón "Agendar Cita"
- **CustomerIntention.AGENDAR_CITA**: Nueva intención (única modificación al análisis)
- **RAG Context**: Disponibilidad se incluye en contexto para todas las personas
- **Conversation Flow**: Solicitud de cita sigue flujo natural del embudo
- **BusinessSchedule**: Base para herencia automática de horarios

### **Configuración Simplificada para Admins**:
```
Paso 1: Configurar horarios del negocio (ya existe en BusinessSchedule)
Paso 2: Para cada servicio → "Usar horarios del negocio" [DEFAULT]
Paso 3: Solo servicios especiales → "Configurar horarios específicos"
Paso 4: Sistema auto-genera slots basado en duración del servicio
```

### **Estrategia de Testing**:
- Validar que análisis del cliente NO cambia con nueva funcionalidad
- Testing end-to-end: webapp → availability sync → bot response → booking
- Cliente champion para validar flujo completo de agendamiento

## 🚨 INSTRUCCIONES CRÍTICAS PARA EL ASISTENTE

1. **MINIMAL CHANGES to CustomerAnalysisService**: Solo agregar 1 nueva intención `AGENDAR_CITA`
2. **NEVER MODIFY Customer Journey Prompts**: Embudo de ventas se mantiene 99% intacto
3. **WEBAPP-FIRST APPROACH**: Gestión principal via webapp, no comandos Telegram
4. **HERENCIA DE HORARIOS**: BusinessSchedule como base, ServiceSchedule solo si necesario
5. **APPOINTMENT INTENT as EXTENSION**: Detección de citas como extensión del análisis actual

### **Momento de Mostrar Botón "Agendar Cita"**:
```python
# En respuesta final, DESPUÉS del análisis
if customer_analysis.recommended_persona == AssistantPersona.SOCIO:
    # Cliente listo para acción - mostrar botón agendar
    show_appointment_button = True
elif customer_analysis.intention == CustomerIntention.AGENDAR_CITA:
    # Cliente pidió cita explícitamente - incluir disponibilidad en respuesta
    include_availability_in_response = True
```

### **Flujo de Configuración Simplificado**:
```python
# DEFAULT: Herencia automática
service.use_business_schedule = True  # 90% de servicios

# EXCEPCIÓN: Solo si necesario
service.use_business_schedule = False  # Servicios especiales
service.custom_schedule = ServiceSchedule(...)  # Configuración específica
```

### **Cambio Mínimo en Customer Analysis**:
```python
# ÚNICA MODIFICACIÓN al enum existente:
class CustomerIntention(Enum):
    # ... todas las intenciones existentes se mantienen ...
    AGENDAR_CITA = "agendar_cita"  # Nueva línea SOLAMENTE
```

## 🎯 PRIMERA TAREA
Comenzar con **FASE 1: Modelos de Citas con Herencia de Horarios**. Crear los modelos Appointment y ServiceSchedule (opcional) siguiendo los patrones existentes pero optimizados para gestión simplificada de citas profesionales.

**Criterio de Éxito Fase 1**: 
- Poder crear una cita via SQLAlchemy sin afectar funcionalidad existente
- Servicios heredan automáticamente horarios de BusinessSchedule
- Solo servicios especiales requieren configuración custom

**¿Listo para empezar con la Fase 1 de Modelos Optimizados?**