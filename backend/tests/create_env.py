"""Generate credentials only for the isolated verification Compose project."""
import secrets
from pathlib import Path
import bcrypt

target = Path(__file__).resolve().parents[2] / '.env.test'
if not target.exists():
    password = secrets.token_urlsafe(24)
    values = {
        'POSTGRES_PASSWORD': secrets.token_hex(32),
        'APP_DB_PASSWORD': secrets.token_hex(32),
        'JWT_SECRET_KEY': secrets.token_hex(48),
        'ADMIN_USERNAME': 'phoenix-test',
        'ADMIN_PASSWORD_HASH': bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
        'TEST_ADMIN_PASSWORD': password,
        'WEB_PORT': '18080',
        'CHECKOUT_RATE_LIMIT': '100/minute',
        'ALLOWED_ORIGINS': 'http://localhost:18080',
    }
    with target.open('x', encoding='utf-8') as output:
        output.write(''.join(f"{key}='{value}'\n" for key, value in values.items()))
print('Isolated verification environment is ready.')
