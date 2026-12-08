-- Generated from Alembic. For an empty PostgreSQL database only.
BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE platforms (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE customers (
    id SERIAL PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    email VARCHAR(255)
);

CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    platform_id INTEGER REFERENCES platforms(id),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    specifications TEXT,
    price NUMERIC(10, 2) NOT NULL,
    discount_price NUMERIC(10, 2),
    stock INTEGER NOT NULL,
    is_used BOOLEAN NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);

CREATE TABLE product_images (
    id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    image_url VARCHAR(500) NOT NULL,
    is_main BOOLEAN NOT NULL
);

CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    status VARCHAR(50) NOT NULL,
    total_amount NUMERIC(10, 2) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
    updated_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE order_items (
    id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    price_at_purchase NUMERIC(10, 2) NOT NULL
);

CREATE TABLE repair_requests (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    device_name VARCHAR(255) NOT NULL,
    issue_description TEXT NOT NULL,
    status VARCHAR(50) NOT NULL,
    estimated_cost NUMERIC(10, 2),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);

CREATE TABLE repair_notes (
    id SERIAL PRIMARY KEY,
    repair_id INTEGER NOT NULL REFERENCES repair_requests(id) ON DELETE CASCADE,
    note TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now()
);

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

-- Running upgrade 0001 -> 0002

ALTER TABLE orders ADD COLUMN checkout_key VARCHAR(36);

ALTER TABLE orders ADD COLUMN request_hash VARCHAR(64);

ALTER TABLE orders ADD COLUMN inventory_reserved BOOLEAN DEFAULT false NOT NULL;

ALTER TABLE orders ADD CONSTRAINT uq_orders_checkout_key UNIQUE (checkout_key);

ALTER TABLE product_images ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT now();

ALTER TABLE products ADD CONSTRAINT ck_products_prices CHECK (price >= 0 AND (discount_price IS NULL OR (discount_price >= 0 AND discount_price <= price)));

ALTER TABLE products ADD CONSTRAINT ck_products_stock CHECK (stock >= 0);

ALTER TABLE orders ADD CONSTRAINT ck_orders_total CHECK (total_amount >= 0);

ALTER TABLE order_items ADD CONSTRAINT ck_order_items_values CHECK (quantity > 0 AND price_at_purchase >= 0);

CREATE INDEX ix_products_category_created ON products (category_id, created_at, id);

CREATE INDEX ix_product_images_product_id ON product_images (product_id);

CREATE INDEX ix_orders_created ON orders (created_at, id);

CREATE INDEX ix_order_items_product_id ON order_items (product_id);

CREATE INDEX ix_order_items_order_id ON order_items (order_id);

UPDATE alembic_version SET version_num='0002' WHERE alembic_version.version_num = '0001';

-- Running upgrade 0002 -> 0003

ALTER TABLE customers ALTER COLUMN phone DROP NOT NULL;

ALTER TABLE products ALTER COLUMN stock SET DEFAULT '0';

ALTER TABLE products ALTER COLUMN is_used SET DEFAULT false;

ALTER TABLE product_images ALTER COLUMN is_main SET DEFAULT false;

ALTER TABLE orders ALTER COLUMN status SET DEFAULT 'pending';

ALTER TABLE orders ALTER COLUMN total_amount SET DEFAULT '0.00';

UPDATE orders SET updated_at = created_at WHERE updated_at IS NULL;

ALTER TABLE orders ALTER COLUMN updated_at SET NOT NULL;

ALTER TABLE orders ALTER COLUMN updated_at SET DEFAULT now();

ALTER TABLE repair_requests ADD COLUMN updated_at TIMESTAMP WITH TIME ZONE;

UPDATE repair_requests SET updated_at = created_at WHERE updated_at IS NULL;

ALTER TABLE repair_requests ALTER COLUMN updated_at SET NOT NULL;

ALTER TABLE repair_requests ALTER COLUMN updated_at SET DEFAULT now();

ALTER TABLE repair_requests ALTER COLUMN status SET DEFAULT 'received';

ALTER TABLE products DROP CONSTRAINT products_platform_id_fkey;

ALTER TABLE products ADD CONSTRAINT products_platform_id_fkey FOREIGN KEY(platform_id) REFERENCES platforms (id) ON DELETE SET NULL;

ALTER TABLE repair_requests DROP CONSTRAINT repair_requests_customer_id_fkey;

ALTER TABLE repair_requests ADD CONSTRAINT repair_requests_customer_id_fkey FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE CASCADE;

ALTER TABLE orders ADD CONSTRAINT ck_orders_status CHECK (status IN ('pending','paid','shipped','completed','cancelled','новий','підтверджено','відправлено','виконано','скасовано'));

ALTER TABLE repair_requests ADD CONSTRAINT ck_repairs_cost CHECK (estimated_cost >= 0);

ALTER TABLE repair_requests ADD CONSTRAINT ck_repairs_status CHECK (status IN ('received','diagnosing','awaiting_parts','repairing','ready','returned'));

UPDATE alembic_version SET version_num='0003' WHERE alembic_version.version_num = '0002';

-- Running upgrade 0003 -> 0004

INSERT INTO categories(name)
        SELECT name FROM (VALUES ('Консолі'), ('Ігри'), ('Аксесуари')) AS defaults(name)
        WHERE NOT EXISTS (SELECT 1 FROM categories);

INSERT INTO platforms(name)
        SELECT name FROM (VALUES ('PlayStation 5'), ('Xbox Series X'), ('Nintendo Switch'),
        ('PlayStation 4'), ('Xbox One'), ('Retro')) AS defaults(name)
        WHERE NOT EXISTS (SELECT 1 FROM platforms);

UPDATE alembic_version SET version_num='0004' WHERE alembic_version.version_num = '0003';

-- Running upgrade 0004 -> 0005

CREATE TABLE accounts (
    id UUID NOT NULL,
    email VARCHAR(320) NOT NULL,
    hashed_password VARCHAR(1024) NOT NULL,
    is_active BOOLEAN NOT NULL,
    is_superuser BOOLEAN NOT NULL,
    is_verified BOOLEAN NOT NULL,
    first_name VARCHAR(100) DEFAULT '' NOT NULL,
    last_name VARCHAR(100) DEFAULT '' NOT NULL,
    phone VARCHAR(20) DEFAULT '' NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_accounts_email ON accounts (email);

CREATE TABLE account_sessions (
    token VARCHAR(64) NOT NULL,
    user_id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (token),
    FOREIGN KEY(user_id) REFERENCES accounts (id) ON DELETE CASCADE
);

CREATE INDEX ix_account_sessions_user_id ON account_sessions (user_id);

CREATE INDEX ix_account_sessions_created_at ON account_sessions (created_at);

CREATE TABLE account_identities (
    id SERIAL NOT NULL,
    account_id UUID NOT NULL,
    provider VARCHAR(20) NOT NULL,
    subject VARCHAR(255) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT uq_account_identity UNIQUE (provider, subject),
    FOREIGN KEY(account_id) REFERENCES accounts (id) ON DELETE CASCADE
);

CREATE INDEX ix_account_identities_account_id ON account_identities (account_id);

UPDATE alembic_version SET version_num='0005' WHERE alembic_version.version_num = '0004';

-- Running upgrade 0005 -> 0006

CREATE TABLE store_messages (
    id SERIAL NOT NULL,
    account_id UUID NOT NULL,
    sender VARCHAR(20) NOT NULL,
    body TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT ck_store_messages_sender CHECK (sender IN ('customer','store')),
    FOREIGN KEY(account_id) REFERENCES accounts (id) ON DELETE CASCADE
);

CREATE INDEX ix_store_messages_account_id ON store_messages (account_id);

ALTER TABLE repair_requests ADD COLUMN account_id UUID;

ALTER TABLE repair_requests ADD FOREIGN KEY(account_id) REFERENCES accounts (id);

CREATE INDEX ix_repair_requests_account_id ON repair_requests (account_id);

ALTER TABLE repair_requests ADD COLUMN call_me BOOLEAN DEFAULT 'false' NOT NULL;

ALTER TABLE repair_requests ADD COLUMN quote_approved BOOLEAN DEFAULT 'false' NOT NULL;

ALTER TABLE repair_requests ADD COLUMN revision INTEGER DEFAULT '0' NOT NULL;

ALTER TABLE repair_requests DROP CONSTRAINT ck_repairs_status;

ALTER TABLE repair_requests ADD CONSTRAINT ck_repairs_status CHECK (status IN ('received','diagnosing','awaiting_parts','repairing','ready','returned','under_review','accepted','rejected','in_transit_to_center','under_repair','in_transit_to_customer','delivered','cancelled'));

CREATE TABLE repair_events (
    id SERIAL NOT NULL,
    repair_id INTEGER NOT NULL,
    actor VARCHAR(150) NOT NULL,
    status VARCHAR(50) NOT NULL,
    note TEXT NOT NULL,
    quoted_cost NUMERIC(10, 2),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(repair_id) REFERENCES repair_requests (id) ON DELETE CASCADE
);

CREATE INDEX ix_repair_events_repair_id ON repair_events (repair_id);

UPDATE alembic_version SET version_num='0006' WHERE alembic_version.version_num = '0005';

-- Running upgrade 0006 -> 0007

ALTER TABLE orders ADD COLUMN account_id UUID;

ALTER TABLE orders ADD FOREIGN KEY(account_id) REFERENCES accounts (id);

CREATE INDEX ix_orders_account_id ON orders (account_id);

ALTER TABLE orders ADD COLUMN delivery_snapshot JSONB;

ALTER TABLE orders ADD COLUMN delivery_amount NUMERIC(10, 2) DEFAULT '0' NOT NULL;

ALTER TABLE orders ADD COLUMN payment_method VARCHAR(100);

ALTER TABLE orders ADD COLUMN payment_status VARCHAR(30) DEFAULT 'unknown' NOT NULL;

ALTER TABLE order_items ADD COLUMN product_name VARCHAR(255);

CREATE TABLE order_events (
    id SERIAL NOT NULL,
    order_id INTEGER NOT NULL,
    actor VARCHAR(150) NOT NULL,
    status VARCHAR(50) NOT NULL,
    note TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE
);

CREATE INDEX ix_order_events_order_id ON order_events (order_id);

UPDATE alembic_version SET version_num='0007' WHERE alembic_version.version_num = '0006';

-- Running upgrade 0007 -> 0008

CREATE TABLE account_admin_events (
    id SERIAL NOT NULL,
    account_id UUID NOT NULL,
    actor VARCHAR(150) NOT NULL,
    active BOOLEAN NOT NULL,
    reason TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(account_id) REFERENCES accounts (id)
);

CREATE INDEX ix_account_admin_events_account_id ON account_admin_events (account_id);

UPDATE alembic_version SET version_num='0008' WHERE alembic_version.version_num = '0007';

-- Running upgrade 0008 -> 0009

CREATE TABLE staff_sessions (
    token_digest VARCHAR(64) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (token_digest)
);

CREATE INDEX ix_staff_sessions_expires_at ON staff_sessions (expires_at);

UPDATE alembic_version SET version_num='0009' WHERE alembic_version.version_num = '0008';

-- Running upgrade 0009 -> 0010

CREATE TABLE staff_audit_events (
    id BIGSERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    actor VARCHAR(100) NOT NULL,
    action VARCHAR(24) NOT NULL,
    resource_type VARCHAR(24) NOT NULL,
    resource_id VARCHAR(64) NOT NULL,
    resource_label VARCHAR(255),
    account_id UUID,
    changes JSONB,
    PRIMARY KEY (id)
);

CREATE INDEX ix_staff_audit_events_resource ON staff_audit_events (resource_type, id);

UPDATE alembic_version SET version_num='0010' WHERE alembic_version.version_num = '0009';

COMMIT;
