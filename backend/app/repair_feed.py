"""Transport options for following one's own repair. The repair history remains authoritative."""
import asyncio
import hashlib
from collections import Counter, defaultdict
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
from typing import Annotated

import strawberry
from fastapi import APIRouter, HTTPException, Query, Request, Response, WebSocketException
from sqlalchemy import select
from starlette.requests import HTTPConnection
from strawberry.extensions import MaxAliasesLimiter, MaxTokensLimiter, QueryDepthLimiter
from strawberry.fastapi import GraphQLRouter
from strawberry.types import Info

from app.accounts import SESSION_SECONDS
from app.config import ALLOWED_ORIGINS, CUSTOMER_COOKIE
from app.database import AsyncSessionLocal
from app.models import Account, AccountSession, RepairRequest
from app.origins import normalize_origin

router = APIRouter()
_waiting: dict[int, set[asyncio.Event]] = defaultdict(set)
_listeners = Counter()
_sockets = Counter()


def repair_committed(repair_id: int):
    for event in _waiting.get(repair_id, ()):
        event.set()


def session_digest(connection: HTTPConnection):
    token = connection.cookies.get(CUSTOMER_COOKIE)
    if connection.scope['type'] == 'websocket':
        if not token or normalize_origin(connection.headers.get('origin', '')) not in ALLOWED_ORIGINS:
            raise WebSocketException(code=1008)
    if not token:
        raise HTTPException(401, 'Потрібен вхід покупця')
    return hashlib.sha256(token.encode()).hexdigest()


@strawberry.type
class RepairStatus:
    id: int
    status: str
    revision: int


async def snapshot(digest: str, repair_id: int) -> RepairStatus:
    query = (select(RepairRequest.id, RepairRequest.status, RepairRequest.revision)
             .join(Account, Account.id == RepairRequest.account_id)
             .join(AccountSession, AccountSession.user_id == Account.id)
             .where(RepairRequest.id == repair_id, Account.is_active.is_(True),
                    AccountSession.token == digest,
                    AccountSession.created_at > datetime.now(timezone.utc) - timedelta(seconds=SESSION_SECONDS)))
    async with AsyncSessionLocal() as db:
        row = (await db.execute(query)).mappings().first()
    if row is None:
        raise HTTPException(404, 'Заявка недоступна')
    return RepairStatus(**row)


async def changed(digest, repair_id, after, seconds, disconnected=None):
    if _listeners[digest] >= 8:
        raise HTTPException(429, 'Забагато відкритих підписок')
    event = asyncio.Event()
    _waiting[repair_id].add(event)
    _listeners[digest] += 1
    deadline = asyncio.get_running_loop().time() + seconds
    try:
        while True:
            event.clear()
            if disconnected and await disconnected():
                return None
            state = await snapshot(digest, repair_id)
            if state.revision != after:
                return state
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                return None
            # Recheck ownership, session revocation and commits from other workers.
            try:
                await asyncio.wait_for(event.wait(), min(remaining, 5))
            except TimeoutError:
                pass
    finally:
        _waiting[repair_id].discard(event)
        if not _waiting[repair_id]:
            del _waiting[repair_id]
        _listeners[digest] -= 1
        if not _listeners[digest]:
            del _listeners[digest]


@router.get('/api/account/repairs/{repair_id}/updates', response_model=None)
async def poll(request: Request, repair_id: int, response: Response,
               after: Annotated[int, Query(ge=-1)] = -1,
               wait: Annotated[int, Query(ge=0, le=20)] = 0):
    state = await changed(session_digest(request), repair_id, after, wait, request.is_disconnected)
    if state is None:
        return Response(status_code=204, headers={'Cache-Control': 'no-store'})
    response.headers['Cache-Control'] = 'no-store'
    return state


async def context(connection: HTTPConnection):
    digest = session_digest(connection)
    if connection.scope['type'] != 'websocket':
        yield {'session_digest': digest}
        return
    query = (select(AccountSession.user_id).join(Account, Account.id == AccountSession.user_id)
             .where(AccountSession.token == digest, Account.is_active.is_(True),
                    AccountSession.created_at > datetime.now(timezone.utc) - timedelta(seconds=SESSION_SECONDS)))
    async with AsyncSessionLocal() as db:
        active = await db.scalar(query)
    if active is None or _sockets[digest] >= 8:
        raise WebSocketException(code=1008)
    _sockets[digest] += 1
    try:
        yield {'session_digest': digest}
    finally:
        _sockets[digest] -= 1
        if not _sockets[digest]:
            del _sockets[digest]


@strawberry.type
class QueryRoot:
    @strawberry.field
    async def repair_status(self, info: Info, repair_id: int) -> RepairStatus:
        return await snapshot(info.context['session_digest'], repair_id)


@strawberry.type
class Subscription:
    @strawberry.subscription
    async def repair_updates(self, info: Info, repair_id: int, after: int = -1) -> AsyncGenerator[RepairStatus, None]:
        while True:
            state = await changed(info.context['session_digest'], repair_id, after, 20)
            if state is not None:
                after = state.revision
                yield state


schema = strawberry.Schema(query=QueryRoot, subscription=Subscription,
                           extensions=[MaxAliasesLimiter(4), MaxTokensLimiter(160), QueryDepthLimiter(4)])
graphql_router = GraphQLRouter(schema, context_getter=context, graphql_ide=None, allow_queries_via_get=False,
                               subscription_protocols=('graphql-transport-ws',), max_subscriptions_per_connection=4,
                               connection_init_wait_timeout=timedelta(seconds=8),
                               allowed_origins=sorted(ALLOWED_ORIGINS))
router.include_router(graphql_router, prefix='/api/account/repair-feed')
