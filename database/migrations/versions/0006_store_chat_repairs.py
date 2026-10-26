"""Owned store conversations and repair approvals/history; preserve legacy rows."""
from alembic import op
import sqlalchemy as sa

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None
LEGACY = "'received','diagnosing','awaiting_parts','repairing','ready','returned'"
NEW = "'under_review','accepted','rejected','in_transit_to_center','under_repair','in_transit_to_customer','delivered','cancelled'"


def upgrade():
    op.create_table('store_messages',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('account_id', sa.Uuid(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('sender', sa.String(20), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("sender IN ('customer','store')", name='ck_store_messages_sender'))
    op.create_index('ix_store_messages_account_id', 'store_messages', ['account_id'])
    op.add_column('repair_requests', sa.Column('account_id', sa.Uuid(), sa.ForeignKey('accounts.id')))
    op.create_index('ix_repair_requests_account_id', 'repair_requests', ['account_id'])
    op.add_column('repair_requests', sa.Column('call_me', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('repair_requests', sa.Column('quote_approved', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('repair_requests', sa.Column('revision', sa.Integer(), server_default='0', nullable=False))
    op.drop_constraint('ck_repairs_status', 'repair_requests', type_='check')
    op.create_check_constraint('ck_repairs_status', 'repair_requests', f'status IN ({LEGACY},{NEW})')
    op.create_table('repair_events',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('repair_id', sa.Integer(), sa.ForeignKey('repair_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('actor', sa.String(150), nullable=False),
        sa.Column('status', sa.String(50), nullable=False),
        sa.Column('note', sa.Text(), nullable=False),
        sa.Column('quoted_cost', sa.Numeric(10, 2)),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index('ix_repair_events_repair_id', 'repair_events', ['repair_id'])


def downgrade():
    # Prevent silently destroying repair histories through an accidental downgrade.
    raise RuntimeError('Restore the coordinated backup to roll back chat/repair data.')
