"""Durable authorization primitives; no controller, HTTP execution or internal commits."""

from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import Update, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Action, OperationAttempt
from app.domain.actions import payload_hash, validate_transition
from app.domain.enums import ActionState, ActionType, Mode


class ActionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def prepare(
        self,
        task_id: UUID,
        session_id: UUID,
        mode: Mode,
        kind: ActionType,
        payload: dict[str, Any],
        expires_at: datetime,
        idempotency_key: str,
    ) -> Action:
        item = Action(
            task_id=task_id,
            session_id=session_id,
            mode=mode,
            kind=kind,
            payload=payload,
            payload_hash=payload_hash(payload),
            expires_at=expires_at,
            idempotency_key=idempotency_key,
        )
        self.db.add(item)
        await self.db.flush()
        return item

    async def get(self, action_id: UUID, session_id: UUID, mode: Mode) -> Action | None:
        return cast(
            Action | None,
            await self.db.scalar(
                select(Action).where(
                    Action.id == action_id, Action.session_id == session_id, Action.mode == mode
                )
            ),
        )

    def scoped_update(self, action_id: UUID, session_id: UUID, mode: Mode) -> Update:
        return (
            update(Action)
            .where(Action.id == action_id, Action.session_id == session_id, Action.mode == mode)
            .execution_options(synchronize_session=False)
        )

    async def confirm(
        self,
        action_id: UUID,
        session_id: UUID,
        mode: Mode,
        payload: dict[str, Any],
        *,
        explicit_authorization: bool,
    ) -> bool:
        if explicit_authorization is not True:
            raise ValueError("Explicit human authorization is required.")
        statement = (
            self.scoped_update(action_id, session_id, mode)
            .where(
                Action.state == ActionState.PENDING,
                Action.payload_hash == payload_hash(payload),
                Action.payload == payload,
                Action.expires_at > func.clock_timestamp(),
            )
            .values(
                state=ActionState.CONFIRMED,
                confirmed_at=func.clock_timestamp(),
                confirmation_evidence={"explicit_authorization": True},
            )
            .returning(Action.id)
        )
        return await self.db.scalar(statement) is not None

    async def claim(
        self, action_id: UUID, session_id: UUID, mode: Mode, payload: dict[str, Any]
    ) -> bool:
        # One conditional UPDATE is the authoritative claim, even without a Redis lock.
        statement = (
            self.scoped_update(action_id, session_id, mode)
            .where(
                Action.state == ActionState.CONFIRMED,
                Action.confirmed_at.is_not(None),
                Action.expires_at > func.clock_timestamp(),
                Action.payload_hash == payload_hash(payload),
                Action.payload == payload,
            )
            .values(state=ActionState.EXECUTING, claimed_at=func.clock_timestamp())
            .returning(Action.id)
        )
        return await self.db.scalar(statement) is not None

    async def transition(
        self,
        action_id: UUID,
        session_id: UUID,
        mode: Mode,
        source: ActionState,
        target: ActionState,
    ) -> bool:
        validate_transition(source, target)
        if target in {ActionState.CONFIRMED, ActionState.EXECUTING}:
            raise ValueError("Use the dedicated confirmation or claim primitive.")
        values: dict[str, Any] = {"state": target}
        if target in {ActionState.SUCCEEDED, ActionState.FAILED}:
            values["completed_at"] = func.clock_timestamp()
        statement = (
            self.scoped_update(action_id, session_id, mode)
            .where(Action.state == source)
            .values(**values)
            .returning(Action.id)
        )
        return await self.db.scalar(statement) is not None

    async def stale(self, before: datetime) -> list[Action]:
        return list(
            await self.db.scalars(
                select(Action).where(
                    Action.state == ActionState.EXECUTING, Action.claimed_at < before
                )
            )
        )

    async def record_attempt(
        self,
        action_id: UUID,
        attempt_number: int,
        correlation_id: str,
        http_status: int | None = None,
        error_code: str | None = None,
    ) -> OperationAttempt:
        # No arbitrary provider body or headers can be passed to this primitive.
        item = OperationAttempt(
            action_id=action_id,
            attempt_number=attempt_number,
            correlation_id=correlation_id,
            http_status=http_status,
            error_code=error_code,
            details={},
        )
        self.db.add(item)
        await self.db.flush()
        return item
