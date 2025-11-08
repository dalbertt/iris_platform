# CONTEXTO DEL PROYECTO: Telegram SaaS Platform - Implementación de Sistema de Servicios

## 🎯 OBJETIVO PRINCIPAL
Implementar un sistema completo de gestión de servicios integrado con RAG para negocios que brindan servicios (lashistas, peluquerías, asesorías, etc.) manteniendo la arquitectura multi-tenant existente.

## 📋 ARQUITECTURA ACTUAL
- **Backend**: FastAPI + Python 3.11 + PostgreSQL + Redis + ChromaDB
- **AI**: LangChain + OpenAI (GPT-4o-mini) + text-embedding-3-small
- **Multi-tenancy**: Aislamiento por business_id en PostgreSQL y ChromaDB collections separadas
- **RAG existente**: Productos + knowledge documents sincronizados automáticamente

## 🛠️ PLAN DE DESARROLLO ESTRUCTURADO

### **FASE 1: Modelos de Base de Datos [PRIORITARIO]**
**Objetivo**: Crear foundation sólida para servicios
**Entregables**:
- [ ] Modelo `Service` con campos: name, description, duration_minutes, price, category, tags, business_id
- [ ] Modelo `BusinessSchedule` básico para horarios (opcional en esta fase)
- [ ] Migración Alembic que mantenga compatibilidad con datos existentes
- [ ] Validación de relaciones Business → Services

**Criterios de Éxito**:
- Servicios se crean/consultan correctamente via SQLAlchemy
- Migración ejecuta sin errores en base existente
- Aislamiento multi-tenant funciona (business_id correctamente aplicado)

### **FASE 2: Integración RAG Automática [CRÍTICO]**
**Objetivo**: Sincronización automática servicios ↔ ChromaDB
**Entregables**:
- [ ] Método `_create_service_document()` optimizado para embeddings
- [ ] Método `sync_service_to_vector_db()` con manejo de errores
- [ ] Auto-sync en CRUD operations (crear/actualizar/eliminar servicio)
- [ ] Testing de retrieval con queries naturales sobre servicios

**Criterios de Éxito**:
- Servicio creado en PostgreSQL → automáticamente disponible en RAG
- Queries como "¿qué servicios ofrecen?" retornan información correcta
- Performance acceptable (< 2 segundos para sync)

### **FASE 3: WebApp de Gestión [FUNCIONAL]**
**Objetivo**: Interfaz admin para gestión de servicios
**Entregables**:
- [ ] Template `services/manage.html` con formulario de creación
- [ ] Vista listado de servicios con edición inline
- [ ] Validación frontend + feedback visual
- [ ] Integración con API endpoints

**Criterios de Éxito**:
- Admin puede crear/editar servicios via web sin errores
- Cambios se reflejan inmediatamente en bot RAG
- UI intuitiva y responsive

### **FASE 4: API REST Completa [BACKEND]**
**Objetivo**: Endpoints robustos para todas las operaciones
**Entregables**:
- [ ] `/api/v1/services/` CRUD completo con Pydantic schemas
- [ ] Validación de business ownership y permissions
- [ ] Error handling y status codes apropiados
- [ ] Documentación Swagger actualizada

**Criterios de Éxito**:
- API endpoints funcionan correctamente en /docs
- Validación previene operaciones cross-business
- Responses consistentes con arquitectura existente

### **FASE 5: Comandos Telegram [INTEGRACIÓN]**
**Objetivo**: Gestión de servicios desde Telegram
**Entregables**:
- [ ] Comando `/servicio_agregar` con parsing inteligente
- [ ] Comando `/servicios_listar` con paginación
- [ ] Integración con RAG pipeline existente
- [ ] Admin permissions y validaciones

**Criterios de Éxito**:
- Admin puede gestionar servicios completamente desde Telegram
- Bot responde correctamente sobre servicios via RAG
- Comandos siguen patrones existentes (/producto_agregar)

### **FASE 6: Testing e Integración [VALIDACIÓN]**
**Objetivo**: Validar flujo completo end-to-end
**Entregables**:
- [ ] Test: Webapp → API → DB → RAG → Bot response
- [ ] Test: Telegram command → sync → RAG retrieval
- [ ] Performance testing con múltiples businesses
- [ ] Refinamiento basado en testing

**Criterios de Éxito**:
- Flujo completo funciona sin errores
- Performance acceptable bajo carga
- Cliente champion puede usar el sistema efectivamente

## 🔧 CONSIDERACIONES TÉCNICAS CLAVE

### **Patrones a Seguir**:
- **Auto-sync Pattern**: Como productos, servicios deben sincronizar automáticamente a ChromaDB
- **Multi-tenant Isolation**: business_id en todas las queries y operations
- **Error Handling**: Graceful fallbacks si ChromaDB falla
- **Logging Pattern**: `_logger = logging.getLogger(__name__)` en todos los servicios

### **Archivos Principales a Modificar**:
- `app/models/` → Nuevos modelos Service, BusinessSchedule
- `app/services/rag_service.py` → Métodos de sincronización servicios
- `app/templates/` → Nuevos templates para gestión servicios
- `app/api/endpoints/` → Nuevos endpoints REST
- `app/services/telegram_service.py` → Nuevos comandos

### **Testing Strategy**:
- Usar `/docs` Swagger para testing API endpoints
- Cliente champion como early adopter para validation
- Monitorear logs para identificar issues de performance

## 🚨 INSTRUCCIONES PARA EL ASISTENTE

1. **DESARROLLO INCREMENTAL**: Implementar fase por fase, validando cada una antes de continuar
2. **SEGUIR PATRONES EXISTENTES**: Usar como referencia el sistema de productos ya implementado
3. **MANTENER COMPATIBILIDAD**: No romper funcionalidad existente
4. **MULTI-TENANT ALWAYS**: Todo filtrado por business_id sin excepciones
5. **AUTO-SYNC CRITICAL**: Sincronización a ChromaDB debe ser automática y confiable

## 🎯 PRIMERA TAREA
Comenzar con **FASE 1: Modelos de Base de Datos**. Crear el modelo Service siguiendo los patrones existentes en `app/models/product.py` pero optimizado para servicios en lugar de productos físicos.

**¿Listo para empezar con la Fase 1?**