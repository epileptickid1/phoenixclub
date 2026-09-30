import os
import urllib.parse
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Завантажуємо змінні з .env файлу
load_dotenv()

SERVER = os.getenv("SERVER", "localhost\\SQLEXPRESS")
DATABASE = os.getenv("DATABASE", "phoenixclub")

odbc_str = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={SERVER};"
    f"DATABASE={DATABASE};"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

params = urllib.parse.quote_plus(odbc_str)
DATABASE_URL = f"mssql+aioodbc:///?odbc_connect={params}"

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session