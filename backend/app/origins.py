"""One explicit origin policy for CORS and browser mutations."""
import os
from urllib.parse import urlsplit

LOOPBACK_HOSTS = ('localhost', '127.0.0.1', '::1')


def normalize_origin(value: str) -> str | None:
    try:
        url = urlsplit(value.strip())
        if (url.scheme not in ('http', 'https') or not url.hostname or url.username
                or url.password or url.path not in ('', '/') or url.query or url.fragment):
            return None
        host = f'[{url.hostname}]' if ':' in url.hostname else url.hostname
        port = url.port
        suffix = f':{port}' if port and port != (443 if url.scheme == 'https' else 80) else ''
        return f'{url.scheme}://{host}{suffix}'
    except ValueError:
        return None


def trusted_origins(public_url: str, extra: str) -> set[str]:
    result = set()
    for value in [public_url, *extra.split(',')]:
        origin = normalize_origin(value)
        if not origin:
            continue
        result.add(origin)
        url = urlsplit(origin)
        # Only aliases of explicitly configured loopback addresses, on the same
        # scheme and port. Never infer trust from Host/Forwarded/Origin headers.
        if url.hostname in LOOPBACK_HOSTS:
            suffix = f':{url.port}' if url.port else ''
            result.update(f'{url.scheme}://{host}{suffix}' for host in ('localhost', '127.0.0.1', '[::1]'))
    return result


def allowed_origins(public_url: str) -> set[str]:
    return trusted_origins(public_url, os.getenv('ALLOWED_ORIGINS', 'http://localhost:5173'))
