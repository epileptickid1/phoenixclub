"""Keep one journal of staff actions across the shop."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'staff_audit_events',
        sa.Column('id', sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('actor', sa.String(100), nullable=False),
        sa.Column('action', sa.String(24), nullable=False),
        sa.Column('resource_type', sa.String(24), nullable=False),
        sa.Column('resource_id', sa.String(64), nullable=False),
        sa.Column('resource_label', sa.String(255)),
        sa.Column('account_id', sa.Uuid()),
        sa.Column('changes', JSONB(none_as_null=True)),
    )
    op.create_index('ix_staff_audit_events_resource', 'staff_audit_events', ['resource_type', 'id'])


def downgrade():
    op.drop_table('staff_audit_events')
