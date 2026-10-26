"""Check clean PostgreSQL setup and the current SQL snapshot in isolated databases."""
import asyncio
import os
from pathlib import Path
import subprocess
from uuid import uuid4

import asyncpg


async def main():
    settings = dict(host=os.environ['POSTGRES_HOST'],
                    user=os.getenv('POSTGRES_USER', 'phoenixclub'),
                    password=os.environ['POSTGRES_PASSWORD'])
    connection = await asyncpg.connect(database=os.getenv('POSTGRES_DB', 'phoenixclub'), **settings)
    # Names are generated here, never taken from user input.
    databases = ['schema_check_' + uuid4().hex[:12] for _ in range(2)]
    try:
        for database in databases:
            await connection.execute(f'CREATE DATABASE {database}')
        env = {**os.environ, 'POSTGRES_DB': databases[0]}
        subprocess.run(['alembic', 'upgrade', 'head'], env=env, check=True)
        # Re-running on an already initialized database must also work.
        subprocess.run(['alembic', 'upgrade', 'head'], env=env, check=True)
        subprocess.run(['alembic', 'check'], env=env, check=True)
        sql_connection = await asyncpg.connect(database=databases[1], **settings)
        try:
            await sql_connection.execute(Path('/sql/current_schema.sql').read_text(encoding='utf-8-sig'))
        finally:
            await sql_connection.close()
        subprocess.run(['alembic', 'check'], env={**env, 'POSTGRES_DB': databases[1]}, check=True)
        print('PASS: clean migrations, repeat upgrade, and current_schema.sql match the application models.')
    finally:
        for database in databases:
            await connection.execute(f'DROP DATABASE IF EXISTS {database}')
        await connection.close()


asyncio.run(main())
