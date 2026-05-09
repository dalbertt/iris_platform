"""add_unit_price_to_stock_move_lines

Revision ID: c1d2e3f4a5b6
Revises: b3c4d5e6f7a8
Create Date: 2026-05-09 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'c1d2e3f4a5b6'
down_revision = 'b3c4d5e6f7a8'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('stock_move_lines', sa.Column('unit_price', sa.Numeric(10, 2), nullable=True))


def downgrade():
    op.drop_column('stock_move_lines', 'unit_price')
