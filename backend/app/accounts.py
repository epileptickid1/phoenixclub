"""Customer authentication. Admin JWTs remain a separate authority."""
import hashlib
import hmac
import os
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi_users import BaseUserManager, FastAPIUsers, UUIDIDMixin, exceptions, schemas
from fastapi_users.authentication import AuthenticationBackend, CookieTransport
from fastapi_users.authentication.strategy.db import DatabaseStrategy
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from fastapi_users_db_sqlalchemy.access_token import SQLAlchemyAccessTokenDatabase
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.audit import record_staff_event
from app.auth import SECRET_KEY, active_staff_username
from app.config import ALLOWED_ORIGINS, CSRF_COOKIE, CUSTOMER_COOKIE, PUBLIC_URL, SECURE_COOKIES, STAFF_COOKIE
from app.database import get_db
from app.models import Account, AccountIdentity, AccountSession
from app.origins import normalize_origin
from app.rate_limits import limiter

SESSION_SECONDS = 60 * 60 * 24 * 7
CSRF_ERROR = 'Refresh the page and try again (CSRF)'
csrf_signer = URLSafeTimedSerializer(SECRET_KEY, salt='customer-csrf')
Db = Annotated[AsyncSession, Depends(get_db)]


def safe_return(value: str | None) -> str:
    return value if value in ('/checkout', '/account', '/account?section=chat', '/repairs') else '/account'


@limiter.limit(os.getenv('ACCOUNT_RATE_LIMIT', '20/minute'))
async def auth_budget(request: Request):
    pass


async def require_csrf(request: Request):
    if request.method in ('GET', 'HEAD', 'OPTIONS'):
        return
    origin = request.headers.get('origin')
    if origin and normalize_origin(origin) not in ALLOWED_ORIGINS:
        raise HTTPException(403, {'code': 'ORIGIN_NOT_ALLOWED',
                            'message': 'Адреса сайту не дозволена. Відкрийте офіційну адресу магазину або повідомте адміністратора.'})
    cookie = request.cookies.get(CSRF_COOKIE, '')
    header = request.headers.get('x-csrf-token', '')
    if not cookie or not hmac.compare_digest(cookie.encode(), header.encode()):
        raise HTTPException(403, CSRF_ERROR)
    try:
        csrf_signer.loads(cookie, max_age=SESSION_SECONDS)
    except BadSignature:
        raise HTTPException(403, CSRF_ERROR)


class AccountCreate(schemas.BaseUserCreate):
    password: str = Field(min_length=12, max_length=128)

    @field_validator('email')
    @classmethod
    def normalize_email(cls, value):
        return value.lower()


class AccountRead(schemas.BaseUser[UUID]):
    first_name: str
    last_name: str
    phone: str


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    first_name: str = Field(max_length=100)
    last_name: str = Field(max_length=100)
    phone: str = Field(max_length=20, pattern=r'^[+0-9 ()-]*$')


def mail_configured():
    return bool(os.getenv('SMTP_HOST') and os.getenv('SMTP_FROM'))


def send_account_email(address, subject, link):
    message = EmailMessage()
    message['From'] = os.environ['SMTP_FROM']
    message['To'] = address
    message['Subject'] = subject
    message.set_content(f'{subject}\n\n{link}\n\nIf you did not request this, ignore this email.')
    with smtplib.SMTP(os.environ['SMTP_HOST'], int(os.getenv('SMTP_PORT', '587')), timeout=15) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if os.getenv('SMTP_USERNAME'):
            smtp.login(os.environ['SMTP_USERNAME'], os.environ['SMTP_PASSWORD'])
        smtp.send_message(message)


class AccountManager(UUIDIDMixin, BaseUserManager[Account, UUID]):
    reset_password_token_secret = SECRET_KEY
    verification_token_secret = SECRET_KEY

    async def validate_password(self, password, user):
        if not 12 <= len(password) <= 128:
            raise exceptions.InvalidPasswordException(reason='Use 12–128 characters.')

    async def authenticate(self, credentials):
        if len(credentials.password) > 128:
            return None
        credentials.username = credentials.username.lower()
        return await super().authenticate(credentials)

    async def on_after_forgot_password(self, user, token, request=None):
        await run_in_threadpool(send_account_email, user.email, 'PhoenixClub: reset password',
                                f'{PUBLIC_URL}/auth?action=reset&token={quote(token)}')

    async def on_after_request_verify(self, user, token, request=None):
        await run_in_threadpool(send_account_email, user.email, 'PhoenixClub: verify email',
                                f'{PUBLIC_URL}/auth?action=verify&token={quote(token)}')

    async def on_after_reset_password(self, user, request=None):
        await self.user_db.session.execute(delete(AccountSession).where(AccountSession.user_id == user.id))
        await self.user_db.session.commit()


async def get_manager(db: Db):
    yield AccountManager(SQLAlchemyUserDatabase(db, Account))


class HashedSessionStrategy(DatabaseStrategy):
    """The browser holds the secret; only its SHA-256 digest is stored in PostgreSQL."""
    async def write_token(self, user):
        token = secrets.token_urlsafe(32)
        await self.database.create({'token': hashlib.sha256(token.encode()).hexdigest(), 'user_id': user.id})
        return token

    async def read_token(self, token, user_manager):
        return await super().read_token(hashlib.sha256(token.encode()).hexdigest() if token else None, user_manager)

    async def destroy_token(self, token, user):
        await super().destroy_token(hashlib.sha256(token.encode()).hexdigest(), user)


class CustomerSessionStore(SQLAlchemyAccessTokenDatabase):
    def __init__(self, db: AsyncSession, staff_token: str | None):
        super().__init__(db, AccountSession)
        self.staff_token = staff_token

    async def create(self, create_dict):
        if self.staff_token and (admin := await active_staff_username(self.session, self.staff_token)):
            account_id = create_dict['user_id']
            # The session database commits both inserts together.
            record_staff_event(self.session, admin, 'customer_signed_in', 'account', account_id, account_id=account_id)
        return await super().create(create_dict)


def get_strategy(db: Db, request: Request):
    return HashedSessionStrategy(CustomerSessionStore(db, request.cookies.get(STAFF_COOKIE)), SESSION_SECONDS)


transport = CookieTransport(cookie_name=CUSTOMER_COOKIE, cookie_max_age=SESSION_SECONDS,
                            cookie_secure=SECURE_COOKIES, cookie_httponly=True, cookie_samesite='lax')
customer_backend = AuthenticationBackend(name='customer', transport=transport, get_strategy=get_strategy)
users = FastAPIUsers[Account, UUID](get_manager, [customer_backend])
current_account = users.current_user(active=True)
CurrentAccount = Annotated[Account, Depends(current_account)]
router = APIRouter(prefix='/api/account', tags=['customer account'], dependencies=[Depends(require_csrf)])
router.include_router(users.get_register_router(AccountRead, AccountCreate), dependencies=[Depends(auth_budget)])
router.include_router(users.get_auth_router(customer_backend), dependencies=[Depends(auth_budget)])


async def require_mail():
    if not mail_configured():
        raise HTTPException(503, 'Email service is not configured yet. Contact the store for help.')


router.include_router(users.get_reset_password_router(), dependencies=[Depends(auth_budget), Depends(require_mail)])
router.include_router(users.get_verify_router(AccountRead), dependencies=[Depends(auth_budget), Depends(require_mail)])


@router.get('/csrf')
async def csrf(request: Request, response: Response):
    token = request.cookies.get(CSRF_COOKIE, '')
    try:
        csrf_signer.loads(token, max_age=SESSION_SECONDS)
    except BadSignature:
        token = csrf_signer.dumps(secrets.token_urlsafe(32))
        response.set_cookie(CSRF_COOKIE, token, max_age=SESSION_SECONDS, secure=SECURE_COOKIES,
                            httponly=False, samesite='lax')
    response.headers['Cache-Control'] = 'no-store'
    return {'csrf_cookie': CSRF_COOKIE, 'csrf_token': token}


@router.get('/me', response_model=AccountRead)
async def profile(account: CurrentAccount, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return account


@router.patch('/me', response_model=AccountRead)
async def update_profile(body: ProfileUpdate, account: CurrentAccount, db: Db):
    for key, value in body.model_dump().items():
        setattr(account, key, value)
    await db.commit()
    return account


# Authlib validates OIDC signatures, issuer, audience, state and nonce. No client
# access/refresh tokens need to be retained after exchanging the identity claim.
oauth = OAuth()
for provider, metadata in (
    ('google', 'https://accounts.google.com/.well-known/openid-configuration'),
    ('apple', 'https://appleid.apple.com/.well-known/openid-configuration'),
):
    prefix = provider.upper()
    if os.getenv(f'{prefix}_CLIENT_ID') and os.getenv(f'{prefix}_CLIENT_SECRET') and (provider != 'apple' or SECURE_COOKIES):
        oauth.register(provider, client_id=os.environ[f'{prefix}_CLIENT_ID'],
                       client_secret=os.environ[f'{prefix}_CLIENT_SECRET'], server_metadata_url=metadata,
                       client_kwargs={'scope': 'openid email profile' if provider == 'google' else 'openid email name',
                                      'token_endpoint_auth_method': 'client_secret_post'})


@router.get('/capabilities')
async def capabilities():
    return {'google': oauth.create_client('google') is not None,
            'apple': oauth.create_client('apple') is not None, 'email_delivery': mail_configured()}


# OAuth callback uses provider state/nonce rather than the form CSRF header.
oauth_router = APIRouter(prefix='/api/account/oauth', tags=['customer OAuth'])


@oauth_router.get('/{provider}/start', dependencies=[Depends(auth_budget)])
async def oauth_start(provider: str, request: Request, next: str = '/account'):
    client = oauth.create_client(provider) if provider in ('google', 'apple') else None
    if client is None:
        raise HTTPException(503, 'This sign-in provider is not configured yet.')
    request.session['return_to'] = safe_return(next)
    kwargs = {'response_mode': 'form_post'} if provider == 'apple' else {}
    return await client.authorize_redirect(request, f'{PUBLIC_URL}/api/account/oauth/{provider}/callback', **kwargs)


async def finish_oauth(provider: str, request: Request, db, manager, strategy):
    client = oauth.create_client(provider) if provider in ('google', 'apple') else None
    target = safe_return(request.session.pop('return_to', None))
    if client is None:
        raise HTTPException(503, 'This sign-in provider is not configured yet.')
    try:
        token = await client.authorize_access_token(request)
        claims = token.get('userinfo')
        if not claims or not claims.get('sub'):
            raise ValueError('Missing verified identity')
        identity = await db.scalar(select(AccountIdentity).where(
            AccountIdentity.provider == provider, AccountIdentity.subject == claims['sub']))
        if identity:
            account = await manager.get(identity.account_id)
        else:
            if claims.get('email_verified') not in (True, 'true') or not claims.get('email'):
                raise ValueError('Verified email required')
            email = claims['email'].lower()
            # Never attach a provider to an existing password account just because
            # emails match. Explicit account linking requires reauthentication.
            registration = AccountCreate(email=email, password=secrets.token_urlsafe(48))
            if await db.scalar(select(Account.id).where(Account.email == registration.email)):
                raise exceptions.UserAlreadyExists()
            # Identity and account must commit together: a failed callback must
            # never leave an orphan account that blocks a subsequent sign-in.
            password_hash = await run_in_threadpool(manager.password_helper.hash, registration.password)
            account = Account(email=registration.email, hashed_password=password_hash,
                              is_active=True, is_superuser=False, is_verified=True)
            db.add(account)
            await db.flush()
            db.add(AccountIdentity(account_id=account.id, provider=provider, subject=claims['sub']))
            await db.commit()
        if not account.is_active:
            raise ValueError('Inactive account')
        response = await customer_backend.login(strategy, account)
        response.status_code = 303
        response.headers['Location'] = target
        return response
    except (OAuthError, ValueError, exceptions.UserAlreadyExists, exceptions.UserNotExists, IntegrityError):
        await db.rollback()
        return RedirectResponse('/auth?error=provider&next=' + quote(target), status_code=303)


@oauth_router.get('/{provider}/callback')
async def oauth_callback(provider: str, request: Request, db: Db,
                         manager=Depends(get_manager), strategy=Depends(get_strategy)):
    return await finish_oauth(provider, request, db, manager, strategy)


@oauth_router.post('/apple/callback')
async def apple_callback(request: Request, db: Db,
                         manager=Depends(get_manager), strategy=Depends(get_strategy)):
    return await finish_oauth('apple', request, db, manager, strategy)
