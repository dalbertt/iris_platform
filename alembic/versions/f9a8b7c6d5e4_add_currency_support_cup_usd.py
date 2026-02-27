"""add_currency_support_cup_usd

Soporte de dualidad monetaria CUP/USD para el mercado cubano.

Agrega:
- Enum Currency (USD, CUP)
- Campos de moneda en products, services, delivery_zones
- Configuración de moneda en businesses (default_currency, exchange_rate)
- Snapshots de moneda en orders para auditoría

Revision ID: f9a8b7c6d5e4
Revises: 2a81eced36d6
Create Date: 2026-02-26 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'f9a8b7c6d5e4'
down_revision = '2a81eced36d6'
branch_labels = None
depends_on = None


def upgrade():
    # 1. Crear enum Currency en PostgreSQL
    currency_enum = postgresql.ENUM('USD', 'CUP', name='currency')
    currency_enum.create(op.get_bind())
    
    # 2. Agregar campos a tabla businesses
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
    
    # 3. Agregar campo currency a tabla products
    op.add_column('products', sa.Column('currency', currency_enum, nullable=True))
    op.execute("UPDATE products SET currency = 'USD' WHERE currency IS NULL")
    op.alter_column('products', 'currency', nullable=False)
    
    # 4. Agregar campo currency a tabla services
    op.add_column('services', sa.Column('currency', currency_enum, nullable=True))
    op.execute("UPDATE services SET currency = 'USD' WHERE currency IS NULL")
    op.alter_column('services', 'currency', nullable=False)
    
    # 5. Agregar campo currency a tabla delivery_zones
    op.add_column('delivery_zones', sa.Column('currency', currency_enum, nullable=True))
    # Default CUP para delivery zones (más común en Cuba)
    op.execute("UPDATE delivery_zones SET currency = 'CUP' WHERE currency IS NULL")
    op.alter_column('delivery_zones', 'currency', nullable=False)
    
    # 6. Cambiar delivery_cost de Float a Numeric en delivery_zones
    op.alter_column('delivery_zones', 'delivery_cost',
                    type_=sa.Numeric(10, 2),
                    postgresql_using='delivery_cost::numeric(10,2)')
    
    # 7. Agregar campos snapshot de moneda a tabla orders
    op.add_column('orders', sa.Column('subtotal_currency', currency_enum, nullable=True))
    op.add_column('orders', sa.Column('delivery_cost_currency', currency_enum, nullable=True))
    op.add_column('orders', sa.Column('total_currency', currency_enum, nullable=True))
    op.add_column('orders', sa.Column('exchange_rate_snapshot', sa.Numeric(10, 2), nullable=True))
    
    # Poblar órdenes existentes con valores por defecto (USD)
    op.execute("""
        UPDATE orders 
        SET subtotal_currency = 'USD',
            total_currency = 'USD',
            delivery_cost_currency = 'USD',
            exchange_rate_snapshot = 120.00
        WHERE subtotal_currency IS NULL
    """)


def downgrade():
    # Eliminar campos de orders
    op.drop_column('orders', 'exchange_rate_snapshot')
    op.drop_column('orders', 'total_currency')
    op.drop_column('orders', 'delivery_cost_currency')
    op.drop_column('orders', 'subtotal_currency')
    
    # Revertir delivery_cost a Float
    op.alter_column('delivery_zones', 'delivery_cost',
                    type_=sa.Float,
                    postgresql_using='delivery_cost::float')
    
    # Eliminar campo currency de delivery_zones
    op.drop_column('delivery_zones', 'currency')
    
    # Eliminar campo currency de services
    op.drop_column('services', 'currency')
    
    # Eliminar campo currency de products
    op.drop_column('products', 'currency')
    
    # Eliminar campos de businesses
    op.drop_column('businesses', 'exchange_rate_updated_at')
    op.drop_column('businesses', 'exchange_rate_cup_per_usd')
    op.drop_column('businesses', 'default_currency')
    
    # Eliminar enum Currency
    currency_enum = postgresql.ENUM('USD', 'CUP', name='currency')
    currency_enum.drop(op.get_bind())
