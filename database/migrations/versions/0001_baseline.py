"""Baseline: the nine-table schema from the original application models."""
from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute('CREATE TABLE categories (\n    id SERIAL PRIMARY KEY,\n    name VARCHAR(100) NOT NULL UNIQUE\n)')
    op.execute('CREATE TABLE platforms (\n    id SERIAL PRIMARY KEY,\n    name VARCHAR(100) NOT NULL UNIQUE\n)')
    op.execute('CREATE TABLE customers (\n    id SERIAL PRIMARY KEY,\n    first_name VARCHAR(100) NOT NULL,\n    last_name VARCHAR(100) NOT NULL,\n    phone VARCHAR(20) NOT NULL,\n    email VARCHAR(255)\n)')
    op.execute('CREATE TABLE products (\n    id SERIAL PRIMARY KEY,\n    category_id INTEGER NOT NULL REFERENCES categories(id),\n    platform_id INTEGER REFERENCES platforms(id),\n    name VARCHAR(255) NOT NULL,\n    description TEXT,\n    specifications TEXT,\n    price NUMERIC(10, 2) NOT NULL,\n    discount_price NUMERIC(10, 2),\n    stock INTEGER NOT NULL,\n    is_used BOOLEAN NOT NULL,\n    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()\n)')
    op.execute('CREATE TABLE product_images (\n    id SERIAL PRIMARY KEY,\n    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,\n    image_url VARCHAR(500) NOT NULL,\n    is_main BOOLEAN NOT NULL\n)')
    op.execute('CREATE TABLE orders (\n    id SERIAL PRIMARY KEY,\n    customer_id INTEGER NOT NULL REFERENCES customers(id),\n    status VARCHAR(50) NOT NULL,\n    total_amount NUMERIC(10, 2) NOT NULL,\n    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),\n    updated_at TIMESTAMP WITH TIME ZONE\n)')
    op.execute('CREATE TABLE order_items (\n    id SERIAL PRIMARY KEY,\n    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,\n    product_id INTEGER NOT NULL REFERENCES products(id),\n    quantity INTEGER NOT NULL,\n    price_at_purchase NUMERIC(10, 2) NOT NULL\n)')
    op.execute('CREATE TABLE repair_requests (\n    id SERIAL PRIMARY KEY,\n    customer_id INTEGER NOT NULL REFERENCES customers(id),\n    device_name VARCHAR(255) NOT NULL,\n    issue_description TEXT NOT NULL,\n    status VARCHAR(50) NOT NULL,\n    estimated_cost NUMERIC(10, 2),\n    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()\n)')
    op.execute('CREATE TABLE repair_notes (\n    id SERIAL PRIMARY KEY,\n    repair_id INTEGER NOT NULL REFERENCES repair_requests(id) ON DELETE CASCADE,\n    note TEXT NOT NULL,\n    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()\n)')


def downgrade():
    raise RuntimeError('Baseline downgrade would destroy the shop data. Restore a backup instead.')
