from typing import Annotated, get_args

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.staff_sessions import get_current_admin
from app.database import get_db
from app.models import Order
from app.orders import display_status
from app.schemas import OrderStatus

router = APIRouter(
    prefix='/api/admin',
    tags=['admin order statistics'],
    dependencies=[Depends(get_current_admin)],
)
Db = Annotated[AsyncSession, Depends(get_db)]


class OrderStatusCount(BaseModel):
    status: OrderStatus
    count: int = Field(ge=0)


class OrderStatusSummary(BaseModel):
    total: int = Field(ge=0)
    by_status: list[OrderStatusCount]


@router.get('/order-status-summary')
async def order_status_summary(response: Response, db: Db) -> OrderStatusSummary:
    rows = await db.execute(select(Order.status, func.count()).group_by(Order.status))
    counts = dict.fromkeys(get_args(OrderStatus), 0)
    for status, count in rows:
        counts[display_status(status)] += count

    response.headers['Cache-Control'] = 'no-store'
    return OrderStatusSummary(
        total=sum(counts.values()),
        by_status=[OrderStatusCount(status=status, count=count) for status, count in counts.items()],
    )
