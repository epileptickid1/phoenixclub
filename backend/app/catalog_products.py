from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Product
from app.schemas import ProductResponse


PRODUCT_ID_LIMIT = 2147483647


def build_product_response(product: Product) -> ProductResponse:
    images = sorted(product.images, key=lambda image: image.id)
    main_image = next((image.image_url for image in images if image.is_main), None)
    if not main_image and images:
        main_image = images[0].image_url
    return ProductResponse(
        id=product.id, name=product.name, description=product.description, specifications=product.specifications,
        price=product.price, discount_price=product.discount_price, stock=product.stock, is_used=product.is_used,
        category_id=product.category_id, platform_id=product.platform_id, created_at=product.created_at,
        images=[
            {"id": image.id, "image_url": image.image_url, "is_main": image.is_main}
            for image in images
        ],
        main_image_url=main_image,
    )


async def load_product(db: AsyncSession, product_id: int) -> ProductResponse | None:
    product = await db.scalar(select(Product).options(selectinload(Product.images)).where(Product.id == product_id))
    return build_product_response(product) if product is not None else None
