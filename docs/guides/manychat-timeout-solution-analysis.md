# Análisis: Solución para Timeouts en Manychat Webhook

## 📋 Problema Identificado

**Síntoma**: El webhook de Manychat (`/manychat/webhook/{business_id}`) tiene un timeout HTTP menor al tiempo que toma el sistema en procesar y responder.

**Causa Raíz**: El flujo actual es **síncrono y bloqueante**:
```
Instagram → Manychat → POST /manychat/webhook/{business_id} → [ESPERA] → Respuesta
                                    ↓
                           1. Análisis de intención (OpenAI)
                           2. Recuperación RAG (ChromaDB)
                           3. Análisis de cliente (OpenAI)
                           4. Conversación con Tools (OpenAI + loops)
                           5. Formateo respuesta
                                    ↓
                              TIMEOUT (Manychat desconecta)
```

**Tiempo Promedio de Procesamiento**:
- Análisis de intención: ~1-2 segundos
- Recuperación RAG: ~0.5-1 segundo
- Análisis de cliente: ~2-3 segundos
- Conversación con Tools: ~3-5 segundos (puede ser más con múltiples tool calls)
- **TOTAL**: 7-12 segundos (puede llegar a 15-20 segundos en casos complejos)

**Timeout de Manychat**: ~5-10 segundos (estimado, varía según configuración)

---

## 🎯 Soluciones Propuestas

### ✅ **SOLUCIÓN 1: Patrón Async Response (RECOMENDADA)**

**Arquitectura**: Webhook inmediato + Worker asíncrono + API de envío de Manychat

```
Instagram → Manychat → POST /webhook (responde 200 OK inmediato)
                            ↓
                       Redis Queue
                            ↓
                    Background Worker (FastAPI BackgroundTasks o Celery)
                            ↓
                    Procesa mensaje completo
                            ↓
                    POST a Manychat Send API → Usuario en Instagram
```

**Ventajas**:
- ✅ Webhook responde en <500ms (solo valida y encola)
- ✅ Sin cambios en la lógica RAG/Tools existente
- ✅ Escalable (múltiples workers si crece el tráfico)
- ✅ Manejo de errores robusto (reintentos en worker)
- ✅ Monitoreo completo del pipeline

**Desventajas**:
- ⚠️ Requiere API de envío de Manychat (Send API)
- ⚠️ Complejidad de infraestructura moderada

**Implementación**:

#### Paso 1: Modificar endpoint webhook (respuesta inmediata)
```python
@router.post("/webhook/{business_id}")
async def manychat_webhook(
    business_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_database)
):
    # 1. Validación rápida (negocio existe, manychat habilitado)
    business = db.query(Business).filter(Business.id == business_id).first()
    if not business or not business.manychat_enabled:
        return _error_response("⚠️ Configuración inválida")
    
    # 2. Extraer payload
    payload = await request.json()
    user_message = payload.get("last_input_text", "").strip()
    user_id = payload.get("user_id", "unknown")
    
    # 3. Encolar procesamiento en background
    background_tasks.add_task(
        process_manychat_message_async,
        business_id=business_id,
        user_id=user_id,
        user_message=user_message,
        payload=payload
    )
    
    # 4. Respuesta INMEDIATA a Manychat (< 500ms)
    return JSONResponse(
        content={"status": "processing"},
        status_code=200
    )
```

#### Paso 2: Worker asíncrono
```python
async def process_manychat_message_async(
    business_id: int,
    user_id: str,
    user_message: str,
    payload: dict
):
    """
    Background task que procesa el mensaje sin timeout
    """
    try:
        # TODO EL PROCESAMIENTO ACTUAL (sin cambios)
        # - Análisis de intención
        # - RAG retrieval
        # - Unified conversation with tools
        # - Formateo de respuesta
        
        response_text = await procesar_mensaje_completo(...)
        
        # Enviar respuesta via Manychat Send API
        await send_to_manychat(
            user_id=user_id,
            business_id=business_id,
            message=response_text
        )
        
    except Exception as e:
        _logger.error(f"Error en worker async: {e}")
        # Enviar mensaje de error al usuario
        await send_to_manychat(
            user_id=user_id,
            business_id=business_id,
            message="⚠️ Error procesando tu mensaje. Intenta nuevamente."
        )
```

#### Paso 3: Integración con Manychat Send API
```python
async def send_to_manychat(user_id: str, business_id: int, message: str):
    """
    Envía mensaje al usuario vía Manychat Send API
    """
    business = get_business(business_id)
    
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.manychat.com/fb/sending/sendContent",
            headers={
                "Authorization": f"Bearer {business.manychat_api_token}",
                "Content-Type": "application/json"
            },
            json={
                "subscriber_id": user_id,
                "data": {
                    "version": "v2",
                    "content": {
                        "messages": [
                            {"type": "text", "text": message}
                        ]
                    }
                }
            },
            timeout=10.0
        )
        
        if response.status_code != 200:
            _logger.error(f"Error enviando a Manychat: {response.text}")
            raise Exception(f"Manychat Send API error: {response.status_code}")
```

**Requisitos**:
1. API Token de Manychat (agregar a modelo `Business.manychat_api_token`)
2. Subscriber ID desde webhook de Manychat
3. Configurar Send API en Manychat dashboard

---

### ✅ **SOLUCIÓN 2: Make.com como Orquestador (ALTERNATIVA SIMPLE)**

**Arquitectura**: Manychat → Make.com → Tu API → Make.com → Manychat

```
Instagram → Manychat → Webhook a Make.com
                            ↓
                       Make HTTP Module (POST a tu API)
                       [Timeout: 120 segundos]
                            ↓
                       Tu API procesa (10-15 seg)
                            ↓
                       Make recibe respuesta
                            ↓
                       Make.com Send to Manychat Module → Usuario
```

**Ventajas**:
- ✅ **CERO cambios en código backend** (solo ajustar respuesta JSON)
- ✅ Make.com tiene timeout de 120 segundos (suficiente)
- ✅ Interface visual para debugging
- ✅ Reintentos automáticos configurables
- ✅ Logging integrado de Make.com
- ✅ Escalamiento automático

**Desventajas**:
- 💰 Costo de Make.com (pero tier gratuito puede ser suficiente)
- ⚠️ Dependencia de servicio externo
- ⚠️ Latencia adicional (~200-500ms por hop)

**Implementación en Make.com**:

#### Escenario Make.com:
1. **Webhook Module** (recibe de Manychat)
   - Trigger: Webhook URL
   - Parse: JSON payload

2. **HTTP Module** (llama a tu API)
   - URL: `https://tu-dominio.com/api/v1/manychat/process-message`
   - Method: POST
   - Timeout: 120 segundos
   - Body: Forward Manychat payload

3. **Manychat Send Message Module**
   - Subscriber ID: {{webhook.user_id}}
   - Message: {{http_response.message}}

#### Ajuste mínimo en tu código:
```python
@router.post("/process-message")  # Nuevo endpoint para Make.com
async def process_message_for_make(
    request: Request,
    db: Session = Depends(get_database)
):
    """
    Endpoint optimizado para Make.com (respuesta simple)
    """
    payload = await request.json()
    
    # TODO EL PROCESAMIENTO ACTUAL
    response_text = await procesar_mensaje_completo(...)
    
    # Respuesta simple para Make.com
    return {
        "message": response_text,
        "user_id": payload.get("user_id"),
        "success": True
    }
```

**Configuración Make.com**:
- Costo: ~$9/mes (1000 operaciones = ~333 conversaciones de 3 mensajes)
- Tier gratuito: 1000 ops/mes (suficiente para testing)

---

### ✅ **SOLUCIÓN 3: Google Apps Script como Proxy (ECONÓMICA)**

**Arquitectura**: Similar a Make.com pero usando Google Apps Script como orquestador gratuito

```
Instagram → Manychat → Webhook a Google Apps Script
                            ↓
                       Apps Script → UrlFetchApp.fetch(tu_api)
                       [Timeout: 60 segundos]
                            ↓
                       Tu API procesa
                            ↓
                       Apps Script → POST a Manychat Send API
```

**Ventajas**:
- ✅ **GRATUITO** (6 min/ejecución, suficiente para tu caso)
- ✅ Sin cambios en código backend
- ✅ Timeout de 60 segundos (suficiente)
- ✅ Integración con Google Sheets para logging (opcional)

**Desventajas**:
- ⚠️ Límites de cuota diaria (pero muy generosos)
- ⚠️ Performance ligeramente inferior a Make.com
- ⚠️ Requiere mantener script en Google

**Implementación Google Apps Script**:

```javascript
function doPost(e) {
  try {
    // 1. Parse payload de Manychat
    const payload = JSON.parse(e.postData.contents);
    const userId = payload.user_id;
    const message = payload.last_input_text;
    const businessId = extractBusinessId(e.parameter.path); // De URL
    
    // 2. Llamar a tu API (60 seg timeout)
    const response = UrlFetchApp.fetch(
      `https://tu-dominio.com/api/v1/manychat/process-message`,
      {
        method: 'POST',
        contentType: 'application/json',
        payload: JSON.stringify(payload),
        muteHttpExceptions: true,
        timeout: 60000 // 60 segundos
      }
    );
    
    const result = JSON.parse(response.getContentText());
    
    // 3. Enviar respuesta a Manychat
    sendToManychat(userId, result.message, businessId);
    
    // 4. Log en Google Sheet (opcional)
    logToSheet(userId, message, result.message);
    
    return ContentService.createTextOutput("OK");
    
  } catch (error) {
    Logger.log("Error: " + error);
    // Enviar mensaje de error al usuario
    sendToManychat(userId, "⚠️ Error procesando mensaje", businessId);
    return ContentService.createTextOutput("ERROR");
  }
}

function sendToManychat(userId, message, businessId) {
  // Obtener API token desde Properties Service
  const apiToken = PropertiesService.getScriptProperties()
    .getProperty(`MANYCHAT_TOKEN_${businessId}`);
  
  UrlFetchApp.fetch(
    "https://api.manychat.com/fb/sending/sendContent",
    {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${apiToken}`,
        'Content-Type': 'application/json'
      },
      payload: JSON.stringify({
        subscriber_id: userId,
        data: {
          version: "v2",
          content: {
            messages: [{ type: "text", text: message }]
          }
        }
      })
    }
  );
}

function logToSheet(userId, userMessage, botResponse) {
  const sheet = SpreadsheetApp.openById("YOUR_SHEET_ID").getActiveSheet();
  sheet.appendRow([
    new Date(),
    userId,
    userMessage,
    botResponse
  ]);
}
```

**Despliegue**:
1. Apps Script → New Project
2. Pegar código
3. Deploy → Web App
4. Permisos: "Anyone" (o "Anyone with link")
5. Copiar URL → Configurar en Manychat webhook

---

### ⚠️ **SOLUCIÓN 4: Optimización del Pipeline (PARCIAL)**

**Estrategia**: Reducir tiempo de procesamiento sin cambiar arquitectura

**Mejoras posibles**:

#### 1. Caché agresivo de embeddings
```python
# En RAGService
self.embedding_cache = {}  # Cache en memoria

async def retrieve_from_vector_db(self, query: str, ...):
    cache_key = f"{business_id}:{query[:50]}"
    
    if cache_key in self.embedding_cache:
        _logger.info("🎯 Cache hit de embeddings")
        return self.embedding_cache[cache_key]
    
    # Proceso normal...
    results = await self._do_retrieval(...)
    
    # Cache con TTL de 5 min
    self.embedding_cache[cache_key] = results
    return results
```

#### 2. Paralelizar llamadas OpenAI
```python
# En unified_conversation_with_tools.py
async def process_message_with_tools(...):
    # ANTES: Secuencial (5-8 seg)
    # customer_analysis = await self._analyze_customer(...)
    # response = await self._conversation_with_tools(...)
    
    # DESPUÉS: Paralelo (3-5 seg)
    customer_task = asyncio.create_task(self._analyze_customer(...))
    conversation_task = asyncio.create_task(self._conversation_with_tools(...))
    
    customer_analysis, response = await asyncio.gather(
        customer_task,
        conversation_task
    )
```

#### 3. Timeout reducido en OpenAI
```python
# En config.py
OPENAI_TIMEOUT_MANYCHAT = 5  # Segundos (vs 30 actual)

# En rag_service.py
self.llm = ChatOpenAI(
    timeout=settings.OPENAI_TIMEOUT_MANYCHAT if is_manychat else 30,
    max_tokens=1000 if is_manychat else 2500  # Respuestas más cortas
)
```

#### 4. Skip análisis de cliente en casos simples
```python
if intent_analysis.intention in ["saludo", "despedida", "agradecimiento"]:
    # Respuesta directa sin análisis de cliente (ahorra 2-3 seg)
    return await self._quick_response(user_message)
```

**Mejora esperada**: 7-12 seg → 4-7 seg (todavía arriesgado para timeout de 5-10 seg)

**Ventajas**:
- ✅ Sin cambios arquitectónicos
- ✅ Mejora performance en todos los canales (Telegram también)

**Desventajas**:
- ⚠️ **NO RESUELVE el problema de raíz** (sigue habiendo riesgo de timeout)
- ⚠️ Trade-offs en calidad de respuestas

---

## 🎖️ Recomendación Final

### **MEJOR SOLUCIÓN**: Solución 2 (Make.com) para implementación rápida

**Justificación**:
1. ✅ **Cero cambios en código** (solo crear endpoint simplificado)
2. ✅ Implementación en **1-2 horas** vs días para Solución 1
3. ✅ Interface visual para debugging
4. ✅ Timeout de 120 seg (10x más que necesitas)
5. ✅ Reintentos automáticos
6. ✅ Escalable sin tocar backend

**Plan de Implementación**:

#### Fase 1: Setup Make.com (30 min)
1. Crear cuenta Make.com (tier gratuito)
2. Crear escenario con 3 módulos:
   - Webhook (trigger)
   - HTTP Request (tu API)
   - Manychat Send Message
3. Obtener Manychat API token
4. Configurar webhook en Manychat → URL de Make.com

#### Fase 2: Endpoint simplificado (30 min)
```python
# app/api/endpoints/manychat.py

@router.post("/process-message")
async def process_for_make(
    request: Request,
    db: Session = Depends(get_database)
):
    """Endpoint optimizado para Make.com (respuesta JSON simple)"""
    payload = await request.json()
    business_id = payload.get("business_id")
    user_message = payload.get("last_input_text", "")
    
    # Reusar lógica existente del webhook
    response_text = await _process_manychat_message_logic(
        business_id, user_message, payload, db
    )
    
    return {
        "message": response_text,
        "user_id": payload.get("user_id"),
        "timestamp": time.time()
    }
```

#### Fase 3: Testing (30 min)
1. Enviar mensaje de prueba desde Instagram
2. Verificar logs en Make.com
3. Validar respuesta en Instagram
4. Medir tiempos de procesamiento

#### Fase 4: Monitoreo (opcional)
- Dashboard de Make.com muestra historial completo
- Opcional: Agregar Google Sheets para logging extendido

**Costo**: $0 (tier gratuito) o $9/mes (tier básico si superas 1000 ops/mes)

---

### **ALTERNATIVA DE LARGO PLAZO**: Solución 1 (Async Response Pattern)

Si el proyecto escala y quieres control total:
1. Implementar después de validar product-market fit
2. Más robusto para alto volumen (1000+ mensajes/día)
3. Menor latencia (sin hop de Make.com)

**Cuándo migrar**:
- Más de 5000 mensajes/mes (costo Make.com > $50/mes)
- Necesitas sub-segundo de latencia
- Quieres analytics propietario completo

---

## 📊 Comparación de Soluciones

| Criterio | Solución 1 (Async) | Solución 2 (Make.com) | Solución 3 (Apps Script) | Solución 4 (Optimización) |
|----------|-------------------|----------------------|-------------------------|--------------------------|
| **Tiempo de implementación** | 2-3 días | 1-2 horas | 3-4 horas | 1 día |
| **Complejidad código** | Alta | Baja | Baja | Media |
| **Timeout efectivo** | Ilimitado | 120 seg | 60 seg | 4-7 seg (sigue arriesgado) |
| **Costo mensual** | $0 | $0-$9 | $0 | $0 |
| **Escalabilidad** | Excelente | Buena | Moderada | Limitada |
| **Confiabilidad** | Muy alta | Alta | Media-Alta | Media |
| **Debugging** | Logs propios | Interface Make.com | Google Logs | Logs propios |
| **Riesgo** | Bajo (tras testing) | Muy bajo | Bajo | Alto (no resuelve timeout) |

---

## 🚀 Próximos Pasos Recomendados

1. **AHORA**: Implementar Solución 2 (Make.com)
   - Setup en 1-2 horas
   - Validar que resuelve el timeout
   - Monitorear por 1 semana

2. **CORTO PLAZO** (si Make.com funciona):
   - Agregar logging a Google Sheets desde Make.com
   - Optimizar respuestas (Solución 4) para reducir latencia general

3. **LARGO PLAZO** (si escala el negocio):
   - Evaluar migración a Solución 1 (Async Pattern)
   - Implementar métricas de performance
   - Considerar Celery para workers más robustos

---

## 📝 Notas Adicionales

### Consideraciones de Manychat
- **API Token**: Necesitas Pro plan de Manychat ($15/mes) para acceso a Send API
- **Webhook vs Send API**: Webhook es para recibir, Send API es para enviar
- **Rate limits**: 100 req/seg (suficiente para tu caso)

### Alternativa si NO tienes Manychat Pro
Si no puedes usar Send API de Manychat:
- **Solución 2 o 3 siguen siendo válidas** (Make.com y Apps Script pueden usar "Manychat Action" en lugar de API directa)
- Make.com tiene integración nativa con Manychat que no requiere Pro plan

### Testing de Timeout Actual
Para medir timeout exacto de Manychat:
```python
@router.post("/test-timeout/{seconds}")
async def test_timeout(seconds: int):
    """Endpoint para medir timeout de Manychat"""
    await asyncio.sleep(seconds)
    return {"waited": seconds, "success": True}
```

Probar con: 5, 10, 15, 20 segundos desde Manychat y ver cuándo falla.

---

## 🔗 Referencias

- [Manychat Send API Documentation](https://manychat.github.io/dynamic_block_docs/)
- [Make.com Manychat Integration](https://www.make.com/en/integrations/manychat)
- [Google Apps Script UrlFetchApp](https://developers.google.com/apps-script/reference/url-fetch/url-fetch-app)
- [FastAPI BackgroundTasks](https://fastapi.tiangolo.com/tutorial/background-tasks/)
- [OpenAI Timeout Best Practices](https://platform.openai.com/docs/guides/rate-limits)
