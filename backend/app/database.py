import os

from sqlalchemy import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app import config  # Load root/backend dotenv files independently of the working directory.


def database_url():
    explicit = os.getenv("DATABASE_URL")
    if explicit:
        if not explicit.startswith("postgresql+asyncpg://"):
            raise RuntimeError("DATABASE_URL must use postgresql+asyncpg://")
        return explicit
    password = os.getenv("POSTGRES_PASSWORD")
    if not password:
        raise RuntimeError("Run python backend/setup_env.py to configure PostgreSQL and authentication.")
    return URL.create(
        "postgresql+asyncpg", username=os.getenv("POSTGRES_USER", "phoenixclub"),
        password=password, host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5432")), database=os.getenv("POSTGRES_DB", "phoenixclub"),
    )


engine = create_async_engine(database_url(), pool_pre_ping=True, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
