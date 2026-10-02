"""Run inside the migration container. Uses and retains a fresh isolated database."""
import asyncio
import os
import subprocess
from uuid import uuid4

import asyncpg


async def main():
    settings = dict(host=os.environ['POSTGRES_HOST'], user='phoenixclub', password=os.environ['POSTGRES_PASSWORD'])
    connection = await asyncpg.connect(database='phoenixclub', **settings)
    database = 'migration_check_' + uuid4().hex[:12]
    await connection.execute(f'CREATE DATABASE {database}')
    await connection.close()
    env = {**os.environ, 'POSTGRES_DB': database}
    subprocess.run(['alembic', 'upgrade', '0001'], env=env, check=True)
    connection = await asyncpg.connect(database=database, **settings)
    await connection.execute("""
        INSERT INTO categories (id, name) VALUES (2, 'Консолі'), (4, 'Ігри'), (6, 'Аксесуари');
        INSERT INTO products (id, category_id, name, price, stock, is_used)
        VALUES (100, 2, 'Імпортований товар', 20, 1, false);
        ALTER TABLE product_images ADD COLUMN created_at TIMESTAMPTZ DEFAULT now();
        INSERT INTO product_images (id, product_id, image_url, is_main, created_at)
        VALUES (200, 100, '/static/uploads/legacy.png', true, '2020-01-01T10:00:00Z');
        INSERT INTO customers (id, first_name, last_name, phone) VALUES (50, 'Ім’я', 'Тест', '+380671234567');
        INSERT INTO orders (id, customer_id, status, total_amount) VALUES (80, 50, 'paid', 20);
        INSERT INTO order_items (order_id, product_id, quantity, price_at_purchase) VALUES (80, 100, 1, 20);
        INSERT INTO repair_requests (id, customer_id, device_name, issue_description, status, created_at)
        VALUES (10, 50, 'PS5', 'Legacy repair', 'received', '2021-01-01T00:00:00Z');
    """)
    await connection.close()
    subprocess.run(['alembic', 'upgrade', 'head'], env=env, check=True)
    subprocess.run(['alembic', 'upgrade', 'head'], env=env, check=True)
    connection = await asyncpg.connect(database=database, **settings)
    assert await connection.fetchval('SELECT inventory_reserved FROM orders WHERE id=80') is False
    assert await connection.fetchval('SELECT category_id FROM products WHERE id=100') == 2
    assert (await connection.fetchval('SELECT created_at FROM product_images WHERE id=200')).year == 2020
    assert (await connection.fetchval('SELECT updated_at FROM repair_requests WHERE id=10')).year == 2021
    await connection.execute('UPDATE customers SET phone=NULL WHERE id=50')
    from pathlib import Path
    await connection.execute(Path('/sql/003_reset_sequences.sql').read_text())
    inserted = await connection.fetchval("INSERT INTO categories (name) VALUES ('Нова') RETURNING id")
    assert inserted == 7
    try:
        await connection.execute('UPDATE products SET stock=-1 WHERE id=100')
    except asyncpg.CheckViolationError:
        pass
    else:
        raise AssertionError('Stock constraint missing')
    await connection.close()
    # Exercise the new cancellation code against an imported, unreserved order.
    code = """
import asyncio
from app.database import AsyncSessionLocal, engine
from app.orders import change_status
from app.models import Product
async def main():
    async with AsyncSessionLocal() as db:
        await change_status(db, 80, 'скасовано')
        assert (await db.get(Product, 100)).stock == 1
    await engine.dispose()
asyncio.run(main())
"""
    subprocess.run(['python', '-c', code], env=env, check=True)
    print('PASS: upgrade, rerun, legacy image timestamp/IDs, sequence reset, constraints, legacy cancellation.')
    print(f'Isolated migration database retained for inspection: {database}')
    # Validate the standalone SQL artifact as well as the migration runner.
    standalone = database + '_sql'
    connection = await asyncpg.connect(database='phoenixclub', **settings)
    await connection.execute(f'CREATE DATABASE {standalone}')
    await connection.close()
    connection = await asyncpg.connect(database=standalone, **settings)
    await connection.execute(Path('/sql/current_schema.sql').read_text(encoding='utf-8-sig'))
    assert await connection.fetchval('SELECT version_num FROM alembic_version') == '0003'
    await connection.close()
    subprocess.run(['alembic', 'check'], env={**env, 'POSTGRES_DB': standalone}, check=True)
    print('PASS: standalone current_schema.sql executes and matches the ORM.')
    historical = database + '_export'
    connection = await asyncpg.connect(database='phoenixclub', **settings)
    await connection.execute(f'CREATE DATABASE {historical}')
    await connection.close()
    connection = await asyncpg.connect(database=historical, **settings)
    await connection.execute(Path('/sql/mssql_export_schema.sql').read_text())
    await connection.execute("INSERT INTO customers(first_name,last_name) VALUES ('First','Null')")
    try:
        await connection.execute("INSERT INTO customers(first_name,last_name) VALUES ('Second','Null')")
    except asyncpg.UniqueViolationError:
        pass
    else:
        raise AssertionError('Historical SQL Server NULL uniqueness was not preserved')
    await connection.close()
    print('PASS: full MSSQL export translation executes and preserves unique NULL semantics.')


asyncio.run(main())
