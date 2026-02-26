# Análisis: Gestión de Clientes para MVP Web Chat

**Fecha**: 25 Feb 2026  
**Contexto**: El chat web es ahora el canal principal (no Telegram). Necesitamos gestión consistente de clientes usando session_id.

---

## 1. Problemas Actuales

### 1.1 Modelo Customer está acoplado a Telegram

```python
# Actual: app/models/customer.py
telegram_user_id = Column(BigInteger, nullable=False, index=True)  # ❌ Requerido
telegram_username = Column(String(255), nullable=True)

__table_args__ = (
    UniqueConstraint("business_id", "telegram_user_id", name="uq_telegram_customer_business"),  # ❌ Solo Telegram
)
```

**Impacto**: Imposible crear clientes desde web chat (session_id no es telegram_user_id).

### 1.2 Inconsistencia entre Orders y Appointments

| Modelo | Relación con Customer | Problema |
|--------|----------------------|----------|
| **Appointment** | FK `user_id` → customers | ✅ Relacional, pero usa hardcoded `user_id=1` |
| **Order** | String `customer_chat_id` | ❌ No hay FK, solo string |

**Impacto**: 
- No se pueden consultar pedidos por cliente de forma relacional
- Datos duplicados (customer_name, customer_username en orders)

### 1.3 Web Chat no persiste clientes en BD

**Flujo actual**:
1. Cliente abre chat → genera session_id en frontend
2. Session_id se usa para Redis context: `webapp_{session_id}_{business_id}`
3. create_order recibe `customer_chat_id = "webapp_abc123_1"`
4. Order se guarda con ese string, pero **no se crea Customer en BD**

**Impacto**:
- No hay registro histórico de clientes
- Imposible rastrear pedidos/citas por cliente
- Asistente no puede personalizar respuestas ("Hola de nuevo, María")

---

## 2. Solución para MVP

### 2.1 Objetivo

Que el asistente pueda:
- ✅ Identificar si un cliente es nuevo o recurrente (por session_id)
- ✅ Asociar pedidos y citas al mismo Customer
- ✅ Consultar historial del cliente ("¿En qué va mi pedido?")
- ✅ Personalizar saludos ("Hola de nuevo, Pedro")

### 2.2 Cambios Necesarios

#### A. Migración: Hacer Customer agnóstico del canal

```python
# Nuevo esquema:
class Customer(Base):
    __tablename__ = "customers"
    
    id = Column(Integer, primary_key=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False)
    
    # Identificadores por canal (ambos opcionales, pero al menos uno requerido)
    telegram_user_id = Column(BigInteger, nullable=True, index=True)  # 🔄 Ahora nullable
    session_id = Column(String(100), nullable=True, index=True)       # 🆕 Para web chat
    
    # Información básica
    first_name = Column(String(255))
    last_name = Column(String(255), nullable=True)
    phone = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)
    
    # Metadatos
    source = Column(String(20), default="WEBCHAT")  # 🆕 TELEGRAM | WEBCHAT
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_active = Column(DateTime(timezone=True))
    
    # Nuevo constraint: un cliente puede ser de Telegram O de web, pero identificable
    __table_args__ = (
        UniqueConstraint("business_id", "telegram_user_id", name="uq_telegram_customer"),
        UniqueConstraint("business_id", "session_id", name="uq_webchat_customer"),
        CheckConstraint(
            "telegram_user_id IS NOT NULL OR session_id IS NOT NULL",
            name="ck_customer_has_identifier"
        ),
    )
```

**Migración Alembic**:
- Hacer telegram_user_id nullable
- Agregar session_id, source
- Eliminar constraint anterior, agregar nuevos

#### B. Actualizar CustomerService

```python
# Nuevo método en customer_service.py:
@staticmethod
def get_or_create_from_session(
    db: Session,
    session_id: str,
    business_id: int,
    first_name: Optional[str] = None,
    phone: Optional[str] = None,
    email: Optional[str] = None
) -> Customer:
    """
    Obtiene o crea cliente desde web chat usando session_id.
    
    Args:
        session_id: ID de sesión del navegador
        business_id: ID del negocio
        first_name: Nombre capturado en conversación (opcional)
        phone: Teléfono capturado (opcional)
        email: Email capturado (opcional)
    
    Returns:
        Customer existente o nuevo
    """
    # Buscar por session_id
    customer = db.query(Customer).filter(
        Customer.session_id == session_id,
        Customer.business_id == business_id
    ).first()
    
    if customer:
        # Actualizar info si cambió
        if first_name and first_name != customer.first_name:
            customer.first_name = first_name
        if phone:
            customer.phone = phone
        if email:
            customer.email = email
        
        customer.last_active = datetime.utcnow()
        db.commit()
        db.refresh(customer)
        return customer
    
    # Crear nuevo
    customer = Customer(
        business_id=business_id,
        session_id=session_id,
        first_name=first_name or "Cliente Web",
        source="WEBCHAT",
        last_active=datetime.utcnow()
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    
    return customer
```

#### C. Actualizar Order model

```python
# Agregar FK opcional a customers (migración gradual)
class Order(Base):
    # ... existente ...
    
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)  # 🆕
    customer_chat_id = Column(String, nullable=True)  # 🔄 Ahora nullable (legacy)
    
    # Relación
    customer = relationship("Customer", back_populates="orders")  # 🆕
```

**Nota**: Mantener customer_chat_id temporalmente para no romper órdenes antiguas.

#### D. Actualizar unified_conversation_with_tools

```python
# En process_message_with_tools:
async def process_message_with_tools(
    self,
    chat_id: str,  # Ej: "webapp_abc123_1" o "telegram_123456"
    db: Session,
    business_id: int,
    # ... otros params ...
):
    # 1. Extraer session_id del chat_id
    if chat_id.startswith("webapp_"):
        parts = chat_id.split("_")
        session_id = parts[1]  # "abc123"
        
        # 2. Get or create customer
        from app.services.customer_service import CustomerService
        customer = CustomerService.get_or_create_from_session(
            db=db,
            session_id=session_id,
            business_id=business_id
        )
        
        # 3. Inyectar customer_id en lugar de chat_id
        customer_context = {
            "customer_id": customer.id,
            "customer_name": customer.first_name,
            "is_returning": customer.created_at < (datetime.utcnow() - timedelta(hours=1))
        }
    
    # ... luego al invocar tools, inyectar customer_id en lugar de customer_chat_id
```

#### E. Actualizar tools de creación

```python
# En _tool_create_order:
def _tool_create_order(
    self,
    customer_id: int,  # 🔄 Cambió de customer_chat_id a customer_id
    # ... otros params ...
):
    order_data = OrderCreate(
        business_id=self.business_id,
        customer_id=customer_id,  # 🔄 FK relacional
        # ... resto igual ...
    )

# En _tool_create_appointment:
def _tool_create_appointment(
    self,
    customer_id: int,  # 🔄 Cambió de user_id=1 hardcoded
    # ... otros params ...
):
    appointment_data = AppointmentCreate(
        business_id=self.business_id,
        user_id=customer_id,  # 🔄 Ahora dinámico
        # ... resto igual ...
    )
```

---

## 3. Flujo Completo Actualizado

```
1. Cliente abre /chat/negocio → Frontend genera session_id (UUID)

2. Cliente envía primer mensaje
   ↓
3. webapp_chat.py recibe session_id → construye chat_id = "webapp_{session_id}_{business_id}"
   ↓
4. unified_conversation_with_tools.process_message_with_tools:
   - Detecta que es webapp_
   - Extrae session_id
   - Llama CustomerService.get_or_create_from_session(session_id, business_id)
   - Si es nuevo → crea Customer(session_id="abc123", source="WEBCHAT", first_name="Cliente Web")
   - Si existe → actualiza last_active
   ↓
5. Durante conversación, LLM captura nombre/teléfono del cliente
   - Se puede actualizar customer.first_name / customer.phone
   ↓
6. LLM invoca create_order o create_appointment
   - Reciben customer_id (no customer_chat_id)
   - Se crea con FK a customers
   ↓
7. En futuras visitas, mismo session_id → mismo Customer
   - Asistente puede decir "Hola de nuevo, Pedro"
   - Puede consultar historial: "Tu último pedido fue..."
```

---

## 4. Ventajas de Esta Solución

| Antes | Después |
|-------|---------|
| ❌ Clientes web no existen en BD | ✅ Cada sesión web crea un Customer |
| ❌ Orders sin FK, solo string | ✅ Orders con FK relacional a customers |
| ❌ Appointments con user_id=1 hardcoded | ✅ Appointments con customer_id dinámico |
| ❌ No se puede consultar historial | ✅ `customer.orders`, `customer.appointments` funcionan |
| ❌ Datos duplicados (nombres en orders) | ✅ Datos en Customer, orders solo tienen FK |
| ❌ Asistente trata a todos como nuevos | ✅ Asistente reconoce clientes recurrentes |

---

## 5. Plan de Implementación (Secuencial)

### Fase 1: Migración de BD y Modelo (~30 min)
1. Crear migración Alembic para Customer
2. Actualizar modelo Customer en `app/models/customer.py`
3. Actualizar modelo Order con customer_id FK
4. Aplicar migración

### Fase 2: Service Layer (~20 min)
1. Implementar `get_or_create_from_session` en CustomerService
2. Agregar método `update_customer_info_from_conversation` (para actualizar nombre/teléfono capturados por LLM)

### Fase 3: Integración con Asistente (~30 min)
1. Modificar `unified_conversation_with_tools.py`:
   - Detectar si es webapp o telegram
   - Llamar CustomerService según corresponda
   - Inyectar customer_id en contexto
2. Actualizar tools:
   - `_tool_create_order`: recibir customer_id
   - `_tool_create_appointment`: usar customer_id dinámico

### Fase 4: Testing (~15 min)
1. Probar creación de cliente web
2. Probar orden con FK a customer
3. Probar cita con customer_id correcto
4. Verificar persistencia entre sesiones (mismo session_id)

**Total estimado: ~1.5 horas**

---

## 6. Consideraciones Técnicas

### 6.1 Persistencia del session_id

El session_id del frontend se guarda en `localStorage`:
```js
// En chat frontend
let sessionId = localStorage.getItem('iris_session_id');
if (!sessionId) {
    sessionId = generateUUID();
    localStorage.setItem('iris_session_id', sessionId);
}
```

**Duración**: Indefinida (hasta que usuario borre datos del navegador).

### 6.2 Migración de datos existentes

**Orders antiguos sin customer_id**:
- Pueden quedar con customer_id=NULL temporalmente
- Script de migración opcional para crear Customers retroactivos si customer_chat_id tiene patrón identificable

**Appointments antiguos con user_id=1**:
- Funcionan igual, solo son genéricos
- Futuros appointments tendrán customer_id real

### 6.3 Casos edge

**Cliente usa múltiples navegadores**:
- Cada navegador = session_id diferente = Customer diferente
- MVP asume 1 dispositivo por cliente
- Solución futura: vincular por teléfono/email

**Cliente borra datos del navegador**:
- Pierde session_id → se crea nuevo Customer
- Historial anterior no se pierde (está en BD)
- Solución futura: login opcional para recuperar historial

---

## 7. Próximos Pasos (Post-MVP)

1. **Unificación de clientes duplicados**: Si detectamos mismo teléfono en múltiples customers, permitir merge
2. **Login opcional**: Permitir al cliente autenticarse con teléfono para acceder a su historial desde cualquier dispositivo
3. **Segmentación de clientes**: Etiquetar clientes frecuentes, dormidos, VIP según actividad
4. **Exportación de clientes**: CSV desde admin panel

---

## Resumen Ejecutivo

**Problema**: Los clientes del web chat no se guardan en BD, imposibilitando tracking de pedidos/citas y personalización.

**Solución MVP**: 
1. Hacer Customer agnóstico del canal (session_id para web, telegram_user_id para Telegram)
2. Crear/actualizar Customer automáticamente al recibir mensajes web
3. Vincular Orders y Appointments con FK a Customer

**Impacto**: 
- ✅ Cada interacción web crea un registro de cliente
- ✅ Órdenes y citas rastreables por cliente
- ✅ Asistente puede personalizar ("Hola de nuevo") y consultar historial

**Esfuerzo**: ~1.5 horas (migración + código + testing)

**Prioridad**: Alta (crítico para MVP funcional)

=======================================================================

# Implementación Completada: ✅

## Fase 1: Modelos y Base de Datos
Modelo Customer (customer.py):

✅ telegram_user_id ahora es nullable
✅ Agregado session_id para web chat
✅ Agregado campo source (TELEGRAM | WEBCHAT)
✅ Nuevos constraints de unicidad por canal
✅ CheckConstraint para garantizar al menos un identificador
✅ Relación orders agregada
Modelo Order (order.py):

✅ Agregado customer_id (FK a customers)
✅ customer_chat_id ahora es nullable (legacy)
✅ Relación customer agregada
Migración (2a81eced36d6):

✅ Aplicada exitosamente
✅ Historial lineal sin bifurcaciones
✅ Clientes existentes migrados con source='TELEGRAM'

## Fase 2: Service Layer
CustomerService (customer_service.py):

✅ get_or_create_from_session(): Gestiona clientes web por session_id
✅ update_customer_info_from_conversation(): Actualiza datos capturados por LLM
✅ get_or_create_customer(): Actualizado con source='TELEGRAM'

## Fase 3: Integración con Asistente
UnifiedConversationWithTools (unified_conversation_with_tools.py):

✅ Detecta automáticamente si es webapp o telegram por el chat_id
✅ Crea/obtiene Customer al inicio de cada conversación
✅ Inyecta customer_id en tools automáticamente
✅ Actualiza info del customer cuando LLM captura datos
OpenAIToolsService (openai_tools_service.py):

✅ _tool_create_appointment: Recibe customer_id dinámico (no más user_id=1 hardcoded)
✅ _tool_create_order: Recibe customer_id en lugar de customer_chat_id
OrderService (order_service.py):

✅ Acepta customer_id como FK relacional
Schemas (order.py):

✅ OrderCreate ahora acepta customer_id (preferido) y customer_chat_id (legacy)

## Fase 4: Testing
Tests Ejecutados (test_customer_multi_channel.py):

✅ Creación de clientes web con session_id
✅ Actualización de clientes existentes
✅ Compatibilidad con clientes Telegram
✅ Constraints de unicidad por canal
✅ Todos los tests pasaron correctamente

## Flujo Funcional Actual
1. Usuario abre /chat/negocio
   → Frontend genera session_id: "abc123..."
   
2. Usuario envía mensaje
   → webapp_chat.py construye chat_id: "webapp_abc123_1"
   
3. unified_conversation_with_tools detecta "webapp_"
   → Llama CustomerService.get_or_create_from_session()
   → Si nuevo: crea Customer(session_id="abc123", source="WEBCHAT")
   → Si existe: actualiza last_active
   
4. LLM conversa y captura datos (nombre, teléfono)
   → Se actualiza customer automáticamente
   
5. LLM invoca create_order o create_appointment
   → Reciben customer_id (FK relacional)
   → Order/Appointment se crea con FK a Customer
   
6. En futuras visitas con mismo session_id
   → Mismo Customer reconocido
   → Asistente puede personalizar: "Hola de nuevo, Pedro"
   → Puede consultar historial de pedidos/citas

## Próximos Pasos (Opcionales para Post-MVP)
1. Unificación de duplicados: Merge de customers con mismo teléfono
2. Login opcional: Autenticación por teléfono para acceso multi-dispositivo
3. Panel admin de clientes: Ver lista, historial, segmentación
4. Analytics: Clientes frecuentes, dormidos, tasa de retorno