import asyncio
import sys
from pathlib import Path

import bcrypt
import pytest
from fastapi import HTTPException
from jose import jwt

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
from app import auth


def test_missing_and_placeholder_secret_fail_startup(monkeypatch):
    for secret in ('', 'CHANGE-ME-IN-PRODUCTION-USE-LONG-RANDOM-STRING'):
        monkeypatch.setattr(auth, 'SECRET_KEY', secret)
        with pytest.raises(RuntimeError):
            auth.validate_auth_config()


def test_default_admin_password_fails_startup(monkeypatch):
    monkeypatch.setattr(auth, 'SECRET_KEY', 'test-secret-' * 4)
    monkeypatch.setattr(auth, 'ADMIN_PASSWORD_HASH', bcrypt.hashpw(b'admin123', bcrypt.gensalt(rounds=4)).decode())
    with pytest.raises(RuntimeError, match='default admin password'):
        auth.validate_auth_config()


@pytest.mark.parametrize('claims', [{'sub': 'admin'}, {'sub': 'admin', 'exp': 1}])
def test_missing_or_expired_token_is_rejected(monkeypatch, claims):
    monkeypatch.setattr(auth, 'SECRET_KEY', 'test-secret-' * 4)
    monkeypatch.setattr(auth, 'ADMIN_USERNAME', 'admin')
    token = jwt.encode(claims, auth.SECRET_KEY, algorithm='HS256')
    with pytest.raises(HTTPException) as error:
        asyncio.run(auth.get_current_admin(token))
    assert error.value.status_code == 401
