"""add_products_and_mixed_to_businesstype_enum

Revision ID: a1b2c3d4e5f6
Revises: ea89d3036a3f
Create Date: 2026-02-19 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1b2c3d4e5f6'
down_revision = 'ea89d3036a3f'
branch_labels = None
depends_on = None


def upgrade():
    # PostgreSQL requires ALTER TYPE ... ADD VALUE to extend an enum.
    # IF NOT EXISTS is supported from PostgreSQL 9.3+ to make it idempotent.
    op.execute("ALTER TYPE businesstype ADD VALUE IF NOT EXISTS 'PRODUCTS'")
    op.execute("ALTER TYPE businesstype ADD VALUE IF NOT EXISTS 'MIXED'")


def downgrade():
    # PostgreSQL does not support removing values from an enum natively.
    # A full replacement is required; this is intentionally left as a no-op
    # since these values will eventually replace the legacy ones.
    pass
