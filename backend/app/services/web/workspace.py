"""Browser workspace ownership and bounded durable history; no scheduling writes."""

from collections.abc import Awaitable
from datetime import datetime
from typing import cast
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select

from app.core.resources import Resources
from app.db.models import Action, Message, Session, Task
from app.domain.enums import ActionState, Role
from app.domain.time import timezone, utc_now
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
from app.schemas.agent import ConversationContext
from app.schemas.scheduling import PreparedOperation
from app.schemas.web import MessageView, SessionView


class Workspace:
    def __init__(self, resources: Resources, identity: UUID) -> None:
        self.r, self.id = resources, identity
        self.mode = resources.settings.app_mode
        self.key = f"calpilot:web:workspace:{identity}:{self.mode.value}:sessions"

    async def own(self, sid: UUID) -> None:
        if not await cast(Awaitable[int], self.r.redis.sismember(self.key, str(sid))):
            raise HTTPException(404)
        async with self.r.database.sessions() as db:
            session = await ConversationRepository(db).get(sid, self.mode)
            if session is None or session.archived_at:
                raise HTTPException(404)

    async def context(self, sid: UUID) -> ConversationContext:
        await self.own(sid)
        async with self.r.database.sessions() as db:
            task = await db.scalar(
                select(Task)
                .where(Task.session_id == sid, Task.parameters.has_key("agent_state"))
                .order_by(Task.created_at.desc())
                .limit(1)
            )
            return (
                ConversationContext.model_validate(task.parameters["agent_state"])
                if task
                else ConversationContext()
            )

    async def view(self, sid: UUID) -> SessionView:
        context = await self.context(sid)
        async with self.r.database.sessions() as db:
            session = await db.get(Session, sid)
            assert session is not None
            pending = context.pending
            expired_pending = None
            if pending:
                action = await ActionRepository(db).get(pending.action_id, sid, self.mode)
                if (
                    action
                    and action.state in {ActionState.PENDING, ActionState.EXPIRED}
                    and action.expires_at <= utc_now()
                ):
                    expired_pending = pending
                if (
                    not action
                    or action.state != ActionState.PENDING
                    or action.expires_at <= utc_now()
                ):
                    pending = None
            return SessionView(
                id=sid,
                title=session.title,
                timezone=session.timezone,
                mode=self.mode,
                updated_at=session.updated_at,
                pending=pending,
                expired_pending=expired_pending,
                candidate_set=context.graph_run
                if context.candidates_expire_at
                and datetime.fromisoformat(context.candidates_expire_at) > utc_now()
                else None,
            )

    async def create(self, zone: str) -> SessionView:
        try:
            timezone(zone)
        except ValueError:
            raise HTTPException(422) from None
        sid = await self.r.conversation(self.id).create(zone)
        await cast(Awaitable[int], self.r.redis.sadd(self.key, str(sid)))
        return await self.view(sid)

    async def listing(self, offset: int, limit: int) -> list[SessionView]:
        # SQL bounds results; membership filtering never grants cross-workspace access.
        members = await cast(Awaitable[set[bytes]], self.r.redis.smembers(self.key))
        ids = [UUID(m.decode() if isinstance(m, bytes) else m) for m in members]
        async with self.r.database.sessions() as db:
            rows = list(
                await db.scalars(
                    select(Session)
                    .where(
                        Session.id.in_(ids),
                        Session.mode == self.mode,
                        Session.archived_at.is_(None),
                    )
                    .order_by(Session.updated_at.desc())
                    .offset(offset)
                    .limit(limit)
                )
            )
            return [
                SessionView(
                    id=s.id,
                    title=s.title,
                    timezone=s.timezone,
                    mode=s.mode,
                    updated_at=s.updated_at,
                )
                for s in rows
            ]

    async def messages(self, sid: UUID, before: int | None, limit: int) -> list[MessageView]:
        await self.own(sid)
        async with self.r.database.sessions() as db:
            query = select(Message).where(Message.session_id == sid)
            if before is not None:
                query = query.where(Message.sequence < before)
            rows = list(await db.scalars(query.order_by(Message.sequence.desc()).limit(limit)))
            return [
                MessageView(
                    id=m.id,
                    sequence=m.sequence,
                    role=m.role.value,
                    content=m.content,
                    response=m.details.get("response") if m.role == Role.ASSISTANT else None,
                )
                for m in reversed(rows)
            ]

    async def update(self, sid: UUID, title: str | None = None, archive: bool = False) -> None:
        await self.own(sid)
        async with self.r.database.sessions() as db, db.begin():
            owner = await db.get(Session, sid, with_for_update=True)
            assert owner is not None
            if archive:
                busy = await db.scalar(
                    select(Message.id)
                    .where(
                        Message.session_id == sid,
                        Message.details["processing"].as_boolean().is_(True),
                    )
                    .limit(1)
                )
                actions = list(
                    await db.scalars(
                        select(Action)
                        .where(
                            Action.session_id == sid,
                            Action.state.in_(
                                [
                                    ActionState.PENDING,
                                    ActionState.CONFIRMED,
                                    ActionState.EXECUTING,
                                    ActionState.UNKNOWN,
                                    ActionState.RECONCILING,
                                ]
                            ),
                        )
                        .with_for_update()
                    )
                )
                if busy or any(a.state != ActionState.PENDING for a in actions):
                    raise HTTPException(409)
                for action in actions:
                    await ActionRepository(db).transition(
                        action.id, sid, self.mode, ActionState.PENDING, ActionState.REJECTED
                    )
                owner.archived_at = utc_now()
            elif title:
                owner.title = title.strip() or "New conversation"

    async def action(self, sid: UUID, aid: UUID) -> tuple[PreparedOperation, ActionState]:
        await self.own(sid)
        async with self.r.database.sessions() as db:
            a = await ActionRepository(db).get(aid, sid, self.mode)
            if a is None:
                raise HTTPException(404)
            return PreparedOperation(
                action_id=a.id,
                session_id=sid,
                mode=a.mode,
                kind=a.kind,
                payload_hash=a.payload_hash,
                expires_at=a.expires_at,
            ), a.state
