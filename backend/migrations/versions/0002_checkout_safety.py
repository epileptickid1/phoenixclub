"""Inventory reservations, checkout retries, image timestamps and data constraints."""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('orders', sa.Column('checkout_key', sa.String(36), nullable=True))
    op.add_column('orders', sa.Column('request_hash', sa.String(64), nullable=True))
    op.add_column('orders', sa.Column('inventory_reserved', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_unique_constraint('uq_orders_checkout_key', 'orders', ['checkout_key'])
    # Legacy sqlcode.txt already has this nullable field; preserve imported values.
    op.execute('ALTER TABLE product_images ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT now()')
    op.create_check_constraint('ck_products_prices', 'products', 'price >= 0 AND (discount_price IS NULL OR (discount_price >= 0 AND discount_price <= price))')
    op.create_check_constraint('ck_products_stock', 'products', 'stock >= 0')
    op.create_check_constraint('ck_orders_total', 'orders', 'total_amount >= 0')
    op.create_check_constraint('ck_order_items_values', 'order_items', 'quantity > 0 AND price_at_purchase >= 0')
    for table, name, columns in (
        ('products', 'ix_products_category_created', ['category_id', 'created_at', 'id']),
        ('product_images', 'ix_product_images_product_id', ['product_id']),
        ('orders', 'ix_orders_created', ['created_at', 'id']),
        ('order_items', 'ix_order_items_product_id', ['product_id']),
        ('order_items', 'ix_order_items_order_id', ['order_id']),
    ):
        op.create_index(name, table, columns)


def downgrade():
    raise RuntimeError('Restore a verified backup; automatic downgrade would discard checkout safety data.')
