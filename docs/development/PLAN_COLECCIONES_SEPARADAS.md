# Plan de Implementación: Optimización de ChromaDB con Colecciones Separadas

**Fecha de creación:** 30 de noviembre de 2025  
**Branch objetivo:** `feature/vector-store-optimization`  
**Estimación:** 1-2 días (EXPRESS MODE)  
**Prioridad:** MEDIA (Pre-launch optimization)  
**Riesgo:** BAJO (no hay data de producción que migrar)

---

## ⚡ VERSIÓN EXPRESS (1-2 días)

**Día 1:**
- ✅ Refactoring de rag_service.py (3-4 horas)
- ✅ Testing crítico manual con bot (1 hora)

**Día 2 (opcional):**
- ✅ Ajustes si hay issues
- ✅ Commit y merge

**Testing reducido:**
- Solo 3 flujos críticos de conversación
- No scripts automatizados
- Validación directa en Telegram

---

## 📋 Tabla de Contenidos

1. [Contexto y Justificación](#contexto-y-justificación)
2. [Análisis de Impacto](#análisis-de-impacto)
3. [Arquitectura Objetivo](#arquitectura-objetivo)
4. [Plan de Implementación Fase por Fase](#plan-de-implementación-fase-por-fase)
5. [Checklist de Testing](#checklist-de-testing)
6. [Rollback Plan](#rollback-plan)

---

## 🎯 Contexto y Justificación

### Estado Actual

**Arquitectura Actual (Collection Única):**
```python
# Estructura de directorio
./chroma_db/business_1/
  ├── chroma.sqlite3
  └── collection_business_1/  # UNA sola collection
      ├── services (type="service")
      ├── employees (type="employee")
      ├── knowledge (type="knowledge")
      └── business (type="business")

# Búsqueda actual
vector_store.similarity_search(
    query="extensiones de pestañas",
    k=10,
    filter={"type": "service"}  # Filtra DESPUÉS de buscar
)
```

**Problema:**
- Busca en **TODOS** los documentos del negocio (services + employees + knowledge + business)
- Aplica filtro `type` **POST-búsqueda** (después de calcular similitud de 100+ documentos)
- Índice HNSW único optimizado para todos los tipos mezclados → no especializado

**Ejemplo Real:**
- Business con 50 servicios + 30 empleados + 20 knowledge = **100 documentos**
- Query: "quiero agendar extensiones con Wendy"
- Búsqueda actual: Compara contra 100 documentos → filtra 30 employees → retorna 5
- **200 comparaciones vectoriales para retornar 5 documentos**

### Arquitectura Propuesta

**Colecciones Separadas:**
```python
# Estructura de directorio
./chroma_db/business_1/
  ├── services_1/          # Collection SOLO servicios
  ├── employees_1/         # Collection SOLO empleados
  ├── knowledge_1/         # Collection SOLO knowledge
  └── business_1/          # Collection info del negocio

# Búsqueda propuesta
services_vector_store.similarity_search(
    query="extensiones de pestañas",
    k=5  # Busca SOLO en servicios, sin filtros
)
```

**Beneficio:**
- Busca **DIRECTAMENTE** en la collection relevante
- Índice HNSW especializado por tipo de documento
- **30 comparaciones vectoriales para retornar 5 documentos** (6.6x más rápido)

### Por Qué Ahora

✅ **Pre-launch:** No hay data de producción que migrar  
✅ **2 clientes interesados:** Tiempo suficiente antes del lanzamiento  
✅ **Arquitectura correcta desde día 1:** Evita refactoring costoso futuro  
✅ **Escalabilidad:** Preparado para 50+ clientes desde el inicio

---

## 📊 Análisis de Impacto

### Archivos Afectados (Total: 3 archivos principales)

| Archivo | Líneas Modificadas | Complejidad | Riesgo |
|---------|-------------------|-------------|--------|
| `app/services/rag_service.py` | ~150 líneas | 🔴 ALTA | Medio |
| `app/services/telegram_service.py` | ~20 líneas | 🟡 MEDIA | Bajo |
| `app/services/retrieval_strategy.py` | ~10 líneas | 🟢 BAJA | Bajo |

### Funciones Críticas a Modificar

**rag_service.py:**
1. ✏️ `get_vector_store(business_id)` → `get_vector_store(business_id, doc_type)`
2. ✏️ `create_vector_store(business_id)` → `create_vector_store(business_id, doc_type)`
3. ✏️ `retrieve_from_vector_db(...)` → Lógica multi-collection
4. ✏️ `sync_service_to_vector_db()` → Usar collection específica
5. ✏️ `sync_employee_to_vector_db()` → Usar collection específica
6. ✏️ `sync_knowledge_to_vector_db()` → Usar collection específica
7. ✏️ `remove_*_from_vector_db()` → Usar collection específica (5 métodos)

**telegram_service.py:**
1. ✏️ `handle_normal_conversation()` → Pasar doc_type al retrieve

**retrieval_strategy.py:**
1. 📚 Revisar configs (probablemente no requiere cambios, solo documentación)

### Performance Esperada

**Escenario 1: Business pequeño (30 docs total)**
- Actual: 30 comparaciones → 10 docs → filtrar → 5 docs
- Propuesto: 10 comparaciones → 5 docs
- **Mejora: 3x más rápido**

**Escenario 2: Business mediano (100 docs total)**
- Actual: 100 comparaciones → 20 docs → filtrar → 5 docs
- Propuesto: 20 comparaciones → 5 docs
- **Mejora: 5x más rápido**

**Escenario 3: Business grande (500 docs total)**
- Actual: 200 comparaciones (HNSW no busca todo) → 30 docs → filtrar → 5 docs
- Propuesto: 30 comparaciones → 5 docs
- **Mejora: 6.6x más rápido**

---

## 🏗️ Arquitectura Objetivo

### Estructura de Colecciones

```python
# Mapeo de doc_type a collection_name
COLLECTION_MAP = {
    "service": "services_{business_id}",
    "employee": "employees_{business_id}",
    "knowledge": "knowledge_{business_id}",
    "business": "business_{business_id}"
}

# Ejemplo para business_id = 1
collections = {
    "service": "services_1",
    "employee": "employees_1",
    "knowledge": "knowledge_1",
    "business": "business_1"
}
```

### Directorio de Persistencia

```
./chroma_db/
  └── business_1/
      ├── services_1/        # Collection servicios
      │   ├── chroma.sqlite3
      │   └── index/
      ├── employees_1/       # Collection empleados
      │   ├── chroma.sqlite3
      │   └── index/
      ├── knowledge_1/       # Collection knowledge
      │   ├── chroma.sqlite3
      │   └── index/
      └── business_1/        # Collection business info
          ├── chroma.sqlite3
          └── index/
```

### Flujo de Búsqueda Multi-Collection

```python
# ANTES (Collection única con filtros)
async def retrieve_from_vector_db(query, business_id, k=10, doc_types=["service", "employee"]):
    vector_store = get_vector_store(business_id)  # Una sola collection
    
    results = []
    for doc_type in doc_types:
        docs = vector_store.similarity_search(
            query, 
            k=k, 
            filter={"type": doc_type}  # ❌ Filtra POST-búsqueda
        )
        results.extend(docs)
    
    return results[:k]

# DESPUÉS (Collections separadas, búsqueda directa)
async def retrieve_from_vector_db(query, business_id, k=10, doc_types=["service", "employee"]):
    results = []
    
    for doc_type in doc_types:
        vector_store = get_vector_store(business_id, doc_type)  # ✅ Collection específica
        k_for_type = get_k_for_doc_type(config, doc_type)  # Distribución de k
        
        docs = vector_store.similarity_search(query, k=k_for_type)  # ✅ Sin filtros
        results.extend(docs)
    
    return results[:k]
```

---

## 🚀 Plan de Implementación Fase por Fase

### FASE 1: Preparación y Refactoring Core (Día 1-2)

#### 1.1 Crear Branch de Trabajo

```bash
git checkout main
git pull origin main
git checkout -b feature/vector-store-optimization
```

#### 1.2 Modificar `rag_service.py` - Método `get_vector_store()`

**Ubicación:** `app/services/rag_service.py`, línea ~413

**ANTES:**
```python
def get_vector_store(self, business_id: int):
    """Obtiene o crea el vector store para un negocio"""
    vector_store_key = f"business_{business_id}"
    
    # Verificar cache primero
    if vector_store_key in self.vector_stores:
        # ... validación ...
    
    # Crear o recrear vector store
    return self.create_vector_store(business_id)
```

**DESPUÉS:**
```python
def get_vector_store(self, business_id: int, doc_type: str = "service"):
    """
    Obtiene o crea el vector store para un negocio y tipo de documento
    
    Args:
        business_id: ID del negocio
        doc_type: Tipo de documento ("service", "employee", "knowledge", "business")
    
    Returns:
        Chroma vector store instance para ese tipo específico
    """
    vector_store_key = f"{doc_type}_{business_id}"
    
    # Verificar cache primero
    if vector_store_key in self.vector_stores:
        try:
            # Validar que existe y funciona
            test_result = self.vector_stores[vector_store_key]._collection.count()
            _logger.info(f"Vector store '{vector_store_key}' en cache ({test_result} docs)")
            return self.vector_stores[vector_store_key]
        except Exception as e:
            _logger.warning(f"Cache inválido para {vector_store_key}: {e}")
            del self.vector_stores[vector_store_key]
    
    # Crear o recrear vector store
    return self.create_vector_store(business_id, doc_type)
```

#### 1.3 Modificar `create_vector_store()`

**Ubicación:** `app/services/rag_service.py`, línea ~379

**ANTES:**
```python
def create_vector_store(self, business_id: int):
    vector_store_key = f"business_{business_id}"
    persist_directory = f"./chroma_db/business_{business_id}"
    
    # ... código de creación ...
    
    vector_store = Chroma(
        collection_name=vector_store_key,
        embedding_function=self.embeddings,
        persist_directory=persist_directory,
        collection_metadata={
            "hnsw:space": "cosine",
            "hnsw:construction_ef": 200,
            "hnsw:M": 16
        }
    )
```

**DESPUÉS:**
```python
def create_vector_store(self, business_id: int, doc_type: str = "service"):
    """
    Crea un vector store para un tipo específico de documento
    
    Args:
        business_id: ID del negocio
        doc_type: Tipo de documento ("service", "employee", "knowledge", "business")
    """
    vector_store_key = f"{doc_type}_{business_id}"
    collection_name = f"{doc_type}s_{business_id}"  # services_1, employees_1, etc.
    persist_directory = f"./chroma_db/business_{business_id}/{collection_name}"
    
    # Si no hay OpenAI key retornar None temprano
    if not self.embeddings:
        _logger.warning(f"No se puede crear vector store {vector_store_key}: sin OpenAI key")
        return None
    
    # Crear directorio persistente si no existe
    if not os.path.exists(persist_directory):
        os.makedirs(persist_directory, exist_ok=True)
        _logger.info(f"Directorio creado: {persist_directory}")
    
    try:
        vector_store = Chroma(
            collection_name=collection_name,
            embedding_function=self.embeddings,
            persist_directory=persist_directory,
            collection_metadata={
                "hnsw:space": "cosine",
                "hnsw:construction_ef": 200,  # Mismo config que antes
                "hnsw:M": 16,
                "doc_type": doc_type  # Metadata adicional
            }
        )
        
        # Almacenar en cache
        self.vector_stores[vector_store_key] = vector_store
        
        _logger.info(
            f"Vector store creado: {vector_store_key} "
            f"(collection: {collection_name}, dir: {persist_directory})"
        )
        
        return vector_store
        
    except Exception as e:
        _logger.error(f"Error creando vector store {vector_store_key}: {e}")
        return None
```

#### 1.4 Modificar `sync_service_to_vector_db()`

**Ubicación:** `app/services/rag_service.py`, línea ~601

**ANTES:**
```python
def sync_service_to_vector_db(self, service):
    """Sincroniza un servicio individual al vector DB"""
    _logger.info(f"Sincronizando servicio '{service.name}' al vector DB...")
    vector_store = self.get_vector_store(service.business_id)
```

**DESPUÉS:**
```python
def sync_service_to_vector_db(self, service):
    """Sincroniza un servicio individual al vector DB"""
    _logger.info(f"Sincronizando servicio '{service.name}' al vector DB...")
    vector_store = self.get_vector_store(service.business_id, doc_type="service")  # ✅ Collection específica
```

**Aplicar mismo cambio en:**
- ✏️ `sync_employee_to_vector_db()` → `get_vector_store(business_id, "employee")`
- ✏️ `sync_knowledge_to_vector_db()` → `get_vector_store(business_id, "knowledge")`
- ✏️ `sync_business_to_vector_db()` → `get_vector_store(business_id, "business")`
- ✏️ `remove_service_from_vector_db()` → `get_vector_store(business_id, "service")`
- ✏️ `remove_employee_from_vector_db()` → `get_vector_store(business_id, "employee")`
- ✏️ `remove_knowledge_from_vector_db()` → `get_vector_store(business_id, "knowledge")`
- ✏️ `remove_business_from_vector_db()` → `get_vector_store(business_id, "business")`

**Total: 8 métodos a actualizar**

#### 1.5 Refactorizar `retrieve_from_vector_db()`

**Ubicación:** `app/services/rag_service.py`, línea ~1038

**CAMBIO CRÍTICO:** Este método es el corazón de la búsqueda RAG.

**ANTES (lógica simplificada):**
```python
async def retrieve_from_vector_db(
    self, 
    query: str, 
    business_id: int, 
    k: int = 5,
    doc_types: List[str] = None,
    metadata_filters: Dict = None,
    k_distribution: Dict[str, int] = None
) -> list[Document]:
    
    vector_store = self.get_vector_store(business_id)  # ❌ Collection única
    
    # ... lógica de distribución de k ...
    
    for doc_type in doc_types:
        k_target = k_distribution.get(doc_type, 2)
        filter_conditions = {"type": doc_type}  # ❌ Filtro POST-búsqueda
        
        results = await self._search_with_fallback(
            vector_store, query, filter_conditions, k_target, doc_type
        )
```

**DESPUÉS:**
```python
async def retrieve_from_vector_db(
    self, 
    query: str, 
    business_id: int, 
    k: int = 5,
    doc_types: List[str] = None,
    metadata_filters: Dict = None,
    k_distribution: Dict[str, int] = None
) -> list[Document]:
    """
    Recupera documentos del vector DB usando collections separadas por tipo
    
    ARQUITECTURA NUEVA (Collections Separadas):
    - Busca directamente en collection específica (services_1, employees_1, etc.)
    - NO usa filtros post-búsqueda
    - Índices HNSW optimizados por tipo de documento
    
    Args:
        query: Consulta del usuario (expandida por IntentAnalyzer)
        business_id: ID del negocio
        k: Total de documentos a retornar
        doc_types: Tipos a buscar ["service", "employee", "knowledge"]
        metadata_filters: Filtros adicionales (ej: requires_appointment=True)
        k_distribution: Distribución de k por tipo {"service": 5, "employee": 3}
    
    Returns:
        Lista de Documents ordenados por relevancia
    """
    
    if not doc_types:
        doc_types = ["service", "knowledge", "employee", "business"]
    
    _logger.info(
        f"[RAG Multi-Collection] Búsqueda en {len(doc_types)} collections: {doc_types}"
    )
    
    all_results = []
    
    # ═══════════════════════════════════════════════════════════════
    # 🆕 BÚSQUEDA POR COLLECTION SEPARADA
    # ═══════════════════════════════════════════════════════════════
    
    for doc_type in doc_types:
        # Obtener collection específica para este tipo
        vector_store = self.get_vector_store(business_id, doc_type)
        
        if not vector_store:
            _logger.warning(f"Vector store no disponible para {doc_type}_{business_id}")
            continue
        
        # Determinar k para este tipo específico
        if k_distribution and doc_type in k_distribution:
            k_target = k_distribution[doc_type]
        else:
            # Distribuir equitativamente
            k_target = max(1, k // len(doc_types))
        
        _logger.info(f"  → Buscando {k_target} docs en collection '{doc_type}s_{business_id}'")
        
        try:
            # 🔥 BÚSQUEDA DIRECTA SIN FILTROS (collection ya está filtrada por tipo)
            
            # Si hay metadata_filters adicionales (ej: requires_appointment=True)
            if metadata_filters:
                results = vector_store.similarity_search(
                    query, 
                    k=k_target,
                    filter=metadata_filters  # Solo filtros de negocio, NO tipo
                )
            else:
                results = vector_store.similarity_search(query, k=k_target)
            
            _logger.info(f"  ✓ Recuperados {len(results)} docs de tipo '{doc_type}'")
            
            all_results.extend(results)
            
        except Exception as e:
            _logger.error(f"Error buscando en collection {doc_type}_{business_id}: {e}")
            continue
    
    # Ordenar por score si están disponibles (Chroma retorna por defecto ordenados)
    _logger.info(f"[RAG Multi-Collection] Total recuperado: {len(all_results)} documentos")
    
    return all_results[:k]  # Limitar al k total solicitado
```

**ELIMINAR:** Método `_search_with_fallback()` ya no es necesario (línea ~1175)

---

### FASE 2: Actualizar Integraciones (Día 2-3)

#### 2.1 Modificar `telegram_service.py`

**Ubicación:** `app/services/telegram_service.py`, línea ~365

**ANTES:**
```python
retrieved_documents = await rag_service.retrieve_from_vector_db(
    query=intent_analysis.expanded_query,
    business_id=bot_instance.business_id,
    k=retrieval_config.k,
    doc_types=retrieval_config.doc_types,
    metadata_filters=retrieval_config.metadata_filters,
    k_distribution=k_dist
)
```

**DESPUÉS:**
```python
# 🆕 El método retrieve_from_vector_db YA usa collections separadas internamente
# NO requiere cambios en la llamada, solo asegurar que k_distribution esté correcto

retrieved_documents = await rag_service.retrieve_from_vector_db(
    query=intent_analysis.expanded_query,
    business_id=bot_instance.business_id,
    k=retrieval_config.k,
    doc_types=retrieval_config.doc_types,  # ✅ Se mapean a collections separadas
    metadata_filters=retrieval_config.metadata_filters,
    k_distribution=k_dist
)

_logger.info(
    f"[Conversation] Recuperados {len(retrieved_documents)} docs "
    f"usando collections separadas: {retrieval_config.doc_types}"
)
```

**Cambio:** Principalmente documentación, la lógica ya funciona.

#### 2.2 Revisar `retrieval_strategy.py`

**Ubicación:** `app/services/retrieval_strategy.py`

**Acción:** NO requiere cambios en código, solo validar que los `k_distribution` sigan siendo correctos.

**Ejemplo de validación:**
```python
# Config existente (sin cambios)
"agendar_cita": RetrievalConfig(
    doc_types=["employee", "service"],  # ✅ Se mapean a employees_1 y services_1
    k=7,
    metadata_filters={"requires_appointment": True},
    boost_keywords=["disponible", "horario", "agendar"],
    k_distribution={"employee": 4, "service": 3}  # ✅ 4 + 3 = 7 total
)
```

**Testing manual:** Verificar que `4 + 3 = 7` en todas las configs.

---

### FASE 3: Testing y Validación (Día 3)

#### 3.1 Testing Unitario (Manual)

**Script de prueba:** `test/test_vector_store_collections.py`

```python
"""
Test: Validar collections separadas en ChromaDB
"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.services.rag_service import rag_service
from app.database import get_database
from app.models import Business, Service, Employee

def test_separate_collections():
    """Prueba que cada tipo de documento use su propia collection"""
    
    db = next(get_database())
    
    # 1. Obtener business de prueba
    business = db.query(Business).first()
    assert business, "No hay business en la DB"
    
    print(f"\n✓ Business encontrado: {business.name} (ID: {business.id})")
    
    # 2. Verificar que existen collections separadas
    services_store = rag_service.get_vector_store(business.id, "service")
    employees_store = rag_service.get_vector_store(business.id, "employee")
    
    assert services_store is not None, "Collection de servicios no creada"
    assert employees_store is not None, "Collection de empleados no creada"
    
    print(f"✓ Collections creadas correctamente")
    
    # 3. Verificar que collections tienen nombres diferentes
    services_collection = services_store._collection.name
    employees_collection = employees_store._collection.name
    
    assert services_collection != employees_collection, "Collections tienen mismo nombre"
    assert "service" in services_collection, f"Collection servicios mal nombrada: {services_collection}"
    assert "employee" in employees_collection, f"Collection empleados mal nombrada: {employees_collection}"
    
    print(f"✓ Nombres de collections:")
    print(f"  - Servicios: {services_collection}")
    print(f"  - Empleados: {employees_collection}")
    
    # 4. Sincronizar un servicio y verificar que va a la collection correcta
    service = db.query(Service).filter(Service.business_id == business.id).first()
    
    if service:
        rag_service.sync_service_to_vector_db(service)
        
        # Verificar que está en la collection de servicios
        count_services = services_store._collection.count()
        print(f"✓ Servicios en collection: {count_services}")
        assert count_services > 0, "Servicio no se sincronizó"
    
    # 5. Sincronizar un empleado y verificar collection
    employee = db.query(Employee).filter(Employee.business_id == business.id).first()
    
    if employee:
        rag_service.sync_employee_to_vector_db(employee, db)
        
        count_employees = employees_store._collection.count()
        print(f"✓ Empleados en collection: {count_employees}")
        assert count_employees > 0, "Empleado no se sincronizó"
    
    # 6. Probar búsqueda multi-collection
    import asyncio
    
    async def test_retrieval():
        results = await rag_service.retrieve_from_vector_db(
            query="extensiones de pestañas",
            business_id=business.id,
            k=10,
            doc_types=["service", "employee"],
            k_distribution={"service": 6, "employee": 4}
        )
        
        print(f"\n✓ Búsqueda multi-collection:")
        print(f"  - Total documentos recuperados: {len(results)}")
        
        # Verificar que hay docs de ambos tipos
        types_found = {doc.metadata.get("type") for doc in results}
        print(f"  - Tipos encontrados: {types_found}")
        
        assert len(results) > 0, "No se recuperaron documentos"
        
        return results
    
    results = asyncio.run(test_retrieval())
    
    print(f"\n✅ TODAS LAS PRUEBAS PASARON")
    print(f"   Collections separadas funcionando correctamente")
    
    db.close()

if __name__ == "__main__":
    test_separate_collections()
```

**Ejecutar:**
```bash
python test/test_vector_store_collections.py
```

#### 3.2 Testing de Integración (Conversación Real)

**Test:** Probar flujo completo de conversación con collections separadas.

```bash
# 1. Iniciar servidor
docker-compose up --build

# 2. Abrir chat con el bot de prueba en Telegram

# 3. Probar intenciones que requieren múltiples collections:
```

**Casos de prueba:**

| # | Mensaje | Collections Usadas | Esperado |
|---|---------|-------------------|----------|
| 1 | "Quiero agendar extensiones de pestañas con Wendy" | `services_1`, `employees_1` | ✅ Encuentra ambos |
| 2 | "¿Qué servicios ofrecen?" | `services_1`, `knowledge_1` | ✅ Lista servicios |
| 3 | "¿Cuándo está disponible Gretel?" | `employees_1`, `services_1` | ✅ Info de empleado |
| 4 | "Cuánto cuesta la limpieza facial" | `services_1` | ✅ Solo servicios |
| 5 | "¿Tienen política de cancelación?" | `knowledge_1` | ✅ Solo knowledge |

#### 3.3 Verificar Directorios de Persistencia

```bash
# Verificar que se crearon las subcarpetas correctas
ls -la chroma_db/business_1/

# Deberías ver:
# services_1/
# employees_1/
# knowledge_1/
# business_1/
```

---

### FASE 4: Migración de Data Existente (Día 4)

#### 4.1 Script de Migración (Solo si hay data)

**Contexto:** En tu caso NO hay data de producción, pero incluyo el script por completitud.

**Script:** `scripts/migrate_to_separate_collections.py`

```python
"""
Migra vector stores de collection única a collections separadas
SOLO necesario si ya existía data en producción
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database import get_database
from app.models import Business, Service, Employee
from app.services.rag_service import rag_service
from app.services.knowledge_service import knowledge_service

def migrate_business_vector_store(business_id: int):
    """Migra data de un negocio a collections separadas"""
    
    db = next(get_database())
    
    try:
        business = db.query(Business).filter(Business.id == business_id).first()
        
        if not business:
            print(f"❌ Business {business_id} no encontrado")
            return
        
        print(f"\n🔄 Migrando business: {business.name} (ID: {business_id})")
        
        # 1. Re-sincronizar servicios
        services = db.query(Service).filter(Service.business_id == business_id).all()
        print(f"  → Sincronizando {len(services)} servicios...")
        for service in services:
            rag_service.sync_service_to_vector_db(service)
        
        # 2. Re-sincronizar empleados
        employees = db.query(Employee).filter(Employee.business_id == business_id).all()
        print(f"  → Sincronizando {len(employees)} empleados...")
        for employee in employees:
            rag_service.sync_employee_to_vector_db(employee, db)
        
        # 3. Re-sincronizar knowledge docs
        knowledge_docs = knowledge_service.get_all_documents(business_id, db)
        print(f"  → Sincronizando {len(knowledge_docs)} documentos de conocimiento...")
        for doc in knowledge_docs:
            rag_service.sync_knowledge_to_vector_db(doc)
        
        # 4. Re-sincronizar business info
        print(f"  → Sincronizando info del negocio...")
        rag_service.sync_business_to_vector_db(business)
        
        print(f"✅ Migración completada para {business.name}")
        
    except Exception as e:
        print(f"❌ Error migrando business {business_id}: {e}")
    
    finally:
        db.close()

if __name__ == "__main__":
    db = next(get_database())
    
    # Migrar TODOS los negocios
    businesses = db.query(Business).all()
    
    print(f"Migrando {len(businesses)} negocios a collections separadas...\n")
    
    for business in businesses:
        migrate_business_vector_store(business.id)
    
    db.close()
    
    print(f"\n✅ MIGRACIÓN COMPLETA")
```

**Ejecutar (solo si es necesario):**
```bash
python scripts/migrate_to_separate_collections.py
```

#### 4.2 Limpiar Collections Antiguas (Opcional)

```python
"""
Elimina la collection antigua business_{id} después de migrar
"""
import shutil
import os

def cleanup_old_collections():
    """Elimina directorios de collections antiguas"""
    
    chroma_base = "./chroma_db"
    
    for business_dir in os.listdir(chroma_base):
        business_path = os.path.join(chroma_base, business_dir)
        
        if os.path.isdir(business_path):
            # Buscar la collection antigua (single collection)
            old_collection = os.path.join(business_path, f"business_{business_dir.split('_')[1]}")
            
            if os.path.exists(old_collection):
                print(f"🗑️  Eliminando collection antigua: {old_collection}")
                shutil.rmtree(old_collection)
    
    print("✅ Cleanup completado")

if __name__ == "__main__":
    cleanup_old_collections()
```

---

## ✅ Checklist de Testing

### Testing Pre-Merge

- [ ] **Test 1:** Script `test_vector_store_collections.py` pasa sin errores
- [ ] **Test 2:** Conversation flow con múltiples intenciones funciona
- [ ] **Test 3:** Verificar directorios `chroma_db/business_1/services_1/` creados
- [ ] **Test 4:** Logs muestran "Buscando en collection 'services_1'" (no filtros)
- [ ] **Test 5:** Performance: Búsqueda de 10 docs < 500ms (antes ~1s)
- [ ] **Test 6:** No hay errores en logs durante 10 conversaciones
- [ ] **Test 7:** Collections separadas tienen documentos correctos (count > 0)
- [ ] **Test 8:** Sync de nuevo servicio va a `services_X`, no a `business_X`

### Testing Post-Merge

- [ ] **Test 9:** Conversation flow en producción funciona
- [ ] **Test 10:** Webhook de Telegram procesa correctamente
- [ ] **Test 11:** ChromaDB no arroja warnings de collection inexistente
- [ ] **Test 12:** Monitorear logs por 24h sin errores

---

## 🔙 Rollback Plan

### Si algo falla, revertir en 3 pasos:

#### Paso 1: Revertir Commits
```bash
git checkout main
git branch -D feature/vector-store-optimization  # Eliminar branch
```

#### Paso 2: Restaurar Collections Antiguas (si las borraste)
```bash
# Si hiciste backup:
cp -r chroma_db_backup/* chroma_db/

# Si NO hiciste backup, re-sincronizar:
python scripts/resync_all_businesses.py
```

#### Paso 3: Reiniciar Servidor
```bash
docker-compose down
docker-compose up --build
```

### Backup Preventivo (ANTES de implementar)

```bash
# Crear backup de collections actuales
cp -r chroma_db chroma_db_backup_$(date +%Y%m%d)
```

---

## 📈 Métricas de Éxito

| Métrica | Valor Actual | Objetivo | Medición |
|---------|-------------|----------|----------|
| Tiempo de búsqueda | ~800-1000ms | <400ms | Logs de RAG |
| Comparaciones vectoriales | 100-200 | 20-40 | ChromaDB metrics |
| Uso de memoria | Baseline | Sin aumento significativo | Docker stats |
| Errores en logs | 0 | 0 | Monitoring 24h |

---

## 📚 Referencias

- **ChromaDB Collections:** https://docs.trychroma.com/guides#using-collections
- **HNSW Index Tuning:** https://github.com/nmslib/hnswlib#parameters
- **LangChain Chroma:** https://python.langchain.com/docs/integrations/vectorstores/chroma

---

## ✍️ Notas del Desarrollador

**Decisiones arquitectónicas:**

1. **Por qué collections separadas vs metadata optimizada:**
   - Pre-launch = sin costo de migración
   - Índices HNSW especializados por tipo de documento
   - Escalabilidad futura (50+ clientes con 500+ docs cada uno)

2. **Por qué mantener mismo directorio base:**
   - Estructura: `chroma_db/business_1/services_1/`
   - Agrupa por negocio primero, luego por tipo
   - Facilita backup por negocio completo

3. **Por qué NO usar Pinecone/Qdrant:**
   - ChromaDB open-source, sin costos
   - Suficiente para 50-100 clientes
   - Migrar a Pinecone si escalamos a 500+ clientes

**Siguiente paso después de esta optimización:**
- 🔮 Monitorear performance real con clientes
- 🔮 Si escalamos a 200+ clientes → evaluar Pinecone
- 🔮 Implementar caching de embeddings para consultas frecuentes

---

**¿Listo para implementar?** 🚀  
Ejecuta: `git checkout -b feature/vector-store-optimization`
