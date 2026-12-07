from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import SECRET_KEY
from app.database import get_db
from app.models import Product
from app.staff_sessions import get_current_admin

router = APIRouter(prefix='/api/admin/prices', tags=['catalog administration'],
                   dependencies=[Depends(get_current_admin)])
signer = URLSafeTimedSerializer(SECRET_KEY, salt='catalog-price-preview')
Db = Annotated[AsyncSession, Depends(get_db)]


class Selection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ids: Annotated[list[Annotated[int, Field(gt=0)]], Field(min_length=1, max_length=100)]
    percent: Annotated[Decimal, Field(ge=-100, max_digits=8, decimal_places=2)]


class Approval(BaseModel):
    model_config = ConfigDict(extra='forbid')
    preview: Annotated[str, Field(min_length=1, max_length=32768)]


def adjusted(value, factor):
    if value is None:
        return None
    new = (value * factor).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    if new > Decimal('99999999.99'):
        raise HTTPException(422, 'Після зміни ціна перевищить допустиму суму.')
    return str(new)


async def products(db, ids, lock=False):
    query = select(Product).where(Product.id.in_(ids)).order_by(Product.id)
    if lock:
        query = query.with_for_update()
    rows = (await db.scalars(query)).all()
    if len(rows) != len(ids):
        raise HTTPException(409, 'Список товарів змінився. Перегляньте вибір.')
    return rows


def prices(product):
    return [str(product.price), str(product.discount_price) if product.discount_price is not None else None]


@router.post('/preview')
async def preview(selection: Selection, db: Db):
    if len(set(selection.ids)) != len(selection.ids):
        raise HTTPException(422, 'Товар має бути у списку лише один раз.')
    factor = 1 + selection.percent / 100
    rows, changes = [], []
    for item in await products(db, selection.ids):
        before = prices(item)
        after = [adjusted(item.price, factor), adjusted(item.discount_price, factor)]
        rows.append({'id': item.id, 'name': item.name, 'before': before, 'after': after})
        changes.append([item.id, before, after])
    return {'items': rows, 'preview': signer.dumps(changes)}


@router.post('/apply')
async def apply(approval: Approval, db: Db):
    try:
        changes = signer.loads(approval.preview, max_age=600)
    except BadSignature:
        raise HTTPException(409, 'Час попереднього перегляду минув. Перерахуйте ціни.')
    async with db.begin():
        rows = await products(db, [change[0] for change in changes], lock=True)
        # Retrying a committed operation after a lost HTTP response is safe.
        if all(prices(item) == after for item, (_, _, after) in zip(rows, changes, strict=True)):
            return {'count': len(rows)}
        if any(prices(item) != before for item, (_, before, _) in zip(rows, changes, strict=True)):
            raise HTTPException(409, 'Ціни змінилися після перегляду. Перерахуйте їх перед підтвердженням.')
        for item, (_, _, after) in zip(rows, changes, strict=True):
            item.price = Decimal(after[0])
            item.discount_price = Decimal(after[1]) if after[1] is not None else None
    return {'count': len(rows)}
