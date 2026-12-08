from collections import Counter
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.accounts import CurrentAccount, Db, require_csrf
from app.staff_sessions import get_current_admin
from app.audit import record_staff_event
from app.checkout_options import public_options, resolve_options
from app.database import get_db
from app.models import Order, OrderEvent, Product
from app.orders import change_status, display_status
from app.schemas import CheckoutRequest

router = APIRouter(prefix='/api', tags=['account checkout'])
TransactionDb = Annotated[AsyncSession, Depends(get_db, use_cache=False)]
Admin = Annotated[str, Depends(get_current_admin)]


@router.get('/checkout/options')
async def options(account: CurrentAccount):
    return public_options()


@router.post('/checkout/quote', dependencies=[Depends(require_csrf)])
async def quote(body: CheckoutRequest, account: CurrentAccount, db: Db):
    delivery, payment = resolve_options(body)
    quantities = Counter()
    for item in body.items:
        quantities[item.product_id] += item.quantity
    products = (await db.scalars(select(Product).where(Product.id.in_(quantities)))).all()
    if len(products) != len(quantities) or any(quantities[p.id] > min(p.stock, 100) for p in products):
        raise HTTPException(409, 'Перевірте кошик: один із товарів або потрібна кількість недоступні.')
    items = [{'product_id': p.id, 'name': p.name, 'quantity': quantities[p.id],
              'price': str(p.discount_price if p.discount_price is not None else p.price)} for p in products]
    subtotal = sum((Decimal(item['price']) * item['quantity'] for item in items), Decimal('0'))
    return {'items': items, 'subtotal': str(subtotal), 'delivery_amount': delivery['fee'],
            'total_amount': str(subtotal + Decimal(delivery['fee'])), 'currency': 'UAH'}


def brief(order):
    return {'id': order.id, 'status': display_status(order.status), 'payment_status': order.payment_status,
            'total_amount': order.total_amount, 'created_at': order.created_at}


@router.get('/account/orders')
async def orders(account: CurrentAccount, db: Db, offset: int = Query(0, ge=0)):
    return [brief(row) for row in (await db.scalars(select(Order).where(Order.account_id == account.id)
            .order_by(Order.id.desc()).offset(offset).limit(50))).all()]


async def details(db, order_id, account_id=None):
    query = select(Order).where(Order.id == order_id).options(selectinload(Order.customer), selectinload(Order.items))
    if account_id:
        query = query.where(Order.account_id == account_id)
    order = await db.scalar(query)
    if not order:
        raise HTTPException(404, 'Замовлення не знайдено')
    events = (await db.scalars(select(OrderEvent).where(OrderEvent.order_id == order_id).order_by(OrderEvent.id))).all()
    return {**brief(order), 'account_id': order.account_id,
        'contact': {key: getattr(order.customer, key) for key in ('first_name', 'last_name', 'phone', 'email')},
        'delivery': order.delivery_snapshot, 'delivery_amount': order.delivery_amount,
        'payment_method': order.payment_method,
        'items': [{'product_id': i.product_id, 'name': i.product_name or f'Товар #{i.product_id} (попереднє замовлення)',
                   'quantity': i.quantity, 'price': i.price_at_purchase} for i in order.items],
        'history': [{'id': e.id, 'status': display_status(e.status), 'note': e.note, 'created_at': e.created_at,
                     'actor': e.actor if account_id is None else ('Магазин' if e.actor.startswith('admin') else 'Клієнт')} for e in events]}


@router.get('/account/orders/{order_id}')
async def customer_order(order_id: int, account: CurrentAccount, db: Db):
    return await details(db, order_id, account.id)


@router.post('/account/orders/{order_id}/cancel', dependencies=[Depends(require_csrf)])
async def cancel_order(order_id: int, account: CurrentAccount, db: TransactionDb):
    return await change_status(db, order_id, 'скасовано', actor=f'customer:{account.id}', account_id=account.id)


@router.get('/admin/orders/{order_id}')
async def admin_order(order_id: int, admin: Admin, db: Db):
    order = await details(db, order_id)
    record_staff_event(db, admin, 'viewed', 'order', order_id, account_id=order['account_id'])
    await db.commit()
    return order
