"""Seed reference data once, so category edits survive container restarts."""
from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    # Only initialize empty dictionaries. Preserve administrator choices in an
    # existing database, including renames, while fresh installations get defaults.
    op.execute("""INSERT INTO categories(name)
        SELECT name FROM (VALUES ('Консолі'), ('Ігри'), ('Аксесуари')) AS defaults(name)
        WHERE NOT EXISTS (SELECT 1 FROM categories)""")
    op.execute("""INSERT INTO platforms(name)
        SELECT name FROM (VALUES ('PlayStation 5'), ('Xbox Series X'), ('Nintendo Switch'),
        ('PlayStation 4'), ('Xbox One'), ('Retro')) AS defaults(name)
        WHERE NOT EXISTS (SELECT 1 FROM platforms)""")


def downgrade():
    # Never remove reference rows: they may now be referenced by products/orders.
    pass
