import os
import shutil
import uuid
from decimal import Decimal
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import Category, Platform, Product, ProductImage
from app.schemas import (
    CategoryCreate,
    CategoryResponse,
    PlatformCreate,
    PlatformResponse,
    ProductResponse,
    ProductUpdate,
)

# Завантажуємо змінні середовища
load_dotenv()

app = FastAPI(title="PhoenixClub Shop API")

# ---------------------------------------------------------------------------
# CORS Middleware
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Директорія для статичних файлів та завантажених зображень
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOAD_DIR = os.path.join(STATIC_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Ключ адміна зчитується з .env (із безпечним значенням за замовчуванням)
ADMIN_SECRET_KEY = os.getenv("ADMIN_SECRET_KEY", "phoenix_admin_secret_2026")


def verify_admin(x_admin_token: Optional[str] = Header(None)):
    if x_admin_token != ADMIN_SECRET_KEY:
        raise HTTPException(status_code=403, detail="Доступ дозволено лише адміністратору")
    return True


# ---------------------------------------------------------------------------
# Категорії (Categories)
# ---------------------------------------------------------------------------
@app.get("/api/categories", response_model=List[CategoryResponse])
async def get_categories(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Category))
    return result.scalars().all()


@app.post("/api/categories", response_model=CategoryResponse)
async def create_category(category: CategoryCreate, db: AsyncSession = Depends(get_db)):
    new_category = Category(name=category.name)
    db.add(new_category)
    await db.commit()
    await db.refresh(new_category)
    return new_category


# ---------------------------------------------------------------------------
# Платформи (Platforms)
# ---------------------------------------------------------------------------
@app.get("/api/platforms", response_model=List[PlatformResponse])
async def get_platforms(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Platform))
    return result.scalars().all()


@app.post("/api/platforms", response_model=PlatformResponse)
async def create_platform(platform: PlatformCreate, db: AsyncSession = Depends(get_db)):
    new_platform = Platform(name=platform.name)
    db.add(new_platform)
    await db.commit()
    await db.refresh(new_platform)
    return new_platform


# ---------------------------------------------------------------------------
# Товари: Каталог товарів
# ---------------------------------------------------------------------------
@app.get("/api/products", response_model=List[ProductResponse])
async def get_products(category_id: Optional[int] = None, db: AsyncSession = Depends(get_db)):
    query = select(Product).options(selectinload(Product.images))
    if category_id is not None:
        query = query.where(Product.category_id == category_id)

    result = await db.execute(query)
    products = result.scalars().all()

    response = []
    for p in products:
        main_img = next((img.image_url for img in p.images if img.is_main), None)
        if not main_img and p.images:
            main_img = p.images[0].image_url

        response.append(
            ProductResponse(
                id=p.id,
                name=p.name,
                description=p.description,
                specifications=p.specifications,
                price=p.price,
                discount_price=p.discount_price,
                stock=p.stock,
                is_used=p.is_used,
                category_id=p.category_id,
                platform_id=p.platform_id,
                created_at=p.created_at,
                images=[
                    {"id": img.id, "image_url": img.image_url, "is_main": img.is_main}
                    for img in p.images
                ],
                main_image_url=main_img,
            )
        )
    return response


# ---------------------------------------------------------------------------
# Товари: Отримання одного товару за ID
# ---------------------------------------------------------------------------
@app.get("/api/products/{product_id}", response_model=ProductResponse)
async def get_product_by_id(product_id: int, db: AsyncSession = Depends(get_db)):
    query = (
        select(Product)
        .options(selectinload(Product.images))
        .where(Product.id == product_id)
    )
    result = await db.execute(query)
    p = result.scalar_one_or_none()

    if not p:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    main_img = next((img.image_url for img in p.images if img.is_main), None)
    if not main_img and p.images:
        main_img = p.images[0].image_url

    return ProductResponse(
        id=p.id,
        name=p.name,
        description=p.description,
        specifications=p.specifications,
        price=p.price,
        discount_price=p.discount_price,
        stock=p.stock,
        is_used=p.is_used,
        category_id=p.category_id,
        platform_id=p.platform_id,
        created_at=p.created_at,
        images=[
            {"id": img.id, "image_url": img.image_url, "is_main": img.is_main}
            for img in p.images
        ],
        main_image_url=main_img,
    )


# ---------------------------------------------------------------------------
# Адмін-панель: Додавання товару з мульти-завантаженням фотографій
# ---------------------------------------------------------------------------
@app.post("/api/admin/products")
async def create_product_with_images(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    specifications: Optional[str] = Form(None),
    price: Decimal = Form(...),
    discount_price: Optional[Decimal] = Form(None),
    stock: int = Form(1),
    is_used: bool = Form(False),
    category_id: int = Form(...),
    platform_id: Optional[int] = Form(None),
    main_image_index: int = Form(0),
    images: List[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_admin),
):
    product = Product(
        name=name,
        description=description,
        specifications=specifications,
        price=price,
        discount_price=discount_price,
        stock=stock,
        is_used=is_used,
        category_id=category_id,
        platform_id=platform_id,
    )
    db.add(product)
    await db.flush()

    for idx, img_file in enumerate(images):
        if img_file.filename:
            ext = os.path.splitext(img_file.filename)[1]
            unique_filename = f"{uuid.uuid4()}{ext}"
            file_path = os.path.join(UPLOAD_DIR, unique_filename)

            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(img_file.file, buffer)

            img_record = ProductImage(
                product_id=product.id,
                image_url=f"/static/uploads/{unique_filename}",
                is_main=(idx == main_image_index),
            )
            db.add(img_record)

    await db.commit()
    await db.refresh(product)
    return {"status": "success", "product_id": product.id}


# ---------------------------------------------------------------------------
# Адмін-панель: Редагування товару
# ---------------------------------------------------------------------------
@app.put("/api/admin/products/{product_id}")
async def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_admin),
):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(product, field, value)

    await db.commit()
    await db.refresh(product)
    return {"status": "success", "product_id": product.id}


# ---------------------------------------------------------------------------
# Адмін-панель: Видалення товару
# ---------------------------------------------------------------------------
@app.delete("/api/admin/products/{product_id}")
async def delete_product(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    _: bool = Depends(verify_admin),
):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    await db.delete(product)
    await db.commit()
    return {"status": "success", "message": "Товар видалено"}