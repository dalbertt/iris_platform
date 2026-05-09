"""add_price_snapshot_to_appointments

Agrega campos de snapshot de precio a la tabla appointments para soporte contable.
Permite conocer el precio cobrado en una cita aunque el precio del servicio cambie después.

Agrega:
- price_snapshot (Numeric 10,2, nullable)
- currency_snapshot (Enum currency, nullable)

Revision ID: a2b3c4d5e6f7
Revises: 87e13c48ea75
Create Date: 2026-05-09 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'a2b3c4d5e6f7'
down_revision = '87e13c48ea75'
branch_labels = None
depends_on = None


def upgrade():
    # El tipo Enum 'currency' ya existe en PostgreSQL (creado por f9a8b7c6d5e4)
    currency_enum = postgresql.ENUM('USD', 'CUP', name='currency', create_type=False)

    op.add_column('appointments',
        sa.Column('price_snapshot', sa.Numeric(precision=10, scale=2), nullable=True))
    op.add_column('appointments',
        sa.Column('currency_snapshot', currency_enum, nullable=True))


def downgrade():
    op.drop_column('appointments', 'currency_snapshot')
    op.drop_column('appointments', 'price_snapshot')
