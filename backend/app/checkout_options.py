"""Owner-configured methods. Empty until delivery pricing and payment are chosen.

Only an explicitly configured fixed delivery fee and manual payment are supported
here. Live carrier quotes and online payment providers require separate adapters.
"""
import hashlib
import os
from decimal import Decimal
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


class DeliveryMethod(BaseModel):
    model_config = ConfigDict(extra='forbid')
    code: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=100)
    provider: Literal['novaposhta']
    kind: Literal['courier', 'branch', 'locker']
    fee: Decimal = Field(ge=0, le=999999.99, decimal_places=2)


class PaymentMethod(BaseModel):
    model_config = ConfigDict(extra='forbid')
    code: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=100)
    processing: Literal['manual']


class CheckoutOptions(BaseModel):
    model_config = ConfigDict(extra='forbid')
    delivery: list[DeliveryMethod] = []
    payment: list[PaymentMethod] = []


def get_options():
    raw = os.getenv('CHECKOUT_METHODS_JSON', '').strip()
    return CheckoutOptions.model_validate_json(raw) if raw else CheckoutOptions()


def public_options():
    options = get_options()
    data = options.model_dump(mode='json')
    data['revision'] = hashlib.sha256(options.model_dump_json().encode()).hexdigest()
    data['ready'] = bool(options.delivery and options.payment)
    return data


def resolve_options(payload):
    options = public_options()
    if not options['ready']:
        raise HTTPException(503, 'Оформлення тимчасово недоступне: магазин ще налаштовує вартість доставки та спосіб оплати. Кошик збережено.')
    if payload.options_revision != options['revision']:
        raise HTTPException(409, 'Умови доставки або оплати змінилися. Оновіть оформлення.')
    delivery = next((item for item in options['delivery'] if item['code'] == payload.delivery_method), None)
    payment = next((item for item in options['payment'] if item['code'] == payload.payment_method), None)
    if delivery is None or payment is None:
        raise HTTPException(422, 'Оберіть доступні способи доставки та оплати')
    if not payload.delivery_city or not payload.delivery_destination:
        raise HTTPException(422, 'Вкажіть населений пункт і адресу / номер відділення чи поштомата')
    return delivery, payment
