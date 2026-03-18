"""add_notifications_table

Agrega sistema de notificaciones in-app para el admin panel.

Agrega:
- Tabla notifications con campos:
  - id (pk)
  - business_id (fk a businesses)
  - user_id (fk a business_users)
  - type (enum: new_appointment, new_order, cancelled_appointment, rescheduled_appointment)
  - title (String 255)
  - message (Text)
  - reference_id (Integer, nullable)
  - reference_type (String 50, nullable)
  - is_read (Boolean, default False)
  - read_at (DateTime, nullable)
  - created_at (DateTime)

Revision ID: n5o6p7q8r9s0
Revises: h8j9k1l2m3n4
Create Date: 2026-03-11 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'n5o6p7q8r9s0'
down_revision = 'h8j9k1l2m3n4'
branch_labels = None
depends_on = None


def upgrade():
    """Create notifications table"""
    
    # Create notifications table
    op.create_table(
        'notifications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('business_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('type', sa.Enum('NEW_APPOINTMENT', 'NEW_ORDER', 'CANCELLED_APPOINTMENT', 
                                   'RESCHEDULED_APPOINTMENT', name='notificationtype'), 
                  nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('reference_id', sa.Integer(), nullable=True),
        sa.Column('reference_type', sa.String(length=50), nullable=True),
        sa.Column('is_read', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes for efficient queries
    op.create_index('ix_notifications_id', 'notifications', ['id'])
    op.create_index('ix_notifications_business_id', 'notifications', ['business_id'])
    op.create_index('ix_notifications_user_id', 'notifications', ['user_id'])
    op.create_index('ix_notifications_type', 'notifications', ['type'])
    op.create_index('ix_notifications_is_read', 'notifications', ['is_read'])
    op.create_index('ix_notifications_created_at', 'notifications', ['created_at'])
    
    # Create foreign key constraints
    op.create_foreign_key(
        'fk_notifications_business_id',
        'notifications', 'businesses',
        ['business_id'], ['id'],
        ondelete='CASCADE'
    )
    op.create_foreign_key(
        'fk_notifications_user_id',
        'notifications', 'business_users',
        ['user_id'], ['id'],
        ondelete='CASCADE'
    )


def downgrade():
    """Drop notifications table and enum"""
    
    # Drop foreign keys
    op.drop_constraint('fk_notifications_user_id', 'notifications', type_='foreignkey')
    op.drop_constraint('fk_notifications_business_id', 'notifications', type_='foreignkey')
    
    # Drop indexes
    op.drop_index('ix_notifications_created_at', table_name='notifications')
    op.drop_index('ix_notifications_is_read', table_name='notifications')
    op.drop_index('ix_notifications_type', table_name='notifications')
    op.drop_index('ix_notifications_user_id', table_name='notifications')
    op.drop_index('ix_notifications_business_id', table_name='notifications')
    op.drop_index('ix_notifications_id', table_name='notifications')
    
    # Drop table (esto también elimina el enum en PostgreSQL)
    op.drop_table('notifications')
    
    # Eliminar el tipo ENUM manualmente (PostgreSQL)
    op.execute('DROP TYPE IF EXISTS notificationtype')
