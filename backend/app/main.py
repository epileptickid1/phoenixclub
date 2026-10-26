import os
import logging
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from uuid import UUID
import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import func as sa_func
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from app.config import PROJECT_DIR

from app.auth import (
    LoginRequest,
    Token,
    authenticate_admin,
    create_access_token,
    get_current_admin,
    validate_auth_config,
)
from app.database import get_db, engine
from app.orders import checkout, change_status, display_status
from app.uploads import validate_image
from app.models import Category, Order, OrderItem, Platform, Product, ProductImage
from app.schemas import (
    AdminOrderResponse,
    CategoryCreate,
    CategoryResponse,
    CheckoutRequest,
    OrderStatusUpdate,
    PlatformCreate,
    PlatformResponse,
    ProductResponse,
    ProductCreate,
    ProductUpdate,
)

logger = logging.getLogger(__name__)
SCHEMA_REVISION = ScriptDirectory.from_config(AlembicConfig(str(PROJECT_DIR / 'database' / 'alembic.ini'))).get_current_head()


@asynccontextmanager
async def lifespan(app):
    await run_in_threadpool(validate_auth_config)
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(title="PhoenixClub Shop API", lifespan=lifespan)

from app.rate_limits import limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

from app.accounts import router as account_router, oauth_router, PUBLIC_URL, SECURE, CurrentAccount, require_csrf
from starlette.middleware.sessions import SessionMiddleware
app.add_middleware(SessionMiddleware, secret_key=os.environ['JWT_SECRET_KEY'],
                   session_cookie='phoenix_oauth', max_age=600,
                   same_site='none' if SECURE else 'lax', https_only=SECURE)
app.include_router(account_router)
app.include_router(oauth_router)
from app.support import router as support_router
app.include_router(support_router)
from app.customer_orders import router as customer_orders_router
app.include_router(customer_orders_router)

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in ALLOWED_ORIGINS if origin.strip() and origin.strip() != "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-CSRF-Token"],
    expose_headers=["X-Total-Count"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled error on %s", request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Внутрішня помилка сервера"},
    )


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOAD_DIR = os.path.join(STATIC_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Python 3.12 slim images may lack the OS MIME entry for WebP. Explicitly register
# it so browsers display verified uploads instead of receiving octet-stream.
mimetypes.add_type('image/webp', '.webp')
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


MAX_UPLOAD_SIZE = int(os.getenv("MAX_UPLOAD_SIZE_MB", "5")) * 1024 * 1024


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    logger.warning("Database constraint rejected request to %s", request.url.path)
    return JSONResponse(status_code=409, content={"detail": "Дані конфліктують з наявними записами або порушують обмеження"})


@app.get("/api/health")
async def health(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT id FROM orders LIMIT 0"))
        version = await db.scalar(text("SELECT version_num FROM alembic_version"))
        if version != SCHEMA_REVISION:
            raise RuntimeError('Pending migrations')
    except Exception:
        raise HTTPException(503, 'Database is not ready')
    return {"status": "ok"}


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


@app.post("/api/auth/login", response_model=Token)
@limiter.limit("5/minute")
async def login(request: Request, body: LoginRequest):
    if not await run_in_threadpool(authenticate_admin, body.username, body.password):
        raise HTTPException(
            status_code=401,
            detail="Невірне ім'я користувача або пароль",
        )
    access_token = create_access_token(data={"sub": body.username})
    return Token(access_token=access_token)


@app.get("/api/categories", response_model=List[CategoryResponse])
async def get_categories(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Category).order_by(Category.id))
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


@app.get('/api/admin/session')
async def admin_session(admin: Annotated[str, Depends(get_current_admin)]):
    return {'username': admin, 'is_admin': True}


@app.put('/api/categories/{category_id}', response_model=CategoryResponse)
async def update_category(category_id: int, payload: CategoryCreate,
                          db: Annotated[AsyncSession, Depends(get_db)],
                          _: Annotated[str, Depends(get_current_admin)]):
    category = await db.scalar(select(Category).where(Category.id == category_id).with_for_update())
    if category is None:
        raise HTTPException(404, 'Категорію не знайдено')
    category.name = payload.name
    await db.commit()
    await db.refresh(category)
    return category


@app.delete('/api/categories/{category_id}', status_code=204)
async def delete_category(category_id: int, db: Annotated[AsyncSession, Depends(get_db)],
                          _: Annotated[str, Depends(get_current_admin)]):
    category = await db.scalar(select(Category).where(Category.id == category_id).with_for_update())
    if category is None:
        raise HTTPException(404, 'Категорію не знайдено')
    if await db.scalar(select(Product.id).where(Product.category_id == category_id).limit(1)):
        raise HTTPException(409, 'Спочатку перенесіть товари з цієї категорії або видаліть їх')
    await db.delete(category)
    await db.commit()
    return Response(status_code=204)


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


@app.get("/api/products", response_model=List[ProductResponse])
async def get_products(
    response: Response,
    category_id: Optional[int] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    db: AsyncSession = Depends(get_db),
):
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

    response.headers["X-Total-Count"] = str(await db.scalar(select(sa_func.count()).select_from(query.subquery())))
    query = query.order_by(Product.created_at.desc(), Product.id.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    products = result.scalars().all()

    return [build_product_response(p) for p in products]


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
    try:
        data = ProductCreate(name=name, description=description, specifications=specifications,
                             price=price, discount_price=discount_price, stock=stock, is_used=is_used,
                             category_id=category_id, platform_id=platform_id)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors())
    images = [image for image in images if image.filename]
    if len(images) > 5 or (images and not 0 <= main_image_index < len(images)):
        raise HTTPException(422, 'Максимум 5 зображень; оберіть коректне головне фото')
    prepared = []
    for image in images:
        content = await image.read(MAX_UPLOAD_SIZE + 1)
        if len(content) > MAX_UPLOAD_SIZE:
            raise HTTPException(413, f'Файл {image.filename} перевищує {MAX_UPLOAD_SIZE // (1024 * 1024)} МБ')
        extension = await run_in_threadpool(validate_image, content, image.filename)
        prepared.append((content, extension))
    paths = []
    try:
        async with db.begin():
            product = Product(**data.model_dump())
            db.add(product)
            await db.flush()
            for idx, (content, extension) in enumerate(prepared):
                filename = f'{uuid.uuid4()}{extension}'
                path = Path(UPLOAD_DIR) / filename
                paths.append(path)
                await run_in_threadpool(path.write_bytes, content)
                db.add(ProductImage(product_id=product.id, image_url=f'/static/uploads/{filename}',
                                    is_main=idx == main_image_index))
        return {'status': 'success', 'product_id': product.id}
    except Exception:
        for path in paths:
            await run_in_threadpool(path.unlink, missing_ok=True)
        raise


@app.put("/api/admin/products/{product_id}")
async def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    result = await db.execute(select(Product).where(Product.id == product_id).with_for_update())
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    update_data = payload.model_dump(exclude_unset=True)
    try:
        ProductCreate(**{field: update_data.get(field, getattr(product, field))
                         for field in ProductCreate.model_fields})
    except ValidationError as exc:
        raise RequestValidationError(exc.errors())
    for field, value in update_data.items():
        setattr(product, field, value)

    await db.commit()
    await db.refresh(product)
    return {"status": "success", "product_id": product.id}


@app.delete("/api/admin/products/{product_id}")
async def delete_product(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    result = await db.execute(select(Product).where(Product.id == product_id).with_for_update())
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    if await db.scalar(select(OrderItem.id).where(OrderItem.product_id == product_id).limit(1)):
        raise HTTPException(409, 'Товар має замовлення. Змініть наявність замість видалення.')
    image_paths = [Path(UPLOAD_DIR) / Path(image.image_url).name for image in product.images]
    await db.delete(product)
    await db.commit()
    for path in image_paths:
        try:
            await run_in_threadpool(path.unlink, missing_ok=True)
        except OSError:
            logger.exception('Could not remove unused image %s', path.name)
    return {"status": "success", "message": "Товар видалено"}


@app.post("/api/orders", dependencies=[Depends(require_csrf)])
@limiter.limit(os.getenv('CHECKOUT_RATE_LIMIT', '10/minute'))
async def create_order(
    request: Request,
    payload: CheckoutRequest,
    account: CurrentAccount,
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
    db: AsyncSession = Depends(get_db, use_cache=False),
):
    return await checkout(db, payload, str(idempotency_key), account.id)


@app.get("/api/admin/orders", response_model=List[AdminOrderResponse])
async def get_admin_orders(
    response: Response,
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    query = (
        select(Order)
        .options(
            selectinload(Order.customer),
            selectinload(Order.items).selectinload(OrderItem.product),
        )
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )
    response.headers["X-Total-Count"] = str(await db.scalar(select(sa_func.count(Order.id))))
    res = await db.execute(query)
    orders = res.scalars().all()

    response = []
    for o in orders:
        c_name = (
            f"{o.customer.first_name} {o.customer.last_name}"
            if o.customer
            else "Невідомий клієнт"
        )
        c_phone = (o.customer.phone or "") if o.customer else ""
        c_email = o.customer.email if o.customer else None
        items_data = [
            {
                "product_id": it.product_id,
                "product_name": it.product_name or (it.product.name if it.product else "Видалений товар"),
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
                status=display_status(o.status),
                payment_status=o.payment_status,
                delivery_amount=o.delivery_amount,
                total_amount=o.total_amount,
                created_at=o.created_at,
                updated_at=o.updated_at,
                items=items_data,
            )
        )
    return response


@app.put("/api/admin/orders/{order_id}/status")
async def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    return await change_status(db, order_id, payload.status, actor=f'admin:{_}')
