"""Manual reference-data repair utility; not run on startup.

Fresh installations seed once via revision 0004. This explicit utility can
restore default names if an operator deliberately requests them.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from sqlalchemy import select
from app.database import engine, AsyncSessionLocal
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
    print("-> Наповнення мігрованої бази даних...")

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
    async def main():
        try:
            await seed()
        finally:
            await engine.dispose()
    asyncio.run(main())
