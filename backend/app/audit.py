"""Add whitelisted staff events to the existing transaction."""
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import StaffAuditEvent

AuditAction = Literal['published', 'updated', 'deleted', 'status_changed', 'status_overridden',
                      'message_sent', 'viewed', 'customer_signed_in']
AuditResource = Literal['product', 'category', 'platform', 'gallery', 'order', 'repair', 'conversation', 'account']


def field_changes(before: dict, after: dict) -> dict:
    return {name: [before[name], value] for name, value in after.items() if before[name] != value}


def record_staff_event(db: AsyncSession, actor: str, action: AuditAction, resource_type: AuditResource,
                       resource_id: int | UUID, *, resource_label: str | None = None,
                       account_id: UUID | None = None, changes: dict | None = None) -> None:
    db.add(StaffAuditEvent(
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        resource_label=resource_label,
        account_id=account_id,
        changes=jsonable_encoder(changes, custom_encoder={Decimal: str}),
    ))
