# filepath: alembic/script.py.mako
"""set_default_use_business_schedule

Revision ID: 5e125e942c19
Revises: 2e7df617db38
Create Date: 2025-10-23 06:16:06.480154

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5e125e942c19'
down_revision = '2e7df617db38'
branch_labels = None
depends_on = None


def upgrade():
    # Establecer valores por defecto para servicios existentes
    # Todos los servicios existentes usarán horarios del negocio por defecto
    op.execute("UPDATE services SET use_business_schedule = true WHERE use_business_schedule IS NULL")
    
    # Establecer el valor por defecto en la columna para nuevos registros
    op.alter_column('services', 'use_business_schedule', server_default=sa.text('true'))


def downgrade():
    # Remover el valor por defecto
    op.alter_column('services', 'use_business_schedule', server_default=None)