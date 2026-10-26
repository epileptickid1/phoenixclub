"""Security behavior without contacting any database or identity provider."""
import asyncio
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
from app.accounts import HashedSessionStrategy, safe_return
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
