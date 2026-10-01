"""Database initialization and seeding script for PhoenixClub."""
import asyncio
from sqlalchemy import select
from app.database import engine, init_db, AsyncSessionLocal
from app.models import Category, Platform


DEFAULT_CATEGORIES = [
    "Консолі",
    "Ігри",
    "Аксесуари",
]

DEFAULT_PLATFORMS = [
    "PlayStation 5",
    "Xbox Series X",
    "Nintendo Switch",
    "PlayStation 4",
    "Xbox One",
    "Retro",
]


async def seed():
    print("-> Створення таблиць бази даних...")
    await init_db()
    print(" Таблиці перевірено/створено успішно.")

    async with AsyncSessionLocal() as session:
        # Seed Categories
        print("-> Перевірка початкових категорій...")
        for cat_name in DEFAULT_CATEGORIES:
            res = await session.execute(select(Category).where(Category.name == cat_name))
            if not res.scalar_one_or_none():
                session.add(Category(name=cat_name))
                print(f"   + Додано категорію: {cat_name}")

        # Seed Platforms
        print("-> Перевірка ігрових платформ...")
        for plat_name in DEFAULT_PLATFORMS:
            res = await session.execute(select(Platform).where(Platform.name == plat_name))
            if not res.scalar_one_or_none():
                session.add(Platform(name=plat_name))
                print(f"   + Додано платформу: {plat_name}")

        await session.commit()
        print(" Початкові дані успішно завантажено!")


if __name__ == "__main__":
    asyncio.run(seed())
