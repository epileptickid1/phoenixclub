"""Track expiring, revocable staff sessions independently of customer accounts."""
import sqlalchemy as sa
from alembic import op

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('staff_sessions',
        sa.Column('token_digest', sa.String(64), primary_key=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_staff_sessions_expires_at', 'staff_sessions', ['expires_at'])


def downgrade():
    op.drop_table('staff_sessions')
