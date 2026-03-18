# Guía: Modificar ENUMs en PostgreSQL con Alembic

**Fecha**: 11 Mar 2026  
**Contexto**: PostgreSQL crea ENUMs como tipos reales en la BD, requieren migraciones específicas

---

## Problema

En PostgreSQL, los ENUMs no son simples constraints — son **tipos de datos reales** en la base de datos. Esto significa que modificarlos requiere comandos especiales.

### ❌ Lo que NO funciona:

```python
# Esto NO funcionará para actualizar un enum existente
sa.Column('type', sa.Enum('NEW_APPOINTMENT', 'NEW_ORDER', 'NEW_VALUE', 
                          name='notificationtype'))
```

### ✅ Lo que SÍ funciona:

Usar `ALTER TYPE` de PostgreSQL.

---

## Caso 1: Agregar un Nuevo Valor al Enum

### Ejemplo: Agregar `NEW_MESSAGE` a `NotificationType`

**1. Crear migración**:
```bash
docker-compose exec app alembic revision -m "add_new_message_to_notification_type"
```

**2. Editar la migración**:

```python
"""add_new_message_to_notification_type

Revision ID: abc123def456
Revises: n5o6p7q8r9s0
Create Date: 2026-03-15 10:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = 'abc123def456'
down_revision = 'n5o6p7q8r9s0'
branch_labels = None
depends_on = None


def upgrade():
    """Agregar nuevo valor 'NEW_MESSAGE' al enum notificationtype"""
    
    # PostgreSQL 9.1+: ADD VALUE funciona fuera de transacciones
    # En Alembic, usamos op.execute con autocommit implícito
    op.execute("ALTER TYPE notificationtype ADD VALUE 'NEW_MESSAGE'")


def downgrade():
    """
    ADVERTENCIA: PostgreSQL NO permite eliminar valores de un ENUM.
    
    Para revertir, necesitas:
    1. Eliminar la columna que usa el enum
    2. Eliminar el tipo ENUM
    3. Recrear el ENUM sin el valor
    4. Recrear la columna
    
    Esto es destructivo. Mejor estrategia: no hacer downgrade o migrar a string.
    """
    # Opción 1: No hacer nada (dejar el valor en el enum aunque no se use)
    pass
    
    # Opción 2: Recrear todo (destructivo - perderás datos)
    # op.drop_table('notifications')
    # op.execute('DROP TYPE IF EXISTS notificationtype')
    # ... recrear sin 'NEW_MESSAGE'
```

**3. Actualizar el modelo Python**:

```python
# app/models/notification.py
class NotificationType(enum.Enum):
    NEW_APPOINTMENT = "new_appointment"
    NEW_ORDER = "new_order"
    CANCELLED_APPOINTMENT = "cancelled_appointment"
    RESCHEDULED_APPOINTMENT = "rescheduled_appointment"
    NEW_MESSAGE = "new_message"  # 🆕 NUEVO
```

**4. Aplicar migración**:
```bash
docker-compose exec app alembic upgrade head
```

---

## Caso 2: Cambio Complejo (Renombrar, Eliminar)

Si necesitas renombrar o eliminar valores, la estrategia recomendada es:

### Opción A: Migración en Dos Fases (Recomendado)

**Fase 1**: Agregar nuevo valor, migrar datos
```python
def upgrade():
    # 1. Agregar nuevo valor
    op.execute("ALTER TYPE notificationtype ADD VALUE 'ORDER_RECEIVED'")
    
    # 2. Migrar datos del valor antiguo al nuevo
    op.execute("""
        UPDATE notifications 
        SET type = 'ORDER_RECEIVED' 
        WHERE type = 'NEW_ORDER'
    """)
    
    # 3. Dejar el valor antiguo en el enum (aunque no se use)
    # No se puede eliminar en PostgreSQL sin recrear el tipo
```

**Fase 2**: (Opcional) Limpiar en el futuro
- Esperar varios releases
- Verificar que ninguna instancia usa el valor antiguo
- Recrear el enum completo (requiere downtime o migración cuidadosa)

### Opción B: Migración de Tipo String (Para Cambios Grandes)

Si vas a hacer muchos cambios al enum, considera migrar a `String` con constraint:

```python
def upgrade():
    # 1. Agregar nueva columna string
    op.add_column('notifications', 
        sa.Column('type_str', sa.String(50), nullable=True)
    )
    
    # 2. Copiar datos
    op.execute("""
        UPDATE notifications 
        SET type_str = type::text
    """)
    
    # 3. Eliminar columna enum antigua
    op.drop_column('notifications', 'type')
    
    # 4. Renombrar nueva columna
    op.alter_column('notifications', 'type_str', new_column_name='type')
    
    # 5. Eliminar tipo enum (si no se usa en otra tabla)
    op.execute('DROP TYPE IF EXISTS notificationtype')
    
    # 6. Agregar constraint de validación
    op.create_check_constraint(
        'check_notification_type_values',
        'notifications',
        "type IN ('NEW_APPOINTMENT', 'NEW_ORDER', 'CANCELLED_APPOINTMENT', 'RESCHEDULED_APPOINTMENT')"
    )
```

---

## Caso 3: ENUMs Compartidos Entre Tablas

Si múltiples tablas usan el mismo tipo ENUM, ten cuidado:

```python
# Verificar qué tablas usan el enum
def upgrade():
    # Query para ver dependencias
    result = op.get_bind().execute("""
        SELECT DISTINCT table_name, column_name
        FROM information_schema.columns
        WHERE udt_name = 'notificationtype'
    """)
    
    for row in result:
        print(f"Tabla: {row.table_name}, Columna: {row.column_name}")
```

**Implicación**: Agregar un valor afecta a todas las tablas que usan ese enum.

---

## Buenas Prácticas

### ✅ Hacer:

1. **Agregar valores al final** del enum (no en el medio)
2. **Documentar** por qué agregaste el valor en la migración
3. **Actualizar el modelo Python** al mismo tiempo
4. **Probar downgrade** en desarrollo antes de producción
5. **Considerar valores futuros** al diseñar el enum inicial

### ❌ Evitar:

1. **Eliminar valores** de un enum en producción (casi imposible sin downtime)
2. **Renombrar valores** directamente (requiere recrear el tipo)
3. **Asumir que downgrade funciona** como upgrade (ENUMs son asimétricos)
4. **Usar ENUMs para datos que cambian frecuentemente** (considera una tabla lookup)

---

## Estrategia Defensiva: Valores "Extensibles"

Al crear ENUMs nuevos, considera agregar un valor genérico para el futuro:

```python
class NotificationType(enum.Enum):
    NEW_APPOINTMENT = "new_appointment"
    NEW_ORDER = "new_order"
    CANCELLED_APPOINTMENT = "cancelled_appointment"
    RESCHEDULED_APPOINTMENT = "rescheduled_appointment"
    CUSTOM = "custom"  # Para casos no previstos
```

Luego usa un campo adicional para especificar el subtipo:
```python
sa.Column('type', sa.Enum(...), nullable=False),
sa.Column('custom_type', sa.String(50), nullable=True)  # Solo si type='CUSTOM'
```

---

## Alternativa: PostgreSQL CHECK Constraint

Para datos que cambian frecuentemente, considera usar `String` + `CHECK`:

```python
sa.Column('type', sa.String(50), nullable=False),
sa.CheckConstraint(
    "type IN ('new_appointment', 'new_order', 'cancelled_appointment')",
    name='check_notification_type'
)
```

**Ventajas**:
- Más fácil modificar (solo alterar el constraint)
- Downgrade más limpio
- Más flexible

**Desventajas**:
- No se valida en el tipo de dato (solo en INSERT/UPDATE)
- Mensajes de error menos claros
- Consumes más espacio (varchar vs enum interno)

---

## Resumen

| Operación | Dificultad | Comando |
|---|---|---|
| **Agregar valor** | ✅ Fácil | `ALTER TYPE name ADD VALUE 'NEW_VALUE'` |
| **Renombrar valor** | ❌ Difícil | Recrear tipo + migrar datos |
| **Eliminar valor** | ❌ Muy difícil | Recrear tipo + migrar datos |
| **Reordenar valores** | ⚠️ Imposible | El orden no importa en PostgreSQL |

**Recomendación**: Si prevés cambios frecuentes al enum, usa `String` con `CHECK` constraint en lugar de `ENUM`.

---

## Referencias

- [PostgreSQL ALTER TYPE Documentation](https://www.postgresql.org/docs/current/sql-altertype.html)
- [Alembic Enum Operations](https://alembic.sqlalchemy.org/en/latest/ops.html#alembic.operations.Operations.execute)
- [SQLAlchemy Enum Type](https://docs.sqlalchemy.org/en/20/core/type_basics.html#sqlalchemy.types.Enum)
