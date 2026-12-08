import hashlib
import os
import re
from datetime import datetime, timezone
from uuid import uuid4

import bcrypt
from app import config
from fastapi import HTTPException, status
from fastapi.security import HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import StaffSession

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH", "")


def validate_auth_config():
    if len(SECRET_KEY) < 32 or any(s in SECRET_KEY.lower() for s in ('change-me', 'replace', 'your-secret')):
        raise RuntimeError('Set JWT_SECRET_KEY to a random secret of at least 32 characters.')
    if not ADMIN_USERNAME.strip() or not re.fullmatch(r'\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}', ADMIN_PASSWORD_HASH):
        raise RuntimeError('Set ADMIN_USERNAME and a valid ADMIN_PASSWORD_HASH; run scripts/setup_env.py.')
    if verify_password('admin123', ADMIN_PASSWORD_HASH):
        raise RuntimeError('The default admin password is forbidden. Run scripts/setup_env.py.')
    if not 1 <= ACCESS_TOKEN_EXPIRE_MINUTES <= 1440:
        raise RuntimeError('ACCESS_TOKEN_EXPIRE_MINUTES must be between 1 and 1440.')

staff_bearer = HTTPBearer(
    scheme_name="StaffBearer", bearerFormat="JWT", auto_error=False,
    description="Paste the access_token returned by POST /api/auth/login (JSON username and password).",
)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=72)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def create_access_token(username: str, expires: datetime) -> str:
    return jwt.encode({"sub": username, "exp": expires, "jti": uuid4().hex}, SECRET_KEY, algorithm=ALGORITHM)


def authenticate_admin(username: str, password: str) -> bool:
    if username != ADMIN_USERNAME:
        return False
    return verify_password(password, ADMIN_PASSWORD_HASH)


def unauthorized():
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Невалідний або прострочений токен",
        headers={"WWW-Authenticate": "Bearer"},
    )
def staff_identity(token: str) -> str:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require_exp": True, "require_sub": True})
        if payload.get("sub") != ADMIN_USERNAME or not payload.get("jti"):
            raise unauthorized()
    except JWTError:
        raise unauthorized()
    return ADMIN_USERNAME


def staff_token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def active_staff_username(db: AsyncSession, token: str) -> str | None:
    try:
        username = staff_identity(token)
    except HTTPException:
        return None
    active = await db.scalar(select(StaffSession.token_digest).where(
        StaffSession.token_digest == staff_token_digest(token),
        StaffSession.expires_at > datetime.now(timezone.utc),
    ))
    return username if active is not None else None
