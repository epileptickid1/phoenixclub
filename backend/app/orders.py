"""Transactional checkout and inventory handling (PostgreSQL)."""
import hashlib
import json
from collections import Counter
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select, text

from app.audit import record_staff_event
from app.models import Customer, Order, OrderItem, Product, OrderEvent
from app.checkout_options import resolve_options


def checkout_result(order):
    return {'status': 'success', 'order_id': order.id, 'total_amount': str(order.total_amount),
            'message': 'Замовлення успішно створено'}


async def checkout(db, payload, checkout_key, account_id):
    quantities = Counter()
    for item in payload.items:
        quantities[item.product_id] += item.quantity
    if any(q > 100 for q in quantities.values()):
        raise HTTPException(422, 'Максимум 100 одиниць одного товару')
    normalized = payload.model_dump(mode='json', exclude={'items'})
    normalized['items'] = sorted(quantities.items())
    normalized['account_id'] = str(account_id)
    digest = hashlib.sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()
    async with db.begin():
        # Serialize retries even before an order exists; the unique key is a second safeguard.
        await db.execute(text('SELECT pg_advisory_xact_lock(:key)'),
                         {'key': int.from_bytes(hashlib.sha256(checkout_key.encode()).digest()[:8], signed=True)})
        existing = await db.scalar(select(Order).where(Order.checkout_key == checkout_key))
        if existing:
            if existing.account_id != account_id or existing.request_hash != digest:
                raise HTTPException(409, 'Ключ замовлення вже використано для іншого кошика')
            return checkout_result(existing)
        delivery, payment = resolve_options(payload)
        products = (await db.scalars(select(Product).where(Product.id.in_(quantities))
                                    .order_by(Product.id).with_for_update())).all()
        if len(products) != len(quantities):
            raise HTTPException(409, 'Один із товарів більше недоступний')
        items = []
        total = Decimal('0.00')
        for product in products:
            quantity = quantities[product.id]
            if product.stock < quantity:
                raise HTTPException(409, f'Недостатньо товару: {product.name}. Доступно: {product.stock}')
            price = product.discount_price if product.discount_price is not None else product.price
            total += price * quantity
            product.stock -= quantity
            items.append(OrderItem(product_id=product.id, product_name=product.name, quantity=quantity, price_at_purchase=price))
        delivery_amount = Decimal(delivery['fee'])
        total += delivery_amount
        if payload.expected_total is not None and payload.expected_total != total:
            raise HTTPException(409, 'Ціна змінилася. Перевірте актуальну суму перед підтвердженням.')
        if total > Decimal('99999999.99'):
            raise HTTPException(422, 'Сума замовлення перевищує допустиму')
        # Customer is a contact snapshot for this order, not an account identified by phone.
        # This avoids duplicate-phone lookup failures and preserves past contact information.
        customer = Customer(**payload.model_dump(include={'first_name', 'last_name', 'phone', 'email'}))
        order = Order(customer=customer, status='новий', total_amount=total, items=items,
                      checkout_key=checkout_key, request_hash=digest, inventory_reserved=True,
                      account_id=account_id, delivery_amount=delivery_amount,
                      delivery_snapshot={**delivery, 'city': payload.delivery_city, 'destination': payload.delivery_destination},
                      payment_method=payment['label'], payment_status='unpaid')
        db.add(order)
        await db.flush()
        db.add(OrderEvent(order_id=order.id, actor=f'customer:{account_id}', status='новий', note='Замовлення створено'))
        result = checkout_result(order)
    return result


TRANSITIONS = {
    'новий': {'підтверджено', 'скасовано'},
    'pending': {'підтверджено', 'скасовано'},
    'підтверджено': {'відправлено', 'скасовано'},
    'відправлено': {'виконано'},
    'виконано': set(), 'скасовано': set(),
}

LEGACY_STATUSES = {'pending': 'новий', 'paid': 'підтверджено', 'shipped': 'відправлено',
                   'completed': 'виконано', 'cancelled': 'скасовано'}


def display_status(status):
    return LEGACY_STATUSES.get(status, status)


async def change_status(db, order_id, new_status, actor='admin', account_id=None):
    async with db.begin():
        query = select(Order).where(Order.id == order_id)
        if account_id:
            query = query.where(Order.account_id == account_id)
        order = await db.scalar(query.with_for_update())
        if not order:
            raise HTTPException(404, 'Замовлення не знайдено')
        current_status = display_status(order.status)
        if new_status == current_status:
            return {'status': 'success', 'order_id': order.id, 'new_status': current_status}
        if new_status not in TRANSITIONS.get(current_status, set()):
            raise HTTPException(409, 'Недопустима зміна статусу замовлення')
        staff = actor.removeprefix('admin:') if actor.startswith('admin:') else None
        if new_status == 'скасовано' and order.inventory_reserved:
            items = (await db.scalars(select(OrderItem).where(OrderItem.order_id == order.id))).all()
            products = (await db.scalars(select(Product).where(Product.id.in_([i.product_id for i in items]))
                                        .order_by(Product.id).with_for_update())).all()
            by_id = {p.id: p for p in products}
            for item in items:
                product = by_id[item.product_id]
                previous_stock = product.stock
                product.stock += item.quantity
                if staff:
                    record_staff_event(db, staff, 'updated', 'product', product.id, resource_label=product.name,
                                       changes={'stock': [previous_stock, product.stock], 'order_id': [None, order.id]})
            order.inventory_reserved = False
        order.status = new_status
        db.add(OrderEvent(order_id=order.id, actor=actor, status=new_status, note='Статус замовлення оновлено'))
        if staff:
            record_staff_event(db, staff, 'status_changed', 'order', order.id,
                               account_id=order.account_id, changes={'status': [current_status, new_status]})
    return {'status': 'success', 'order_id': order.id, 'new_status': order.status}
