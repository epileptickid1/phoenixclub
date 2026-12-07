import hashlib
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import delete, select
from starlette.concurrency import run_in_threadpool

from app.accounts import require_csrf
from app.auth import (ACCESS_TOKEN_EXPIRE_MINUTES, LoginRequest, Token, authenticate_admin,
                      create_access_token, staff_bearer, staff_identity, unauthorized)
from app.config import SECURE_COOKIES, STAFF_COOKIE
from app.database import AsyncSessionLocal
from app.models import StaffSession
from app.rate_limits import limiter

router = APIRouter(prefix='/api/auth', tags=['staff sessions'])
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(staff_bearer)]


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


async def request_token(request, credentials):
    if credentials:
        return credentials.credentials
    token = request.cookies.get(STAFF_COOKIE)
    if not token:
        raise unauthorized()
    await require_csrf(request)
    return token


async def get_current_admin(request: Request, credentials: Credentials) -> str:
    token = await request_token(request, credentials)
    identity = staff_identity(token)
    # End the auth transaction before a controller starts its own unit of work.
    async with AsyncSessionLocal() as db:
        active = await db.scalar(select(StaffSession.token_digest).where(
            StaffSession.token_digest == digest(token), StaffSession.expires_at > datetime.now(timezone.utc)))
    if active is None:
        raise unauthorized()
    return identity


@router.post('/login', response_model=Token | None)
@limiter.limit('5/minute')
async def login(request: Request, body: LoginRequest, browser: bool = False):
    if browser:
        await require_csrf(request)
    if not await run_in_threadpool(authenticate_admin, body.username, body.password):
        raise HTTPException(401, "Невірне ім'я користувача або пароль")
    now = datetime.now(timezone.utc)
    expiry = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(body.username, expiry)
    async with AsyncSessionLocal.begin() as db:
        await db.execute(delete(StaffSession).where(StaffSession.expires_at <= now))
        if browser and (old_token := request.cookies.get(STAFF_COOKIE)):
            await db.execute(delete(StaffSession).where(StaffSession.token_digest == digest(old_token)))
        db.add(StaffSession(token_digest=digest(token), expires_at=expiry))
    if not browser:
        return Token(access_token=token)
    response = Response(status_code=204, headers={'Cache-Control': 'no-store'})
    response.set_cookie(STAFF_COOKIE, token, max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60, path='/api',
                        httponly=True, secure=SECURE_COOKIES, samesite='strict')
    return response


@router.post('/logout', status_code=204)
async def logout(request: Request, credentials: Credentials):
    # Repeated logout succeeds even if the previous response was lost.
    if credentials or request.cookies.get(STAFF_COOKIE):
        token = await request_token(request, credentials)
        async with AsyncSessionLocal.begin() as db:
            await db.execute(delete(StaffSession).where(StaffSession.token_digest == digest(token)))
    response = Response(status_code=204, headers={'Cache-Control': 'no-store'})
    if not credentials:
        response.delete_cookie(STAFF_COOKIE, path='/api', httponly=True, secure=SECURE_COOKIES, samesite='strict')
    return response
