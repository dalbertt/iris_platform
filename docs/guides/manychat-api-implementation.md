# Implementación: Manychat Send API para Resolver Timeouts

## 🎯 Solución Elegida: Async Response con Manychat Send API

**Arquitectura**:
```
Instagram → Manychat HTTP Module → POST /webhook/{business_id}
                                         ↓
                                    Responde 200 OK (< 500ms)
                                         ↓
                                    FastAPI BackgroundTask
                                         ↓
                                    Procesa mensaje (10-15 seg)
                                         ↓
                           POST https://api.manychat.com/fb/sending/sendContent
                                         ↓
                                    Usuario en Instagram
```

**Ventajas**:
- ✅ **Sin timeout**: Webhook responde inmediatamente
- ✅ **Sin servicios externos**: No necesitas Make.com o Apps Script
- ✅ **Control total**: Todo en tu código
- ✅ **Manejo de errores robusto**: Puedes reintentar envíos fallidos
- ✅ **Escalable**: Background tasks asíncronos

---

## 📋 Requisitos Previos

### 1. Manychat API Token

**¿Dónde obtenerlo?**
- Dashboard de Manychat → Settings → API
- Necesitas plan **Pro** de Manychat ($15/mes) para acceso a Send API
- Generar API Token con permisos de `fb:messaging`

**Scopes necesarios**:
```
fb:user:read       # Leer info del subscriber
fb:messaging       # Enviar mensajes
```

### 2. Subscriber ID

El `subscriber_id` viene en el webhook de Manychat:
```json
{
  "user_id": "1234567890",           // ← Este es el subscriber_id
  "first_name": "Juan",
  "last_name": "Pérez",
  "last_input_text": "Hola, necesito ayuda"
}
```

**⚠️ IMPORTANTE**: `user_id` de Manychat ≠ `user_id` de Instagram. Manychat usa su propio ID interno.

---

## 🔧 Implementación Paso a Paso

### FASE 1: Actualizar Modelo Business

Agregar campo para almacenar API Token de Manychat:

```python
# app/models/business.py

class Business(Base):
    __tablename__ = "businesses"
    
    # ... campos existentes ...
    
    # Manychat integration
    manychat_enabled = Column(Boolean, default=False)
    manychat_api_token = Column(String(500), nullable=True)  # ← NUEVO
    
    # Opcional: configuración adicional
    manychat_webhook_secret = Column(String(255), nullable=True)  # Para validar webhooks
```

**Migración Alembic**:
```bash
# Crear migración
alembic revision --autogenerate -m "add_manychat_api_token"

# Aplicar
alembic upgrade head
```

---

### FASE 2: Servicio de Manychat Send API

Crear servicio dedicado para enviar mensajes vía Manychat:

```python
# app/services/manychat_service.py

import httpx
import logging
from typing import Optional, Dict, List
from sqlalchemy.orm import Session
from app.models.business import Business

_logger = logging.getLogger(__name__)


class ManychatService:
    """
    Servicio para interactuar con Manychat Send API
    Documentación: https://api.manychat.com/swagger#/Sending
    """
    
    BASE_URL = "https://api.manychat.com/fb"
    
    def __init__(self):
        self.client = None  # Se crea por request para usar async context
    
    async def send_text_message(
        self,
        subscriber_id: str,
        message: str,
        business_id: int,
        db: Session
    ) -> bool:
        """
        Envía mensaje de texto a usuario en Instagram vía Manychat
        
        Args:
            subscriber_id: ID del usuario en Manychat (viene en webhook como user_id)
            message: Texto a enviar (sin Markdown, Instagram no lo soporta)
            business_id: ID del negocio
            db: Sesión de base de datos
            
        Returns:
            True si se envió correctamente, False si falló
        """
        try:
            # Obtener business y validar API token
            business = db.query(Business).filter(Business.id == business_id).first()
            
            if not business:
                _logger.error(f"[Manychat] Business {business_id} no encontrado")
                return False
            
            if not business.manychat_api_token:
                _logger.error(f"[Manychat] Business '{business.name}' no tiene API token configurado")
                return False
            
            # Preparar payload según documentación de Manychat
            payload = {
                "subscriber_id": subscriber_id,
                "data": {
                    "version": "v2",
                    "content": {
                        "messages": [
                            {
                                "type": "text",
                                "text": message
                            }
                        ]
                    }
                }
            }
            
            # Enviar a Manychat Send API
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.BASE_URL}/sending/sendContent",
                    headers={
                        "Authorization": f"Bearer {business.manychat_api_token}",
                        "Content-Type": "application/json"
                    },
                    json=payload,
                    timeout=10.0
                )
                
                # Log de respuesta
                _logger.info(
                    f"[Manychat] Send API response: "
                    f"status={response.status_code}, "
                    f"subscriber={subscriber_id[:10]}..."
                )
                
                if response.status_code == 200:
                    _logger.info(f"[Manychat] ✅ Mensaje enviado exitosamente a {subscriber_id}")
                    return True
                else:
                    _logger.error(
                        f"[Manychat] ❌ Error enviando mensaje: "
                        f"status={response.status_code}, "
                        f"response={response.text}"
                    )
                    return False
        
        except httpx.TimeoutException:
            _logger.error(f"[Manychat] ⏱️ Timeout enviando a API de Manychat")
            return False
        
        except Exception as e:
            _logger.error(f"[Manychat] ❌ Error inesperado: {e}", exc_info=True)
            return False
    
    async def send_multiple_messages(
        self,
        subscriber_id: str,
        messages: List[str],
        business_id: int,
        db: Session,
        delay_between_messages: float = 0.5
    ) -> bool:
        """
        Envía múltiples mensajes con delay entre ellos (simular typing)
        
        Args:
            subscriber_id: ID del usuario
            messages: Lista de mensajes a enviar
            business_id: ID del negocio
            db: Sesión de base de datos
            delay_between_messages: Segundos de espera entre mensajes
            
        Returns:
            True si TODOS se enviaron correctamente
        """
        import asyncio
        
        if not messages:
            _logger.warning("[Manychat] Lista de mensajes vacía")
            return False
        
        success_count = 0
        
        for idx, message in enumerate(messages):
            # Enviar mensaje
            success = await self.send_text_message(
                subscriber_id=subscriber_id,
                message=message,
                business_id=business_id,
                db=db
            )
            
            if success:
                success_count += 1
            else:
                _logger.warning(f"[Manychat] Falló envío de mensaje {idx + 1}/{len(messages)}")
            
            # Delay entre mensajes (excepto el último)
            if idx < len(messages) - 1:
                await asyncio.sleep(delay_between_messages)
        
        _logger.info(f"[Manychat] Enviados {success_count}/{len(messages)} mensajes")
        return success_count == len(messages)
    
    async def send_with_quick_replies(
        self,
        subscriber_id: str,
        message: str,
        quick_replies: List[Dict[str, str]],
        business_id: int,
        db: Session
    ) -> bool:
        """
        Envía mensaje con botones de respuesta rápida
        
        Args:
            subscriber_id: ID del usuario
            message: Texto del mensaje
            quick_replies: Lista de botones, ej: [{"title": "Sí", "payload": "YES"}]
            business_id: ID del negocio
            db: Sesión de base de datos
            
        Returns:
            True si se envió correctamente
        """
        try:
            business = db.query(Business).filter(Business.id == business_id).first()
            
            if not business or not business.manychat_api_token:
                return False
            
            # Formato de quick replies según Manychat API
            formatted_replies = []
            for reply in quick_replies:
                formatted_replies.append({
                    "type": "node",
                    "caption": reply.get("title", ""),
                    "target": reply.get("payload", "")  # Puede ser node ID o texto
                })
            
            payload = {
                "subscriber_id": subscriber_id,
                "data": {
                    "version": "v2",
                    "content": {
                        "messages": [
                            {
                                "type": "text",
                                "text": message,
                                "quick_replies": formatted_replies
                            }
                        ]
                    }
                }
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.BASE_URL}/sending/sendContent",
                    headers={
                        "Authorization": f"Bearer {business.manychat_api_token}",
                        "Content-Type": "application/json"
                    },
                    json=payload,
                    timeout=10.0
                )
                
                return response.status_code == 200
        
        except Exception as e:
            _logger.error(f"[Manychat] Error enviando quick replies: {e}")
            return False


# Instancia global
manychat_service = ManychatService()
```

---

### FASE 3: Modificar Endpoint Webhook

Actualizar `/manychat/webhook/{business_id}` para responder inmediatamente y procesar en background:

```python
# app/api/endpoints/manychat.py

from fastapi import BackgroundTasks
from app.services.manychat_service import manychat_service

@router.post("/webhook/{business_id}")
async def manychat_webhook(
    business_id: int,
    request: Request,
    background_tasks: BackgroundTasks,  # ← NUEVO
    db: Session = Depends(get_database)
):
    """
    Webhook para recibir mensajes desde Manychat (Instagram).
    VERSIÓN ASYNC: Responde inmediatamente y procesa en background.
    """
    try:
        # ═══════════════════════════════════════════════════════════════
        # PASO 1: VALIDACIÓN RÁPIDA (< 100ms)
        # ═══════════════════════════════════════════════════════════════
        
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            _logger.warning(f"Intento de acceso a negocio inexistente: {business_id}")
            return _simple_success_response()  # 200 OK sin respuesta de texto
        
        if not business.manychat_enabled:
            _logger.warning(f"Manychat no habilitado para negocio '{business.name}'")
            return _simple_success_response()
        
        # Validar API token configurado
        if not business.manychat_api_token:
            _logger.error(f"[Manychat] Business '{business.name}' sin API token configurado")
            # Enviar error directo (no hay forma de enviar async sin token)
            return _error_response("⚠️ Configuración incompleta. Contacta al administrador.")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 2: EXTRAER DATOS DEL PAYLOAD (< 50ms)
        # ═══════════════════════════════════════════════════════════════
        
        payload = await request.json()
        _logger.info(f"[Manychat] 📩 Payload recibido para business {business_id}")
        
        user_message = payload.get("last_input_text", "").strip()
        subscriber_id = payload.get("user_id", "unknown")  # ← Subscriber ID de Manychat
        first_name = payload.get("first_name", "Usuario")
        last_name = payload.get("last_name", "")
        full_name = f"{first_name} {last_name}".strip()
        
        _logger.info(f"[Manychat] 👤 Usuario: {full_name} (Subscriber: {subscriber_id[:10]}...)")
        _logger.info(f"[Manychat] 💬 Mensaje: '{user_message}'")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 3: ENCOLAR PROCESAMIENTO EN BACKGROUND
        # ═══════════════════════════════════════════════════════════════
        
        background_tasks.add_task(
            process_manychat_message_async,
            business_id=business_id,
            subscriber_id=subscriber_id,
            user_message=user_message,
            full_name=full_name,
            payload=payload
        )
        
        _logger.info(f"[Manychat] ⚡ Mensaje encolado para procesamiento async")
        
        # ═══════════════════════════════════════════════════════════════
        # PASO 4: RESPONDER INMEDIATAMENTE A MANYCHAT (< 500ms total)
        # ═══════════════════════════════════════════════════════════════
        
        return _simple_success_response()
        
    except json.JSONDecodeError as e:
        _logger.error(f"❌ Error decodificando JSON de Manychat: {e}")
        return _simple_success_response()  # 200 OK para que Manychat no reintente
    
    except Exception as e:
        _logger.error(f"❌ Error procesando webhook: {e}", exc_info=True)
        return _simple_success_response()


def _simple_success_response() -> JSONResponse:
    """
    Respuesta 200 OK sin contenido.
    Manychat solo necesita un 200 para confirmar recepción.
    """
    return JSONResponse(
        content={"status": "received"},
        status_code=200
    )
```

---

### FASE 4: Worker de Procesamiento Asíncrono

Función background task que procesa el mensaje y envía respuesta vía Manychat API:

```python
# app/api/endpoints/manychat.py (continuación)

async def process_manychat_message_async(
    business_id: int,
    subscriber_id: str,
    user_message: str,
    full_name: str,
    payload: dict
):
    """
    Background task que procesa mensaje sin restricción de timeout.
    Se ejecuta DESPUÉS de que el webhook ya respondió 200 OK.
    
    FLUJO:
    1. Obtener contexto conversacional
    2. Análisis de intención
    3. Recuperación RAG
    4. Procesamiento con OpenAI Tools
    5. Envío vía Manychat Send API
    """
    from app.database import get_database
    from app.services.intent_analyzer import intent_analyzer
    from app.services.retrieval_strategy import get_retrieval_config, enrich_config_with_entities
    from app.services.rag_service import rag_service
    from app.services.unified_conversation_with_tools import unified_conversation_with_tools
    from app.services.conversation_context_service import conversation_context_service
    import time
    
    _logger.info(f"[Manychat Async] 🚀 Iniciando procesamiento para subscriber {subscriber_id[:10]}...")
    
    try:
        # Obtener sesión de DB (NO usar Depends en background task)
        db = next(get_database())
        
        try:
            # ═══════════════════════════════════════════════════════════════
            # PASO 1: CONTEXTO CONVERSACIONAL
            # ═══════════════════════════════════════════════════════════════
            
            chat_id = f"manychat_{subscriber_id}_{business_id}"
            context = conversation_context_service.get_context(chat_id)
            
            # Agregar mensaje actual
            context.append({
                "role": "user",
                "content": user_message,
                "timestamp": time.time(),
                "platform": "instagram",
                "user_id": subscriber_id,
                "user_name": full_name
            })
            
            context = context[-10:]  # Últimos 10 mensajes
            
            # Formatear contexto
            if len(context) > 1:
                conversation_context = f"Conversación continua de Instagram con {full_name}.\n\nHistorial reciente:\n"
                for msg in context[:-1]:
                    role = "Cliente" if msg["role"] == "user" else "Asistente"
                    conversation_context += f"{role}: {msg['content']}\n"
                conversation_context += f"\nNueva consulta del cliente: {user_message}"
            else:
                conversation_context = f"Nueva conversación de Instagram con {full_name}.\nPrimera consulta: {user_message}"
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 2: ANÁLISIS DE INTENCIÓN
            # ═══════════════════════════════════════════════════════════════
            
            intent_analysis = await intent_analyzer.analyze_light(
                user_message=user_message,
                conversation_context=context[-3:] if len(context) > 1 else []
            )
            
            _logger.info(f"[Manychat Async] Intención: {intent_analysis.intention}")
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 3: RECUPERACIÓN RAG
            # ═══════════════════════════════════════════════════════════════
            
            retrieval_config = get_retrieval_config(intent_analysis.intention)
            retrieval_config = enrich_config_with_entities(retrieval_config, intent_analysis.entities)
            
            retrieved_documents = []
            if not retrieval_config.skip_retrieval:
                retrieved_documents = await rag_service.retrieve_from_vector_db(
                    query=intent_analysis.expanded_query,
                    business_id=business_id,
                    k=retrieval_config.k,
                    doc_types=retrieval_config.doc_types,
                    metadata_filters=retrieval_config.metadata_filters,
                    k_distribution=retrieval_config.k_distribution
                )
                _logger.info(f"[Manychat Async] Documentos recuperados: {len(retrieved_documents)}")
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 4: PROCESAMIENTO CON OPENAI TOOLS
            # ═══════════════════════════════════════════════════════════════
            
            unified_response_data = await unified_conversation_with_tools.process_message_with_tools(
                user_message=user_message,
                conversation_context=conversation_context,
                business_id=business_id,
                chat_id=chat_id,
                db=db,
                retrieved_documents=retrieved_documents,
                intent_analysis=intent_analysis
            )
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 5: EXTRAER MENSAJES Y FORMATEAR PARA INSTAGRAM
            # ═══════════════════════════════════════════════════════════════
            
            messages_to_send = unified_response_data.get("messages", [])
            
            if not messages_to_send:
                _logger.error("[Manychat Async] No hay mensajes para enviar")
                messages_to_send = [{"content": "Disculpa, no pude procesar tu consulta."}]
            
            # Combinar mensajes (Instagram prefiere un solo mensaje)
            message_contents = [
                msg.get("content", "") 
                for msg in messages_to_send 
                if isinstance(msg, dict) and msg.get("content")
            ]
            
            combined_response = "\n\n".join(message_contents) if message_contents else \
                "Hola, soy Iris. ¿En qué puedo ayudarte?"
            
            # Limpiar Markdown para Instagram
            instagram_response = markdown_to_plain_text(combined_response)
            
            _logger.info(f"[Manychat Async] 📝 Respuesta preparada ({len(instagram_response)} chars)")
            
            # ═══════════════════════════════════════════════════════════════
            # PASO 6: ENVIAR VÍA MANYCHAT SEND API
            # ═══════════════════════════════════════════════════════════════
            
            success = await manychat_service.send_text_message(
                subscriber_id=subscriber_id,
                message=instagram_response,
                business_id=business_id,
                db=db
            )
            
            if success:
                _logger.info(f"[Manychat Async] ✅ Respuesta enviada exitosamente")
                
                # Guardar respuesta en contexto
                context.append({
                    "role": "assistant",
                    "content": instagram_response,
                    "timestamp": time.time(),
                    "platform": "instagram"
                })
                
                conversation_context_service.save_context(chat_id, context)
            else:
                _logger.error(f"[Manychat Async] ❌ Falló envío a Manychat API")
        
        finally:
            # Cerrar sesión de DB
            db.close()
    
    except Exception as e:
        _logger.error(f"[Manychat Async] ❌ Error en procesamiento: {e}", exc_info=True)
        
        # Intentar enviar mensaje de error al usuario
        try:
            db = next(get_database())
            await manychat_service.send_text_message(
                subscriber_id=subscriber_id,
                message="⚠️ Ocurrió un error procesando tu mensaje. Por favor intenta nuevamente.",
                business_id=business_id,
                db=db
            )
            db.close()
        except:
            _logger.error("[Manychat Async] No se pudo enviar mensaje de error al usuario")
```

---

## 🧪 Testing

### 1. Configurar API Token en Base de Datos

```sql
-- Actualizar business con Manychat API token
UPDATE businesses 
SET 
    manychat_api_token = 'tu_api_token_aqui',
    manychat_enabled = true
WHERE id = 1;
```

O vía API:
```bash
curl -X PUT "http://localhost:8000/api/v1/businesses/1" \
  -H "Content-Type: application/json" \
  -d '{
    "manychat_api_token": "tu_api_token_aqui",
    "manychat_enabled": true
  }'
```

### 2. Endpoint de Testing

Agregar endpoint para probar Send API sin webhook:

```python
# app/api/endpoints/manychat.py

@router.post("/test-send/{business_id}")
async def test_send_api(
    business_id: int,
    subscriber_id: str,
    message: str,
    db: Session = Depends(get_database)
):
    """
    Endpoint de testing para probar Manychat Send API
    
    Ejemplo:
    POST /api/v1/manychat/test-send/1?subscriber_id=123456&message=Hola
    """
    success = await manychat_service.send_text_message(
        subscriber_id=subscriber_id,
        message=message,
        business_id=business_id,
        db=db
    )
    
    return {
        "success": success,
        "subscriber_id": subscriber_id,
        "message": message,
        "business_id": business_id
    }
```

### 3. Validar Flujo Completo

1. **Enviar mensaje de prueba** desde Instagram a tu bot de Manychat
2. **Verificar logs**:
   ```
   [Manychat] 📩 Payload recibido para business 1
   [Manychat] ⚡ Mensaje encolado para procesamiento async
   [Manychat Async] 🚀 Iniciando procesamiento...
   [Manychat Async] Intención: consulta_producto
   [Manychat Async] Documentos recuperados: 3
   [Manychat Async] 📝 Respuesta preparada (150 chars)
   [Manychat] ✅ Mensaje enviado exitosamente
   ```
3. **Verificar respuesta** en Instagram

---

## 📊 Monitoreo y Métricas

### Logs Estructurados

```python
# app/services/manychat_service.py

import structlog

_logger = structlog.get_logger(__name__)

async def send_text_message(...):
    start_time = time.time()
    
    # ... envío ...
    
    duration = time.time() - start_time
    
    _logger.info(
        "manychat_send_api",
        subscriber_id=subscriber_id[:10],
        business_id=business_id,
        success=success,
        duration_ms=int(duration * 1000),
        message_length=len(message)
    )
```

### Métricas Recomendadas

- ⏱️ **Tiempo de respuesta webhook**: < 500ms
- 📨 **Tiempo procesamiento background**: promedio 10-15 seg
- ✅ **Tasa de éxito envío**: > 95%
- ❌ **Tasa de error**: < 5%
- 🔄 **Mensajes en cola**: monitorear si crece

---

## ⚠️ Consideraciones Importantes

### 1. Rate Limits de Manychat

- **Send API**: 100 requests/segundo por token
- **Por usuario**: 1 mensaje cada 0.5 segundos (recomendado)
- Si superas límite: HTTP 429 (Too Many Requests)

**Solución**: Implementar throttling en `manychat_service.py`

### 2. Reintentos en Caso de Fallo

```python
# app/services/manychat_service.py

from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10)
)
async def send_text_message_with_retry(...):
    """Versión con reintentos automáticos"""
    return await send_text_message(...)
```

### 3. Validación de Webhook (Seguridad)

Manychat puede firmar webhooks con secret:

```python
import hmac
import hashlib

def validate_manychat_signature(
    payload: bytes,
    signature: str,
    secret: str
) -> bool:
    """Valida que el webhook viene de Manychat"""
    expected = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(expected, signature)
```

### 4. Manejo de Mensajes Duplicados

Instagram/Manychat puede enviar el mismo mensaje 2 veces:

```python
# En process_manychat_message_async
message_hash = hashlib.md5(
    f"{subscriber_id}:{user_message}:{int(time.time() / 60)}"
    .encode()
).hexdigest()

# Guardar en Redis con TTL de 2 minutos
if redis_client.exists(f"processed_message:{message_hash}"):
    _logger.info("[Manychat] Mensaje duplicado ignorado")
    return

redis_client.setex(f"processed_message:{message_hash}", 120, "1")
```

---

## 🚀 Próximos Pasos

### Corto Plazo
1. ✅ Implementar modificaciones en código (2-3 horas)
2. ✅ Testing con usuario real en Instagram (30 min)
3. ✅ Monitorear logs por 1 semana

### Mediano Plazo
- Implementar reintentos automáticos
- Agregar métricas a dashboard
- Optimizar pipeline RAG (ver Solución 4 del análisis)

### Largo Plazo
- Considerar Celery si el volumen crece >10,000 msg/día
- Implementar queue persistente (RabbitMQ/Redis Streams)

---

## 📚 Referencias

- [Manychat Send API Documentation](https://api.manychat.com/swagger#/Sending)
- [FastAPI BackgroundTasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [Instagram Message Limits](https://developers.facebook.com/docs/messenger-platform/policy/policy-overview/#message_tags)
