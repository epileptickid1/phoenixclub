import io
import warnings
from pathlib import Path

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

FORMATS = {'.jpg': 'JPEG', '.jpeg': 'JPEG', '.png': 'PNG', '.webp': 'WEBP', '.gif': 'GIF'}


def validate_image(content: bytes, filename: str):
    extension = Path(filename).suffix.lower()
    if extension not in FORMATS:
        raise HTTPException(422, 'Дозволені формати: JPG, PNG, WebP, GIF')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as image:
                if image.format != FORMATS[extension] or image.width * image.height > 25_000_000:
                    raise ValueError('Invalid image format or dimensions')
                image.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(422, 'Файл не є коректним зображенням або має завеликі розміри')
    return extension
