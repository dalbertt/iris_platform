# 0010 — Base contable: price_snapshot en Appointment + Expense con categorías dinámicas

**Estado:** Completado — 09 de mayo de 2026

## Contexto

Para tener un reporte básico de flujo de caja se necesitan dos piezas de infraestructura que hoy faltan:

1. **`price_snapshot` en `Appointment`**: el modelo guarda `service_id` pero no el precio en el momento de la cita. Si el dueño sube el precio de un servicio, no hay forma de reconstruir cuánto generó una cita pasada. Campo imprescindible antes de poder reportar ingresos por servicios.

2. **Modelo `Expense`**: hoy no existe ninguna forma de registrar gastos operativos (renta, electricidad, sueldos, insumos). Sin esta pieza el reporte de flujo de caja solo muestra ingresos.

**Decisión de diseño — categorías dinámicas**: Las categorías de gastos son etiquetas libres creadas por cada negocio (`ExpenseCategory` como tabla, no Enum). Esto permite que Cliente piloto use "Materia prima", "Publicidad IG", "Renta local" sin que el sistema les diga cómo nombrar sus categorías. El impacto en el esquema es mínimo: una tabla de lookup con dos columnas.

**Fase A (descuento automático de stock en `create_order`) queda fuera de este spec** — no hay clientes activos vendiendo productos vía asistente y Cliente piloto comenzará por el módulo de gestión manual.

**Referencia**: [Inventario y Contabilidad — Estado y pendientes](../executive/2026-05-06-inventario-contabilidad-pendientes.md) — Fase B.

---

## Cambios requeridos

### 1. Modelo: `app/models/appointment.py`

Agregar dos campos al final de las columnas de `Appointment`, antes de las relaciones:

```python
from sqlalchemy import Numeric
from app.models.enums import Currency

# Dentro de class Appointment(Base):
price_snapshot  = Column(Numeric(10, 2), nullable=True)
currency_snapshot = Column(Enum(Currency), nullable=True)
```

Nullable por retrocompatibilidad con citas existentes que no tienen este dato.

---

### 2. Service: `app/services/appointment_service.py`

En la función que crea la cita (buscar `create_appointment` o similar), después de resolver el servicio, copiar precio y moneda:

```python
appointment.price_snapshot  = service.price
appointment.currency_snapshot = service.currency
```

Debe hacerse antes del `db.commit()`. Si `service.price` es `None` (servicio sin precio definido), se guarda `None` — no es error.

---

### 3. Migración Alembic — `price_snapshot` en `appointments`

Nueva migración:

```python
def upgrade() -> None:
    op.add_column("appointments",
        sa.Column("price_snapshot", sa.Numeric(precision=10, scale=2), nullable=True))
    op.add_column("appointments",
        sa.Column("currency_snapshot",
                  sa.Enum("USD", "CUP", name="currency"),
                  nullable=True))

def downgrade() -> None:
    op.drop_column("appointments", "currency_snapshot")
    op.drop_column("appointments", "price_snapshot")
```

> El tipo Enum `currency` ya existe en la BD (usado por `Order`). Pasar `create_type=False` si SQLAlchemy lo intenta crear de nuevo.

---

### 4. Modelo: `app/models/expense.py` (nuevo archivo)

```python
import enum
from sqlalchemy import (Column, Integer, String, Numeric, Date,
                        DateTime, ForeignKey, Enum, Boolean)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class ExpenseCategory(Base):
    """Categorías de gasto definidas por cada negocio (lookup dinámico)."""
    __tablename__ = "expense_categories"

    id          = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)
    name        = Column(String(100), nullable=False)        # ej. "Renta local", "Publicidad IG"
    is_active   = Column(Boolean, default=True, nullable=False)

    business  = relationship("Business")
    expenses  = relationship("Expense", back_populates="category")


class Expense(Base):
    """Gasto operativo registrado manualmente por el dueño o admin."""
    __tablename__ = "expenses"

    id          = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=False, index=True)
    category_id = Column(Integer, ForeignKey("expense_categories.id"), nullable=True)
    amount      = Column(Numeric(10, 2), nullable=False)
    currency    = Column(Enum("USD", "CUP", name="currency"), nullable=False)
    description = Column(String(500), nullable=True)
    date        = Column(Date, nullable=False)        # fecha del gasto, no necesariamente hoy
    created_by  = Column(Integer, ForeignKey("business_users.id"), nullable=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    business  = relationship("Business")
    category  = relationship("ExpenseCategory", back_populates="expenses")
    creator   = relationship("BusinessUser", foreign_keys=[created_by])
```

**Notas de diseño**:
- `category_id` nullable: permite registrar un gasto sin categoría ("sin clasificar") antes de que el negocio haya creado sus categorías.
- `currency` usa el Enum existente `currency` en la BD (mismo que `Order` y `price_snapshot`).
- Sin proveedor, sin número de referencia, sin adjuntos — YAGNI.

---

### 5. Migración Alembic — tablas `expense_categories` y `expenses`

```python
def upgrade() -> None:
    op.create_table(
        "expense_categories",
        sa.Column("id",          sa.Integer, primary_key=True),
        sa.Column("business_id", sa.Integer, sa.ForeignKey("businesses.id"), nullable=False),
        sa.Column("name",        sa.String(100), nullable=False),
        sa.Column("is_active",   sa.Boolean, nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_expense_categories_business_id",
                    "expense_categories", ["business_id"])

    op.create_table(
        "expenses",
        sa.Column("id",          sa.Integer, primary_key=True),
        sa.Column("business_id", sa.Integer, sa.ForeignKey("businesses.id"), nullable=False),
        sa.Column("category_id", sa.Integer, sa.ForeignKey("expense_categories.id"), nullable=True),
        sa.Column("amount",      sa.Numeric(10, 2), nullable=False),
        sa.Column("currency",    sa.Enum("USD", "CUP", name="currency",
                                         create_type=False), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("date",        sa.Date, nullable=False),
        sa.Column("created_by",  sa.Integer, sa.ForeignKey("business_users.id"), nullable=True),
        sa.Column("created_at",  sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_expenses_business_id", "expenses", ["business_id"])
    op.create_index("ix_expenses_date",        "expenses", ["date"])

def downgrade() -> None:
    op.drop_table("expenses")
    op.drop_table("expense_categories")
```

---

### 6. Schema: `app/schemas/expense.py` (nuevo archivo)

```python
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field


class ExpenseCategoryCreate(BaseModel):
    name: str = Field(..., max_length=100)

class ExpenseCategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    is_active: Optional[bool] = None

class ExpenseCategoryOut(BaseModel):
    id:         int
    name:       str
    is_active:  bool

    class Config:
        from_attributes = True


class ExpenseCreate(BaseModel):
    category_id: Optional[int] = None
    amount:      Decimal = Field(..., gt=0)
    currency:    str     = Field(..., pattern="^(USD|CUP)$")
    description: Optional[str] = Field(None, max_length=500)
    date:        date

class ExpenseUpdate(BaseModel):
    category_id: Optional[int] = None
    amount:      Optional[Decimal] = Field(None, gt=0)
    currency:    Optional[str]  = Field(None, pattern="^(USD|CUP)$")
    description: Optional[str] = Field(None, max_length=500)
    date:        Optional[date] = None

class ExpenseOut(BaseModel):
    id:           int
    business_id:  int
    category_id:  Optional[int]
    category:     Optional[ExpenseCategoryOut]
    amount:       Decimal
    currency:     str
    description:  Optional[str]
    date:         date
    created_by:   Optional[int]
    created_at:   datetime

    class Config:
        from_attributes = True
```

---

### 7. Service: `app/services/expense_service.py` (nuevo archivo)

Funciones CRUD estándar siguiendo el patrón del proyecto:

```python
def create_expense_category(db, business_id, data: ExpenseCategoryCreate) -> ExpenseCategory
def list_expense_categories(db, business_id, include_inactive=False) -> list[ExpenseCategory]
def update_expense_category(db, category_id, business_id, data: ExpenseCategoryUpdate) -> ExpenseCategory
def delete_expense_category(db, category_id, business_id) -> None
    # Solo permitido si no tiene gastos asociados; de lo contrario hacer is_active=False

def create_expense(db, business_id, created_by, data: ExpenseCreate) -> Expense
def list_expenses(db, business_id,
                  category_id=None, date_from=None, date_to=None,
                  page=1, per_page=50) -> tuple[list[Expense], int]
def update_expense(db, expense_id, business_id, data: ExpenseUpdate) -> Expense
def delete_expense(db, expense_id, business_id) -> None
```

---

### 8. API: `app/api/endpoints/expenses.py` (nuevo archivo)

Router con prefijo `/api/v1/expenses`, bajo autenticación `get_current_business_user`:

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET    | `/categories` | Lista categorías del negocio |
| POST   | `/categories` | Crea categoría |
| PATCH  | `/categories/{id}` | Renombra / desactiva categoría |
| DELETE | `/categories/{id}` | Elimina si sin gastos, else 409 |
| GET    | `/` | Lista gastos (filtros: `category_id`, `date_from`, `date_to`, `page`) |
| POST   | `/` | Crea gasto |
| PATCH  | `/{id}` | Edita gasto |
| DELETE | `/{id}` | Elimina gasto |

Registrar el router en `app/main.py` junto a los demás.

---

### 9. Frontend — CRUD de gastos en el panel admin

**Nuevas plantillas**:

- `app/templates/expenses/list.html` — página principal del módulo Gastos
- `app/templates/expenses/components/expense_form_modal.html` — modal para crear/editar gasto
- `app/templates/expenses/components/category_manager.html` — sección inline para gestionar categorías (listar, crear, renombrar, desactivar)

**Ruta web**: `GET /webapp/expenses` (nuevo endpoint en el router de vistas del webapp, no en `/api/v1`).

**Vista `list.html`**:
- Filtros en cabecera: selector de período (mes/año), filtro por categoría, moneda.
- Tabla desktop / cards mobile (patrón de `inventory/movements.html`).
- Botón "Nuevo gasto" → abre `expense_form_modal`.
- Sección colapsable "Gestionar categorías" que muestra `category_manager` inline.
- Totales al pie: suma por moneda para el período filtrado.

**Modal `expense_form_modal.html`**:
- Campos: fecha (default: hoy), monto, moneda (USD/CUP), categoría (select poblado desde `/api/v1/expenses/categories`), descripción (textarea opcional).
- Misma estructura que `stock_adjust_modal.html`.

**Menú lateral**: agregar ítem "Gastos" en la navegación del admin panel, junto a Inventario.

---

## Flujo — registro de cita con price_snapshot

```
Usuario confirma cita
  → appointment_service.create_appointment()
      → carga Service por service_id
      → appointment.price_snapshot  = service.price
      → appointment.currency_snapshot = service.currency
      → db.commit()
```

## Flujo — registro de gasto

```
Admin abre panel Gastos → "Nuevo gasto"
  → completa formulario (fecha, monto, moneda, categoría, descripción)
  → POST /api/v1/expenses/
  → expense_service.create_expense()
  → gasto guardado en BD
  → tabla se actualiza con el nuevo registro
```

---

## Notas

- **Retrocompatibilidad**: `price_snapshot` y `currency_snapshot` son nullable. Las citas existentes no se recalculan — el reporte de flujo de caja solo sumará citas con `price_snapshot IS NOT NULL`.
- **Categorías por defecto**: No se crean categorías por defecto al crear un negocio. El dueño las crea según su necesidad. Si un negocio tiene 0 categorías, el select del formulario muestra solo "Sin categoría".
- **Moneda**: `Expense.currency` usa el Enum `currency` ya existente en PostgreSQL (`USD`/`CUP`). No crear un nuevo tipo.
- **El Enum `currency` en PostgreSQL**: ya existe (creado por migraciones de `Order`). Al agregar columnas nuevas con ese tipo usar `create_type=False` en Alembic.
- **Reporte de flujo de caja** (Fase C) queda fuera de este spec — se implementa en `0011-cashflow-report.md` una vez que esta base esté desplegada.
