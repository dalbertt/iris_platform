# Chat WebApp con Chatwoot - Plan de Implementación

## 🎯 Resumen Ejecutivo

**Decisión estratégica:** Utilizar Chatwoot (open source) en lugar de construir frontend desde cero.

**Beneficios:**
- ✅ Ahorro de 50-60 horas de desarrollo frontend
- ✅ UI profesional nivel Intercom/Drift lista para usar
- ✅ Seguridad enterprise-grade incluida
- ✅ Gratis (self-hosted en Docker)
- ✅ Tiempo de implementación: 2-3 días vs 2-3 semanas

---

## 🏗️ Arquitectura del Sistema

### Stack Tecnológico Final

```
Frontend (Usuario):
- Chatwoot Widget (JavaScript SDK)
- UI moderna tipo Intercom
- Responsive automático
- Dark mode incluido

Middleware:
- Chatwoot Server (Docker)
- PostgreSQL (compartida)
- Redis (compartida)

Backend (Tu código):
- FastAPI (existente)
- Webhook endpoint para procesar mensajes
- RAG Pipeline (OpenAI + ChromaDB)
- Sistema de citas existente

Persistencia:
- Redis: Contexto conversacional
- PostgreSQL: Historial + configuración
- ChromaDB: Embeddings de productos/servicios
```

### Flujo de Comunicación

```
Usuario → Chatwoot Widget
            ↓
      Chatwoot Server
            ↓
   Webhook POST → FastAPI /api/v1/chatwoot/webhook
            ↓
   Extrae mensaje + conversation_id + business_id
            ↓
   Tu RAG Pipeline (código existente):
      - Contexto de Redis
      - Análisis de intención
      - Retrieval de ChromaDB
      - OpenAI Tools
      - Respuesta generada
            ↓
   POST → Chatwoot API /conversations/{id}/messages
            ↓
      Chatwoot Server
            ↓
      Usuario ve respuesta en widget
```

---

## 📋 Plan de Implementación por Fases

### FASE 1: Setup y Testing Básico (Día 1 - 4-6 horas)

**Objetivo:** Tener Chatwoot funcionando con respuestas automáticas básicas.

#### 1.1 Deploy de Chatwoot (1-2 horas)

**Archivo:** `docker-compose.yml`

```yaml
services:
  # ... tus servicios existentes (app, db, redis)

  chatwoot:
    image: chatwoot/chatwoot:latest
    command: bundle exec rails s -p 3000 -b 0.0.0.0
    ports:
      - "3000:3000"
    depends_on:
      - db
      - redis
    environment:
      - NODE_ENV=production
      - RAILS_ENV=production
      - INSTALLATION_ENV=docker
      
      # URLs
      - FRONTEND_URL=https://iris.lab406.com
      - BACKEND_URL=https://iris.lab406.com
      
      # Base de datos (compartida con tu app)
      - POSTGRES_HOST=db
      - POSTGRES_PORT=5432
      - POSTGRES_DATABASE=chatwoot
      - POSTGRES_USERNAME=postgres
      - POSTGRES_PASSWORD=password
      
      # Redis (compartido con tu app)
      - REDIS_URL=redis://redis:6379
      
      # Seguridad
      - SECRET_KEY_BASE=${CHATWOOT_SECRET_KEY_BASE}
      
      # Email (opcional para notificaciones)
      - MAILER_SENDER_EMAIL=noreply@iris.lab406.com
      - SMTP_DOMAIN=iris.lab406.com
      - SMTP_ADDRESS=smtp.gmail.com
      - SMTP_PORT=587
      - SMTP_USERNAME=${SMTP_USERNAME}
      - SMTP_PASSWORD=${SMTP_PASSWORD}
      - SMTP_AUTHENTICATION=plain
      - SMTP_ENABLE_STARTTLS_AUTO=true
    
    volumes:
      - chatwoot_data:/app/storage
    
    restart: unless-stopped

volumes:
  postgres_data:
  redis_data:
  chatwoot_data:  # Nuevo volumen
```

**Agregar al `.env`:**
```bash
# Chatwoot Configuration
CHATWOOT_SECRET_KEY_BASE=generate_with_openssl_rand_hex_64
CHATWOOT_API_TOKEN=  # Lo obtendrás después del setup
CHATWOOT_ACCOUNT_ID=  # Lo obtendrás después del setup

# Email (opcional)
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password
```

**Comandos:**
```bash
# Generar SECRET_KEY_BASE
openssl rand -hex 64

# Iniciar Chatwoot
docker-compose up -d chatwoot

# Ver logs
docker-compose logs -f chatwoot

# Acceder a Chatwoot
# http://localhost:3000
```

#### 1.2 Configuración Inicial de Chatwoot (30 minutos)

1. **Primera vez en http://localhost:3000:**
   - Crear cuenta de administrador
   - Email: tu_email@tudominio.com
   - Password: contraseña segura
   
2. **Configurar tu cuenta:**
   - Nombre de la organización: "Lab406" o tu nombre
   - Industry: "Technology"
   - Company size: según tu caso

3. **Crear primer Inbox:**
   - Settings → Inboxes → Add Inbox
   - Tipo: Website
   - Channel Name: "Negocio Test"
   - Website URL: https://iris.lab406.com
   - Domain: iris.lab406.com
   
4. **Copiar Website Token:**
   ```javascript
   websiteToken: 'ABC123XYZ456'  // ← Guarda esto
   ```

5. **Obtener API Access Token:**
   - Click en tu avatar (esquina superior derecha)
   - Profile Settings → Access Token
   - Copia el token
   - Agrégalo al `.env`: `CHATWOOT_API_TOKEN=token_aqui`

6. **Obtener Account ID:**
   - Settings → Account Settings
   - Mira la URL: `/app/accounts/{ACCOUNT_ID}/settings`
   - Agrégalo al `.env`: `CHATWOOT_ACCOUNT_ID=1`

#### 1.3 Crear Endpoint Webhook (2-3 horas)

**Archivo nuevo:** `app/api/endpoints/chatwoot.py`

```python
"""
Endpoints para integración con Chatwoot
"""
from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.orm import Session
from app.database import get_database
import httpx
import logging
import os

_logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/chatwoot",
    tags=["chatwoot"]
)

# Configuración
CHATWOOT_API_URL = os.getenv("CHATWOOT_API_URL", "http://chatwoot:3000")
CHATWOOT_API_TOKEN = os.getenv("CHATWOOT_API_TOKEN")
CHATWOOT_ACCOUNT_ID = os.getenv("CHATWOOT_ACCOUNT_ID")


@router.post("/webhook")
async def chatwoot_webhook(
    request: Request,
    db: Session = Depends(get_database)
):
    """
    Recibe mensajes de Chatwoot y responde con tu RAG
    """
    try:
        payload = await request.json()
        
        # Log completo para debugging
        _logger.info(f"📨 Webhook recibido: {payload}")
        
        # Filtrar solo mensajes entrantes del usuario
        if payload.get("message_type") != "incoming":
            _logger.info("⏭️ Ignorando mensaje saliente")
            return {"status": "ignored", "reason": "outgoing_message"}
        
        # Extraer datos
        event = payload.get("event")
        if event != "message_created":
            _logger.info(f"⏭️ Ignorando evento: {event}")
            return {"status": "ignored", "reason": f"event_{event}"}
        
        message_content = payload.get("content", "")
        conversation_id = payload["conversation"]["id"]
        inbox_id = payload["inbox"]["id"]
        sender = payload.get("sender", {})
        
        _logger.info(f"💬 Mensaje: '{message_content}'")
        _logger.info(f"🆔 Conversation: {conversation_id}, Inbox: {inbox_id}")
        
        # TODO Fase 2: Mapear inbox_id → business_id
        # Por ahora, usar business_id = 1 para testing
        business_id = 1
        
        # TODO Fase 2: Conectar con tu RAG
        # Por ahora, respuesta de prueba
        response_text = (
            f"¡Hola! Soy Iris, tu asistente virtual de Lab406. 👋\\n\\n"
            f"He recibido tu mensaje: '{message_content}'\\n\\n"
            f"Pronto podré ayudarte con servicios, citas y mucho más. "
            f"Por ahora estoy en modo de prueba."
        )
        
        # Enviar respuesta a Chatwoot
        await send_chatwoot_message(
            conversation_id=conversation_id,
            content=response_text
        )
        
        return {"status": "success"}
        
    except Exception as e:
        _logger.error(f"❌ Error procesando webhook: {str(e)}", exc_info=True)
        # Siempre retornar 200 para que Chatwoot no reintente
        return {"status": "error", "message": str(e)}


async def send_chatwoot_message(conversation_id: int, content: str):
    """
    Envía un mensaje de respuesta a Chatwoot
    """
    url = f"{CHATWOOT_API_URL}/api/v1/accounts/{CHATWOOT_ACCOUNT_ID}/conversations/{conversation_id}/messages"
    
    headers = {
        "api_access_token": CHATWOOT_API_TOKEN,
        "Content-Type": "application/json"
    }
    
    payload = {
        "content": content,
        "message_type": "outgoing",
        "private": False
    }
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            
            if response.status_code == 200:
                _logger.info(f"✅ Respuesta enviada a Chatwoot")
            else:
                _logger.error(f"❌ Error enviando a Chatwoot: {response.status_code} - {response.text}")
                
    except Exception as e:
        _logger.error(f"❌ Error en petición a Chatwoot: {str(e)}")


@router.get("/health")
async def chatwoot_health():
    """
    Verifica configuración de Chatwoot
    """
    return {
        "chatwoot_url": CHATWOOT_API_URL,
        "api_token_configured": bool(CHATWOOT_API_TOKEN),
        "account_id": CHATWOOT_ACCOUNT_ID
    }
```

**Registrar router en `app/main.py`:**

```python
# app/main.py
from app.api.endpoints import (
    # ... otros imports existentes
    chatwoot  # ← Agregar
)

# Más abajo
app.include_router(chatwoot.router, prefix="/api/v1", tags=["chatwoot"])
```

**Actualizar `.env`:**
```bash
# Agregar
CHATWOOT_API_URL=http://chatwoot:3000
```

#### 1.4 Configurar Webhook en Chatwoot (15 minutos)

**Para desarrollo local con ngrok/localtunnel:**

```bash
# Opción 1: ngrok (requiere cuenta)
ngrok http 8000

# Opción 2: localtunnel (sin cuenta)
npx localtunnel --port 8000

# Te dará una URL pública temporal:
# https://abc-123.loca.lt
```

**En Chatwoot Dashboard:**
1. Settings → Integrations
2. Click en "Configure" en **Webhooks**
3. Add new webhook:
   ```
   URL: https://tu-url-temporal.loca.lt/api/v1/chatwoot/webhook
   Events: ✅ message_created
   ```
4. Save

#### 1.5 Testing Completo (30 minutos)

**Test 1: HTML de Prueba**

Crear `test-chatwoot-widget.html`:

```html
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Test Widget Chatwoot</title>
    <style>
        body {
            font-family: system-ui, -apple-system, sans-serif;
            max-width: 800px;
            margin: 50px auto;
            padding: 20px;
        }
        h1 { color: #00B87C; }
        .instructions {
            background: #f0f0f0;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
        }
    </style>
</head>
<body>
    <h1>🧪 Test Widget Chatwoot - Lab406</h1>
    
    <div class="instructions">
        <h3>Instrucciones:</h3>
        <ol>
            <li>Mira la esquina inferior derecha → debería aparecer el widget</li>
            <li>Click en el widget para abrir el chat</li>
            <li>Envía un mensaje de prueba</li>
            <li>Deberías recibir respuesta automática de Iris</li>
        </ol>
    </div>

    <p>Si todo funciona, verás el icono de chat en la esquina 👇</p>

    <!-- Widget de Chatwoot -->
    <script>
    (function(d,t) {
      var BASE_URL="http://localhost:3000";  // ← Tu URL de Chatwoot
      var g=d.createElement(t),s=d.getElementsByTagName(t)[0];
      g.src=BASE_URL+"/packs/js/sdk.js";
      g.defer = true;
      g.async = true;
      s.parentNode.insertBefore(g,s);
      g.onload=function(){
        window.chatwootSDK.run({
          websiteToken: 'TU_WEBSITE_TOKEN_AQUI',  // ← Reemplaza esto
          baseUrl: BASE_URL
        })
      }
    })(document,"script");
    </script>
</body>
</html>
```

**Test 2: Verificar Logs**

```bash
# Terminal 1: Ver logs de FastAPI
docker-compose logs -f app | grep chatwoot

# Terminal 2: Ver logs de Chatwoot
docker-compose logs -f chatwoot

# Deberías ver:
# app: 📨 Webhook recibido...
# app: 💬 Mensaje: 'hola'
# app: ✅ Respuesta enviada a Chatwoot
```

---

### FASE 2: Integración con RAG (Día 2 - 4-6 horas)

**Objetivo:** Conectar mensajes de Chatwoot con tu pipeline RAG existente.

#### 2.1 Mapeo Multi-tenancy (2 horas)

**Agregar campos a Business model:**

```python
# app/models/business.py
class Business(Base):
    # ... campos existentes
    
    # Chatwoot integration
    chatwoot_inbox_id = Column(Integer, unique=True, nullable=True)
    chatwoot_inbox_identifier = Column(String(100), unique=True, nullable=True)
```

**Migración Alembic:**

```bash
docker-compose exec app alembic revision --autogenerate -m "add_chatwoot_fields_to_business"
docker-compose exec app alembic upgrade head
```

**Service para manejar mapping:**

```python
# app/services/chatwoot_service.py
from sqlalchemy.orm import Session
from app.models.business import Business
import logging

_logger = logging.getLogger(__name__)

class ChatwootService:
    
    @staticmethod
    def get_business_by_inbox(db: Session, inbox_id: int):
        """
        Obtiene el negocio asociado a un inbox de Chatwoot
        """
        business = db.query(Business).filter(
            Business.chatwoot_inbox_id == inbox_id
        ).first()
        
        if not business:
            _logger.warning(f"No se encontró negocio para inbox_id: {inbox_id}")
            return None
        
        return business
    
    @staticmethod
    def create_inbox_for_business(business: Business, inbox_id: int, identifier: str):
        """
        Asocia un inbox de Chatwoot a un negocio
        """
        business.chatwoot_inbox_id = inbox_id
        business.chatwoot_inbox_identifier = identifier
```

#### 2.2 Conectar RAG Pipeline (2-3 horas)

**Actualizar `chatwoot.py` para usar tu RAG:**

```python
# app/api/endpoints/chatwoot.py
from app.services.chatwoot_service import ChatwootService
from app.services.unified_conversation_with_tools import process_message_with_tools
from app.services.conversation_context_service import ConversationContextService
from app.services.customer_analysis_service import CustomerAnalysisService

# ... imports existentes

@router.post("/webhook")
async def chatwoot_webhook(
    request: Request,
    db: Session = Depends(get_database)
):
    """
    Recibe mensajes de Chatwoot y responde con tu RAG
    """
    try:
        payload = await request.json()
        
        # Validaciones básicas
        if payload.get("message_type") != "incoming":
            return {"status": "ignored"}
        
        if payload.get("event") != "message_created":
            return {"status": "ignored"}
        
        # Extraer datos
        message_content = payload.get("content", "")
        conversation_id = payload["conversation"]["id"]
        inbox_id = payload["inbox"]["id"]
        
        _logger.info(f"💬 Mensaje recibido: '{message_content}' (inbox: {inbox_id})")
        
        # Obtener negocio asociado al inbox
        business = ChatwootService.get_business_by_inbox(db, inbox_id)
        
        if not business:
            _logger.error(f"❌ No se encontró negocio para inbox {inbox_id}")
            await send_chatwoot_message(
                conversation_id=conversation_id,
                content="Lo siento, hay un error de configuración. Contacta al administrador."
            )
            return {"status": "error", "message": "business_not_found"}
        
        _logger.info(f"🏢 Negocio: {business.name} (ID: {business.id})")
        
        # Generar chat_id único para Redis
        chat_id = f"chatwoot_{conversation_id}"
        
        # Obtener contexto conversacional
        context_service = ConversationContextService()
        conversation_context = context_service.get_context(chat_id)
        
        # Análisis de cliente (opcional pero recomendado)
        customer_analysis = None
        try:
            customer_analysis = await CustomerAnalysisService.analyze_customer(
                db=db,
                business_id=business.id,
                user_message=message_content,
                conversation_context=conversation_context
            )
            _logger.info(f"📊 Análisis: {customer_analysis.get('stage', 'unknown')}")
        except Exception as e:
            _logger.warning(f"⚠️ Error en análisis de cliente: {str(e)}")
        
        # Procesar con tu RAG (¡el código que YA TIENES!)
        response = await process_message_with_tools(
            user_message=message_content,
            conversation_context=conversation_context,
            business_id=business.id,
            chat_id=chat_id,
            db=db,
            send_message_func=lambda text: send_chatwoot_message(conversation_id, text),
            customer_analysis=customer_analysis
        )
        
        _logger.info(f"🤖 Respuesta generada: {response[:100]}...")
        
        # Enviar respuesta a Chatwoot
        await send_chatwoot_message(
            conversation_id=conversation_id,
            content=response
        )
        
        # Actualizar contexto en Redis
        context_service.add_to_context(
            chat_id=chat_id,
            role="user",
            content=message_content
        )
        context_service.add_to_context(
            chat_id=chat_id,
            role="assistant",
            content=response
        )
        
        return {"status": "success"}
        
    except Exception as e:
        _logger.error(f"❌ Error crítico: {str(e)}", exc_info=True)
        return {"status": "error", "message": str(e)}
```

#### 2.3 Testing RAG Completo (1 hora)

**Escenarios de prueba:**

1. **Consulta de servicios:**
   - "¿Qué servicios ofrecen?"
   - Verificar que retrieval de ChromaDB funcione

2. **Agendamiento de citas:**
   - "Quiero agendar una cita para mañana"
   - Verificar que OpenAI Tools detecte la intención

3. **Preguntas de productos:**
   - "Cuánto cuesta el corte de pelo?"
   - Verificar que RAG busque en productos

4. **Conversación con contexto:**
   - Mensaje 1: "Hola"
   - Mensaje 2: "Cuáles son tus horarios?"
   - Verificar que mantenga contexto

---

### FASE 3: Multi-negocio y Personalización (Día 3 - 3-4 horas)

**Objetivo:** Cada negocio tiene su propio inbox con branding personalizado.

#### 3.1 Script para Crear Inboxes (2 horas)

**Archivo nuevo:** `scripts/setup_chatwoot_inboxes.py`

```python
"""
Script para crear inboxes de Chatwoot automáticamente para cada negocio
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import asyncio
import httpx
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.business import Business
from app.services.chatwoot_service import ChatwootService
import logging

logging.basicConfig(level=logging.INFO)
_logger = logging.getLogger(__name__)

CHATWOOT_API_URL = os.getenv("CHATWOOT_API_URL", "http://localhost:3000")
CHATWOOT_API_TOKEN = os.getenv("CHATWOOT_API_TOKEN")
CHATWOOT_ACCOUNT_ID = os.getenv("CHATWOOT_ACCOUNT_ID")


async def create_chatwoot_inbox(business: Business):
    """
    Crea un inbox en Chatwoot para un negocio
    """
    url = f"{CHATWOOT_API_URL}/api/v1/accounts/{CHATWOOT_ACCOUNT_ID}/inboxes"
    
    headers = {
        "api_access_token": CHATWOOT_API_TOKEN,
        "Content-Type": "application/json"
    }
    
    # Generar identifier único
    identifier = business.name.lower().replace(" ", "_")
    
    payload = {
        "name": business.name,
        "channel": {
            "type": "web_widget",
            "website_url": f"https://iris.lab406.com/chat/{identifier}",
            "widget_color": business.chat_primary_color or "#00B87C",
            "welcome_title": business.name,
            "welcome_tagline": business.chat_welcome_message or "¿En qué puedo ayudarte?",
            "website_token": None  # Se genera automáticamente
        }
    }
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            
            if response.status_code == 200:
                data = response.json()
                inbox_id = data["id"]
                website_token = data["website_token"]
                
                _logger.info(f"✅ Inbox creado para {business.name}")
                _logger.info(f"   Inbox ID: {inbox_id}")
                _logger.info(f"   Website Token: {website_token}")
                
                return inbox_id, identifier, website_token
            else:
                _logger.error(f"❌ Error: {response.status_code} - {response.text}")
                return None, None, None
                
    except Exception as e:
        _logger.error(f"❌ Error creando inbox: {str(e)}")
        return None, None, None


async def setup_all_inboxes():
    """
    Crea inboxes para todos los negocios activos
    """
    db: Session = SessionLocal()
    
    try:
        businesses = db.query(Business).filter(
            Business.is_active == True,
            Business.chatwoot_inbox_id == None  # Solo los que no tienen
        ).all()
        
        _logger.info(f"📋 Encontrados {len(businesses)} negocios sin inbox")
        
        for business in businesses:
            _logger.info(f"\n🏢 Procesando: {business.name}")
            
            inbox_id, identifier, website_token = await create_chatwoot_inbox(business)
            
            if inbox_id:
                # Guardar en base de datos
                ChatwootService.create_inbox_for_business(
                    business=business,
                    inbox_id=inbox_id,
                    identifier=identifier
                )
                db.commit()
                
                _logger.info(f"✅ Asociado inbox {inbox_id} al negocio {business.id}")
                _logger.info(f"📝 Widget token: {website_token}")
            
            await asyncio.sleep(1)  # Rate limiting
        
        _logger.info(f"\n🎉 Proceso completado!")
        
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(setup_all_inboxes())
```

**Ejecutar:**
```bash
docker-compose exec app python scripts/setup_chatwoot_inboxes.py
```

#### 3.2 Personalización Visual (1-2 horas)

**Actualizar colores/logo vía API:**

```python
# app/services/chatwoot_service.py

async def update_inbox_customization(
    inbox_id: int, 
    business: Business
):
    """
    Actualiza la personalización de un inbox
    """
    url = f"{CHATWOOT_API_URL}/api/v1/accounts/{CHATWOOT_ACCOUNT_ID}/inboxes/{inbox_id}"
    
    headers = {
        "api_access_token": CHATWOOT_API_TOKEN,
        "Content-Type": "application/json"
    }
    
    payload = {
        "name": business.name,
        "widget_color": business.chat_primary_color or "#00B87C",
        "welcome_title": business.name,
        "welcome_tagline": business.chat_welcome_message or "¿En qué puedo ayudarte?",
        "avatar_url": business.chat_logo_url
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.patch(url, headers=headers, json=payload)
        
        if response.status_code == 200:
            _logger.info(f"✅ Inbox {inbox_id} actualizado")
            return True
        else:
            _logger.error(f"❌ Error actualizando inbox: {response.text}")
            return False
```

---

## 📊 Comparativa: Plan Original vs Plan Chatwoot

| Aspecto | Plan Original | Plan Chatwoot | Ahorro |
|---------|--------------|---------------|--------|
| **Tiempo total** | 66-82h | 13-19h | **-70%** |
| **Frontend** | Construir desde cero | Widget listo | **100%** |
| **UI/UX Design** | 8-12h diseño | $0 (incluido) | **100%** |
| **Seguridad web** | Tu responsabilidad | Chatwoot maneja | **100%** |
| **Animaciones** | Programar manualmente | Incluidas | **100%** |
| **Responsive** | CSS manual | Automático | **100%** |
| **Dark mode** | 2-4h desarrollo | Incluido | **100%** |
| **PWA básica** | 4-8h setup | Incluida | **100%** |
| **Testing UI** | Extensivo | Mínimo | **80%** |
| **Mantenimiento** | Alto | Bajo | **90%** |
| **Actualizaciones** | Manuales | Automáticas | **100%** |

**Resultado:** Lanzas en **2-3 días** en lugar de **2-3 semanas**.

---

## 🚀 Roadmap de Implementación

### Semana 1 (Ahora)
- ✅ Día 1: Setup Chatwoot + Testing básico
- ✅ Día 2: Integración RAG completa
- ✅ Día 3: Multi-negocio + personalización

### Semana 2
- Página de aterrizaje por negocio: `/chat/{slug}`
- Integración con Manychat (botón "Chat Web")
- Analytics básico de conversaciones

### Mes 2
- Dashboard de gestión de inboxes
- Quick replies configurables por negocio
- Horarios de atención automatizados
- Reportes de métricas

### Mes 3
- Notificaciones push (PWA)
- Transferencia a agente humano (opcional)
- Integración con sistema de tickets
- Exportación de conversaciones

---

## 📁 Estructura de Archivos Final

```
telegram_saas_platform/
├── docker-compose.yml          # ← Agregar servicio chatwoot
├── .env                        # ← Agregar vars de Chatwoot
├── app/
│   ├── api/endpoints/
│   │   └── chatwoot.py        # ← NUEVO: Webhook endpoint
│   ├── models/
│   │   └── business.py        # ← Actualizar con campos Chatwoot
│   └── services/
│       └── chatwoot_service.py # ← NUEVO: Lógica Chatwoot
├── scripts/
│   └── setup_chatwoot_inboxes.py # ← NUEVO: Setup automático
└── alembic/versions/
    └── xxx_add_chatwoot_fields.py # ← Migración
```

---

## 🔒 Consideraciones de Seguridad

### Seguridad Manejada por Chatwoot
- ✅ XSS Protection
- ✅ CSRF Tokens
- ✅ SQL Injection Prevention
- ✅ Rate Limiting
- ✅ Input Sanitization
- ✅ Secure Cookies
- ✅ HTTPS Enforcement

### Tu Responsabilidad
- ✅ Validar `business_id` en webhook
- ✅ Rate limiting en endpoint webhook (opcional)
- ✅ Logging de conversaciones sensibles
- ✅ Backup de base de datos Chatwoot

---

## 🎯 Métricas de Éxito

### Técnicas
- ✅ Tiempo de respuesta < 2 segundos
- ✅ Uptime > 99%
- ✅ Tasa de error < 1%

### Negocio
- ✅ Adopción: % de clientes que usan chat web
- ✅ Conversión: Citas agendadas vía chat
- ✅ Satisfacción: Rating de conversaciones

---

## 🆘 Troubleshooting

### Webhook no llega

**Problema:** Mensajes no llegan a FastAPI.

**Solución:**
```bash
# Para desarrollo, usar túnel público
npx localtunnel --port 8000

# Actualizar webhook URL en Chatwoot con la URL pública
```

### Respuesta no aparece en widget

**Problema:** RAG procesa pero usuario no ve respuesta.

**Verificar:**
1. ¿API Token es correcto?
2. ¿Account ID es correcto?
3. ¿Conversation ID es el correcto?
4. Ver logs de Chatwoot: `docker-compose logs chatwoot`

### Error al crear inbox

**Problema:** Script falla al crear inbox.

**Verificar:**
```bash
# Test manual de API
curl -X POST http://localhost:3000/api/v1/accounts/{account_id}/inboxes \
  -H "api_access_token: YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "Test", "channel": {"type": "web_widget"}}'
```

---

## 📚 Recursos

### Documentación
- Chatwoot Docs: https://www.chatwoot.com/docs
- Chatwoot API: https://www.chatwoot.com/developers/api
- GitHub: https://github.com/chatwoot/chatwoot

### Comunidad
- Discord: https://discord.gg/cJXdrwS
- Forum: https://chatwoot.discourse.group

---

## ✅ Checklist de Implementación

### Día 1
- [ ] Docker Compose actualizado con servicio Chatwoot
- [ ] Chatwoot desplegado y accesible en localhost:3000
- [ ] Cuenta de admin creada
- [ ] Primer inbox creado
- [ ] Website token obtenido
- [ ] API token obtenido
- [ ] Endpoint webhook creado en FastAPI
- [ ] Router registrado en main.py
- [ ] Variables de entorno configuradas
- [ ] Test HTML funcionando
- [ ] Webhook configurado en Chatwoot (con túnel público)
- [ ] Mensaje de prueba enviado y recibido

### Día 2
- [ ] Campos Chatwoot agregados a Business model
- [ ] Migración Alembic ejecutada
- [ ] ChatwootService creado
- [ ] Webhook conectado con RAG pipeline
- [ ] Context service integrado
- [ ] Customer analysis integrado
- [ ] Testing con conversaciones reales
- [ ] Contexto persiste entre mensajes

### Día 3
- [ ] Script de setup de inboxes creado
- [ ] Inboxes creados para todos los negocios
- [ ] Mapping inbox → business funcionando
- [ ] Personalización visual configurada
- [ ] Testing multi-negocio completo
- [ ] Documentación actualizada

---

## 🎉 Conclusión

**Con Chatwoot:**
- 🚀 Lanzas en 2-3 días (no 2-3 semanas)
- 💰 Ahorras 50-60 horas de desarrollo
- 🎨 UI profesional garantizada
- 🔒 Seguridad enterprise-grade
- 📈 Escalable a múltiples negocios
- 🆓 Costo: $0 (self-hosted)

**Tu ventaja competitiva sigue siendo:**
- ✅ Tu RAG/IA superior
- ✅ Tu sistema de citas
- ✅ Tu conocimiento del mercado
- ✅ Tu integración multi-canal

Enfócate en lo que te hace único, deja el frontend a los expertos. 🎯

---

**Fecha de creación**: 13 de diciembre, 2025  
**Última actualización**: 13 de diciembre, 2025  
**Estado**: Listo para implementar mañana  
**Tiempo estimado**: 2-3 días
