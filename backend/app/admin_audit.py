"""Staff-only read access to the audit journal."""
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel
from sqlalchemy import or_, select

from app.accounts import Db
from app.audit import AuditAction, AuditResource
from app.models import Account, StaffAuditEvent
from app.staff_sessions import get_current_admin

router = APIRouter(prefix='/api/admin', tags=['staff audit'], dependencies=[Depends(get_current_admin)])


class StaffAuditItem(BaseModel):
    id: int
    created_at: datetime
    actor: str
    action: AuditAction
    resource_type: AuditResource
    resource_id: str
    resource_label: str | None
    account_id: UUID | None
    account_email: str | None
    changes: dict | None


class StaffAuditPage(BaseModel):
    items: list[StaffAuditItem]
    next_before: int | None


@router.get('/audit')
async def list_staff_events(
    response: Response,
    db: Db,
    before: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
    resource: AuditResource | None = None,
    action: AuditAction | None = None,
    search: Annotated[str, Query(max_length=120)] = '',
) -> StaffAuditPage:
    response.headers['Cache-Control'] = 'no-store'
    event = StaffAuditEvent
    query = select(event, Account.email).outerjoin(Account, Account.id == event.account_id)
    if before is not None:
        query = query.where(event.id < before)
    if resource is not None:
        query = query.where(event.resource_type == resource)
    if action is not None:
        query = query.where(event.action == action)
    if term := search.strip():
        query = query.where(or_(
            event.actor.icontains(term, autoescape=True),
            event.resource_id == term,
            event.resource_label.icontains(term, autoescape=True),
            Account.email.icontains(term, autoescape=True),
        ))
    page_size = 30
    rows = (await db.execute(query.order_by(event.id.desc()).limit(page_size + 1))).all()
    return StaffAuditPage(
        items=[StaffAuditItem(
            id=row.id, created_at=row.created_at, actor=row.actor, action=row.action,
            resource_type=row.resource_type, resource_id=row.resource_id, resource_label=row.resource_label,
            account_id=row.account_id, account_email=email, changes=row.changes,
        ) for row, email in rows[:page_size]],
        next_before=rows[page_size - 1][0].id if len(rows) > page_size else None,
    )
