"""Create local secrets without overwriting existing configuration or printing secrets."""
import getpass
import argparse
import secrets
from pathlib import Path

import bcrypt

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--pgadmin', action='store_true', help='Create separate pgAdmin login credentials; keep app.env unchanged')
args = parser.parse_args()

target = Path(__file__).resolve().parents[1] / '.envs' / ('pgadmin.env' if args.pgadmin else 'app.env')
target.parent.mkdir(parents=True, exist_ok=True)
if target.exists():
    raise SystemExit(f'.envs/{target.name} already exists. Kept existing credentials; no files changed.')
if args.pgadmin:
    with target.open('x', encoding='utf-8') as output:
        output.write('PGADMIN_DEFAULT_EMAIL=admin@example.com\n'
                     f'PGADMIN_DEFAULT_PASSWORD={secrets.token_hex(24)}\n')
    print('Created .envs/pgadmin.env with a separate pgAdmin email/password. Open that file to read them.')
    print('Start: docker compose --env-file .envs/app.env --profile tools up -d --wait')
    print('Open http://localhost:5051. Register server host postgres, port 5432; see docs/database.md.')
    raise SystemExit(0)

print('This creates .envs/app.env once. Database passwords and the JWT key are generated automatically.')
print('PostgreSQL user/database default to phoenixclub. You choose only the shop admin password.')
password = getpass.getpass('Choose the admin password (12+ characters): ')
if len(password) < 12 or len(password.encode()) > 72:
    raise SystemExit('Use at least 12 characters and at most 72 UTF-8 bytes.')
if password != getpass.getpass('Confirm admin password: '):
    raise SystemExit('Passwords do not match. No files changed.')
password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
with target.open('x', encoding='utf-8') as output:
    output.write(
        'POSTGRES_USER=phoenixclub\nPOSTGRES_DB=phoenixclub\n'
        f"POSTGRES_PASSWORD={secrets.token_hex(32)}\n"
        f"APP_DB_PASSWORD={secrets.token_hex(32)}\n"
        f"JWT_SECRET_KEY={secrets.token_hex(48)}\n"
        f"ADMIN_USERNAME=admin\nADMIN_PASSWORD_HASH='{password_hash}'\n"
        'ALLOWED_ORIGINS=http://localhost:8080,http://localhost:5173\n'
    )
print('Created .envs/app.env with database credentials, JWT key and hashed shop admin password.')
print('Start with: docker compose --env-file .envs/app.env up --build -d --wait')
