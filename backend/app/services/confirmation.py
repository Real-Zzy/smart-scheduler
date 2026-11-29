"""Trusted application confirmation events, shared by text and future UI adapters."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.approval import approves
from app.db.models import Action
from app.domain.actions import payload_hash
from app.domain.enums import ActionState
from app.integrations.cal.errors import AuthorizationFailure
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
from app.runtime.fencing import require_turn, turn_lease
from app.schemas.agent import UserTurn
from app.schemas.scheduling import PreparedOperation


@dataclass(frozen=True)
class ApprovalEvent:
    event_id: UUID
    action_id: UUID
    payload_hash: str
    source: Literal["text", "button"]

    @classmethod
    def user_text(cls, turn: UserTurn, pending: PreparedOperation) -> "ApprovalEvent":
        if not approves(turn.text, str(pending.action_id), pending.kind.value):
            raise AuthorizationFailure()
        return cls(turn.request_id, pending.action_id, pending.payload_hash, "text")

    @classmethod
    def trusted_button(cls, event_id: UUID, pending: PreparedOperation) -> "ApprovalEvent":
        # Only a trusted server adapter may construct this after resolving the user
        # session and exact displayed action. No public HTTP endpoint exists yet.
        return cls(event_id, pending.action_id, pending.payload_hash, "button")


class ConfirmationService:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.sessions = sessions

    async def confirm(
        self, pending: PreparedOperation, task_id: UUID, event: ApprovalEvent
    ) -> bool:
        if event.action_id != pending.action_id or event.payload_hash != pending.payload_hash:
            return False
        async with self.sessions() as db, db.begin():
            owner = await ConversationRepository(db).get(pending.session_id, pending.mode)
            if owner is None or owner.archived_at:
                return False
            await db.refresh(owner, with_for_update=True)
            await require_turn(db, turn_lease.get())
            task = await ConversationRepository(db).get_task(
                task_id, pending.session_id, pending.mode
            )
            action = await ActionRepository(db).get(
                pending.action_id, pending.session_id, pending.mode
            )
            if (
                task is None
                or action is None
                or task.parameters.get("agent_state", {}).get("pending")
                != pending.model_dump(mode="json")
            ):
                return False
            if (
                action.kind != pending.kind
                or action.payload_hash != pending.payload_hash
                or payload_hash(action.payload) != pending.payload_hash
            ):
                return False
            eligible = list(
                await db.scalars(
                    select(Action.id).where(
                        Action.session_id == pending.session_id,
                        Action.mode == pending.mode,
                        Action.state == ActionState.PENDING,
                    )
                )
            )
            if eligible != [action.id]:
                return False
            if not await ActionRepository(db).confirm(
                action.id,
                pending.session_id,
                pending.mode,
                action.payload,
                explicit_authorization=True,
            ):
                return False
            action.confirmation_evidence = {
                "explicit_authorization": True,
                "source": event.source,
                "event_id": str(event.event_id),
            }
            return True
