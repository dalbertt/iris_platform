# Soporte de Dualidad Monetaria CUP/USD
## Propuesta Técnica MVP

**Fecha**: 25 Feb 2026  
**Estado**: Propuesta pendiente de implementación  
**Prioridad**: Alta — requisito crítico para mercado cubano

---

## 1. Problema

El mercado cubano opera con dualidad monetaria:

- **USD**: Moneda de referencia para productos/servicios (más estable)
- **CUP**: Moneda local, usada principalmente para entregas/domicilios
- **Tasa de cambio fluctuante**: Varía según mercado informal (~120-350 CUP/USD)

### Casos reales:
- Negocio vende ropa en USD pero cobra domicilio en CUP
- Productos en USD $25 pero entrega "Vedado 500 CUP"
- Negocios ajustan precios según su propia tasa (no siempre la oficial)

### Problemas actuales en el sistema:
❌ Precios sin indicador de moneda  
❌ No se puede calcular total de pedido con monedas mixtas  
❌ No hay conversión automática  
❌ El asistente IA no puede comunicar precios correctamente  
❌ Catálogo público muestra precios sin contexto de moneda

---

## 2. Solución Propuesta: MVP Simple

### Principios:
✅ Solo 2 monedas: CUP y USD  
✅ Tasa de cambio configurable por negocio  
✅ Cada precio lleva su moneda explícita  
✅ Conversión automática en cálculo de totales  
✅ Moneda preferida del negocio para mostrar precios convertidos

### Alcance MVP:
- Configurar moneda para cada precio (productos, servicios, entregas)
- Tasa de cambio por negocio (actualizable manualmente)
- Cálculo de totales unificado (convertir todo a moneda preferida)
- Mostrar precios con símbolo correcto en catálogo y chat
- **NO incluye**: historial de tasas, conversión automática desde API externa, multi-moneda (solo CUP/USD)

---

## 3. Cambios en Base de Datos

### 3.1 Nuevo Enum: Currency

```python
# app/models/enums.py (nuevo archivo)
class Currency(enum.Enum):
    USD = "USD"  # Dólar estadounidense
    CUP = "CUP"  # Peso cubano
```

### 3.2 Tabla: `businesses` (modificar)

**Nuevos campos**:
- `default_currency` (Enum Currency): Moneda preferida del negocio para mostrar totales
- `exchange_rate_cup_per_usd` (Decimal 10,2): Tasa de cambio CUP/USD que usa el negocio
- `exchange_rate_updated_at` (DateTime): Timestamp de última actualización de tasa

**Valores por defecto**:
- `default_currency`: USD (mayoría del mercado usa USD como referencia)
- `exchange_rate_cup_per_usd`: 120.00 (valor conservador inicial)

### 3.3 Tabla: `products` (modificar)

**Nuevo campo**:
- `currency` (Enum Currency, NOT NULL, default='USD'): Moneda del precio

**Migración**: Campo obligatorio con valor por defecto para registros existentes

### 3.4 Tabla: `services` (modificar)

**Nuevo campo**:
- `currency` (Enum Currency, NOT NULL, default='USD'): Moneda del precio

### 3.5 Tabla: `delivery_zones` (modificar)

**Nuevo campo**:
- `currency` (Enum Currency, NOT NULL, default='CUP'): Moneda del costo de entrega

**Justificación del default**: Entregas casi siempre se cobran en CUP en Cuba

### 3.6 Tabla: `orders` (modificar)

**Nuevos campos** (snapshots al momento de la orden):
- `subtotal_currency` (Enum Currency): Moneda del subtotal de productos
- `delivery_cost_currency` (Enum Currency): Moneda original del costo de entrega
- `total_currency` (Enum Currency): Moneda del total final (=default_currency del negocio)
- `exchange_rate_snapshot` (Decimal 10,2): Tasa de cambio usada en el pedido

**Propósito**: Auditoría completa — saber a qué tasa se calculó cada pedido

---

## 4. Lógica de Conversión

### 4.1 Función de conversión simple

```python
# app/services/currency_service.py
from decimal import Decimal
from app.models.enums import Currency

class CurrencyService:
    @staticmethod
    def convert(
        amount: Decimal,
        from_currency: Currency,
        to_currency: Currency,
        exchange_rate_cup_per_usd: Decimal
    ) -> Decimal:
        """
        Convierte monto entre CUP y USD.
        
        Args:
            amount: Monto a convertir
            from_currency: Moneda origen
            to_currency: Moneda destino
            exchange_rate_cup_per_usd: Tasa CUP/USD (ej: 120.00 = 1 USD = 120 CUP)
        
        Returns:
            Monto convertido, redondeado a 2 decimales
        """
        if from_currency == to_currency:
            return amount
        
        if from_currency == Currency.USD and to_currency == Currency.CUP:
            return (amount * exchange_rate_cup_per_usd).quantize(Decimal('0.01'))
        
        if from_currency == Currency.CUP and to_currency == Currency.USD:
            return (amount / exchange_rate_cup_per_usd).quantize(Decimal('0.01'))
        
        raise ValueError(f"Conversión no soportada: {from_currency} → {to_currency}")
    
    @staticmethod
    def format_price(amount: Decimal, currency: Currency) -> str:
        """Formatea precio con símbolo correcto"""
        if currency == Currency.USD:
            return f"${amount:.2f}"
        else:  # CUP
            return f"{amount:.2f} CUP"
```

### 4.2 Modificar OrderService.create_order()

**Flujo actualizado**:

1. **Calcular subtotal de productos** (pueden estar en USD o CUP):
   - Sumar productos en USD → `subtotal_usd`
   - Sumar productos en CUP → `subtotal_cup`
   - Convertir ambos a `default_currency` del negocio → `subtotal_unified`

2. **Agregar costo de entrega**:
   - Obtener `delivery_cost` de la zona con su `currency`
   - Convertir a `default_currency` → `delivery_cost_unified`

3. **Calcular total**:
   ```python
   total_amount = subtotal_unified + delivery_cost_unified
   ```

4. **Guardar snapshots** en Order:
   - `subtotal_currency`, `delivery_cost_currency`, `total_currency`
   - `exchange_rate_snapshot` (tasa usada para este pedido)

### 4.3 Pseudocódigo del cálculo

```python
# En OrderService._validate_and_calculate_items()
subtotal_by_currency = {Currency.USD: Decimal('0'), Currency.CUP: Decimal('0')}

for item in order_items:
    product = db.query(Product).get(item['product_id'])
    item_total = Decimal(str(product.price)) * item['quantity']
    subtotal_by_currency[product.currency] += item_total

# Convertir todo a moneda preferida del negocio
subtotal_unified = Decimal('0')
for currency, amount in subtotal_by_currency.items():
    converted = CurrencyService.convert(
        amount=amount,
        from_currency=currency,
        to_currency=business.default_currency,
        exchange_rate_cup_per_usd=business.exchange_rate_cup_per_usd
    )
    subtotal_unified += converted

# Convertir delivery_cost a moneda del negocio
delivery_cost_unified = CurrencyService.convert(
    amount=delivery_zone.delivery_cost,
    from_currency=delivery_zone.currency,
    to_currency=business.default_currency,
    exchange_rate_cup_per_usd=business.exchange_rate_cup_per_usd
)

total_amount = subtotal_unified + delivery_cost_unified
```

---

## 5. API Endpoints

### 5.1 Actualizar tasa de cambio

```
PATCH /api/v1/businesses/{business_id}/exchange-rate
Authorization: JWT del manager/admin
Body:
{
  "exchange_rate_cup_per_usd": 135.50
}

Response:
{
  "business_id": 1,
  "exchange_rate_cup_per_usd": 135.50,
  "exchange_rate_updated_at": "2026-02-25T10:30:00Z"
}
```

**Validaciones**:
- Solo managers del negocio pueden actualizar
- Rate debe ser > 0
- Rate debe ser razonable (50-500 para evitar errores de entrada)

### 5.2 Consultar configuración de moneda

```
GET /api/v1/businesses/{business_id}/currency-config
Response:
{
  "default_currency": "USD",
  "exchange_rate_cup_per_usd": 135.50,
  "exchange_rate_updated_at": "2026-02-25T10:30:00Z",
  "last_updated_by": "user@example.com"
}
```

---

## 6. UI/UX en Admin Panel

### 6.1 Settings: Tab de Configuración de Moneda

**Ubicación**: `/webapp/business/settings` → **Nuevo tab "Moneda"**

**Implementación**: Agregar un 5to tab a la página de settings existente (junto a "Información Básica", "Telegram", "Chatbot", "Notificaciones")

**Navegación del tab**:
```html
<button class="tab-button" data-tab="currency">
    <i data-lucide="dollar-sign"></i>
    Moneda
</button>
```

**Contenido del tab**:

**Sección: Configuración de Moneda**
- **Moneda preferida del negocio**: Radio buttons USD / CUP
  - Label: "¿En qué moneda quieres ver tus totales?"
  - Helper: "Esta será la moneda en que se muestren los totales de pedidos y reportes"
  
- **Tasa de cambio actual**: Input numérico
  - Label: "1 USD = ___ CUP"
  - Placeholder: "135.00"
  - Helper: "Actualiza este valor cuando cambie la tasa del mercado informal"

- **Última actualización**: Texto readonly (info-card)
  - "Actualizado: 25 Feb 2026, 10:30 AM"

**Validaciones**:
- Tasa entre 50-1000 CUP/USD (validación en backend)
- Mostrar warning si tasa es muy diferente a la anterior (±20%)

**Botones**:
- "Guardar Cambios" → llama a `PATCH /api/v1/businesses/{id}/exchange-rate`
- "Cancelar" → reload

**Por qué es un tab y no un módulo**:
- No es extenso (solo 2 campos configurables)
- Es configuración del negocio, no gestión de registros
- Mejor UX: los managers esperan encontrarlo en "Configuración"
- Consistente con otros ajustes del negocio

### 6.2 Productos: Selector de moneda

En formulario de crear/editar producto:
```
Precio: [____] [USD ▾]
              └─ Dropdown: USD / CUP
```

### 6.3 Servicios: Selector de moneda

Igual que productos.

### 6.4 Zonas de Entrega: Selector de moneda

```
Costo de entrega: [____] [CUP ▾]
                          └─ Dropdown: USD / CUP
```

Default: CUP (es lo más común)

### 6.5 Órdenes: Mostrar desglose de monedas

En vista de detalle de orden:
```
Productos (USD):       $45.00
Entrega (CUP):         500.00 CUP → $1.22 USD (tasa: 410.00)
────────────────────────────────
Total (USD):           $46.22
```

---

## 7. Catálogo Público y Chat

### 7.1 Catálogo (`/{slug}`)

**Mostrar precio con moneda**:
```html
<!-- Antes -->
<span class="price">$25.00</span>

<!-- Ahora -->
<span class="price">
  {% if product.currency.value == 'USD' %}
    ${{ product.price }}
  {% else %}
    {{ product.price }} CUP
  {% endif %}
</span>
```

### 7.2 Chat: Asistente comunica precios correctamente

**Actualizar prompts del LLM**:

```python
# En unified_conversation_with_tools.py
system_prompt += """
IMPORTANTE - Precios y Monedas:
- Siempre menciona la moneda al hablar de precios
- Si productos están en USD y entrega en CUP, explica ambos
- Ejemplo: "El Vestido Rojo cuesta $25 USD y la entrega al Vedado es 500 CUP"
- Al confirmar pedido, muestra el total convertido en la moneda preferida del negocio
"""
```

**En tool `create_order`**:
- Calcular total y comunicar: "Total: $48.70 USD (productos $45 + entrega 500 CUP ≈ $3.70 a tasa 135)"

---

## 8. Migración de Datos Existentes

### Alembic Migration: `add_currency_support.py`

```python
"""
Add currency support for CUP/USD dual pricing

Revision ID: abc123def456
Revises: a1b2c3d4e5f6
Create Date: 2026-02-25
"""

def upgrade():
    # 1. Crear enum Currency
    currency_enum = postgresql.ENUM('USD', 'CUP', name='currency')
    currency_enum.create(op.get_bind())
    
    # 2. Actualizar Business
    op.add_column('businesses', sa.Column('default_currency', currency_enum, nullable=True))
    op.add_column('businesses', sa.Column('exchange_rate_cup_per_usd', sa.Numeric(10, 2), nullable=True))
    op.add_column('businesses', sa.Column('exchange_rate_updated_at', sa.DateTime(timezone=True), nullable=True))
    
    # Valores por defecto para registros existentes
    op.execute("UPDATE businesses SET default_currency = 'USD' WHERE default_currency IS NULL")
    op.execute("UPDATE businesses SET exchange_rate_cup_per_usd = 120.00 WHERE exchange_rate_cup_per_usd IS NULL")
    op.execute("UPDATE businesses SET exchange_rate_updated_at = NOW() WHERE exchange_rate_updated_at IS NULL")
    
    # Hacer campos NOT NULL después de poblar
    op.alter_column('businesses', 'default_currency', nullable=False)
    op.alter_column('businesses', 'exchange_rate_cup_per_usd', nullable=False)
    
    # 3. Actualizar Products
    op.add_column('products', sa.Column('currency', currency_enum, nullable=True))
    op.execute("UPDATE products SET currency = 'USD' WHERE currency IS NULL")
    op.alter_column('products', 'currency', nullable=False)
    
    # 4. Actualizar Services
    op.add_column('services', sa.Column('currency', currency_enum, nullable=True))
    op.execute("UPDATE services SET currency = 'USD' WHERE currency IS NULL")
    op.alter_column('services', 'currency', nullable=False)
    
    # 5. Actualizar DeliveryZones
    op.add_column('delivery_zones', sa.Column('currency', currency_enum, nullable=True))
    op.execute("UPDATE delivery_zones SET currency = 'CUP' WHERE currency IS NULL")
    op.alter_column('delivery_zones', 'currency', nullable=False)
    
    # 6. Actualizar Orders (snapshots)
    op.add_column('orders', sa.Column('subtotal_currency', currency_enum, nullable=True))
    op.add_column('orders', sa.Column('delivery_cost_currency', currency_enum, nullable=True))
    op.add_column('orders', sa.Column('total_currency', currency_enum, nullable=True))
    op.add_column('orders', sa.Column('exchange_rate_snapshot', sa.Numeric(10, 2), nullable=True))
```

---

## 9. Testing

### 9.1 Casos de prueba críticos

1. **Conversión USD → CUP**:
   - Producto $10 USD, tasa 130 → debería ser 1300 CUP

2. **Conversión CUP → USD**:
   - Entrega 500 CUP, tasa 125 → debería ser $4.00 USD

3. **Pedido mixto**:
   - 2 productos en USD ($20 + $15)
   - 1 producto en CUP (1000 CUP)
   - Entrega en CUP (500 CUP)
   - Tasa: 100
   - **Total esperado en USD**: $20 + $15 + $10 (1000÷100) + $5 (500÷100) = **$50 USD**

4. **Cambio de tasa no afecta órdenes pasadas**:
   - Crear orden con tasa 120
   - Cambiar tasa a 150
   - Verificar que orden guardó `exchange_rate_snapshot=120`

### 9.2 Script de prueba

```python
# test/test_currency_conversion.py
def test_mixed_currency_order():
    # Setup
    business = create_test_business(
        default_currency=Currency.USD,
        exchange_rate_cup_per_usd=Decimal('100.00')
    )
    
    product_usd = create_product(price=20, currency=Currency.USD)
    product_cup = create_product(price=1000, currency=Currency.CUP)
    delivery_zone = create_delivery_zone(cost=500, currency=Currency.CUP)
    
    # Create order
    order = OrderService.create_order(
        order_data=OrderCreate(
            business_id=business.id,
            order_items=[
                {"product_id": product_usd.id, "quantity": 1},
                {"product_id": product_cup.id, "quantity": 1}
            ],
            delivery_zone_name=delivery_zone.zone_name,
            requires_delivery=True
        ),
        db=db
    )
    
    # Verify
    assert order.total_amount == Decimal('35.00')  # 20 + 10 + 5
    assert order.total_currency == Currency.USD
    assert order.exchange_rate_snapshot == Decimal('100.00')
```

---

## 10. Roadmap de Implementación

### Fase 1: Backend (1-2 días)
1. ✅ Crear enum Currency
2. ✅ Migración Alembic (agregar campos)
3. ✅ Actualizar modelos SQLAlchemy
4. ✅ Implementar CurrencyService
5. ✅ Actualizar OrderService con lógica de conversión
6. ✅ Schemas Pydantic con campos de moneda
7. ✅ Endpoint PATCH /exchange-rate

### Fase 2: Admin Panel (1 día)
8. ✅ Tab "Moneda" en Settings (`/webapp/business/settings`)
9. ✅ Selectores de moneda en productos/servicios/zonas
10. [ ] Vista de orden con desglose de conversión  (TODO: esto puede esperar a una mejora post-MVP si el tiempo es crítico)

### Fase 3: Frontend Público (1 día)
11. ✅ Catálogo muestra precios con moneda
12. ✅ Actualizar prompts del asistente para comunicar monedas
13. ✅ Tool `create_order` calcula y comunica total correctamente

### Fase 4: Testing (medio día)
14. [ ] Tests unitarios de conversión
15. [ ] Test de pedido mixto end-to-end
16. [ ] Validación con datos reales

**Tiempo total estimado: 3-4 días**

---

## 11. Mejoras Futuras (Post-MVP)

### No implementar ahora:
- ❌ Historial de tasas de cambio
- ❌ API externa para tasa automática (no existe una confiable para Cuba)
- ❌ Soporte de más monedas (EUR, CAD, etc.)
- ❌ Precios dinámicos que se ajustan automáticamente
- ❌ Reportes de ganancia/pérdida por fluctuación

### Implementar solo si hay demanda real:
- 🔄 Notificación al manager cuando tasa del mercado cambia significativamente
- 🔄 Sugerencia de actualizar tasa basada en análisis de otras plataformas
- 🔄 Modo "precio fijo en CUP" para negocios que prefieren estabilidad local

---

## 12. Resumen Ejecutivo

| Aspecto | Decisión |
|---------|----------|
| **Monedas soportadas** | CUP y USD únicamente |
| **Tasa de cambio** | Configurable por negocio, actualización manual |
| **Moneda de cada precio** | Explícita en producto/servicio/entrega |
| **Cálculo de totales** | Conversión automática a moneda preferida del negocio |
| **Auditoría** | Snapshot de tasa en cada pedido |
| **Complejidad** | Baja — función de conversión simple |
| **Tiempo de implementación** | 3-4 días |
| **Impacto** | Alto — resuelve blocker crítico para mercado cubano |

### Próximo paso:
Implementar Fase 1 (Backend) con migración y lógica de conversión.
