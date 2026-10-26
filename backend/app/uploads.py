import io
import warnings
from pathlib import Path

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

FORMATS = {'.jpg': 'JPEG', '.jpeg': 'JPEG', '.png': 'PNG', '.webp': 'WEBP', '.gif': 'GIF'}
EXTENSIONS = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp', 'GIF': '.gif'}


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
