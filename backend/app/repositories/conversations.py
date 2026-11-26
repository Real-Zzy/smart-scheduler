"""Focused persistence. Methods flush, never commit; use caller-owned session.begin()."""

from typing import Any, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Message, Session, Task
from app.domain.enums import Intent, Mode, Role, TaskStatus


class ConversationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, mode: Mode, timezone: str, title: str = "New conversation") -> Session:
        item = Session(mode=mode, timezone=timezone, title=title)
        self.db.add(item)
        await self.db.flush()
        return item

    async def get(self, session_id: UUID, mode: Mode) -> Session | None:
        return cast(
            Session | None,
            await self.db.scalar(
                select(Session).where(Session.id == session_id, Session.mode == mode)
            ),
        )

    async def add_message(self, session_id: UUID, role: Role, content: str) -> Message:
        item = Message(session_id=session_id, role=role, content=content)
        self.db.add(item)
        await self.db.flush()
        return item

    async def messages(self, session_id: UUID, mode: Mode) -> list[Message]:
        query = (
            select(Message)
            .join(Session, Session.id == Message.session_id)
            .where(Session.id == session_id, Session.mode == mode)
            .order_by(Message.sequence)
        )
        return list(await self.db.scalars(query))

    async def create_task(
        self,
        session_id: UUID,
        intent: Intent,
        parameters: dict[str, Any] | None = None,
        depends_on: UUID | None = None,
    ) -> Task:
        item = Task(
            session_id=session_id,
            intent=intent,
            parameters=parameters or {},
            depends_on_task_id=depends_on,
        )
        self.db.add(item)
        await self.db.flush()
        return item

    async def get_task(self, task_id: UUID, session_id: UUID, mode: Mode) -> Task | None:
        query = (
            select(Task)
            .join(Session, Session.id == Task.session_id)
            .where(Task.id == task_id, Task.session_id == session_id, Session.mode == mode)
        )
        return cast(Task | None, await self.db.scalar(query))

    async def update_task(self, task_id: UUID, session_id: UUID, status: TaskStatus) -> bool:
        from sqlalchemy import update

        statement = (
            update(Task)
            .where(Task.id == task_id, Task.session_id == session_id)
            .values(status=status)
            .returning(Task.id)
        )
        return await self.db.scalar(statement) is not None
