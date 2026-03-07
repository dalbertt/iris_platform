"""add_is_archived_to_appointments

Agrega funcionalidad de archivado a citas para ocultar citas canceladas sin eliminar historial.

Agrega:
- Campo is_archived (Boolean, default False, con índice)
- Campo archived_at (DateTime timezone-aware, nullable)

Esto permite a los clientes limpiar la vista de citas sin perder información histórica.

Revision ID: h8j9k1l2m3n4
Revises: f9a8b7c6d5e4
Create Date: 2026-03-07 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'h8j9k1l2m3n4'
down_revision = 'f9a8b7c6d5e4'
branch_labels = None
depends_on = None


def upgrade():
    """Agregar campos de archivado a appointments"""
    
    # Agregar campo is_archived con default False
    op.add_column('appointments', 
        sa.Column('is_archived', sa.Boolean(), nullable=False, 
                  server_default='false', 
                  comment='Si está archivada, no se muestra en vistas por defecto')
    )
    
    # Agregar campo archived_at
    op.add_column('appointments', 
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True,
                  comment='Fecha de archivado')
    )
    
    # Crear índice en is_archived para optimizar consultas de filtrado
    op.create_index('ix_appointments_is_archived', 'appointments', ['is_archived'])


def downgrade():
    """Revertir cambios: eliminar campos de archivado"""
    
    # Eliminar índice
    op.drop_index('ix_appointments_is_archived', table_name='appointments')
    
    # Eliminar columnas
    op.drop_column('appointments', 'archived_at')
    op.drop_column('appointments', 'is_archived')
