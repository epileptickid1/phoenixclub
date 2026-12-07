import io
import logging
import os
import re
import warnings
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models import ProductImage

FORMATS = {'.jpg': 'JPEG', '.jpeg': 'JPEG', '.png': 'PNG', '.webp': 'WEBP', '.gif': 'GIF'}
EXTENSIONS = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp', 'GIF': '.gif'}
STATIC_DIR = Path(__file__).resolve().parent / 'static'
UPLOAD_DIR = STATIC_DIR / 'uploads'
UPLOAD_URL_PREFIX = '/static/uploads/'
GENERATED_FILENAME = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\.(jpg|png|webp|gif)')
MAX_PRODUCT_IMAGES = 5
MAX_UPLOAD_SIZE = int(os.getenv('MAX_UPLOAD_SIZE_MB', '5')) * 1024 * 1024
logger = logging.getLogger(__name__)


def validate_image(content: bytes, filename: str):
    extension = Path(filename).suffix.lower()
    if extension not in FORMATS:
        raise HTTPException(422, 'Дозволені формати: JPG, PNG, WebP, GIF')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as image:
                detected_extension = EXTENSIONS.get(image.format)
                if detected_extension is None:
                    raise HTTPException(422, 'Вміст файлу має бути зображенням JPG, PNG, WebP або GIF')
                if image.width * image.height > 25_000_000:
                    raise HTTPException(422, 'Зображення перевищує 25 мегапікселів; зменште його ширину або висоту')
                image.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(422, 'Не вдалося прочитати зображення: файл пошкоджений або має небезпечні розміри')
    # Downloaded images can have a misleading filename. Store the verified format
    # so StaticFiles serves the matching Content-Type, regardless of that name.
    return detected_extension


async def prepare_images(images: list[UploadFile]) -> list[tuple[bytes, str]]:
    prepared = []
    for image in images:
        content = await image.read(MAX_UPLOAD_SIZE + 1)
        if len(content) > MAX_UPLOAD_SIZE:
            raise HTTPException(413, f'Файл {image.filename} перевищує {MAX_UPLOAD_SIZE // (1024 * 1024)} МБ')
        extension = await run_in_threadpool(validate_image, content, image.filename)
        prepared.append((content, extension))
    return prepared


def write_upload(content: bytes, extension: str, created: list[str]) -> str:
    filename = f'{uuid4()}{extension}'
    url = UPLOAD_URL_PREFIX + filename
    with (UPLOAD_DIR / filename).open('xb') as file:
        created.append(url)
        file.write(content)
    return url


async def remove_unreferenced_uploads(db: AsyncSession, urls: list[str]) -> None:
    paths = {url: UPLOAD_DIR / url.removeprefix(UPLOAD_URL_PREFIX) for url in urls
             if url.startswith(UPLOAD_URL_PREFIX) and GENERATED_FILENAME.fullmatch(url.removeprefix(UPLOAD_URL_PREFIX))}
    if not paths:
        return
    # Recheck references after the write transaction ends. When the database
    # cannot confirm the outcome of a commit, keep files for recovery.
    try:
        referenced = await db.scalars(select(ProductImage.image_url).where(ProductImage.image_url.in_(paths)))
    except SQLAlchemyError:
        logger.exception('Could not confirm which uploads are unused')
        return
    for url in paths.keys() - set(referenced):
        try:
            await run_in_threadpool(paths[url].unlink, missing_ok=True)
        except OSError:
            logger.exception('Could not remove unused image %s', paths[url].name)
