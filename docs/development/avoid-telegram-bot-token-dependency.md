# Plan de Migración: Eliminar Dependencia Obligatoria del Token de Telegram

## 📋 Contexto

El proyecto está migrando hacia una arquitectura multi-canal con dos frentes principales:
1. **Plataforma de Administración**: Para dueños de negocios (gestión de productos, servicios, citas, etc.)
2. **Chat Web**: Para clientes interactuando con el asistente AI

Actualmente, el sistema requiere un token de Telegram obligatorio al crear un negocio, lo cual no tiene sentido para negocios que solo quieren usar el Chat Web o la plataforma administrativa.

## 🔍 Análisis de Situación Actual

### Estado del Modelo de Datos
- ✅ **Migración Alembic**: `telegram_bot_token` es `nullable=True` (línea 31 de `d10219718a46_initial_database_refactored.py`)
- ✅ **Modelo SQLAlchemy**: No especifica `nullable` explícitamente (por defecto es True) - correcto según migración
- ❌ **Schema Pydantic**: `BusinessCreate.telegram_bot_token` es obligatorio (`Field(..., min_length=1)`)
- ✅ **Constraint DB**: Existe `UniqueConstraint` en el token (correcto - si existe debe ser único)

### Dependencias Identificadas

#### 1. **Schemas (`app/schemas/business.py`)**
```python
# ACTUAL (Problema)
class BusinessBase(BaseModel):
    telegram_bot_token: str = Field(..., min_length=1)  # Obligatorio

# OBJETIVO
class BusinessBase(BaseModel):
    telegram_bot_token: Optional[str] = Field(None, min_length=1)  # Opcional
```

#### 2. **Servicio de Creación (`app/services/business_service.py`)**
```python
# Línea 35-36: Intenta inicializar bot sin verificar si token existe
if db_business.telegram_bot_token and db_business.chatbot_enabled:
    await start_single_bot(db_business.id)
```
✅ **Estado**: Ya tiene validación condicional - funciona correctamente

#### 3. **Templates HTML**
- `app/templates/webapp/business_selector.html` línea 393: Campo marcado como `required`
- `app/templates/business/settings.html` línea 688-697: Campo sin `required` pero UI puede indicar obligatorio

#### 4. **🚨 PROBLEMA CRÍTICO: Inicialización de ChromaDB (`main.py`)**

```python
# Líneas 146-148 en main.py - @app.on_event("startup")
bot_instances = TelegramBotManager.load_active_businesses()  # ❌ Solo negocios CON token
for bot in bot_instances:
    initialize_vector_db_for_business(bot.business_id)  # ❌ ChromaDB solo para estos
```

**Impacto catastrófico**:
- ❌ Negocios sin token NO inicializan ChromaDB al arrancar la app
- ❌ Sin ChromaDB → RAG no funciona
- ❌ Sin RAG → Chat Web no puede buscar productos/servicios
- ❌ Sistema 100% dependiente de Telegram para funcionar

**Root Cause**: `TelegramBotManager.load_active_businesses()` filtra:
```python
Businesses.telegram_bot_token.isnot(None)  # Excluye negocios sin token
```

#### 5. **Servicios Parcialmente Afectados** ⚠️
- **RAG Service**: `sync_business_to_rag()` NO depende del token ✅
- **Telegram Bot Manager**: Ya filtra negocios con token (necesita método alternativo) ⚠️
- **Order Service**: Funciona independiente del token ✅
- **Appointment Service**: Sin dependencias de Telegram ✅

---

## 🎯 Plan de Implementación

### 🚨 FASE 0: Inicialización ChromaDB Desacoplada (CRÍTICO - 30 minutos)

**PROBLEMA**: `main.py` solo inicializa ChromaDB para negocios con token de Telegram.

**SOLUCIÓN**: Inicializar ChromaDB para negocios activos con `chatbot_enabled=True`, independiente del token.

#### 0.1. Modificar `main.py` - Inicialización para Negocios con Chatbot Habilitado

**Archivo:** `app/main.py`

**Estado actual (líneas 146-148):**
```python
bot_instances = TelegramBotManager.load_active_businesses()  # ❌ Solo con token
for bot in bot_instances:
    initialize_vector_db_for_business(bot.business_id)
```

**Nuevo código:**
```python
# Inicializar ChromaDB para todos los negocios activos con chatbot habilitado
# (independiente de si usan Telegram, Chat Web, o ambos)
_logger.info("Inicializando BD Vectorial para negocios con chatbot...")
from app.database import get_database
from app.models.business import Business, BusinessStatus

db = next(get_database())
try:
    # Filtrar por: status ACTIVE + chatbot_enabled (con o sin Telegram)
    active_businesses_with_chatbot = db.query(Business).filter(
        Business.status == BusinessStatus.ACTIVE,
        Business.chatbot_enabled == True
    ).all()
    
    initialized_count = 0
    for business in active_businesses_with_chatbot:
        try:
            initialize_vector_db_for_business(business.id)
            channels = ['Chat Web']  # Siempre disponible
            if business.telegram_bot_token:
                channels.append('Telegram')
            _logger.info(f"✅ ChromaDB inicializado para '{business.name}' (ID: {business.id}) - Canales: {', '.join(channels)}")
            initialized_count += 1
        except Exception as e:
            _logger.error(f"❌ Error inicializando ChromaDB para negocio {business.id}: {e}")
    
    _logger.info(f"✅ ChromaDB inicializado para {initialized_count}/{len(active_businesses_with_chatbot)} negocios")
finally:
    db.close()
```

**Cambios clave:**
- ✅ No depende de `TelegramBotManager` (desacoplado)
- ✅ Filtra por `chatbot_enabled=True` (requisito del usuario)
- ✅ Funciona con o sin `telegram_bot_token`
- ✅ Logging detallado de canales disponibles

#### 0.2. Mantener lógica de bots de Telegram separada

**NO modificar** `TelegramBotManager.load_active_businesses()` - ya funciona correctamente
para su propósito específico (cargar solo bots de Telegram).

La separación de responsabilidades es:
- **ChromaDB**: Todos los negocios con `chatbot_enabled=True`
- **Telegram Bots**: Solo negocios con token + enabled

#### 0.3. Verificar scripts relacionados

**Archivo:** `scripts/cleanup_and_resync_chromadb.py`

**Verificar si usa** `TelegramBotManager.load_active_businesses()` y considerar cambiar a lógica similar:

```python
# Si el script actualmente usa:
bot_instances = TelegramBotManager.load_active_businesses()

# Considerar cambiar a:
from app.database import get_database
from app.models.business import Business, BusinessStatus

db = next(get_database())
active_businesses = db.query(Business).filter(
    Business.status == BusinessStatus.ACTIVE,
    Business.chatbot_enabled == True
).all()
db.close()
```

---

### FASE 1: Schemas y Validación (30 minutos)

#### 1.1. Modificar `app/schemas/business.py`

**Archivos a modificar:**
- `app/schemas/business.py`

**Cambios necesarios:**

```python
# BusinessBase
class BusinessBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    slug: Optional[str] = Field(None, min_length=3, max_length=100, pattern=r'^[a-z0-9]+$')
    description: Optional[str] = None
    business_type: BusinessType
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=20)
    address: Optional[str] = None
    telegram_bot_token: Optional[str] = Field(None, min_length=1)  # 🔄 CAMBIO: Ahora opcional
    telegram_bot_username: Optional[str] = None
    telegram_webhook_url: Optional[str] = None
    welcome_message: Optional[str] = "¡Bienvenido! ¿En qué puedo ayudarte?"
    chatbot_enabled: bool = True
    sales_notification_chat_id: Optional[str] = None
```

**Validaciones adicionales:**
- Si se proporciona `telegram_bot_token`, debe tener al menos 1 carácter
- Si `telegram_bot_token` es None, `telegram_bot_username` y `telegram_webhook_url` también deberían ignorarse

#### 1.2. Actualizar documentación del endpoint

**Archivo:** `app/api/endpoints/business.py`

```python
@router.post("/", response_model=BusinessResponse, status_code=status.HTTP_201_CREATED)
async def create_business(
    business: BusinessCreate,
    db: Session = Depends(get_database)
):
    """
    Crear un nuevo negocio.
    
    - **name**: Nombre del negocio (requerido)
    - **business_type**: Tipo de negocio (restaurant, retail, service, ecommerce, other)
    - **email**: Email único del negocio (requerido)
    - **telegram_bot_token**: Token del bot de Telegram (OPCIONAL - solo si usarás Telegram)
    - **phone**: Teléfono de contacto (opcional)
    - **address**: Dirección del negocio (opcional)
    - **description**: Descripción del negocio (opcional)
    
    **Nota**: El token de Telegram solo es necesario si planeas usar el canal de Telegram.
    El negocio funcionará completamente sin él usando Chat Web o la plataforma administrativa.
    """
    return await BusinessService.create_business(db=db, business_data=business)
```

---

### FASE 2: Lógica de Negocio (20 minutos)

#### 2.1. Verificar `business_service.py`

**Archivo:** `app/services/business_service.py`

**Estado actual:** ✅ Ya funciona correctamente
```python
# Línea 35-37 en create_business
if db_business.telegram_bot_token and db_business.chatbot_enabled:
    await start_single_bot(db_business.id)
```

**Acción:** Agregar logging para indicar modo de operación

```python
# Manejar configuración de bot de forma asíncrona
try:
    if db_business.telegram_bot_token and db_business.chatbot_enabled:
        await start_single_bot(db_business.id)
        _logger.info(f"Bot de Telegram configurado para negocio {db_business.id}")
    else:
        _logger.info(f"Negocio {db_business.id} creado sin bot de Telegram (solo Chat Web/Admin)")
except Exception as e:
    _logger.error(f"Error al configurar bot para negocio {db_business.id}: {e}")
```

#### 2.2. Verificar `telegram_bot_manager.py`

**Estado actual:** ✅ Funciona correctamente - filtra automáticamente negocios sin token
```python
# Línea 41-42
businesses = db.query(Business).filter(
    Business.status == BusinessStatus.ACTIVE,
    Business.telegram_bot_token.isnot(None),  # ✅ Ya filtra
    Business.chatbot_enabled == True
).all()
```

**Acción:** Sin cambios necesarios

#### 2.3. Revisar handlers de mensajes

**Archivos a verificar:**
- `app/services/telegram_service.py`
- `app/services/chat_web_service.py` (si existe)

**Validación:** Asegurar que Chat Web funcione sin dependencias de Telegram

---

### FASE 3: Templates HTML (30 minutos)

#### 3.1. Modificar `business_selector.html`

**Archivo:** `app/templates/webapp/business_selector.html`

**Cambios:**

```html
<!-- Línea ~393 -->
<div class="mb-3">
    <label for="telegram_bot_token" class="form-label">
        Token del Bot de Telegram
        <span class="text-muted">(Opcional - solo si usarás Telegram)</span>
    </label>
    <input 
        type="text" 
        class="form-control" 
        id="telegram_bot_token" 
        name="telegram_bot_token" 
        placeholder="123456789:ABCdefGHIjklMNOpqrsTUVwxyz"
    >
    <small class="text-muted">
        Si no tienes un bot de Telegram, puedes dejarlo vacío. 
        El negocio funcionará con Chat Web y la plataforma administrativa.
        <a href="https://t.me/botfather" target="_blank">¿Cómo crear un bot?</a>
    </small>
</div>
```

**JavaScript de validación (línea ~496):**

```javascript
// Validar que si se proporciona token, no esté vacío
const tokenValue = formData.get('telegram_bot_token');
if (tokenValue && tokenValue.trim() === '') {
    formData.delete('telegram_bot_token');  // Eliminar si está vacío
}

// En el objeto de envío
telegram_bot_token: tokenValue && tokenValue.trim() !== '' ? tokenValue : null,
```

#### 3.2. Modificar `settings.html`

**Archivo:** `app/templates/business/settings.html`

**Cambios similares en la sección de Telegram:**

```html
<!-- Línea ~688 -->
<div class="card">
    <div class="card-header">
        <h5 class="mb-0">
            <i class="bi bi-telegram"></i> Configuración de Telegram
            <span class="badge bg-secondary">Opcional</span>
        </h5>
    </div>
    <div class="card-body">
        <div class="alert alert-info">
            <i class="bi bi-info-circle"></i>
            La integración con Telegram es opcional. Solo configura esto si quieres 
            que los clientes interactúen por Telegram. El Chat Web funcionará sin esto.
        </div>
        
        <!-- Campo token igual que business_selector -->
    </div>
</div>
```

---

### FASE 4: Validaciones Adicionales (20 minutos)

#### 4.1. Crear validador custom en Pydantic

**Archivo nuevo:** `app/api/utils/business_validators.py`

```python
from typing import Optional
from pydantic import validator

def validate_telegram_config(cls, values):
    """
    Validador para configuración de Telegram:
    - Si telegram_bot_token existe, debe ser válido (formato)
    - Si no existe token, ignorar otros campos de Telegram
    """
    token = values.get('telegram_bot_token')
    
    if token:
        # Validar formato básico del token (números:caracteres)
        if ':' not in token or len(token) < 20:
            raise ValueError('Formato de token de Telegram inválido')
    else:
        # Si no hay token, limpiar campos relacionados
        values['telegram_bot_username'] = None
        values['telegram_webhook_url'] = None
        
    return values
```

**Aplicar en `BusinessCreate`:**

```python
class BusinessCreate(BusinessBase):
    @validator('*', pre=True)
    def validate_telegram_fields(cls, v, values):
        return validate_telegram_config(cls, values)
```

#### 4.2. Revisar endpoints que asumen token existe

**Comando de búsqueda:**
```bash
grep -r "telegram_bot_token" app/api/endpoints/ --include="*.py"
```

**Archivos a revisar:**
- `telegram_webhook.py`: Ya maneja casos sin token (busca en active_bots)
- Otros endpoints de Telegram deben verificar existencia antes de usar

#### 4.3. Agregar helper en Business model

**Archivo:** `app/models/business.py`

```python
class Business(Base):
    # ... campos existentes ...
    
    @property
    def has_telegram_integration(self) -> bool:
        """Indica si el negocio tiene Telegram configurado"""
        return bool(self.telegram_bot_token and self.chatbot_enabled)
    
    @property
    def integration_channels(self) -> list:
        """Lista de canales de integración activos"""
        channels = ['admin', 'chat_web']  # Siempre disponibles
        if self.has_telegram_integration:
            channels.append('telegram')
        return channels
```

---

### FASE 5: Testing y Documentación (30 minutos)

#### 5.1. Script de testing

**Archivo nuevo:** `test/test_business_without_telegram.py`

```python
import asyncio
import httpx
import json

async def test_create_business_without_telegram():
    """
    Test: Crear negocio sin token de Telegram
    Debe funcionar correctamente y permitir operaciones normales
    """
    base_url = "http://localhost:8000/api/v1"
    
    # 1. Crear negocio SIN token
    business_data = {
        "name": "Test Business Sin Telegram",
        "business_type": "service",
        "email": "test-sin-telegram@example.com",
        "description": "Negocio de prueba sin Telegram",
        "chatbot_enabled": True
        # NO incluir telegram_bot_token
    }
    
    async with httpx.AsyncClient() as client:
        # Crear negocio
        response = await client.post(f"{base_url}/businesses/", json=business_data)
        print(f"Status: {response.status_code}")
        print(f"Response: {response.json()}")
        
        assert response.status_code == 201, f"Error: {response.text}"
        business = response.json()
        business_id = business['id']
        
        # Verificar que se creó sin token
        assert business['telegram_bot_token'] is None
        print("✅ Negocio creado sin token de Telegram")
        
        # 2. Crear producto (debe funcionar)
        product_data = {
            "name": "Producto Test",
            "description": "Producto de prueba",
            "price": 29.99,
            "business_id": business_id
        }
        
        response = await client.post(f"{base_url}/products/", json=product_data)
        assert response.status_code == 201
        print("✅ Producto creado correctamente")
        
        # 3. Verificar sincronización RAG (debe funcionar)
        # TODO: Agregar query RAG
        
        # 4. Crear servicio (debe funcionar)
        service_data = {
            "name": "Servicio Test",
            "description": "Servicio de prueba",
            "price": 49.99,
            "duration_minutes": 60,
            "business_id": business_id
        }
        
        response = await client.post(f"{base_url}/services/", json=service_data)
        assert response.status_code == 201
        print("✅ Servicio creado correctamente")
        
        print("\n✅ TODOS LOS TESTS PASARON - Negocio funciona sin Telegram")

if __name__ == "__main__":
    asyncio.run(test_create_business_without_telegram())
```

#### 5.2. Actualizar `.github/copilot-instructions.md`

**Sección a agregar/modificar:**

```markdown
### Configuración Multi-Canal

El sistema soporta tres canales de interacción:

1. **Plataforma Administrativa** (Siempre disponible)
   - Gestión de productos, servicios, citas
   - Dashboard de analíticas
   - Gestión de empleados

2. **Chat Web** (Siempre disponible)
   - Interfaz web para clientes
   - Sin requisitos de configuración externa
   - Mismo pipeline RAG que Telegram

3. **Telegram Bot** (Opcional)
   - Requiere `telegram_bot_token` configurado
   - Activación: `chatbot_enabled = True`
   - Validación: `business.has_telegram_integration`

### Creación de Negocios

**Sin Telegram:**
```python
business_data = {
    "name": "Mi Negocio",
    "business_type": "service",
    "email": "contacto@negocio.com"
    # telegram_bot_token es opcional
}
```

**Con Telegram:**
```python
business_data = {
    # ... campos básicos ...
    "telegram_bot_token": "123456:ABC...",
    "telegram_bot_username": "@mi_bot",
    "chatbot_enabled": True
}
```

### Verificación de Canales

```python
# Verificar si Telegram está disponible
if business.has_telegram_integration:
    await start_single_bot(business.id)

# Obtener canales activos
channels = business.integration_channels  # ['admin', 'chat_web', 'telegram']
```
```

#### 5.3. Actualizar README.md

**Sección de configuración:**

```markdown
## 🚀 Quick Start

### Opción 1: Sin Telegram (Solo Chat Web + Admin)

```bash
# .env mínimo
OPENAI_API_KEY=sk-...
DATABASE_URL=postgresql://...
REDIS_HOST=redis
# NO necesitas TELEGRAM_BOT_TOKEN
```

Crear negocio:
```bash
curl -X POST http://localhost:8000/api/v1/businesses/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Mi Negocio",
    "business_type": "service",
    "email": "contacto@ejemplo.com"
  }'
```

### Opción 2: Con Telegram

```bash
# .env completo
OPENAI_API_KEY=sk-...
TELEGRAM_BOT_TOKEN=123456:ABC...  # Opcional
USE_WEBHOOKS=false
```

Crear negocio con Telegram:
```bash
# Incluir telegram_bot_token en el JSON
```
```

---

## 📊 Checklist de Implementación

### Pre-implementación
- [x] Análisis de dependencias completado
- [x] Plan documentado
- [x] 🚨 Problema crítico de ChromaDB identificado
- [x] Ajustes según feedback (sin TelegramBotManager, filtrar chatbot_enabled)
- [ ] Backup de base de datos
- [ ] Branch de desarrollo creado

### 🚨 Fase 0: ChromaDB Desacoplado (CRÍTICO)
- [ ] Modificar `main.py` para inicializar ChromaDB con filtro: ACTIVE + chatbot_enabled
- [ ] NO crear método en TelegramBotManager (desacoplar de Telegram)
- [ ] Revisar `cleanup_and_resync_chromadb.py` si es necesario
- [ ] Test: Crear negocio sin token pero con chatbot_enabled → ChromaDB se inicializa
- [ ] Test: Reiniciar app → ChromaDB carga para negocios sin token
- [ ] Verificar logs muestran canales disponibles (Chat Web, Telegram, o ambos)

### Fase 1: Schemas
- [ ] Modificar `BusinessBase` en `schemas/business.py`
- [ ] Modificar `BusinessCreate` en `schemas/business.py`
- [ ] Actualizar docstring en `endpoints/business.py`
- [ ] Test manual: POST sin token devuelve 201

### Fase 2: Lógica de Negocio
- [ ] Agregar logs en `business_service.py`
- [ ] Verificar `telegram_bot_manager.py` (sin cambios)
- [ ] Test: Crear negocio sin token funciona end-to-end

### Fase 3: Templates
- [ ] Modificar `business_selector.html` - remover required
- [ ] Modificar `settings.html` - marcar como opcional
- [ ] Test manual: UI permite crear sin token
- [ ] Test manual: UI muestra ayuda contextual

### Fase 4: Validaciones
- [ ] Crear `business_validators.py`
- [ ] Aplicar validador en schema
- [ ] Agregar properties en model Business
- [ ] Revisar endpoints que usan telegram_bot_token
- [ ] Test: Validaciones funcionan correctamente

### Fase 5: Testing
- [ ] Crear `test_business_without_telegram.py`
- [ ] Ejecutar test suite completo
- [ ] Actualizar `copilot-instructions.md`
- [ ] Actualizar `README.md`
- [ ] Test: Negocio sin Telegram + productos + RAG funciona

### Post-implementación
- [ ] Code review
- [ ] Merge a main
- [ ] Deploy a staging
- [ ] Test en staging
- [ ] Deploy a production
- [ ] Actualizar documentación de usuario

---

## 🔄 Orden de Ejecución Recomendado

1. **Crear branch**: `git checkout -b feature/optional-telegram-token`
2. **🚨 EJECUTAR FASE 0 PRIMERO** (ChromaDB desacoplado - sin esto nada funciona)
3. **Ejecutar fases en orden**: 0 → 1 → 2 → 3 → 4 → 5
4. **Testing entre fases**: No pasar a siguiente fase sin validar anterior
5. **Commit atómicos**: Un commit por fase con mensaje descriptivo

**NOTA CRÍTICA**: La Fase 0 es BLOQUEANTE. Sin ella, los negocios sin token
no tendrán ChromaDB y el sistema no funcionará para Chat Web.

**Filtro ChromaDB**: Solo negocios con `status=ACTIVE` Y `chatbot_enabled=True`
(con o sin `telegram_bot_token`).

---

## ⚠️ Consideraciones y Riesgos

### Riesgos Mitigados
- ✅ **Database constraints**: Token es nullable en migración
- ⚠️ **Bot manager**: Ya filtra negocios sin token (correcto para bots, necesita método alternativo)
- ⚠️ **RAG sync**: No depende del token, pero inicialización SÍ depende (FASE 0 lo corrige)

### Riesgos a Monitorear
- ⚠️ **Código legacy**: Puede haber código que asume token existe
- ⚠️ **Tests existentes**: Pueden fallar si asumen token obligatorio
- ⚠️ **Webhooks**: Verificar que no se registren webhooks sin token

### Rollback Plan
Si algo sale mal:
```bash
# 1. Revertir migración de schema si se creó
alembic downgrade -1

# 2. Revertir código
git revert <commit-hash>

# 3. Re-deploy versión anterior
docker-compose down && docker-compose up --build
```

---

## 📈 Métricas de Éxito

- [ ] Negocio se puede crear sin `telegram_bot_token`
- [ ] Productos/Servicios funcionan sin token
- [ ] RAG sync funciona sin token
- [ ] Chat Web funciona sin token
- [ ] Plataforma admin funciona sin token
- [ ] Negocios con token siguen funcionando igual
- [ ] Zero downtime en producción
- [ ] Tests pasan al 100%

---

## 🚀 Siguientes Pasos Post-Migración

1. **Migrar negocios existentes**: Script para identificar negocios que no usan Telegram
2. **Dashboard de canales**: UI para ver qué canales tiene cada negocio
3. **Activación selectiva**: Permitir activar/desactivar canales independientemente
4. **Analytics por canal**: Métricas separadas para cada canal

---

## 📞 Contacto y Soporte

Para preguntas sobre esta migración:
- **Documentación**: Este archivo
- **Código relacionado**: Ver enlaces en secciones correspondientes
- **Testing**: `test/test_business_without_telegram.py`