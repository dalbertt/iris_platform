"""add_expense_categories_and_expenses_tables

Crea las tablas para el módulo contable de gastos:
- expense_categories: categorías de gasto dinámicas por negocio
- expenses: registros de gastos operativos

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
Create Date: 2026-05-09 12:01:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'b3c4d5e6f7a8'
down_revision = 'a2b3c4d5e6f7'
branch_labels = None
depends_on = None


def upgrade():
    currency_enum = postgresql.ENUM('USD', 'CUP', name='currency', create_type=False)

    op.create_table(
        'expense_categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('business_id', sa.Integer(), sa.ForeignKey('businesses.id'), nullable=False),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_expense_categories_id', 'expense_categories', ['id'], unique=False)
    op.create_index('ix_expense_categories_business_id', 'expense_categories', ['business_id'])

    op.create_table(
        'expenses',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('business_id', sa.Integer(), sa.ForeignKey('businesses.id'), nullable=False),
        sa.Column('category_id', sa.Integer(), sa.ForeignKey('expense_categories.id'), nullable=True),
        sa.Column('amount', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('currency', currency_enum, nullable=False),
        sa.Column('description', sa.String(500), nullable=True),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('created_by', sa.Integer(), sa.ForeignKey('business_users.id'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_expenses_id', 'expenses', ['id'], unique=False)
    op.create_index('ix_expenses_business_id', 'expenses', ['business_id'])
    op.create_index('ix_expenses_date', 'expenses', ['date'])


def downgrade():
    op.drop_index('ix_expenses_date', table_name='expenses')
    op.drop_index('ix_expenses_business_id', table_name='expenses')
    op.drop_index('ix_expenses_id', table_name='expenses')
    op.drop_table('expenses')

    op.drop_index('ix_expense_categories_business_id', table_name='expense_categories')
    op.drop_index('ix_expense_categories_id', table_name='expense_categories')
    op.drop_table('expense_categories')
