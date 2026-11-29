"""Read-only recovery and fenced ownership on actual PostgreSQL and Redis."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import pytest_asyncio
from langgraph.checkpoint.redis.aio import AsyncRedisSaver
from redis.asyncio import Redis
from sqlalchemy import select

from app.core.config import Settings
from app.db.models import Action, Message, OperationAttempt, Task
from app.domain.enums import ActionState, Mode, Role
from app.integrations.cal.errors import (
    AuthenticationFailure,
    AuthorizationFailure,
    MalformedResponse,
    NetworkTimeout,
    ProviderUnavailable,
    RateLimited,
    UncertainMutation,
)
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
from app.schemas.agent import UserTurn
from app.schemas.scheduling import (
    BookingAttendee,
    CancelBookingRequest,
    CreateBookingRequest,
    RescheduleBookingRequest,
)
from app.services.confirmation import ApprovalEvent, ConfirmationService
from app.services.conversation import ConversationService
from app.services.recovery.actions import ActionRecoveryService
from app.services.scheduling import SchedulingFactory

pytestmark = pytest.mark.asyncio(loop_scope="session")
NOW = datetime(2030, 1, 7, 8, tzinfo=UTC)
BOOK = "Book a 30 minute meeting tomorrow at 1 PM with Synthetic Founder, founder@example.com"


@pytest_asyncio.fixture(loop_scope="session")
async def recovery(database, infrastructure_settings):
    ticks = [NOW]
    async with Redis.from_url(infrastructure_settings.redis_url.get_secret_value()) as redis:
        settings = Settings(_env_file=None, postgres_password="synthetic", default_timezone="UTC")
        factory = SchedulingFactory(settings, redis, database.sessions, lambda: ticks[0])
        saver = AsyncRedisSaver(
            redis_client=redis,
            checkpoint_prefix="calpilot:test:recovery",
            checkpoint_write_prefix="calpilot:test:recoverywrite",
        )
        await saver.asetup()
        agent = ConversationService(
            database.sessions,
            factory,
            __import__("app.integrations.llm.mock", fromlist=["MockLLMProvider"]).MockLLMProvider(),
            saver,
            Mode.MOCK,
            lambda: ticks[0],
        )
        sid = await agent.create("UTC")
        services = factory.for_session(sid)
        recover = ActionRecoveryService(database.sessions, services, sid, lambda: ticks[0])
        yield agent, sid, services, recover, database, ticks
        await services.provider.reset()
        await factory.close()


async def authorize(p, db):
    assert p.mode == Mode.MOCK
    async with db.sessions() as session, session.begin():
        action = await ActionRepository(session).get(p.action_id, p.session_id, Mode.MOCK)
        assert await ActionRepository(session).confirm(
            action.id, p.session_id, Mode.MOCK, action.payload, explicit_authorization=True
        )


def request():
    return CreateBookingRequest(
        event_type_id=1,
        start=NOW + timedelta(days=1, hours=5),
        duration=30,
        attendee=BookingAttendee(
            name="Synthetic Founder", email="founder@example.com", timezone="UTC"
        ),
    )


async def uncertain_call(services, p, db, monkeypatch, name, *, apply=True):
    await authorize(p, db)
    real = getattr(services.provider, name)

    async def lost(*args, **kwargs):
        if apply:
            await real(*args, **kwargs)
        raise UncertainMutation()

    monkeypatch.setattr(services.provider, name, lost)
    assert (await services.mutations.execute(p)).state == ActionState.UNKNOWN


async def test_uncorrelated_create_and_empty_results_stay_unknown(recovery, monkeypatch):
    _, sid, s, r, db, _ = recovery
    p = await s.mutations.prepare(sid, request())
    await uncertain_call(s, p, db, monkeypatch, "create_booking")
    result = await r.reconcile(p.action_id)
    assert result.state == ActionState.UNKNOWN and result.reason == "missing_operation_correlation"
    assert len(result.candidate_uids) == 1 and not result.causal_proof
    async with db.sessions() as session:
        rows = list(
            await session.scalars(
                select(OperationAttempt)
                .where(OperationAttempt.action_id == p.action_id)
                .order_by(OperationAttempt.attempt_number)
            )
        )
        assert len(rows) == 2 and rows[1].details["kind"] == "reconciliation"
        assert rows[1].details["dispatch_intent"] is False
    await s.provider.reset()
    assert (await r.reconcile(p.action_id)).state == ActionState.UNKNOWN


async def test_receipt_recovers_local_outcome_failure_without_redispatch(recovery, monkeypatch):
    _, sid, s, r, db, ticks = recovery
    p = await s.mutations.prepare(sid, request())
    await authorize(p, db)
    monkeypatch.setattr(
        s.mutations,
        "_finish",
        AsyncMock(side_effect=RuntimeError("synthetic local persistence failure")),
    )
    with pytest.raises(RuntimeError):
        await s.mutations.execute(p)
    ticks[0] += timedelta(seconds=901)
    assert (await r.inspect(p.action_id)).state == ActionState.UNKNOWN
    result = await r.reconcile(p.action_id)
    assert result.state == ActionState.SUCCEEDED and result.causal_proof
    with pytest.raises(AuthorizationFailure):
        await s.mutations.execute(p)
    assert (await r.reconcile(p.action_id)).reason == "authoritative_state"


async def test_cancel_and_replacement_link_verified_read_only(recovery, monkeypatch):
    _, sid, s, r, db, _ = recovery
    create = await s.mutations.prepare(sid, request())
    await authorize(create, db)
    original = (await s.mutations.execute(create)).booking
    move = await s.mutations.prepare(
        sid,
        RescheduleBookingRequest(
            uid=original.uid, start=original.start + timedelta(hours=1), duration=30
        ),
    )
    await uncertain_call(s, move, db, monkeypatch, "reschedule_booking")
    moved = await r.reconcile(move.action_id)
    assert moved.state == ActionState.SUCCEEDED and moved.booking.previous_uid == original.uid
    assert moved.booking.uid != original.uid and not moved.causal_proof
    cancel = await s.mutations.prepare(sid, CancelBookingRequest(uid=moved.booking.uid))
    await uncertain_call(s, cancel, db, monkeypatch, "cancel_booking")
    final = await r.reconcile(cancel.action_id)
    assert final.state == ActionState.SUCCEEDED and final.booking.status == "cancelled"
    assert not final.causal_proof


async def test_stale_predispatch_fence_blocks_late_executor(recovery):
    _, sid, s, r, db, ticks = recovery
    p = await s.mutations.prepare(sid, request())
    await authorize(p, db)
    async with db.sessions() as session, session.begin():
        a = await ActionRepository(session).get(p.action_id, sid, Mode.MOCK)
        payload = a.payload
        assert await ActionRepository(session).claim(a.id, sid, Mode.MOCK, a.payload)
        a.result = {"execution_protocol": 2, "execution_started_at": NOW.isoformat()}
    ticks[0] += timedelta(seconds=901)
    assert (await r.inspect(p.action_id)).state == ActionState.FAILED
    # Resume the old worker beyond its claim: dispatch intent must lose the fence.
    with pytest.raises(AuthorizationFailure):
        await s.mutations._execute_claimed(p, payload)
    async with db.sessions() as session:
        assert not list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id == p.action_id)
            )
        )


async def test_active_executor_and_provider_failure_are_not_failed(recovery, monkeypatch):
    _, sid, s, r, db, ticks = recovery
    p = await s.mutations.prepare(sid, request())
    await uncertain_call(s, p, db, monkeypatch, "create_booking", apply=False)
    for error in (
        ProviderUnavailable(),
        NetworkTimeout(),
        AuthenticationFailure(),
        RateLimited(),
        MalformedResponse(),
    ):
        monkeypatch.setattr(s.account, "get", AsyncMock(side_effect=error))
        result = await r.reconcile(p.action_id)
        assert result.outcome == "provider_unavailable" and result.state == ActionState.UNKNOWN
        assert result.reason == error.code
    async with db.sessions() as session:
        attempts = list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id == p.action_id)
            )
        )
        assert sum(a.details.get("kind") == "mutation" for a in attempts) == 1
        assert sum(a.details.get("kind") == "reconciliation" for a in attempts) == 5


async def test_concurrent_reconciliation_has_one_owner(recovery, monkeypatch):
    _, sid, s, r, db, _ = recovery
    p = await s.mutations.prepare(sid, request())
    await uncertain_call(s, p, db, monkeypatch, "create_booking", apply=False)
    entered = asyncio.Event()
    release = asyncio.Event()
    real = r._read

    async def wait(*args):
        entered.set()
        await release.wait()
        return await real(*args)

    monkeypatch.setattr(r, "_read", wait)
    first = asyncio.create_task(r.reconcile(p.action_id))
    await entered.wait()
    second = await r.reconcile(p.action_id)
    assert second.reason == "reconciliation_in_progress"
    release.set()
    await first


async def test_stale_reconciler_token_cannot_overwrite_new_reader(recovery, monkeypatch):
    _, sid, s, r, db, ticks = recovery
    p = await s.mutations.prepare(sid, request())
    await uncertain_call(s, p, db, monkeypatch, "create_booking", apply=False)
    entered = asyncio.Event()
    release = asyncio.Event()
    real = r._read

    async def wait(*args):
        entered.set()
        await release.wait()
        return await real(*args)

    monkeypatch.setattr(r, "_read", wait)
    first = asyncio.create_task(r.reconcile(p.action_id))
    await entered.wait()
    ticks[0] += timedelta(seconds=901)
    another = ActionRecoveryService(db.sessions, s, sid, lambda: ticks[0])
    assert (await another.reconcile(p.action_id)).state == ActionState.UNKNOWN
    release.set()
    assert (await first).reason == "reconciliation_claim_lost"


async def test_idempotent_preparation_reuses_one_action_and_task(recovery):
    _, sid, s, _, db, _ = recovery
    results = await asyncio.gather(
        *(
            s.mutations.prepare(sid, request(), idempotency_key="synthetic-request")
            for _ in range(4)
        )
    )
    assert len({p.action_id for p in results}) == 1
    with pytest.raises(Exception) as error:
        await s.mutations.prepare(
            sid, request().model_copy(update={"duration": 60}), idempotency_key="synthetic-request"
        )
    assert str(error.value) == "invalid_request"
    async with db.sessions() as session:
        assert len(list(await session.scalars(select(Task).where(Task.session_id == sid)))) == 1


async def test_missing_checkpoint_repreviews_before_confirming(recovery):
    agent, sid, _, _, db, _ = recovery
    first = await agent.turn(sid, UserTurn(text=BOOK))
    assert first.preview
    async with db.sessions() as session, session.begin():
        task = await session.scalar(
            select(Task).where(Task.session_id == sid, Task.parameters.has_key("agent_state"))
        )
        values = dict(task.parameters)
        ctx = dict(values["agent_state"])
        ctx["graph_run"] = None
        task.parameters = {"agent_state": ctx}
    rebuilt = await agent.turn(sid, UserTurn(text="Confirm"))
    assert rebuilt.recovery_info.new_confirmation_required and rebuilt.action_state is None
    assert (await agent.turn(sid, UserTurn(text="Confirm"))).action_state == "SUCCEEDED"


async def test_interrupted_turn_reuses_preview_and_fences_old_worker(recovery):
    from app.runtime.fencing import TurnLease, require_turn

    agent, sid, _, _, db, ticks = recovery
    turn = UserTurn(text=BOOK)
    admitted = await agent._admit(sid, turn)
    task_id, message_id, zone, ctx, token = admitted
    # Preparation committed before context/response publication was interrupted.
    s = agent.scheduling.for_session(sid)
    s.mutations.expiration = 3600
    await s.mutations.prepare(sid, request(), idempotency_key="agent:" + str(turn.request_id))
    ticks[0] += timedelta(seconds=901)
    recovered = await agent.turn(sid, turn)
    assert recovered.preview and recovered.recovery_info.new_confirmation_required
    async with db.sessions() as session:
        assert len(list(await session.scalars(select(Action).where(Action.session_id == sid)))) == 1
        assert (
            len(
                list(
                    await session.scalars(
                        select(Message).where(Message.session_id == sid, Message.role == Role.USER)
                    )
                )
            )
            == 1
        )
        with pytest.raises(AuthorizationFailure):
            await require_turn(session, TurnLease(message_id, sid, token))


async def test_interrupted_inference_releases_session_without_replaying(recovery):
    agent, sid, _, _, db, ticks = recovery
    turn = UserTurn(text="List tomorrow")
    await agent._admit(sid, turn)
    ticks[0] += timedelta(seconds=901)
    result = await agent.turn(sid, turn)
    assert result.recovery_info.status == "recovery_required"
    assert (await agent.turn(sid, UserTurn(text="List tomorrow"))).status == "ready"
    async with db.sessions() as session:
        assert not list(await session.scalars(select(Action).where(Action.session_id == sid)))


async def test_stale_button_confirmation_is_rejected(recovery):
    agent, sid, _, _, db, _ = recovery
    await agent.turn(sid, UserTurn(text=BOOK))
    async with db.sessions() as session:
        task = await session.scalar(
            select(Task).where(Task.session_id == sid, Task.parameters.has_key("agent_state"))
        )
        from app.schemas.agent import ConversationContext

        pending = ConversationContext.model_validate(task.parameters["agent_state"]).pending
        task_id = task.id
    event = ApprovalEvent.trusted_button(uuid4(), pending)
    await agent.turn(sid, UserTurn(text="Actually make it 4 PM instead"))
    assert not await ConfirmationService(db.sessions).confirm(pending, task_id, event)


async def test_actual_redis_checkpoint_loss_requires_new_confirmation(recovery):
    agent, sid, _, _, db, _ = recovery
    await agent.turn(sid, UserTurn(text=BOOK))
    async with db.sessions() as session:
        task = await session.scalar(
            select(Task).where(Task.session_id == sid, Task.parameters.has_key("agent_state"))
        )
        thread = task.parameters["agent_state"]["graph_run"]
    await agent.checkpointer.adelete_thread(thread)
    restored = await agent.turn(sid, UserTurn(text="Confirm"))
    assert restored.recovery_info.new_confirmation_required and restored.action_state is None
    assert (await agent.turn(sid, UserTurn(text="Confirm"))).action_state == "SUCCEEDED"


async def test_successful_action_with_missing_assistant_response_is_recovered(
    recovery, monkeypatch
):
    agent, sid, _, _, db, ticks = recovery
    await agent.turn(sid, UserTurn(text=BOOK))
    real = ConversationRepository.add_message

    async def fail_assistant(self, session_id, role, content):
        if role == Role.ASSISTANT:
            raise RuntimeError("synthetic publication loss")
        return await real(self, session_id, role, content)

    turn = UserTurn(text="Confirm")
    monkeypatch.setattr(ConversationRepository, "add_message", fail_assistant)
    with pytest.raises(RuntimeError):
        await agent.turn(sid, turn)
    monkeypatch.setattr(ConversationRepository, "add_message", real)
    ticks[0] += timedelta(seconds=901)
    recovered = await agent.turn(sid, turn)
    assert recovered.action_state == "SUCCEEDED"
    assert await agent.turn(sid, turn) == recovered
    async with db.sessions() as session:
        assert (
            len(
                list(
                    await session.scalars(
                        select(OperationAttempt).join(Action).where(Action.session_id == sid)
                    )
                )
            )
            == 1
        )
        assert (
            len(
                list(
                    await session.scalars(
                        select(Message).where(
                            Message.session_id == sid, Message.role == Role.ASSISTANT
                        )
                    )
                )
            )
            == 2
        )


async def test_staged_read_recovers_without_repeating_provider_call(recovery):
    agent, sid, _, _, db, ticks = recovery
    turn = UserTurn(text="List tomorrow")
    admitted = await agent._admit(sid, turn)
    async with db.sessions() as session, session.begin():
        message = await session.get(Message, admitted[1])
        from app.schemas.agent import AgentResponse

        message.details = {
            **message.details,
            "staged_response": AgentResponse(text="No matching bookings were returned.").model_dump(
                mode="json"
            ),
        }
    ticks[0] += timedelta(seconds=901)
    result = await agent.turn(sid, turn)
    assert result.text == "No matching bookings were returned."


async def test_action_recovery_session_and_mode_isolation(recovery):
    _, _, s, r, db, _ = recovery
    other = ActionRecoveryService(db.sessions, s, uuid4())
    p = await s.mutations.prepare(r.sid, request())
    with pytest.raises(AuthorizationFailure):
        await other.reconcile(p.action_id)
    r.mode = Mode.LIVE
    with pytest.raises(AuthorizationFailure):
        await r.reconcile(p.action_id)


async def test_cancel_active_and_not_found_are_inconclusive(recovery, monkeypatch):
    from app.integrations.cal.errors import BookingNotFound

    _, sid, s, r, db, _ = recovery
    create = await s.mutations.prepare(sid, request())
    await authorize(create, db)
    booking = (await s.mutations.execute(create)).booking
    cancel = await s.mutations.prepare(sid, CancelBookingRequest(uid=booking.uid))
    await uncertain_call(s, cancel, db, monkeypatch, "cancel_booking", apply=False)
    assert (await r.reconcile(cancel.action_id)).reason == "target_not_yet_cancelled"
    monkeypatch.setattr(s.bookings, "get", AsyncMock(side_effect=BookingNotFound()))
    assert (await r.reconcile(cancel.action_id)).reason == "not_found_is_not_proof"


async def test_legacy_claim_without_fence_is_not_assumed_unsent(recovery):
    _, sid, s, r, db, ticks = recovery
    p = await s.mutations.prepare(sid, request())
    await authorize(p, db)
    async with db.sessions() as session, session.begin():
        a = await ActionRepository(session).get(p.action_id, sid, Mode.MOCK)
        assert await ActionRepository(session).claim(a.id, sid, Mode.MOCK, a.payload)
    ticks[0] += timedelta(seconds=901)
    assert (await r.inspect(p.action_id)).state == ActionState.UNKNOWN


async def test_missing_slot_candidates_are_refreshed_not_reselected(recovery):
    agent, sid, _, _, db, _ = recovery
    await agent.turn(sid, UserTurn(text=BOOK.replace("at 1 PM", "afternoon")))
    async with db.sessions() as session, session.begin():
        task = await session.scalar(
            select(Task).where(Task.session_id == sid, Task.parameters.has_key("agent_state"))
        )
        ctx = dict(task.parameters["agent_state"])
        ctx["slot_candidates"] = []
        task.parameters = {"agent_state": ctx}
    result = await agent.turn(sid, UserTurn(text="2"))
    assert result.slots and result.preview is None
    async with db.sessions() as session:
        assert not list(await session.scalars(select(Action).where(Action.session_id == sid)))


async def test_late_executor_cannot_overwrite_recovery_or_redispatch(recovery, monkeypatch):
    _, sid, s, r, db, ticks = recovery
    p = await s.mutations.prepare(sid, request())
    await authorize(p, db)
    entered = asyncio.Event()
    release = asyncio.Event()
    calls = 0
    real = s.provider.create_booking

    async def delayed(*args, **kwargs):
        nonlocal calls
        calls += 1
        booking = await real(*args, **kwargs)
        entered.set()
        await release.wait()
        return booking

    monkeypatch.setattr(s.provider, "create_booking", delayed)
    worker = asyncio.create_task(s.mutations.execute(p))
    await entered.wait()
    assert (await r.inspect(p.action_id)).state == ActionState.EXECUTING
    ticks[0] += timedelta(seconds=901)
    assert (await r.inspect(p.action_id)).state == ActionState.UNKNOWN
    release.set()
    with pytest.raises(AuthorizationFailure):
        await worker
    assert (await r.reconcile(p.action_id)).state == ActionState.SUCCEEDED
    assert calls == 1


async def test_incomplete_creation_candidates_stay_unknown(recovery, monkeypatch):
    from app.schemas.scheduling import BookingPage

    _, sid, s, r, db, _ = recovery
    p = await s.mutations.prepare(sid, request())
    await uncertain_call(s, p, db, monkeypatch, "create_booking", apply=False)
    monkeypatch.setattr(
        s.bookings,
        "list",
        AsyncMock(
            return_value=BookingPage(mode=Mode.MOCK, complete=False, limitation="synthetic_cap")
        ),
    )
    assert (await r.reconcile(p.action_id)).reason == "incomplete_provider_results"


async def test_reclaimed_turn_cannot_prepare_an_orphan_action(recovery):
    from app.runtime.fencing import TurnLease

    agent, sid, s, _, db, ticks = recovery
    turn = UserTurn(text=BOOK)
    admitted = await agent._admit(sid, turn)
    ticks[0] += timedelta(seconds=901)
    await agent.turn(sid, turn)
    with pytest.raises(AuthorizationFailure):
        await s.mutations.prepare(
            sid, request(), turn_owner=TurnLease(admitted[1], sid, admitted[4])
        )
    async with db.sessions() as session:
        assert not list(await session.scalars(select(Action).where(Action.session_id == sid)))


async def test_unrelated_rescheduling_replacement_is_rejected(recovery, monkeypatch):
    _, sid, s, r, db, _ = recovery
    p = await s.mutations.prepare(sid, request())
    await authorize(p, db)
    original = (await s.mutations.execute(p)).booking
    move = await s.mutations.prepare(
        sid,
        RescheduleBookingRequest(
            uid=original.uid, start=original.start + timedelta(hours=1), duration=30
        ),
    )
    await uncertain_call(s, move, db, monkeypatch, "reschedule_booking")
    real = s.bookings.get

    async def unrelated(uid):
        booking = await real(uid)
        return (
            booking.model_copy(update={"previous_uid": "synthetic-unrelated"})
            if uid != original.uid
            else booking
        )

    monkeypatch.setattr(s.bookings, "get", unrelated)
    result = await r.reconcile(move.action_id)
    assert (
        result.state == ActionState.UNKNOWN
        and result.reason == "replacement_relationship_conflicts"
    )


async def test_reconciled_move_repairs_context_for_cancel_it(recovery, monkeypatch):
    from app.integrations.cal.mock import MockCalProvider

    agent, sid, _, _, db, _ = recovery
    await agent.turn(sid, UserTurn(text=BOOK))
    created = await agent.turn(sid, UserTurn(text="Confirm"))
    original = created.bookings[0].booking.uid
    real = MockCalProvider.reschedule_booking

    async def lost(self, *args, **kwargs):
        await real(self, *args, **kwargs)
        raise UncertainMutation()

    monkeypatch.setattr(MockCalProvider, "reschedule_booking", lost)
    await agent.turn(sid, UserTurn(text="Move it one hour later"))
    assert (await agent.turn(sid, UserTurn(text="Confirm"))).action_state == "UNKNOWN"
    verified = await agent.turn(sid, UserTurn(text="reconcile"))
    assert (
        verified.action_state == "SUCCEEDED"
        and verified.bookings[0].booking.previous_uid == original
    )
    replacement = verified.bookings[0].booking.uid
    await agent.turn(sid, UserTurn(text="Actually cancel it"))
    async with db.sessions() as session:
        action = await session.scalar(
            select(Action).where(Action.session_id == sid, Action.state == ActionState.PENDING)
        )
        assert action.payload["request"]["uid"] == replacement != original


async def test_concurrent_trusted_button_events_share_authoritative_confirm(recovery):
    from app.schemas.agent import ConversationContext

    agent, sid, s, _, db, _ = recovery
    await agent.turn(sid, UserTurn(text=BOOK))
    async with db.sessions() as session:
        task = await session.scalar(
            select(Task).where(Task.session_id == sid, Task.parameters.has_key("agent_state"))
        )
        pending = ConversationContext.model_validate(task.parameters["agent_state"]).pending
        task_id = task.id
    service = ConfirmationService(db.sessions)
    results = await asyncio.gather(
        *(
            service.confirm(pending, task_id, ApprovalEvent.trusted_button(uuid4(), pending))
            for _ in range(2)
        )
    )
    assert sum(results) == 1
    assert (await s.mutations.execute(pending)).state == ActionState.SUCCEEDED
    async with db.sessions() as session:
        action = await session.get(Action, pending.action_id)
        assert action.confirmation_evidence["source"] == "button"
