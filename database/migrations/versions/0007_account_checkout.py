"""Order ownership, delivery/payment snapshots and fulfillment history."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('orders', sa.Column('account_id', sa.Uuid(), sa.ForeignKey('accounts.id')))
    op.create_index('ix_orders_account_id', 'orders', ['account_id'])
    op.add_column('orders', sa.Column('delivery_snapshot', postgresql.JSONB()))
    op.add_column('orders', sa.Column('delivery_amount', sa.Numeric(10, 2), server_default='0', nullable=False))
    op.add_column('orders', sa.Column('payment_method', sa.String(100)))
    op.add_column('orders', sa.Column('payment_status', sa.String(30), server_default='unknown', nullable=False))
    # Legacy payment states and product names cannot be reconstructed reliably.
    # Keep unknown/null instead of manufacturing historical facts.
    op.add_column('order_items', sa.Column('product_name', sa.String(255)))
    op.create_table('order_events',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('order_id', sa.Integer(), sa.ForeignKey('orders.id', ondelete='CASCADE'), nullable=False),
        sa.Column('actor', sa.String(150), nullable=False),
        sa.Column('status', sa.String(50), nullable=False),
        sa.Column('note', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index('ix_order_events_order_id', 'order_events', ['order_id'])


def downgrade():
    raise RuntimeError('Restore the coordinated backup to roll back order snapshots/history.')
