import os
import shutil
import uuid
from decimal import Decimal
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import func as sa_func
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth import (
    LoginRequest,
    Token,
    authenticate_admin,
    create_access_token,
    get_current_admin,
)
from app.database import get_db
from app.models import Category, Customer, Order, OrderItem, Platform, Product, ProductImage
from app.schemas import (
    AdminOrderResponse,
    CategoryCreate,
    CategoryResponse,
    CheckoutRequest,
    OrderStatusUpdate,
    PlatformCreate,
    PlatformResponse,
    ProductResponse,
    ProductUpdate,
)

# Завантажуємо змінні середовища
load_dotenv()

app = FastAPI(title="PhoenixClub Shop API")

# ---------------------------------------------------------------------------
# Rate Limiting
# ---------------------------------------------------------------------------
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ---------------------------------------------------------------------------
# CORS Middleware — configured via environment variable
# ---------------------------------------------------------------------------
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in ALLOWED_ORIGINS],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# ---------------------------------------------------------------------------
# Global Exception Handler
# ---------------------------------------------------------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Внутрішня помилка сервера"},
    )


# ---------------------------------------------------------------------------
# Директорія для статичних файлів та завантажених зображень
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOAD_DIR = os.path.join(STATIC_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ---------------------------------------------------------------------------
# File upload config
# ---------------------------------------------------------------------------
MAX_UPLOAD_SIZE = int(os.getenv("MAX_UPLOAD_SIZE_MB", "5")) * 1024 * 1024  # bytes
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
}


def validate_upload(file: UploadFile) -> None:
    """Validate uploaded file type and size."""
    if file.filename:
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Недопустимий формат файлу: {ext}. "
                       f"Дозволено: {', '.join(ALLOWED_EXTENSIONS)}",
            )
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Недопустимий тип файлу: {file.content_type}",
        )


async def validate_upload_size(file: UploadFile) -> None:
    """Check file size without reading entire file into memory."""
    size = 0
    chunk_size = 1024 * 1024  # 1 MB
    while chunk := await file.read(chunk_size):
        size += len(chunk)
        if size > MAX_UPLOAD_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"Файл занадто великий. Максимальний розмір: {MAX_UPLOAD_SIZE // (1024 * 1024)} МБ",
            )
    await file.seek(0)


# ---------------------------------------------------------------------------
# Helper: Build ProductResponse from ORM object
# ---------------------------------------------------------------------------
def build_product_response(p: Product) -> ProductResponse:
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
# Authentication
# ---------------------------------------------------------------------------
@app.post("/api/auth/login", response_model=Token)
@limiter.limit("5/minute")
async def login(request: Request, body: LoginRequest):
    if not authenticate_admin(body.username, body.password):
        raise HTTPException(
            status_code=401,
            detail="Невірне ім'я користувача або пароль",
        )
    access_token = create_access_token(data={"sub": body.username})
    return Token(access_token=access_token)


# ---------------------------------------------------------------------------
# Категорії (Categories)
# ---------------------------------------------------------------------------
@app.get("/api/categories", response_model=List[CategoryResponse])
async def get_categories(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Category))
    return result.scalars().all()


@app.post("/api/categories", response_model=CategoryResponse)
async def create_category(
    category: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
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
async def create_platform(
    platform: PlatformCreate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    new_platform = Platform(name=platform.name)
    db.add(new_platform)
    await db.commit()
    await db.refresh(new_platform)
    return new_platform


# ---------------------------------------------------------------------------
# Товари: Каталог товарів (з пагінацією)
# ---------------------------------------------------------------------------
@app.get("/api/products", response_model=List[ProductResponse])
async def get_products(
    category_id: Optional[int] = None,
    q: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    offset = (page - 1) * page_size

    query = select(Product).options(selectinload(Product.images))
    if category_id is not None:
        query = query.where(Product.category_id == category_id)

    if q and q.strip():
        search_pattern = f"%{q.strip()}%"
        query = query.where(
            or_(
                Product.name.ilike(search_pattern),
                Product.description.ilike(search_pattern),
            )
        )

    query = query.order_by(Product.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    products = result.scalars().all()

    return [build_product_response(p) for p in products]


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

    return build_product_response(p)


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
    _: str = Depends(get_current_admin),
):
    # Validate all uploads first
    for img_file in images:
        if img_file.filename:
            validate_upload(img_file)
            await validate_upload_size(img_file)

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
            ext = os.path.splitext(img_file.filename)[1].lower()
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
    _: str = Depends(get_current_admin),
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
    _: str = Depends(get_current_admin),
):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    await db.delete(product)
    await db.commit()
    return {"status": "success", "message": "Товар видалено"}


# ---------------------------------------------------------------------------
# Замовлення: Оформлення замовлення (Публічний ендпоінт)
# ---------------------------------------------------------------------------
@app.post("/api/orders")
async def create_order(payload: CheckoutRequest, db: AsyncSession = Depends(get_db)):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Кошик порожній")

    # Перевірка або створення клієнта за номером телефону
    res = await db.execute(select(Customer).where(Customer.phone == payload.phone.strip()))
    customer = res.scalar_one_or_none()
    if not customer:
        customer = Customer(
            first_name=payload.first_name.strip(),
            last_name=payload.last_name.strip(),
            phone=payload.phone.strip(),
            email=payload.email.strip() if payload.email else None,
        )
        db.add(customer)
        await db.flush()

    total_amount = Decimal("0.00")
    order_items_to_create = []

    for item in payload.items:
        res = await db.execute(select(Product).where(Product.id == item.product_id))
        product = res.scalar_one_or_none()
        if not product:
            raise HTTPException(
                status_code=400, detail=f"Товар з ID {item.product_id} не знайдено в каталозі"
            )

        item_price = product.discount_price if product.discount_price else product.price
        total_amount += item_price * item.quantity
        order_items_to_create.append(
            OrderItem(
                product_id=product.id,
                quantity=item.quantity,
                price_at_purchase=item_price,
            )
        )

    order = Order(
        customer_id=customer.id,
        status="новий",
        total_amount=total_amount,
        items=order_items_to_create,
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)

    return {
        "status": "success",
        "order_id": order.id,
        "total_amount": float(total_amount),
        "message": "Замовлення успішно створено",
    }


# ---------------------------------------------------------------------------
# Адмін-панель: Список усіх замовлень
# ---------------------------------------------------------------------------
@app.get("/api/admin/orders", response_model=List[AdminOrderResponse])
async def get_admin_orders(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    query = (
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items).selectinload(OrderItem.product),
        )
        .order_by(Order.created_at.desc())
    )
    res = await db.execute(query)
    orders = res.scalars().all()

    response = []
    for o in orders:
        c_name = (
            f"{o.customer.first_name} {o.customer.last_name}"
            if o.customer
            else "Невідомий клієнт"
        )
        c_phone = o.customer.phone if o.customer else ""
        c_email = o.customer.email if o.customer else None
        items_data = [
            {
                "product_id": it.product_id,
                "product_name": it.product.name if it.product else "Видалений товар",
                "quantity": it.quantity,
                "price": float(it.price_at_purchase),
            }
            for it in o.items
        ]
        response.append(
            AdminOrderResponse(
                id=o.id,
                customer_id=o.customer_id,
                customer_name=c_name,
                customer_phone=c_phone,
                customer_email=c_email,
                status=o.status,
                total_amount=o.total_amount,
                created_at=o.created_at,
                updated_at=o.updated_at,
                items=items_data,
            )
        )
    return response


# ---------------------------------------------------------------------------
# Адмін-панель: Оновлення статусу замовлення
# ---------------------------------------------------------------------------
@app.put("/api/admin/orders/{order_id}/status")
async def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    res = await db.execute(select(Order).where(Order.id == order_id))
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Замовлення не знайдено")
    order.status = payload.status
    await db.commit()
    return {"status": "success", "order_id": order.id, "new_status": order.status}