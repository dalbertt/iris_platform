"""add_post_booking_message_and_payment_account

Agrega campos de configuración post-agendamiento al modelo Business:
- post_booking_message: Mensaje adicional enviado al cliente tras agendar (instrucciones de pago, etc.)
- payment_account_number: Número de cuenta bancaria para transferencias (Transfermóvil/EnZona)

Revision ID: 38bdef091723
Revises: a5874a6df93a
Create Date: 2026-04-16 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '38bdef091723'
down_revision = 'a5874a6df93a'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('businesses', sa.Column('post_booking_message', sa.Text(), nullable=True))
    op.add_column('businesses', sa.Column('payment_account_number', sa.String(50), nullable=True))


def downgrade():
    op.drop_column('businesses', 'payment_account_number')
    op.drop_column('businesses', 'post_booking_message')
