"""Preserve additional schema details found in script_for_bd.sql."""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column('customers', 'phone', nullable=True)
    op.alter_column('products', 'stock', server_default='0')
    op.alter_column('products', 'is_used', server_default=sa.false())
    op.alter_column('product_images', 'is_main', server_default=sa.false())
    op.alter_column('orders', 'status', server_default='pending')
    op.alter_column('orders', 'total_amount', server_default='0.00')
    op.execute('UPDATE orders SET updated_at = created_at WHERE updated_at IS NULL')
    op.alter_column('orders', 'updated_at', nullable=False, server_default=sa.func.now())
    op.add_column('repair_requests', sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True))
    op.execute('UPDATE repair_requests SET updated_at = created_at WHERE updated_at IS NULL')
    op.alter_column('repair_requests', 'updated_at', nullable=False, server_default=sa.func.now())
    op.alter_column('repair_requests', 'status', server_default='received')
    op.drop_constraint('products_platform_id_fkey', 'products', type_='foreignkey')
    op.create_foreign_key('products_platform_id_fkey', 'products', 'platforms', ['platform_id'], ['id'], ondelete='SET NULL')
    op.drop_constraint('repair_requests_customer_id_fkey', 'repair_requests', type_='foreignkey')
    op.create_foreign_key('repair_requests_customer_id_fkey', 'repair_requests', 'customers', ['customer_id'], ['id'], ondelete='CASCADE')
    op.create_check_constraint('ck_orders_status', 'orders', "status IN ('pending','paid','shipped','completed','cancelled','новий','підтверджено','відправлено','виконано','скасовано')")
    op.create_check_constraint('ck_repairs_cost', 'repair_requests', 'estimated_cost >= 0')
    op.create_check_constraint('ck_repairs_status', 'repair_requests', "status IN ('received','diagnosing','awaiting_parts','repairing','ready','returned')")


def downgrade():
    raise RuntimeError('Restore a verified backup; automatic downgrade would discard imported repair timestamps.')
