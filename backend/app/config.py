import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

from app.origins import LOOPBACK_HOSTS, allowed_origins, normalize_origin

PROJECT_DIR = Path(__file__).resolve().parents[2]
# Containers receive explicit environment variables. Local development uses this
# single file; archived MSSQL settings and test credentials are never auto-loaded.
load_dotenv(PROJECT_DIR / '.envs' / 'app.env')

DEFAULT_PUBLIC_URL = 'http://localhost:8080'


def public_url_settings(value: str) -> tuple[str, bool, str]:
    origin = normalize_origin(value)
    if origin is None:
        raise ValueError('PUBLIC_BASE_URL must be an HTTP or HTTPS origin.')
    url = urlsplit(origin)
    # Browsers share cookies across ports on the same host. Keep the existing
    # names on the normal shop and give other local instances their own names.
    suffix = f'_{url.port}' if url.hostname in LOOPBACK_HOSTS and url.port not in (None, 8080) else ''
    return origin, url.scheme == 'https', suffix


PUBLIC_URL, SECURE_COOKIES, COOKIE_SUFFIX = public_url_settings(os.getenv('PUBLIC_BASE_URL', DEFAULT_PUBLIC_URL))
ALLOWED_ORIGINS = allowed_origins(PUBLIC_URL)
CUSTOMER_COOKIE = 'phoenix_customer' + COOKIE_SUFFIX
STAFF_COOKIE = 'phoenix_staff' + COOKIE_SUFFIX
CSRF_COOKIE = 'phoenix_csrf' + COOKIE_SUFFIX
OAUTH_COOKIE = 'phoenix_oauth' + COOKIE_SUFFIX
