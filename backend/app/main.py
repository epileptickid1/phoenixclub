import os
import logging
import mimetypes
import re
from contextlib import asynccontextmanager
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID
from decimal import Decimal
from typing import List, Optional

from fastapi import Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi_offline import FastAPIOffline
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import func as sa_func
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from app.config import ALLOWED_ORIGINS, OAUTH_COOKIE, PROJECT_DIR, SECURE_COOKIES
from app.directories import directories

from app.auth import validate_auth_config
from app.staff_sessions import get_current_admin, router as staff_router
from app.admin_audit import router as admin_audit_router
from app.admin_order_statistics import router as admin_order_statistics_router
from app.audit import field_changes, record_staff_event
from app.catalog_products import PRODUCT_ID_LIMIT, build_product_response, load_product
from app.database import get_db, engine
from app.orders import LEGACY_STATUSES, checkout, change_status, display_status
from app.product_gallery import router as product_gallery_router
from app.uploads import (MAX_PRODUCT_IMAGES, STATIC_DIR, UPLOAD_DIR, prepare_images,
                         remove_unreferenced_uploads, write_upload)
from app.models import Account, Category, Customer, Order, OrderItem, Platform, Product, ProductImage
from app.schemas import (
    AdminOrderResponse,
    AdminOrderSearch,
    CategoryCreate,
    CategoryResponse,
    CheckoutRequest,
    OrderStatus,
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


app = FastAPIOffline(
    title="PhoenixClub Shop API", lifespan=lifespan,
    openapi_url="/api/openapi.json", docs_url="/api/docs", redoc_url="/api/redoc",
    static_url="/api/docs-assets", swagger_ui_oauth2_redirect_url="/api/docs/oauth2-redirect",
    swagger_ui_parameters={"validatorUrl": None},
)


@app.get("/openapi.json", include_in_schema=False)
async def openapi_alias():
    return JSONResponse(app.openapi())


@app.get("/docs", include_in_schema=False)
@app.get("/redoc", include_in_schema=False)
async def docs_alias(request: Request):
    return RedirectResponse("/api" + request.url.path)

from app.rate_limits import limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

from app.accounts import router as account_router, oauth_router, CurrentAccount, require_csrf
from starlette.middleware.sessions import SessionMiddleware
app.add_middleware(SessionMiddleware, secret_key=os.environ['JWT_SECRET_KEY'],
                   session_cookie=OAUTH_COOKIE, max_age=600,
                   same_site='none' if SECURE_COOKIES else 'lax', https_only=SECURE_COOKIES)
app.include_router(account_router)
app.include_router(staff_router)
app.include_router(product_gallery_router)
app.include_router(oauth_router)
from app.support import router as support_router
app.include_router(support_router)
from app.repair_feed import router as repair_feed_router
app.include_router(repair_feed_router)
from app.customer_orders import router as customer_orders_router
app.include_router(customer_orders_router)
from app.customer_admin import router as customer_admin_router
app.include_router(customer_admin_router)
app.include_router(admin_audit_router)
app.include_router(admin_order_statistics_router)
from app.product_pages import router as product_pages_router, product_url
app.include_router(product_pages_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(ALLOWED_ORIGINS),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-CSRF-Token"],
    expose_headers=["X-Total-Count", "X-Phoenix-Product-URL"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled error on %s", request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Внутрішня помилка сервера"},
    )


UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Python 3.12 slim images may lack the OS MIME entry for WebP. Explicitly register
# it so browsers display verified uploads instead of receiving octet-stream.
mimetypes.add_type('image/webp', '.webp')
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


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


@app.get("/api/categories", response_model=List[CategoryResponse])
async def get_categories(response: Response, db: AsyncSession = Depends(get_db)):
    return await directories.read(Category, db, response)


@app.post("/api/categories", response_model=CategoryResponse)
async def create_category(
    category: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin),
):
    new_category = Category(name=category.name)
    db.add(new_category)
    await db.flush()
    record_staff_event(db, admin, 'published', 'category', new_category.id, resource_label=new_category.name)
    await db.commit()
    directories.invalidate(Category)
    await db.refresh(new_category)
    return new_category


@app.get('/api/admin/session')
async def admin_session(admin: Annotated[str, Depends(get_current_admin)]):
    return {'username': admin, 'is_admin': True}


@app.put('/api/categories/{category_id}', response_model=CategoryResponse)
async def update_category(category_id: int, payload: CategoryCreate,
                          db: Annotated[AsyncSession, Depends(get_db)],
                          admin: Annotated[str, Depends(get_current_admin)]):
    category = await db.scalar(select(Category).where(Category.id == category_id).with_for_update())
    if category is None:
        raise HTTPException(404, 'Категорію не знайдено')
    if category.name != payload.name:
        record_staff_event(db, admin, 'updated', 'category', category.id, resource_label=payload.name,
                           changes={'name': [category.name, payload.name]})
        category.name = payload.name
    await db.commit()
    directories.invalidate(Category)
    await db.refresh(category)
    return category


@app.delete('/api/categories/{category_id}', status_code=204)
async def delete_category(category_id: int, db: Annotated[AsyncSession, Depends(get_db)],
                          admin: Annotated[str, Depends(get_current_admin)]):
    category = await db.scalar(select(Category).where(Category.id == category_id).with_for_update())
    if category is None:
        raise HTTPException(404, 'Категорію не знайдено')
    if await db.scalar(select(Product.id).where(Product.category_id == category_id).limit(1)):
        raise HTTPException(409, 'Спочатку перенесіть товари з цієї категорії або видаліть їх')
    record_staff_event(db, admin, 'deleted', 'category', category.id, resource_label=category.name)
    await db.delete(category)
    await db.commit()
    directories.invalidate(Category)
    return Response(status_code=204)


@app.get("/api/platforms", response_model=List[PlatformResponse])
async def get_platforms(response: Response, db: AsyncSession = Depends(get_db)):
    return await directories.read(Platform, db, response)


@app.get('/api/platforms/suggestions', response_model=list[PlatformResponse])
async def platform_suggestions(q: Annotated[str, Query(min_length=3, max_length=100)],
                               db: Annotated[AsyncSession, Depends(get_db)]):
    term = q.strip()
    if len(term) < 3:
        raise HTTPException(422, 'Введіть принаймні три символи')
    rows = await db.execute(select(Platform).where(Platform.name.icontains(term, autoescape=True))
                            .order_by(Platform.name, Platform.id).limit(20))
    return rows.scalars().all()


@app.get('/api/platforms/{platform_id}', response_model=PlatformResponse)
async def get_platform(platform_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    platform = await db.get(Platform, platform_id)
    if platform is None:
        raise HTTPException(404, 'Платформу не знайдено')
    return platform


@app.post("/api/platforms", response_model=PlatformResponse)
async def create_platform(
    platform: PlatformCreate,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin),
):
    new_platform = Platform(name=platform.name)
    db.add(new_platform)
    await db.flush()
    record_staff_event(db, admin, 'published', 'platform', new_platform.id, resource_label=new_platform.name)
    await db.commit()
    directories.invalidate(Platform)
    await db.refresh(new_platform)
    return new_platform


@app.put('/api/platforms/{platform_id}', response_model=PlatformResponse)
async def update_platform(platform_id: int, payload: PlatformCreate,
                          db: Annotated[AsyncSession, Depends(get_db)],
                          admin: Annotated[str, Depends(get_current_admin)]):
    platform = await db.scalar(select(Platform).where(Platform.id == platform_id).with_for_update())
    if platform is None:
        raise HTTPException(404, 'Платформу не знайдено')
    if platform.name != payload.name:
        record_staff_event(db, admin, 'updated', 'platform', platform.id, resource_label=payload.name,
                           changes={'name': [platform.name, payload.name]})
        platform.name = payload.name
    await db.commit()
    directories.invalidate(Platform)
    await db.refresh(platform)
    return platform


@app.delete('/api/platforms/{platform_id}', status_code=204)
async def delete_platform(platform_id: int, db: Annotated[AsyncSession, Depends(get_db)],
                          admin: Annotated[str, Depends(get_current_admin)]):
    platform = await db.scalar(select(Platform).where(Platform.id == platform_id).with_for_update())
    if platform is None:
        raise HTTPException(404, 'Платформу не знайдено')
    if await db.scalar(select(Product.id).where(Product.platform_id == platform_id).limit(1)):
        raise HTTPException(409, 'Спочатку змініть платформу пов’язаних товарів або приберіть її в цих товарах')
    record_staff_event(db, admin, 'deleted', 'platform', platform.id, resource_label=platform.name)
    await db.delete(platform)
    await db.commit()
    directories.invalidate(Platform)
    return Response(status_code=204)


class ProductPageResponse(BaseModel):
    items: list[ProductResponse]
    next_link: str | None = Field(
        serialization_alias="nextLink",
        description="Origin-relative link to the next page, or null at the end of the collection.",
    )


@app.get("/api/products")
async def get_products(
    request: Request,
    response: Response,
    category_id: Optional[int] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    platform_id: Annotated[int | None, Query(ge=1)] = None,
    min_price: Annotated[Decimal | None, Query(ge=0, le=99999999.99, decimal_places=2)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0, le=99999999.99, decimal_places=2)] = None,
    is_used: bool | None = None,
    in_stock: bool | None = None,
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    skip: Annotated[int | None, Query(ge=0, le=2**63 - 1)] = None,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    db: AsyncSession = Depends(get_db),
) -> list[ProductResponse] | ProductPageResponse:
    """List products as an array, or as items and nextLink when skip or limit is supplied.

    Limit overrides page_size. Skip sets a zero-based offset. The default offset
    is (page - 1) times the effective page size.
    """
    offset_pagination = skip is not None or limit is not None
    size = limit if limit is not None else page_size
    offset = skip if skip is not None else (page - 1) * size

    query = select(Product).options(selectinload(Product.images))
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(422, 'Мінімальна ціна не може перевищувати максимальну')
    if platform_id is not None:
        query = query.where(Product.platform_id == platform_id)
    effective_price = sa_func.coalesce(Product.discount_price, Product.price)
    if min_price is not None:
        query = query.where(effective_price >= min_price)
    if max_price is not None:
        query = query.where(effective_price <= max_price)
    if is_used is not None:
        query = query.where(Product.is_used == is_used)
    if in_stock is not None:
        query = query.where(Product.stock > 0 if in_stock else Product.stock == 0)

    if q and q.strip():
        search_pattern = f"%{q.strip()}%"
        query = query.where(
            or_(
                Product.name.ilike(search_pattern),
                Product.description.ilike(search_pattern),
            )
        )

    response.headers["X-Total-Count"] = str(await db.scalar(select(sa_func.count()).select_from(query.subquery())))
    fetch_size = size + 1 if offset_pagination else size
    query = query.order_by(Product.created_at.desc(), Product.id.desc()).offset(offset).limit(fetch_size)
    result = await db.execute(query)
    products = result.scalars().all()
    items = [build_product_response(product) for product in products[:size]]
    if not offset_pagination:
        return items

    next_link = None
    if len(products) > size:
        filters = ("category_id", "q", "platform_id", "min_price", "max_price", "is_used", "in_stock")
        params = [(name, value) for name, value in request.query_params.items() if name in filters]
        params.extend([("skip", str(offset + size)), ("limit", str(size))])
        root_path = request.scope.get("root_path", "").rstrip("/")
        path = request.app.url_path_for("get_products")
        next_link = f"{root_path}{path}?{urlencode(params)}"
    return ProductPageResponse(items=items, next_link=next_link)


@app.get("/api/products/{product_id}", response_model=ProductResponse)
async def get_product_by_id(product_id: int, response: Response, db: AsyncSession = Depends(get_db)):
    product = await load_product(db, product_id) if 0 < product_id <= PRODUCT_ID_LIMIT else None
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не знайдено")
    response.headers['X-Phoenix-Product-URL'] = product_url(product.id)
    return product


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
    admin: str = Depends(get_current_admin),
):
    try:
        data = ProductCreate(name=name, description=description, specifications=specifications,
                             price=price, discount_price=discount_price, stock=stock, is_used=is_used,
                             category_id=category_id, platform_id=platform_id)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors())
    images = [image for image in images if image.filename]
    if len(images) > MAX_PRODUCT_IMAGES or (images and not 0 <= main_image_index < len(images)):
        raise HTTPException(422, f'Максимум {MAX_PRODUCT_IMAGES} зображень; оберіть коректне головне фото')
    prepared = await prepare_images(images)
    uploaded_urls = []
    try:
        async with db.begin():
            product = Product(**data.model_dump())
            db.add(product)
            await db.flush()
            for idx, (content, extension) in enumerate(prepared):
                url = await run_in_threadpool(write_upload, content, extension, uploaded_urls)
                db.add(ProductImage(product_id=product.id, image_url=url,
                                    is_main=idx == main_image_index))
            record_staff_event(db, admin, 'published', 'product', product.id, resource_label=product.name,
                               changes={'price': [None, product.price], 'stock': [None, product.stock]})
        return {'status': 'success', 'product_id': product.id}
    except Exception:
        await remove_unreferenced_uploads(db, uploaded_urls)
        raise


@app.put("/api/admin/products/{product_id}")
async def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin),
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
    changed = field_changes({field: getattr(product, field) for field in update_data}, update_data)
    for field, value in update_data.items():
        setattr(product, field, value)
    if changed:
        record_staff_event(db, admin, 'updated', 'product', product.id, resource_label=product.name, changes=changed)

    await db.commit()
    await db.refresh(product)
    return {"status": "success", "product_id": product.id}


@app.delete("/api/admin/products/{product_id}")
async def delete_product(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    admin: str = Depends(get_current_admin),
):
    result = await db.execute(select(Product).where(Product.id == product_id).with_for_update())
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    if await db.scalar(select(OrderItem.id).where(OrderItem.product_id == product_id).limit(1)):
        raise HTTPException(409, 'Товар має замовлення. Змініть наявність замість видалення.')
    urls = [image.image_url for image in product.images]
    photos = sorted(image.id for image in product.images)
    record_staff_event(db, admin, 'deleted', 'product', product.id, resource_label=product.name,
                       changes={'photos': [photos, []]} if photos else None)
    await db.delete(product)
    await db.commit()
    await remove_unreferenced_uploads(db, urls)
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
    status: Annotated[OrderStatus | None, Query()] = None,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    return await list_admin_orders(response, db, AdminOrderSearch(page=page, page_size=page_size, status=status))


@app.post("/api/admin/orders/search", response_model=List[AdminOrderResponse])
async def search_admin_orders(
    response: Response,
    filters: AdminOrderSearch,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    # Keeping contact searches in the body leaves them out of URL access logs.
    return await list_admin_orders(response, db, filters)


async def list_admin_orders(response: Response, db: AsyncSession, filters: AdminOrderSearch) -> list[AdminOrderResponse]:
    conditions = []
    if (status := filters.status) is not None:
        stored_statuses = [status, *(legacy for legacy, current in LEGACY_STATUSES.items() if current == status)]
        conditions.append(Order.status.in_(stored_statuses))
    if filters.order_id is not None:
        conditions.append(Order.id == filters.order_id)
    if filters.created_from is not None:
        conditions.append(Order.created_at >= filters.created_from)
    if filters.created_before is not None:
        conditions.append(Order.created_at < filters.created_before)

    matching = select(Order)
    if filters.phone or filters.email:
        matching = matching.join(Customer, Order.customer_id == Customer.id).outerjoin(Account, Order.account_id == Account.id)
    if filters.phone:
        digits = re.sub(r'[^0-9]', '', filters.phone)
        if not digits:
            raise HTTPException(422, 'Введіть хоча б одну цифру номера телефону.')
        conditions.append(or_(
            sa_func.regexp_replace(Customer.phone, '[^0-9]', '', 'g').contains(digits),
            sa_func.regexp_replace(Account.phone, '[^0-9]', '', 'g').contains(digits),
        ))
    if filters.email:
        conditions.append(or_(
            Customer.email.icontains(filters.email, autoescape=True),
            Account.email.icontains(filters.email, autoescape=True),
        ))
    matching = matching.where(*conditions)

    query = (
        matching
        .options(
            selectinload(Order.customer),
            selectinload(Order.items).selectinload(OrderItem.product),
        )
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset((filters.page - 1) * filters.page_size).limit(filters.page_size)
    )
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Total-Count'] = str(await db.scalar(select(sa_func.count()).select_from(matching.subquery())))
    res = await db.execute(query)
    orders = res.scalars().all()

    result = []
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
        result.append(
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
    return result


@app.put("/api/admin/orders/{order_id}/status")
async def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    return await change_status(db, order_id, payload.status, actor=f'admin:{_}')
