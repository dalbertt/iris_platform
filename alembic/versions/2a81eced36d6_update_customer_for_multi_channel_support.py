"""Update customer for multi-channel support (Telegram + WebChat)

Revision ID: 2a81eced36d6
Revises: a1b2c3d4e5f6
Create Date: 2026-02-25 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2a81eced36d6'
down_revision = 'a1b2c3d4e5f6' 
branch_labels = None
depends_on = None


def upgrade():
    # ========================================================================
    # CUSTOMERS TABLE: Hacer agnóstico del canal (Telegram o WebChat)
    # ========================================================================
    
    # 1. Eliminar constraint anterior (solo Telegram)
    op.drop_constraint('uq_telegram_customer_business', 'customers', type_='unique')
    
    # 2. Hacer telegram_user_id nullable (antes era requerido)
    op.alter_column('customers', 'telegram_user_id',
        existing_type=sa.BigInteger(),
        nullable=True
    )
    
    # 3. Agregar nuevos campos
    op.add_column('customers', sa.Column('session_id', sa.String(length=100), nullable=True))
    op.add_column('customers', sa.Column('source', sa.String(length=20), server_default='WEBCHAT', nullable=True))
    
    # 4. Crear índices para session_id
    op.create_index(op.f('ix_customers_session_id'), 'customers', ['session_id'], unique=False)
    
    # 5. Agregar nuevos constraints de unicidad por canal
    op.create_unique_constraint('uq_telegram_customer', 'customers', ['business_id', 'telegram_user_id'])
    op.create_unique_constraint('uq_webchat_customer', 'customers', ['business_id', 'session_id'])
    
    # 6. Agregar constraint de validación: al menos un identificador debe existir
    op.create_check_constraint(
        'ck_customer_has_identifier',
        'customers',
        'telegram_user_id IS NOT NULL OR session_id IS NOT NULL'
    )
    
    # 7. Actualizar clientes existentes (todos son de Telegram)
    op.execute("UPDATE customers SET source = 'TELEGRAM' WHERE telegram_user_id IS NOT NULL")
    
    # ========================================================================
    # ORDERS TABLE: Agregar relación FK con customers
    # ========================================================================
    
    # 1. Agregar customer_id como FK
    op.add_column('orders', sa.Column('customer_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_orders_customer_id'), 'orders', ['customer_id'], unique=False)
    op.create_foreign_key('fk_orders_customer_id', 'orders', 'customers', ['customer_id'], ['id'])
    
    # 2. Hacer customer_chat_id nullable (antes era requerido)
    op.alter_column('orders', 'customer_chat_id',
        existing_type=sa.String(),
        nullable=True
    )


def downgrade():
    # ========================================================================
    # ORDERS TABLE: Revertir cambios
    # ========================================================================
    op.alter_column('orders', 'customer_chat_id',
        existing_type=sa.String(),
        nullable=False
    )
    op.drop_constraint('fk_orders_customer_id', 'orders', type_='foreignkey')
    op.drop_index(op.f('ix_orders_customer_id'), table_name='orders')
    op.drop_column('orders', 'customer_id')
    
    # ========================================================================
    # CUSTOMERS TABLE: Revertir a solo Telegram
    # ========================================================================
    op.execute("DELETE FROM customers WHERE telegram_user_id IS NULL")
    
    op.drop_constraint('ck_customer_has_identifier', 'customers', type_='check')
    op.drop_constraint('uq_webchat_customer', 'customers', type_='unique')
    op.drop_constraint('uq_telegram_customer', 'customers', type_='unique')
    
    op.drop_index(op.f('ix_customers_session_id'), table_name='customers')
    op.drop_column('customers', 'source')
    op.drop_column('customers', 'session_id')
    
    op.alter_column('customers', 'telegram_user_id',
        existing_type=sa.BigInteger(),
        nullable=False
    )
    
    op.create_unique_constraint('uq_telegram_customer_business', 'customers', ['business_id', 'telegram_user_id'])
