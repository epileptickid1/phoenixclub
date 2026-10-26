"""Generate credentials only for the isolated verification Compose project."""
import secrets
from pathlib import Path
import bcrypt
import json

target = Path(__file__).resolve().parents[2] / '.envs' / 'test.env'
target.parent.mkdir(parents=True, exist_ok=True)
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

# Explicit fixtures only in test.env. These are not real delivery/payment offers.
fixtures = {
    'PUBLIC_BASE_URL': 'http://localhost:18080',
    'ACCOUNT_RATE_LIMIT': '1000/minute',
    'CHECKOUT_METHODS_JSON': json.dumps({
        'delivery': [{'code': 'test-branch', 'label': 'TEST ONLY branch', 'provider': 'novaposhta', 'kind': 'branch', 'fee': '0.00'}],
        'payment': [{'code': 'test-manual', 'label': 'TEST ONLY manual payment', 'processing': 'manual'}],
    }),
}
existing = target.read_text(encoding='utf-8')
with target.open('a', encoding='utf-8') as output:
    for key, value in fixtures.items():
        if not any(line.startswith(key + '=') for line in existing.splitlines()):
            output.write(f"{key}='{value}'\n")
