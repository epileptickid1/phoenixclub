from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import asyncio
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'backend'))
from app import accounts, admin_audit
from app.audit import field_changes, record_staff_event


def test_audit_requires_staff_and_returns_only_the_journal_fields():
    account_id = uuid4()
    entries = []
    record_staff_event(SimpleNamespace(add=entries.append), 'operator', 'status_changed', 'repair', 52,
                       account_id=account_id, changes=field_changes(
                           {'status': 'under_review', 'estimated_cost': None},
                           {'status': 'accepted', 'estimated_cost': Decimal('28.10')},
                       ))
    entry = entries[0]
    entry.id = 1
    entry.created_at = datetime.now(timezone.utc)

    async def execute(query):
        return SimpleNamespace(all=lambda: [(entry, 'buyer@example.com')])

    app = FastAPI()
    app.include_router(admin_audit.router)
    app.dependency_overrides[accounts.get_db] = lambda: SimpleNamespace(execute=execute)

    with TestClient(app) as client:
        assert client.get('/api/admin/audit').status_code == 401
        app.dependency_overrides[admin_audit.get_current_admin] = lambda: 'operator'
        response = client.get('/api/admin/audit')
        assert response.status_code == 200
        assert response.headers['cache-control'] == 'no-store'
        value = response.json()['items'][0]
        assert (value['actor'], value['account_id'], value['account_email']) == ('operator', str(account_id), 'buyer@example.com')
        assert value['changes']['estimated_cost'] == [None, '28.10']
        assert client.get('/api/admin/audit', params={'resource': 'other'}).status_code == 422


def test_customer_sign_in_adds_audit_event_before_session_commit(monkeypatch):
    stored = []
    commits = []
    db = SimpleNamespace(add=stored.append)
    account_id = uuid4()

    async def staff(_, token):
        return 'operator' if token == 'active' else None

    async def create(self, values):
        commits.append((list(stored), values))
        stored.clear()

    monkeypatch.setattr(accounts, 'active_staff_username', staff)
    monkeypatch.setattr(accounts.SQLAlchemyAccessTokenDatabase, 'create', create)

    for token in (None, 'expired', 'active'):
        strategy = accounts.HashedSessionStrategy(accounts.CustomerSessionStore(db, token))
        asyncio.run(strategy.write_token(SimpleNamespace(id=account_id)))
    assert [len(events) for events, _ in commits] == [0, 0, 1]
    event = commits[-1][0][0]
    assert (event.actor, event.action, event.account_id) == ('operator', 'customer_signed_in', account_id)
    assert event.changes is None
