from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, or_, select
from app.accounts import Db
from app.audit import record_staff_event
from app.staff_sessions import get_current_admin
from app.models import Account, AccountAdminEvent, AccountSession

router = APIRouter(prefix='/api/admin/customers', tags=['customer administration'], dependencies=[Depends(get_current_admin)])
Admin = Annotated[str, Depends(get_current_admin)]


def public_customer(row):
    return {key: getattr(row, key) for key in ('id', 'email', 'first_name', 'last_name', 'phone', 'is_active', 'is_verified', 'created_at')}


@router.get('')
async def customers(db: Db, q: str = Query('', max_length=200), offset: int = Query(0, ge=0)):
    query = select(Account)
    if q.strip():
        value = f'%{q.strip()}%'
        query = query.where(or_(Account.email.ilike(value), Account.first_name.ilike(value), Account.last_name.ilike(value), Account.phone.ilike(value)))
    rows = (await db.scalars(query.order_by(Account.created_at.desc(), Account.id).offset(offset).limit(50))).all()
    return [public_customer(row) for row in rows]


@router.get('/{account_id}')
async def details(account_id: UUID, db: Db, admin: Admin):
    row = await db.get(Account, account_id)
    if row is None:
        raise HTTPException(404, 'Клієнта не знайдено')
    history = (await db.scalars(select(AccountAdminEvent).where(AccountAdminEvent.account_id == account_id).order_by(AccountAdminEvent.id.desc()))).all()
    record_staff_event(db, admin, 'viewed', 'account', account_id, account_id=account_id)
    await db.commit()
    return {**public_customer(row), 'history': [{'id': e.id, 'actor': e.actor, 'active': e.active, 'reason': e.reason, 'created_at': e.created_at} for e in history]}


class AccessChange(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    active: bool
    expected_active: bool
    reason: str = Field(min_length=1, max_length=2000)


@router.patch('/{account_id}/access')
async def change_access(account_id: UUID, body: AccessChange, db: Db, admin: Admin):
    row = await db.scalar(select(Account).where(Account.id == account_id).with_for_update())
    if row is None:
        raise HTTPException(404, 'Клієнта не знайдено')
    if row.is_active != body.expected_active:
        raise HTTPException(409, 'Стан клієнта змінився. Оновіть сторінку.')
    if row.is_active != body.active:
        record_staff_event(db, admin, 'updated', 'account', account_id, account_id=account_id,
                           changes={'is_active': [row.is_active, body.active]})
        row.is_active = body.active
        await db.execute(delete(AccountSession).where(AccountSession.user_id == account_id))
        db.add(AccountAdminEvent(account_id=account_id, actor=admin, active=body.active, reason=body.reason))
        await db.commit()
    return public_customer(row)
