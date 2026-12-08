"""Customer-owned chat and repair workflow; staff messages represent the store."""
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.accounts import CurrentAccount, Db, require_csrf
from app.audit import field_changes, record_staff_event
from app.staff_sessions import get_current_admin
from app.models import Account, Customer, RepairEvent, RepairRequest, StoreMessage
from app.rate_limits import limiter
from app.repair_feed import repair_committed

router = APIRouter(prefix='/api', tags=['store support'])
Admin = Annotated[str, Depends(get_current_admin)]


class MessageBody(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=4000)


def message_data(message):
    return {'id': message.id, 'sender': message.sender, 'body': message.body, 'created_at': message.created_at}


async def messages(db, account_id, before):
    query = select(StoreMessage).where(StoreMessage.account_id == account_id)
    if before:
        query = query.where(StoreMessage.id < before)
    rows = (await db.scalars(query.order_by(StoreMessage.id.desc()).limit(51))).all()
    return {'messages': [message_data(row) for row in reversed(rows[:50])],
            'next_before': rows[49].id if len(rows) > 50 else None}


@router.get('/account/chat')
async def customer_messages(account: CurrentAccount, db: Db, before: int | None = Query(None, ge=1)):
    return await messages(db, account.id, before)


@router.post('/account/chat', dependencies=[Depends(require_csrf)], status_code=201)
@limiter.limit('30/minute')
async def customer_message(request: Request, body: MessageBody, account: CurrentAccount, db: Db):
    message = StoreMessage(account_id=account.id, sender='customer', body=body.body)
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message_data(message)


@router.get('/admin/conversations')
async def conversations(admin: Admin, db: Db, offset: int = Query(0, ge=0)):
    # An account is the conversation identity: exactly one conversation per user.
    rows = (await db.scalars(select(Account).order_by(Account.created_at.desc(), Account.id).offset(offset).limit(50))).all()
    return [{'account_id': row.id, 'name': f'{row.first_name} {row.last_name}'.strip(), 'email': row.email} for row in rows]


async def require_account(db, account_id):
    if not await db.get(Account, account_id):
        raise HTTPException(404, 'Обліковий запис не знайдено')


@router.get('/admin/conversations/{account_id}')
async def store_messages(account_id: UUID, admin: Admin, db: Db, before: int | None = Query(None, ge=1)):
    await require_account(db, account_id)
    conversation = await messages(db, account_id, before)
    if before is None:
        record_staff_event(db, admin, 'viewed', 'conversation', account_id, account_id=account_id)
        await db.commit()
    return conversation


@router.post('/admin/conversations/{account_id}', status_code=201)
async def store_message(account_id: UUID, body: MessageBody, admin: Admin, db: Db):
    await require_account(db, account_id)
    message = StoreMessage(account_id=account_id, sender='store', body=body.body)
    db.add(message)
    await db.flush()
    record_staff_event(db, admin, 'message_sent', 'conversation', message.id, account_id=account_id)
    await db.commit()
    await db.refresh(message)
    return message_data(message)


class RepairCreate(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    device_name: str = Field(min_length=1, max_length=255)
    issue_description: str = Field(min_length=1, max_length=5000)
    call_me: bool = False
    phone: str = Field(default='', max_length=20, pattern=r'^[+0-9 ()-]*$')


class RepairChange(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    status: Literal['accepted', 'rejected', 'in_transit_to_center', 'under_repair', 'in_transit_to_customer', 'delivered', 'cancelled']
    estimated_cost: Decimal | None = Field(None, ge=0, le=99999999.99, max_digits=10, decimal_places=2)
    note: str = Field(default='', max_length=2000)
    revision: int = Field(ge=0)


class QuoteApproval(BaseModel):
    model_config = ConfigDict(extra='forbid')
    revision: int = Field(ge=0)


class QuoteRevision(QuoteApproval):
    estimated_cost: Decimal = Field(ge=0, le=99999999.99, max_digits=10, decimal_places=2)
    note: str = Field(min_length=1, max_length=2000)


class RepairOverride(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    status: Literal['under_review', 'accepted', 'rejected', 'in_transit_to_center', 'under_repair', 'in_transit_to_customer', 'delivered', 'cancelled']
    note: str = Field(min_length=1, max_length=2000)
    revision: int = Field(ge=0)


STATUS_LABELS = {'under_review': 'На розгляді', 'accepted': 'Прийнято', 'rejected': 'Відхилено',
                 'in_transit_to_center': 'У дорозі до сервісу', 'under_repair': 'У ремонті',
                 'in_transit_to_customer': 'У дорозі до клієнта', 'delivered': 'Доставлено', 'cancelled': 'Скасовано'}


NEXT = {'under_review': {'accepted', 'rejected', 'cancelled'}, 'accepted': {'in_transit_to_center', 'cancelled'},
        'in_transit_to_center': {'under_repair'}, 'under_repair': {'in_transit_to_customer'},
        'in_transit_to_customer': {'delivered'}}


def repair_data(repair):
    return {key: getattr(repair, key) for key in ('id', 'account_id', 'device_name', 'issue_description', 'status',
             'estimated_cost', 'call_me', 'quote_approved', 'revision', 'created_at', 'updated_at')}


def record(db, repair, actor, note):
    db.add(RepairEvent(repair_id=repair.id, actor=actor, status=repair.status,
                       quoted_cost=repair.estimated_cost, note=note))


async def commit_repair(db, repair):
    await db.commit()
    repair_committed(repair.id)
    await db.refresh(repair)


@router.post('/account/repairs', status_code=201, dependencies=[Depends(require_csrf)])
@limiter.limit('10/minute')
async def create_repair(request: Request, body: RepairCreate, account: CurrentAccount, db: Db):
    if body.call_me and len(''.join(filter(str.isdigit, body.phone))) < 7:
        raise HTTPException(422, 'Вкажіть номер телефону для дзвінка')
    contact = Customer(first_name=account.first_name or '-', last_name=account.last_name or '-',
                       phone=body.phone or account.phone or None, email=account.email)
    repair = RepairRequest(customer=contact, account_id=account.id, device_name=body.device_name,
                            issue_description=body.issue_description, call_me=body.call_me, status='under_review')
    db.add(repair)
    await db.flush()
    record(db, repair, f'customer:{account.id}', 'Заявку створено' + ('; клієнт просить зателефонувати' if body.call_me else ''))
    await db.commit()
    return repair_data(repair)


@router.get('/account/repairs')
async def customer_repairs(account: CurrentAccount, db: Db, offset: int = Query(0, ge=0)):
    return [repair_data(row) for row in (await db.scalars(select(RepairRequest).where(
        RepairRequest.account_id == account.id).order_by(RepairRequest.id.desc()).offset(offset).limit(50))).all()]


async def repair_details(db, repair_id, account_id=None):
    query = select(RepairRequest).options(selectinload(RepairRequest.customer)).where(RepairRequest.id == repair_id)
    if account_id:
        query = query.where(RepairRequest.account_id == account_id)
    repair = await db.scalar(query)
    if not repair:
        raise HTTPException(404, 'Заявку не знайдено')
    events = (await db.scalars(select(RepairEvent).where(RepairEvent.repair_id == repair_id).order_by(RepairEvent.id))).all()
    return {**repair_data(repair), 'phone': repair.customer.phone,
            'history': [{'id': e.id, 'actor': e.actor if account_id is None else ('Магазин' if e.actor.startswith('admin:') else 'Клієнт'),
                         'status': e.status, 'note': e.note, 'quoted_cost': e.quoted_cost, 'created_at': e.created_at} for e in events]}


@router.get('/account/repairs/{repair_id}')
async def customer_repair(repair_id: int, account: CurrentAccount, db: Db):
    return await repair_details(db, repair_id, account.id)


@router.post('/account/repairs/{repair_id}/approve', dependencies=[Depends(require_csrf)])
async def approve_quote(repair_id: int, body: QuoteApproval, account: CurrentAccount, db: Db):
    repair = await db.scalar(select(RepairRequest).where(RepairRequest.id == repair_id,
                            RepairRequest.account_id == account.id).with_for_update())
    if not repair:
        raise HTTPException(404, 'Заявку не знайдено')
    if repair.status not in ('accepted', 'in_transit_to_center', 'under_repair') or repair.estimated_cost is None or repair.revision != body.revision:
        raise HTTPException(409, 'Оновіть заявку та перевірте актуальну пропозицію')
    if not repair.quote_approved:
        repair.quote_approved = True
        repair.revision += 1
        record(db, repair, f'customer:{account.id}', 'Клієнт погодив актуальну ціну ремонту')
        await commit_repair(db, repair)
    return repair_data(repair)


@router.get('/admin/repairs')
async def admin_repairs(admin: Admin, db: Db, offset: int = Query(0, ge=0), status: str | None = Query(None, max_length=50)):
    query = select(RepairRequest).options(selectinload(RepairRequest.customer))
    if status:
        query = query.where(RepairRequest.status == status)
    rows = (await db.scalars(query.order_by(RepairRequest.id.desc()).offset(offset).limit(50))).all()
    return [{**repair_data(row), 'customer_name': f'{row.customer.first_name} {row.customer.last_name}'.strip(),
             'customer_email': row.customer.email, 'phone': row.customer.phone} for row in rows]


@router.get('/admin/repairs/{repair_id}')
async def admin_repair(repair_id: int, admin: Admin, db: Db):
    repair = await repair_details(db, repair_id)
    record_staff_event(db, admin, 'viewed', 'repair', repair_id, account_id=repair['account_id'])
    await db.commit()
    return repair


@router.patch('/admin/repairs/{repair_id}')
async def change_repair(repair_id: int, body: RepairChange, admin: Admin, db: Db):
    repair = await db.scalar(select(RepairRequest).where(RepairRequest.id == repair_id).with_for_update())
    if not repair:
        raise HTTPException(404, 'Заявку не знайдено')
    if repair.revision != body.revision or body.status not in NEXT.get(repair.status, set()):
        raise HTTPException(409, 'Недопустимий перехід або заявка змінилася. Оновіть сторінку.')
    if body.status == 'accepted' and body.estimated_cost is None:
        raise HTTPException(422, 'Для прийняття заявки вкажіть запропоновану ціну')
    if body.status != 'accepted' and body.estimated_cost is not None:
        raise HTTPException(422, 'Зміну погодженої ціни ще не підтримано')
    if body.status in ('in_transit_to_center', 'under_repair', 'in_transit_to_customer') and not repair.quote_approved:
        raise HTTPException(409, 'Роботу призупинено до погодження клієнтом актуальної ціни')
    if body.status in ('rejected', 'cancelled') and not body.note:
        raise HTTPException(422, 'Вкажіть причину; для скасування — звернення клієнта телефоном')
    original = {field: getattr(repair, field) for field in ('status', 'estimated_cost', 'quote_approved')}
    repair.status = body.status
    repair.revision += 1
    if body.status == 'accepted':
        if repair.estimated_cost != body.estimated_cost:
            repair.quote_approved = False
        repair.estimated_cost = body.estimated_cost
    changes = field_changes(original, {field: getattr(repair, field) for field in original})
    record_staff_event(db, admin, 'status_changed', 'repair', repair.id, account_id=repair.account_id, changes=changes)
    record(db, repair, f'admin:{admin}', body.note or 'Статус оновлено магазином')
    if repair.account_id:
        labels = {'accepted': 'Прийнято. Погодьте ціну в розділі ремонту перед відправленням пристрою',
                  'rejected': 'Відхилено', 'cancelled': 'Скасовано', 'in_transit_to_center': 'У дорозі до сервісу',
                  'under_repair': 'У ремонті', 'in_transit_to_customer': 'У дорозі до клієнта', 'delivered': 'Доставлено'}
        text = f'Ремонт #{repair.id}: {labels[body.status]}.'
        if body.status == 'accepted':
            text += f' Запропонована вартість: {repair.estimated_cost:.2f} ₴.'
        if body.note:
            text += '\n' + body.note
        db.add(StoreMessage(account_id=repair.account_id, sender='store', body=text))
    await commit_repair(db, repair)
    return repair_data(repair)


@router.patch('/admin/repairs/{repair_id}/quote')
async def revise_quote(repair_id: int, body: QuoteRevision, admin: Admin, db: Db):
    repair = await db.scalar(select(RepairRequest).where(RepairRequest.id == repair_id).with_for_update())
    if not repair:
        raise HTTPException(404, 'Заявку не знайдено')
    if repair.revision != body.revision or repair.status not in ('accepted', 'in_transit_to_center', 'under_repair'):
        raise HTTPException(409, 'Цю пропозицію вже не можна змінити; оновіть заявку')
    if repair.estimated_cost == body.estimated_cost:
        raise HTTPException(422, 'Вартість не змінилася')
    original = {'estimated_cost': repair.estimated_cost, 'quote_approved': repair.quote_approved}
    changes = field_changes(original, {'estimated_cost': body.estimated_cost, 'quote_approved': False})
    record_staff_event(db, admin, 'updated', 'repair', repair.id, account_id=repair.account_id, changes=changes)
    repair.estimated_cost = body.estimated_cost
    repair.quote_approved = False
    repair.revision += 1
    record(db, repair, f'admin:{admin}', 'Ціну змінено; роботу призупинено до нового погодження. ' + body.note)
    if repair.account_id:
        db.add(StoreMessage(account_id=repair.account_id, sender='store',
            body=f'Ремонт #{repair.id}: нова запропонована вартість {body.estimated_cost:.2f} ₴. '
                 f'Роботу призупинено до вашого погодження в розділі ремонту. {body.note}'))
    await commit_repair(db, repair)
    return repair_data(repair)


@router.patch('/admin/repairs/{repair_id}/status-override')
async def override_repair_status(repair_id: int, body: RepairOverride, admin: Admin, db: Db):
    repair = await db.scalar(select(RepairRequest).where(RepairRequest.id == repair_id).with_for_update())
    if not repair:
        raise HTTPException(404, 'Заявку не знайдено')
    if repair.revision != body.revision:
        raise HTTPException(409, 'Заявка змінилася. Оновіть її перед ручною зміною статусу.')
    if repair.status == body.status:
        raise HTTPException(422, 'Оберіть інший статус')
    record_staff_event(db, admin, 'status_overridden', 'repair', repair.id, account_id=repair.account_id,
                       changes={'status': [repair.status, body.status]})
    previous = STATUS_LABELS.get(repair.status, repair.status)
    repair.status = body.status
    repair.revision += 1
    # Correct the recorded operational state without forging customer approval,
    # changing the price, or losing history. This also supports legacy statuses.
    note = f'Ручна зміна статусу: {previous} → {STATUS_LABELS[body.status]}. Причина: {body.note}'
    record(db, repair, f'admin:{admin}', note)
    if repair.account_id:
        db.add(StoreMessage(account_id=repair.account_id, sender='store', body=f'Ремонт #{repair.id}. {note}'))
    await commit_repair(db, repair)
    return repair_data(repair)
