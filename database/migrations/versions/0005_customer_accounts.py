"""Customer accounts, revocable sessions and external identities."""
from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('accounts',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('email', sa.String(320), nullable=False),
        sa.Column('hashed_password', sa.String(1024), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('is_superuser', sa.Boolean(), nullable=False),
        sa.Column('is_verified', sa.Boolean(), nullable=False),
        sa.Column('first_name', sa.String(100), nullable=False, server_default=''),
        sa.Column('last_name', sa.String(100), nullable=False, server_default=''),
        sa.Column('phone', sa.String(20), nullable=False, server_default=''),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index('ix_accounts_email', 'accounts', ['email'], unique=True)
    op.create_table('account_sessions',
        sa.Column('token', sa.String(64), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index('ix_account_sessions_user_id', 'account_sessions', ['user_id'])
    op.create_index('ix_account_sessions_created_at', 'account_sessions', ['created_at'])
    op.create_table('account_identities',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('account_id', sa.Uuid(), sa.ForeignKey('accounts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('provider', sa.String(20), nullable=False),
        sa.Column('subject', sa.String(255), nullable=False),
        sa.UniqueConstraint('provider', 'subject', name='uq_account_identity'))
    op.create_index('ix_account_identities_account_id', 'account_identities', ['account_id'])


def downgrade():
    op.drop_table('account_identities')
    op.drop_table('account_sessions')
    op.drop_table('accounts')
