"""Create local secrets without overwriting existing configuration or printing secrets."""
import getpass
import secrets
from pathlib import Path

import bcrypt

target = Path(__file__).resolve().parents[1] / '.env'
if target.exists():
    raise SystemExit('Root .env already exists; edit it explicitly. No files changed.')
password = getpass.getpass('Choose the admin password (12+ characters): ')
if len(password) < 12 or len(password.encode()) > 72:
    raise SystemExit('Use at least 12 characters and at most 72 UTF-8 bytes.')
if password != getpass.getpass('Confirm admin password: '):
    raise SystemExit('Passwords do not match. No files changed.')
password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
with target.open('x', encoding='utf-8') as output:
    output.write(
        f"POSTGRES_PASSWORD={secrets.token_hex(32)}\n"
        f"APP_DB_PASSWORD={secrets.token_hex(32)}\n"
        f"JWT_SECRET_KEY={secrets.token_hex(48)}\n"
        f"ADMIN_USERNAME=admin\nADMIN_PASSWORD_HASH='{password_hash}'\n"
        'ALLOWED_ORIGINS=http://localhost:8080,http://localhost:5173\n'
    )
print('Created root .env. Start with: docker compose up --build -d --wait')
