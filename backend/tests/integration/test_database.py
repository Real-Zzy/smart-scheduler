"""Real PostgreSQL migration, audit, isolation and execution-claim contracts."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.db.models import Action, OperationAttempt, Session
from app.domain.enums import ActionState as S
from app.domain.enums import ActionType, Intent, Mode, Role, TaskStatus
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository

pytestmark = pytest.mark.asyncio(loop_scope="session")
PAYLOAD = {"event_type_id": 123, "start": "2030-01-10T14:00:00Z"}


async def prepared(db, *, confirm=False, duration=600):
    async with db.sessions() as session, session.begin():
        conversations = ConversationRepository(session)
        owner = await conversations.create(Mode.MOCK, "America/New_York")
        task = await conversations.create_task(owner.id, Intent.BOOK)
        repo = ActionRepository(session)
        action = await repo.prepare(
            task.id,
            owner.id,
            owner.mode,
            ActionType.BOOK,
            PAYLOAD,
            datetime.now(UTC) + timedelta(seconds=duration),
            uuid4().hex,
        )
        if confirm:
            assert await repo.confirm(
                action.id, owner.id, owner.mode, PAYLOAD, explicit_authorization=True
            )
        return action.id, owner.id


async def test_migrations_schema_and_persistence(database):
    async with database.sessions() as session, session.begin():
        tables = set(
            await session.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public'"))
        )
        assert tables == {
            "sessions",
            "messages",
            "tasks",
            "actions",
            "operation_attempts",
            "alembic_version",
        }
        repo = ConversationRepository(session)
        owner = await repo.create(Mode.MOCK, "UTC")
        first = await repo.add_message(owner.id, Role.USER, "First")
        second = await repo.add_message(owner.id, Role.ASSISTANT, "Second")
        assert first.sequence < second.sequence
        assert [m.content for m in await repo.messages(owner.id, Mode.MOCK)] == ["First", "Second"]
        assert not await repo.messages(owner.id, Mode.LIVE)
        assert await repo.get(owner.id, Mode.LIVE) is None
        task = await repo.create_task(owner.id, Intent.LIST, {"range": "today"})
        assert await repo.update_task(task.id, owner.id, TaskStatus.RUNNING)
        assert await repo.get_task(task.id, owner.id, Mode.MOCK) is not None
        assert await repo.get_task(task.id, owner.id, Mode.LIVE) is None
        identity = owner.id
    async with database.sessions() as session:
        assert await ConversationRepository(session).get(identity, Mode.MOCK) is not None


async def test_transaction_rollback(database):
    async with database.sessions() as session:
        transaction = await session.begin()
        owner = await ConversationRepository(session).create(Mode.MOCK, "UTC")
        identity = owner.id
        await transaction.rollback()
    async with database.sessions() as session:
        assert await session.get(Session, identity) is None


async def test_one_local_claim_under_concurrency_without_redis(database):
    action, owner = await prepared(database, confirm=True)

    async def claim():
        async with database.sessions() as session, session.begin():
            return await ActionRepository(session).claim(action, owner, Mode.MOCK, PAYLOAD)

    results = await asyncio.gather(*(claim() for _ in range(12)))
    assert sum(results) == 1
    async with database.sessions() as session:
        stale = await ActionRepository(session).stale(datetime.now(UTC) + timedelta(seconds=1))
        assert action in {item.id for item in stale}


@pytest.mark.parametrize("target", [S.REJECTED, S.EXPIRED, S.SUPERSEDED])
async def test_non_authorized_states_cannot_claim(database, target):
    action, owner = await prepared(database)
    async with database.sessions() as session, session.begin():
        repo = ActionRepository(session)
        assert await repo.transition(action, owner, Mode.MOCK, S.PENDING, target)
        assert not await repo.claim(action, owner, Mode.MOCK, PAYLOAD)


async def test_ownership_mode_payload_and_expiration(database):
    action, owner = await prepared(database, confirm=True)
    async with database.sessions() as session, session.begin():
        repo = ActionRepository(session)
        assert await repo.get(action, owner, Mode.LIVE) is None
        assert not await repo.claim(action, uuid4(), Mode.MOCK, PAYLOAD)
        assert not await repo.claim(action, owner, Mode.LIVE, PAYLOAD)
        assert not await repo.claim(action, owner, Mode.MOCK, {"tampered": True})
    expiring, owner = await prepared(database, confirm=True, duration=1)
    # Wait against the real database clock rather than modifying immutable expiry.
    await asyncio.sleep(1.05)
    async with database.sessions() as session, session.begin():
        assert not await ActionRepository(session).claim(expiring, owner, Mode.MOCK, PAYLOAD)


async def test_explicit_consent_and_uncertain_result_transitions(database):
    action, owner = await prepared(database)
    async with database.sessions() as session, session.begin():
        repo = ActionRepository(session)
        assert not await repo.claim(action, owner, Mode.MOCK, PAYLOAD)
        with pytest.raises(ValueError):
            await repo.confirm(action, owner, Mode.MOCK, PAYLOAD, explicit_authorization=False)
        assert await repo.confirm(action, owner, Mode.MOCK, PAYLOAD, explicit_authorization=True)
        assert await repo.claim(action, owner, Mode.MOCK, PAYLOAD)
        assert await repo.transition(action, owner, Mode.MOCK, S.EXECUTING, S.UNKNOWN)
        assert not await repo.claim(action, owner, Mode.MOCK, PAYLOAD)
        assert await repo.transition(action, owner, Mode.MOCK, S.UNKNOWN, S.RECONCILING)
        assert await repo.transition(action, owner, Mode.MOCK, S.RECONCILING, S.UNKNOWN)
        with pytest.raises(ValueError):
            await repo.transition(action, owner, Mode.MOCK, S.UNKNOWN, S.EXECUTING)


async def test_database_immutability_and_transition_guards(database):
    action, owner = await prepared(database, confirm=True)
    for values in [{"payload": {"changed": True}}, {"state": S.PENDING}]:
        with pytest.raises(DBAPIError):
            async with database.sessions() as session, session.begin():
                await session.execute(update(Action).where(Action.id == action).values(**values))


async def test_attempt_uniqueness_and_audit_preserving_deletion(database):
    action, owner = await prepared(database, confirm=True)
    async with database.sessions() as session, session.begin():
        await ActionRepository(session).record_attempt(action, 1, "test-request", 200)
    with pytest.raises(IntegrityError):
        async with database.sessions() as session, session.begin():
            await ActionRepository(session).record_attempt(action, 1, "duplicate")
    with pytest.raises(IntegrityError):
        async with database.sessions() as session, session.begin():
            await session.execute(delete(Session).where(Session.id == owner))
    with pytest.raises(IntegrityError):
        async with database.sessions() as session, session.begin():
            await session.execute(delete(Action).where(Action.id == action))
    async with database.sessions() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(OperationAttempt)
                .where(OperationAttempt.action_id == action)
            )
            == 1
        )


async def test_cross_session_task_action_relationship_rejected(database):
    action, owner = await prepared(database)
    async with database.sessions() as session:
        original = await session.get(Action, action)
        task = original.task_id
    with pytest.raises(IntegrityError):
        async with database.sessions() as session, session.begin():
            other = await ConversationRepository(session).create(Mode.LIVE, "UTC")
            await ActionRepository(session).prepare(
                task,
                other.id,
                Mode.LIVE,
                ActionType.BOOK,
                PAYLOAD,
                datetime.now(UTC) + timedelta(seconds=60),
                uuid4().hex,
            )
