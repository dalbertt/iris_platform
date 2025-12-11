# Plan de Mejora del Sistema RAG - Fase 1

## Contexto del Problema

### Problema Identificado
Cuando los usuarios hacen preguntas generales sobre los servicios del negocio (ej: "¿Qué servicios ofrecen?"), el sistema solo menciona **5 servicios aleatorios** en lugar de proporcionar una visión general completa de TODOS los servicios disponibles.

**Ejemplo del problema:**
```
Usuario: "¿Qué servicios tienen?"
Respuesta actual: "Tenemos corte de cabello ($25), tinte ($60), manicure ($20), 
                   depilación ($15) y masaje facial ($30)"
Respuesta esperada: "Ofrecemos servicios en 5 categorías:
                     - Cabello: corte, tinte, mechas, keratina (4 servicios)
                     - Uñas: manicure, pedicure, esmaltado (3 servicios)
                     - Belleza facial: masaje, limpieza, botox (3 servicios)
                     - Depilación: cera, láser (2 servicios)
                     - Masajes: relajante, descontracturante (2 servicios)
                     Total: 14 servicios disponibles. Precios desde $15 hasta $80."
```

---

## Diagnóstico Técnico

### Causas Raíz

1. **Limitación de `k` (número de documentos recuperados)**
   - Configuración actual: `k=8` en `retrieval_strategy.py` para `consultar_servicios`
   - Cada servicio es un documento separado en ChromaDB
   - Si hay 20 servicios, solo se recuperan 8 al azar basado en similitud semántica

2. **Falta de documento "catálogo completo"**
   - No existe un documento que agrupe TODOS los servicios
   - Cada servicio vive aislado en su propio documento
   - No hay visión "big picture" del negocio

3. **Documento `business` muy básico**
   - `_create_business_document()` solo incluye: nombre, email, teléfono, dirección
   - NO menciona qué servicios ofrece el negocio
   - Desperdicia una oportunidad de contexto general

4. **Formato de respuesta limitado**
   - `_format_context_documents()` muestra máximo 3 servicios (`[:3]`)
   - No agrupa servicios por categoría
   - No proporciona resumen cuantitativo

---

## Solución: Fase 1 - Quick Wins (4-5 horas)

### Objetivos
- ✅ Resolver el 80% del problema con cambios mínimos
- ✅ Sin complejidad técnica adicional
- ✅ Mantenible a largo plazo
- ✅ Implementación inmediata (1 día de trabajo)

---

### Mejora 1.1: Crear Documento de Catálogo Completo

**Tiempo estimado:** 2-3 horas

#### Descripción
Crear un nuevo tipo de documento especial (`catalog_summary`) que contenga la lista COMPLETA de servicios agrupados por categoría. Este documento se genera automáticamente cada vez que se actualiza un servicio.

#### Implementación

**Archivo:** `app/services/rag_service.py`

**Nuevo método:**
```python
def _create_catalog_summary_document(self, business_id: int, db_session) -> str:
    """
    Genera documento sintético con lista COMPLETA de servicios agrupados por categoría.
    Este documento es ideal para responder preguntas generales tipo "¿qué servicios ofrecen?"
    
    Args:
        business_id: ID del negocio
        db_session: Sesión de base de datos
    
    Returns:
        str: Documento formateado con catálogo completo
    """
    from app.models.service import Service, ServiceStatus
    
    # Obtener TODOS los servicios activos del negocio
    services = db_session.query(Service).filter(
        Service.business_id == business_id,
        Service.status == ServiceStatus.ACTIVE
    ).order_by(Service.category, Service.name).all()
    
    if not services:
        return "Este negocio aún no tiene servicios registrados."
    
    # Agrupar servicios por categoría
    services_by_category = {}
    for service in services:
        category = service.category.value
        if category not in services_by_category:
            services_by_category[category] = []
        services_by_category[category].append(service)
    
    # Construir documento
    doc_sections = [
        "📋 CATÁLOGO COMPLETO DE SERVICIOS",
        f"Total de servicios disponibles: {len(services)}",
        ""
    ]
    
    # Listar servicios por categoría
    for category, category_services in services_by_category.items():
        category_name = category.replace("_", " ").title()
        doc_sections.append(f"\n📂 CATEGORÍA: {category_name} ({len(category_services)} servicio{'s' if len(category_services) > 1 else ''})")
        
        for service in category_services:
            # Información básica del servicio
            service_line = f"  • {service.name} - ${service.price}"
            
            # Agregar duración si está disponible
            if service.duration_minutes:
                service_line += f" ({service.duration_minutes} min)"
            
            # Indicar si tiene variantes
            if service.variants and len(service.variants) > 0:
                service_line += f" [{len(service.variants)} variantes]"
            
            # Indicar si es destacado
            if service.is_featured:
                service_line += " ⭐"
            
            doc_sections.append(service_line)
    
    # Agregar información de resumen
    doc_sections.append("\n" + "─" * 50)
    
    # Rangos de precio
    prices = [float(s.price) for s in services]
    doc_sections.append(f"💰 Rango de precios: ${min(prices):.2f} - ${max(prices):.2f}")
    
    # Rangos de duración
    durations = [s.duration_minutes for s in services if s.duration_minutes]
    if durations:
        doc_sections.append(f"⏱️  Rango de duración: {min(durations)} - {max(durations)} minutos")
    
    # Contar servicios que requieren cita
    services_with_appointment = sum(1 for s in services if s.requires_appointment)
    doc_sections.append(f"📅 Servicios que requieren cita previa: {services_with_appointment}/{len(services)}")
    
    # Servicios disponibles online
    services_online = sum(1 for s in services if s.is_available_online)
    if services_online > 0:
        doc_sections.append(f"💻 Servicios disponibles online: {services_online}")
    
    return "\n".join(doc_sections)
```

**Nuevo método para sincronización:**
```python
def sync_catalog_summary_to_vector_db(self, business_id: int, db_session):
    """
    Sincroniza/actualiza el documento de catálogo completo al vector DB.
    Debe llamarse cada vez que se crea/actualiza/elimina un servicio.
    
    Args:
        business_id: ID del negocio
        db_session: Sesión de base de datos
    """
    _logger.info(f"Sincronizando catálogo completo del negocio {business_id}...")
    
    # Usar collection de "business" para documentos sintéticos del negocio
    vector_store = self.get_vector_store(business_id, doc_type="business")
    
    if not vector_store:
        _logger.warning(f"No se encontró vector store para negocio {business_id}")
        return None
    
    try:
        # Eliminar versión anterior del catálogo si existe
        existing_docs = vector_store.get(
            where={"$and": [
                {"business_id": {"$eq": business_id}}, 
                {"type": {"$eq": "catalog_summary"}}
            ]}
        )
        
        if existing_docs and existing_docs['ids']:
            vector_store.delete(ids=existing_docs['ids'])
            _logger.info(f"Eliminada versión anterior del catálogo")
        
        # Crear nuevo documento de catálogo
        doc_text = self._create_catalog_summary_document(business_id, db_session)
        
        metadata = {
            "type": "catalog_summary",
            "business_id": business_id,
            "doc_category": "overview",  # Para identificar queries generales
        }
        
        document = Document(
            page_content=doc_text,
            metadata=metadata
        )
        
        # Agregar al vector store (NO usar text splitter - mantener completo)
        vector_store.add_documents([document])
        _logger.info(f"✅ Catálogo completo sincronizado para negocio {business_id}")
        
    except Exception as e:
        _logger.error(f"Error sincronizando catálogo del negocio {business_id}: {e}")
```

**Modificar método `sync_service_to_vector_db`:**
```python
def sync_service_to_vector_db(self, service):
    """Sincroniza un servicio individual al vector DB"""
    # ... código existente ...
    
    # AL FINAL del método, agregar:
    # Actualizar catálogo completo cada vez que cambia un servicio
    try:
        from ..database import get_database
        db_session = next(get_database())
        self.sync_catalog_summary_to_vector_db(service.business_id, db_session)
        db_session.close()
    except Exception as e:
        _logger.warning(f"No se pudo actualizar catálogo completo: {e}")
```

**Beneficio:**
- Ahora existe un documento "maestro" con TODOS los servicios
- Se actualiza automáticamente cada vez que hay cambios
- Ideal para responder preguntas generales

---

### Mejora 1.2: Enriquecer Documento `business`

**Tiempo estimado:** 1 hora

#### Descripción
Mejorar `_create_business_document()` para incluir resumen de servicios por categoría, sin listar todos los detalles (eso está en `catalog_summary`).

#### Implementación

**Archivo:** `app/services/rag_service.py`

**Modificar método existente:**
```python
def _create_business_document(self, business: Business, db_session=None) -> str:
    """
    Convierte un negocio a texto para embeddings.
    Ahora incluye resumen de servicios por categoría.
    
    Args:
        business: Modelo Business de SQLAlchemy
        db_session: Sesión de base de datos (opcional)
    """
    doc_sections = [
        f"🏪 NEGOCIO: {business.name}",
        f"🏷️  Tipo: {business.business_type.value.replace('_', ' ').title()}",
    ]
    
    # Información básica
    if business.description:
        doc_sections.append(f"📝 Descripción: {business.description}")
    
    if business.address:
        doc_sections.append(f"📍 Ubicación: {business.address}")
    
    if business.phone:
        doc_sections.append(f"📞 Teléfono: {business.phone}")
    
    if business.email:
        doc_sections.append(f"📧 Email: {business.email}")
    
    # NUEVO: Agregar resumen de servicios
    if db_session:
        from app.models.service import Service, ServiceStatus
        
        services = db_session.query(Service).filter(
            Service.business_id == business.id,
            Service.status == ServiceStatus.ACTIVE
        ).all()
        
        if services:
            doc_sections.append(f"\n🔧 RESUMEN DE SERVICIOS ({len(services)} total):")
            
            # Agrupar por categoría y contar
            categories = {}
            for svc in services:
                cat = svc.category.value.replace("_", " ").title()
                categories[cat] = categories.get(cat, 0) + 1
            
            # Listar categorías
            for cat, count in sorted(categories.items()):
                doc_sections.append(f"  • {cat}: {count} servicio{'s' if count > 1 else ''}")
            
            # Rangos de precio
            prices = [float(s.price) for s in services]
            doc_sections.append(f"\n💰 Precios desde ${min(prices):.2f} hasta ${max(prices):.2f}")
    
    # Horarios (si existen)
    if business.business_schedules and len(business.business_schedules) > 0:
        doc_sections.append("\n🕐 HORARIOS:")
        for schedule in business.business_schedules[:3]:  # Mostrar primeros 3 días
            day = self._get_day_name_spanish(schedule.day_of_week)
            doc_sections.append(f"  • {day}: {schedule.open_time} - {schedule.close_time}")
    
    return "\n".join(doc_sections)
```

**Modificar método `sync_business_to_vector_db`:**
```python
def sync_business_to_vector_db(self, business: Business, db_session=None):
    """Sincroniza un negocio al vector DB"""
    vector_store = self.get_vector_store(business.id, doc_type="business")

    if not vector_store:
        return None
    
    # Crear sesión si no se provee
    should_close = False
    if db_session is None:
        from ..database import get_database
        db_session = next(get_database())
        should_close = True

    try:
        # ... código de eliminación de versión anterior ...
        
        # Crear documento para el negocio (AHORA con db_session)
        doc_text = self._create_business_document(business, db_session)
        
        # ... resto del código existente ...
        
    finally:
        if should_close:
            db_session.close()
```

**Beneficio:**
- Documento "business" ahora tiene contexto de QUÉ ofrece el negocio
- Ayuda en preguntas tipo "¿a qué se dedican?" o "¿qué tipo de servicios tienen?"

---

### Mejora 1.3: Aumentar `k` en Preguntas Generales

**Tiempo estimado:** 30 minutos

#### Descripción
Aumentar el número de documentos recuperados (`k`) cuando se detecta una pregunta general sobre servicios. También agregar el nuevo tipo `catalog_summary` a los tipos de documentos buscados.

#### Implementación

**Archivo:** `app/services/retrieval_strategy.py`

**Modificar configuración existente:**
```python
INTENT_RETRIEVAL_MAP: Dict[str, RetrievalConfig] = {
    
    # ... otras configuraciones ...
    
    "consultar_servicios": RetrievalConfig(
        doc_types=["business", "service", "knowledge"],  # Agregar "business" primero
        k=20,  # Aumentar de 8 a 20 para capturar más servicios
        metadata_filters=None,
        boost_keywords=["servicio", "tratamiento", "procedimiento", "ofrecer", "catálogo", "lista"],
        k_distribution={
            "business": 2,   # Catálogo completo + info general
            "service": 15,   # Top 15 servicios más relevantes
            "knowledge": 3   # Documentos complementarios
        }
    ),
    
    "solicitar_info_servicio": RetrievalConfig(
        doc_types=["service", "knowledge", "employee"],
        k=10,  # Aumentar de 8 a 10
        metadata_filters=None,
        boost_keywords=["descripción", "beneficios", "duración", "proceso", "detalle"],
        k_distribution={"service": 5, "knowledge": 3, "employee": 2}
    ),
    
    "pregunta_general": RetrievalConfig(
        doc_types=["business", "knowledge", "service"],  # Priorizar "business"
        k=12,  # Aumentar de 7 a 12
        metadata_filters=None,
        boost_keywords=["información", "acerca", "sobre", "cómo funciona", "qué hacen"],
        k_distribution={"business": 2, "knowledge": 6, "service": 4}
    ),
    
    # ... resto de configuraciones ...
}
```

**Beneficio:**
- Más documentos disponibles para el LLM al generar respuesta
- Mayor probabilidad de capturar el documento `catalog_summary`
- Mejor cobertura en preguntas amplias

---

### Mejora 1.4: Mejorar Formateo de Contexto para Overview

**Tiempo estimado:** 1 hora

#### Descripción
Mejorar `_format_context_documents()` para detectar si hay un documento de catálogo completo y priorizarlo. Aumentar el límite de servicios mostrados.

#### Implementación

**Archivo:** `app/services/rag_service.py`

**Modificar método existente:**
```python
def _format_context_documents(self, context_docs: List[Document]) -> str:
    """
    Formatea documentos de contexto para el prompt de manera clara.
    Prioriza documento catalog_summary si existe.
    """
    if not context_docs:
        return ""
    
    formatted_context = ""
    
    # Separar por tipos de documentos
    catalog_docs = [doc for doc in context_docs if doc.metadata.get("type") == "catalog_summary"]
    service_docs = [doc for doc in context_docs if doc.metadata.get("type") == "service"]
    employee_docs = [doc for doc in context_docs if doc.metadata.get("type") == "employee"]
    knowledge_docs = [doc for doc in context_docs if doc.metadata.get("type") == "knowledge"]
    business_docs = [doc for doc in context_docs if doc.metadata.get("type") == "business"]
    
    # 🆕 PRIORIDAD 1: Si hay catálogo completo, mostrarlo primero
    if catalog_docs:
        formatted_context += "📋 CATÁLOGO COMPLETO:\n"
        formatted_context += catalog_docs[0].page_content + "\n\n"
        
        # Si ya hay catálogo, limitar servicios individuales a solo 3 más destacados
        service_docs = service_docs[:3]
    else:
        # Si NO hay catálogo, mostrar más servicios individuales
        service_docs = service_docs[:8]  # Aumentar de 3 a 8
    
    # PRIORIDAD 2: Información del negocio (si no es el catálogo)
    business_only_docs = [doc for doc in business_docs if doc.metadata.get("type") != "catalog_summary"]
    if business_only_docs:
        formatted_context += "🏪 INFORMACIÓN DEL NEGOCIO:\n"
        formatted_context += business_only_docs[0].page_content + "\n\n"
    
    # PRIORIDAD 3: Servicios individuales
    if service_docs:
        if catalog_docs:
            formatted_context += "🔧 SERVICIOS DESTACADOS:\n"
        else:
            formatted_context += "🔧 SERVICIOS DISPONIBLES:\n"
        
        for doc in service_docs:
            formatted_context += f"• {doc.page_content}\n\n"
    
    # PRIORIDAD 4: Profesionales
    if employee_docs:
        formatted_context += "👥 PROFESIONALES:\n"
        for doc in employee_docs[:5]:  # Aumentar de 3 a 5
            # Extraer solo información clave del empleado
            content_lines = doc.page_content.split('\n')
            if content_lines:
                formatted_context += f"• {content_lines[0]}\n"  # Nombre y rol
                # Agregar servicios si existen
                service_lines = [line for line in content_lines if "🔧 SERVICIOS" in line]
                if service_lines and len(content_lines) > 1:
                    formatted_context += f"  {content_lines[1]}\n"  # Primera línea de servicios
        formatted_context += "\n"
    
    # PRIORIDAD 5: Conocimiento adicional
    if knowledge_docs:
        formatted_context += "📚 INFORMACIÓN ADICIONAL:\n"
        for doc in knowledge_docs[:3]:  # Aumentar de 2 a 3
            formatted_context += f"• {doc.page_content}\n\n"
    
    return formatted_context.strip()
```

**Beneficio:**
- Catálogo completo se muestra primero si existe
- Mayor cantidad de servicios visibles (8 vs 3 anterior)
- Mejor estructura visual para el LLM

---

## Checklist de Implementación

### Paso 1: Modificar `rag_service.py`
- [ ] Agregar método `_create_catalog_summary_document()`
- [ ] Agregar método `sync_catalog_summary_to_vector_db()`
- [ ] Modificar `sync_service_to_vector_db()` para actualizar catálogo
- [ ] Modificar `_create_business_document()` para incluir resumen de servicios
- [ ] Modificar `sync_business_to_vector_db()` para pasar `db_session`
- [ ] Modificar `_format_context_documents()` para priorizar catálogo

### Paso 2: Modificar `retrieval_strategy.py`
- [ ] Actualizar configuración de `consultar_servicios` (k=20)
- [ ] Actualizar configuración de `solicitar_info_servicio` (k=10)
- [ ] Actualizar configuración de `pregunta_general` (k=12)
- [ ] Agregar "business" a `doc_types` en configuraciones relevantes

### Paso 3: Sincronización Inicial
- [ ] Crear script para sincronizar catálogos de todos los negocios existentes:
```python
# scripts/sync_all_catalogs.py
from app.database import get_database
from app.models.business import Business
from app.services.rag_service import rag_service

db = next(get_database())
businesses = db.query(Business).all()

for business in businesses:
    print(f"Sincronizando catálogo de {business.name}...")
    rag_service.sync_catalog_summary_to_vector_db(business.id, db)

print("✅ Todos los catálogos sincronizados")
```

### Paso 4: Testing
- [ ] Probar pregunta: "¿Qué servicios ofrecen?"
- [ ] Probar pregunta: "Muéstrame todos los servicios"
- [ ] Probar pregunta: "¿A qué se dedican?"
- [ ] Verificar que servicios individuales aún funcionan bien
- [ ] Verificar que preguntas específicas no se vean afectadas

---

## Resultados Esperados

### Antes de Fase 1
```
Usuario: "¿Qué servicios tienen?"
Sistema: "Ofrecemos corte de cabello por $25, tinte completo por $60, 
          manicure por $20, depilación con cera por $15 y masaje facial por $30."
```
**Problemas:**
- Solo menciona 5 servicios
- No agrupa por categorías
- No da visión completa

### Después de Fase 1
```
Usuario: "¿Qué servicios tienen?"
Sistema: "¡Tenemos un catálogo completo de 14 servicios profesionales!

📂 CABELLO (4 servicios):
• Corte de dama - $25 (30 min)
• Corte de caballero - $15 (20 min)
• Tinte completo - $60 (120 min)
• Keratina - $80 (180 min)

📂 UÑAS (3 servicios):
• Manicure - $20 (45 min)
• Pedicure - $25 (60 min)
• Esmaltado semipermanente - $15 (30 min)

📂 BELLEZA FACIAL (3 servicios):
• Limpieza profunda - $30 (60 min)
• Masaje facial - $25 (30 min)
• Tratamiento con botox - $70 (90 min)

📂 DEPILACIÓN (2 servicios):
• Depilación con cera - $15 (30 min)
• Depilación láser - $50 (45 min)

📂 MASAJES (2 servicios):
• Masaje relajante - $40 (60 min)
• Masaje descontracturante - $45 (60 min)

Nuestros precios van desde $15 hasta $80. ¿Te interesa algún servicio en particular?"
```
**Mejoras:**
✅ Muestra TODOS los servicios
✅ Agrupados por categoría
✅ Con precios y duraciones
✅ Resumen cuantitativo
✅ Call-to-action al final

---

## Métricas de Éxito

| Métrica | Antes | Después | Meta |
|---------|-------|---------|------|
| Servicios mencionados en queries generales | 5 | Todos (14+) | 100% |
| Agrupación por categorías | ❌ No | ✅ Sí | ✅ |
| Información de rangos de precio | ❌ No | ✅ Sí | ✅ |
| Tiempo de implementación | - | 4-5 horas | ✅ |
| Complejidad agregada | - | Baja | ✅ |

---

## Mantenimiento Post-Implementación

### Automático
- ✅ Catálogo se actualiza cada vez que se crea/modifica/elimina un servicio
- ✅ No requiere sincronización manual

### Manual (solo al desplegar)
- Ejecutar script de sincronización inicial una vez:
```bash
python scripts/sync_all_catalogs.py
```

### Monitoreo
- Verificar logs de sincronización: `"✅ Catálogo completo sincronizado"`
- Si hay errores, revisar: `"Error sincronizando catálogo del negocio"`

---

## Próximos Pasos (Futuro - Fase 2)

Si después de implementar Fase 1 se necesita más precisión, considerar:

1. **Query Classification** - Detectar automáticamente si es pregunta general o específica
2. **Reranking** - Reordenar documentos por relevancia después de retrieval
3. **Metadata Boosting** - Usar tags/keywords para mejorar búsqueda semántica
4. **Chunking Inteligente** - Prevenir que listas se partan en chunks

**Estimación Fase 2:** 12 horas adicionales

---

**Fecha de creación:** 10 de diciembre, 2025  
**Estado:** Planificación completada - Pendiente de implementación  
**Prioridad:** Alta - Resuelve problema crítico de UX
