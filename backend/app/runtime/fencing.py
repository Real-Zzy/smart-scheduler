"""Durable turn ownership; a reclaimed worker cannot publish or prepare a write."""

from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Message
from app.integrations.cal.errors import AuthorizationFailure


@dataclass(frozen=True)
class TurnLease:
    message_id: UUID
    session_id: UUID
    token: str


turn_lease: ContextVar[TurnLease | None] = ContextVar("turn_lease", default=None)


async def require_turn(db: AsyncSession, lease: TurnLease | None) -> Message | None:
    if lease is None:
        return None
    message = await db.scalar(
        select(Message)
        .where(Message.id == lease.message_id, Message.session_id == lease.session_id)
        .with_for_update()
    )
    if (
        message is None
        or not message.details.get("processing")
        or message.details.get("lease_token") != lease.token
    ):
        raise AuthorizationFailure()
    return message
