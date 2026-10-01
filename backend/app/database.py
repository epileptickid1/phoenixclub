import os
import urllib.parse
from dotenv import load_dotenv
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

load_dotenv()

SERVER = os.getenv("SERVER", "(localdb)\\mssqllocaldb")
DATABASE = os.getenv("DATABASE", "phoenixclub")

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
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

# Configure encoding only for ODBC connections
if "odbc" in DATABASE_URL.lower():
    @event.listens_for(engine.sync_engine, "connect")
    def receive_connect(dbapi_connection, connection_record):
        raw_conn = getattr(dbapi_connection, "_connection", dbapi_connection)
        if hasattr(raw_conn, "connection"):
            raw_conn = raw_conn.connection

        if hasattr(raw_conn, "setdecoding"):
            raw_conn.setdecoding(1, encoding='utf-8')   
            raw_conn.setdecoding(-8, encoding='utf-8')  
            raw_conn.setencoding(encoding='utf-8')

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


async def init_db():
    from app.models import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)