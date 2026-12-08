from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.catalog_products import PRODUCT_ID_LIMIT
from app.audit import field_changes, record_staff_event
from app.database import get_db
from app.models import Product, ProductImage
from app.schemas import PositiveId, ProductImageResponse
from app.staff_sessions import get_current_admin
from app.uploads import MAX_PRODUCT_IMAGES, prepare_images, remove_unreferenced_uploads, write_upload

router = APIRouter(prefix='/api/admin/products', tags=['product gallery'])
Db = Annotated[AsyncSession, Depends(get_db)]
Admin = Annotated[str, Depends(get_current_admin)]


class ImageVersion(BaseModel):
    id: PositiveId
    is_main: bool


class GalleryEdit(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected: list[ImageVersion]
    keep_ids: Annotated[list[PositiveId], Field(max_length=MAX_PRODUCT_IMAGES)]
    main_image_id: PositiveId | None = None
    main_upload_index: Annotated[int, Field(ge=0)] | None = None


class ProductGallery(BaseModel):
    images: list[ProductImageResponse]
    main_image_url: str | None


@router.put('/{product_id}/images')
async def update_product_gallery(
    product_id: Annotated[int, Path(ge=1, le=PRODUCT_ID_LIMIT)],
    edit: Annotated[str, Form(description='JSON gallery edit with expected image IDs and main flags, retained IDs, '
                                         'and either main_image_id or zero-based main_upload_index.')],
    db: Db,
    admin: Admin,
    images: Annotated[list[UploadFile], File()] = [],
) -> ProductGallery:
    try:
        changes = GalleryEdit.model_validate_json(edit)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc

    expected = {image.id: image.is_main for image in changes.expected}
    keep_ids = set(changes.keep_ids)
    files = [image for image in images if image.filename]
    total = len(keep_ids) + len(files)
    if len(expected) != len(changes.expected) or len(keep_ids) != len(changes.keep_ids):
        raise HTTPException(422, 'Зображення не можуть повторюватися')
    if total > MAX_PRODUCT_IMAGES:
        raise HTTPException(422, f'Максимум {MAX_PRODUCT_IMAGES} зображень на товар')
    if not keep_ids.issubset(expected):
        raise HTTPException(422, 'Можна залишити лише поточні зображення цього товару')
    main_id, main_index = changes.main_image_id, changes.main_upload_index
    main_choices = sum(choice is not None for choice in (main_id, main_index))
    if (main_id is not None and main_id not in keep_ids
            or main_index is not None and main_index >= len(files)
            or main_choices != min(1, total)):
        raise HTTPException(422, 'Оберіть коректне головне фото')

    prepared = await prepare_images(files)
    uploaded_urls = []
    removed_urls = []
    retained = []
    try:
        async with db.begin():
            product = (await db.execute(select(Product.id, Product.name).where(Product.id == product_id)
                                        .with_for_update())).one_or_none()
            if product is None:
                raise HTTPException(404, 'Товар не знайдено')
            current = (await db.scalars(select(ProductImage).where(ProductImage.product_id == product_id)
                                        .order_by(ProductImage.id))).all()
            if expected != {image.id: image.is_main for image in current}:
                raise HTTPException(409, 'Фотографії вже змінилися. Оновіть галерею та повторіть дію.')

            for image in current:
                if image.id in keep_ids:
                    image.is_main = image.id == main_id
                    retained.append(image)
                else:
                    removed_urls.append(image.image_url)
                    await db.delete(image)

            for index, (content, extension) in enumerate(prepared):
                url = await run_in_threadpool(write_upload, content, extension, uploaded_urls)
                image = ProductImage(product_id=product_id, image_url=url, is_main=index == main_index)
                db.add(image)
                retained.append(image)
            await db.flush()
            updated = {image.id: image.is_main for image in retained}
            changes = field_changes(
                {'photos': sorted(expected), 'main_photo': next((i for i, main in expected.items() if main), None)},
                {'photos': sorted(updated), 'main_photo': next((i for i, main in updated.items() if main), None)},
            )
            if changes:
                record_staff_event(db, admin, 'updated', 'gallery', product_id, resource_label=product.name, changes=changes)
    except Exception:
        await remove_unreferenced_uploads(db, uploaded_urls)
        raise

    await remove_unreferenced_uploads(db, removed_urls)
    return ProductGallery(images=[ProductImageResponse.model_validate(image) for image in retained],
                          main_image_url=next((image.image_url for image in retained if image.is_main), None))
