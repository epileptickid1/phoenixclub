"""Security behavior without contacting any database or identity provider."""
import asyncio
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
from app import accounts
from app.accounts import AccountCreate, HashedSessionStrategy, safe_return
from app.config import public_url_settings
from app.origins import trusted_origins, normalize_origin
from app.checkout_options import resolve_options, public_options


def test_session_secret_is_hashed_expiring_and_revocable():
    class Store:
        row = None
        async def create(self, data):
            self.row = SimpleNamespace(**data, created_at=datetime.now(timezone.utc))
            return self.row
        async def get_by_token(self, token, max_age=None):
            if self.row and self.row.token == token and (not max_age or self.row.created_at >= max_age):
                return self.row
        async def delete(self, row):
            self.row = None
    account = SimpleNamespace(id=uuid4())
    class Manager:
        def parse_id(self, value): return value
        async def get(self, value):
            assert value == account.id
            return account
    async def run():
        store = Store()
        strategy = HashedSessionStrategy(store, 60)
        token = await strategy.write_token(account)
        assert store.row.token == hashlib.sha256(token.encode()).hexdigest()
        assert store.row.token != token
        assert await strategy.read_token(token, Manager()) == account
        store.row.created_at = datetime(2000, 1, 1, tzinfo=timezone.utc)
        assert await strategy.read_token(token, Manager()) is None
        await strategy.destroy_token(token, account)
        assert store.row is None
    asyncio.run(run())


def test_unconfigured_checkout_fails_closed_and_safe_return(monkeypatch):
    monkeypatch.delenv('CHECKOUT_METHODS_JSON', raising=False)
    assert public_options()['ready'] is False
    with pytest.raises(HTTPException) as error:
        resolve_options(SimpleNamespace())
    assert error.value.status_code == 503
    for path in ['https://evil.example', '//evil.example', '/admin', '/account?next=//evil.example']:
        assert safe_return(path) == '/account'
    assert safe_return('/checkout') == '/checkout'
    assert safe_return('/account?section=chat') == '/account?section=chat'


def test_origin_policy_expands_only_explicit_loopback_ports():
    allowed = trusted_origins('http://localhost:18080', ' https://shop.example/ , *, http://localhost:5173 ')
    assert 'http://127.0.0.1:18080' in allowed
    assert 'http://[::1]:18080' in allowed
    assert 'http://127.0.0.1:5173' in allowed
    assert 'https://shop.example' in allowed
    for origin in ['http://127.0.0.1:8080', 'https://evil.example', 'null', '*', 'https://localhost:18080']:
        assert origin not in allowed
    for value in ['https://shop.example/path', 'https://shop.example?x=1', 'https://user:pass@shop.example', 'https://shop.example:bad']:
        assert normalize_origin(value) is None
    assert normalize_origin('HTTPS://SHOP.EXAMPLE:443/') == 'https://shop.example'


@pytest.mark.parametrize(('configured', 'normalized', 'secure', 'suffix'), [
    ('http://localhost:8080', 'http://localhost:8080', False, ''),
    ('http://127.0.0.1:8080', 'http://127.0.0.1:8080', False, ''),
    ('HTTP://LOCALHOST:18080/', 'http://localhost:18080', False, '_18080'),
    ('http://127.0.0.1:18080', 'http://127.0.0.1:18080', False, '_18080'),
    (' HTTPS://[::1]:18080/ ', 'https://[::1]:18080', True, '_18080'),
    ('HTTPS://SHOP.EXAMPLE:443/', 'https://shop.example', True, ''),
    ('https://shop.example:18080', 'https://shop.example:18080', True, ''),
])
def test_public_url_normalizes_once_for_cookie_scope(configured, normalized, secure, suffix):
    assert public_url_settings(configured) == (normalized, secure, suffix)


def test_csrf_uses_configured_cookie_and_replaces_expired_token(monkeypatch):
    origin, secure, suffix = public_url_settings('HTTPS://LOCALHOST:18080/')
    cookie_name = 'phoenix_csrf' + suffix
    monkeypatch.setattr(accounts, 'CSRF_COOKIE', cookie_name)
    monkeypatch.setattr(accounts, 'SECURE_COOKIES', secure)
    monkeypatch.setattr(accounts, 'ALLOWED_ORIGINS', trusted_origins(origin, ''))
    timestamp = 100
    monkeypatch.setattr(TimestampSigner, 'get_timestamp', lambda self: timestamp)
    app = FastAPI()
    app.add_api_route('/csrf', accounts.csrf)

    @app.post('/write', dependencies=[Depends(accounts.require_csrf)])
    async def write():
        return {'saved': True}

    with TestClient(app, base_url=origin) as client:
        ambient = accounts.csrf_signer.dumps('other-instance')
        client.cookies.set('phoenix_csrf', ambient)
        assert client.post('/write', headers={'X-CSRF-Token': ambient}).status_code == 403
        response = client.get('/csrf', headers={'Host': 'localhost:8080', 'X-Forwarded-Proto': 'http'})
        token = response.json()['csrf_token']
        assert token != ambient
        assert response.json()['csrf_cookie'] == cookie_name
        assert response.headers['set-cookie'].startswith(f'{cookie_name}={token}; ')
        assert 'Secure' in response.headers['set-cookie']
        assert response.headers['cache-control'] == 'no-store'
        assert client.post('/write', headers={'X-CSRF-Token': token, 'Origin': origin}).status_code == 200
        assert client.get('/csrf').json()['csrf_token'] == token
        assert client.cookies['phoenix_csrf'] == ambient

        timestamp += accounts.SESSION_SECONDS + 1
        assert client.post('/write', headers={'X-CSRF-Token': token}).status_code == 403
        new_token = client.get('/csrf').json()['csrf_token']
        assert new_token != token
        assert client.post('/write', headers={'X-CSRF-Token': new_token}).status_code == 200


@pytest.mark.parametrize('email', ['maria@yahoo.com', 'student@gmail.com', 'student@icloud.com', 'student@example.com'])
def test_password_registration_accepts_multiple_email_providers(email):
    # Validation only: never register a real person's address in either database.
    assert AccountCreate(email=email, password='Valid-test-password-123').email == email
