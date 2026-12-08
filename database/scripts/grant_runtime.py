"""Grant runtime DML privileges after migrations, without schema ownership."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from sqlalchemy import text
from app.database import engine


async def main():
    async with engine.begin() as connection:
        await connection.execute(text('GRANT USAGE ON SCHEMA public TO phoenixclub_app'))
        await connection.execute(text('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO phoenixclub_app'))
        await connection.execute(text('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO phoenixclub_app'))
        await connection.execute(text('REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM phoenixclub_app'))
        await connection.execute(text('REVOKE UPDATE, DELETE ON staff_audit_events FROM phoenixclub_app'))
    await engine.dispose()


if __name__ == '__main__':
    asyncio.run(main())
