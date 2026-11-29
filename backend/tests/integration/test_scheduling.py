"""Real durable authorization and Redis mock lifecycle; external network never used."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import pytest_asyncio
from redis.asyncio import Redis
from sqlalchemy import select

from app.db.models import Action, OperationAttempt
from app.domain.enums import ActionState, Mode
from app.integrations.cal.errors import (
    AuthorizationFailure,
    AvailabilityConflict,
    UncertainMutation,
)
from app.integrations.cal.mock import MockCalProvider
from app.repositories.actions import ActionRepository
from app.repositories.conversations import ConversationRepository
from app.schemas.scheduling import (
    AvailabilityQuery,
    BookingAttendee,
    BookingQuery,
    BookingStatus,
    CancelBookingRequest,
    CreateBookingRequest,
    RescheduleBookingRequest,
    TimeRange,
)
from app.services.scheduling import SchedulingServices

pytestmark = pytest.mark.asyncio(loop_scope="session")
NOW = datetime(2030, 1, 7, tzinfo=UTC)
WINDOW = TimeRange(start=NOW + timedelta(hours=9), end=NOW + timedelta(hours=17))
ATTENDEE = BookingAttendee(name="Synthetic Founder", email="founder@example.com", timezone="UTC")
REQUEST = CreateBookingRequest(event_type_id=1, start=WINDOW.start, duration=30, attendee=ATTENDEE)


@pytest_asyncio.fixture(loop_scope="session")
async def scheduling(database, infrastructure_settings):
    async with database.sessions() as db, db.begin():
        session = await ConversationRepository(db).create(Mode.MOCK, "UTC")
        identity = session.id
    async with Redis.from_url(infrastructure_settings.redis_url.get_secret_value()) as redis:
        provider = MockCalProvider(redis, identity, lambda: NOW)
        services = SchedulingServices(provider, database.sessions, lambda: NOW, session_id=identity)
        yield services, provider, identity, database
        await provider.reset()


async def authorize(prepared, database):
    assert prepared.mode == Mode.MOCK, "Synthetic approvals must never authorize Live Mode."
    async with database.sessions() as db, db.begin():
        repo = ActionRepository(db)
        action = await repo.get(prepared.action_id, prepared.session_id, Mode.MOCK)
        assert await repo.confirm(
            action.id, prepared.session_id, Mode.MOCK, action.payload, explicit_authorization=True
        )


async def test_complete_lifecycle_through_shared_services(scheduling):
    services, provider, identity, database = scheduling
    query = AvailabilityQuery(event_type_id=1, window=WINDOW, duration=30)
    slots = await services.availability.slots(query)
    assert slots and (await services.account.get()).mode == Mode.MOCK
    assert (await services.event_types.match(60)).matches
    pending = await services.mutations.prepare(identity, REQUEST)
    with pytest.raises(AuthorizationFailure):
        await services.mutations.execute(pending)
    await authorize(pending, database)
    created = await services.mutations.execute(pending)
    assert created.state == ActionState.SUCCEEDED
    uid = created.booking.uid
    assert (await services.bookings.get(uid)).attendees == (ATTENDEE,)
    assert (await services.bookings.list(BookingQuery())).bookings
    assert slots[0] not in await services.availability.slots(query)
    recreated = MockCalProvider(provider.redis, identity, lambda: NOW)
    assert (await recreated.get_booking(uid)).uid == uid
    move = RescheduleBookingRequest(uid=uid, start=WINDOW.start + timedelta(hours=2), duration=30)
    pending = await services.mutations.prepare(identity, move)
    await authorize(pending, database)
    moved = await services.mutations.execute(pending)
    assert moved.state == ActionState.SUCCEEDED and moved.booking.uid != uid
    assert moved.booking.previous_uid == uid
    assert slots[0] in await services.availability.slots(query)
    pending = await services.mutations.prepare(
        identity, CancelBookingRequest(uid=moved.booking.uid)
    )
    await authorize(pending, database)
    cancelled = await services.mutations.execute(pending)
    assert cancelled.state == ActionState.SUCCEEDED
    assert (await services.bookings.get(moved.booking.uid)).status == BookingStatus.CANCELLED
    assert await services.availability.slots(query) == slots


async def test_claim_committed_before_dispatch_and_concurrent_execution(scheduling):
    services, provider, identity, database = scheduling
    prepared = await services.mutations.prepare(identity, REQUEST)
    await authorize(prepared, database)
    original = provider.create_booking

    async def dispatch(request, **options):
        async with database.sessions() as db:
            action = await db.get(Action, prepared.action_id)
            assert action.state == ActionState.EXECUTING
            assert (
                await db.scalar(
                    select(OperationAttempt).where(OperationAttempt.action_id == action.id)
                )
                is not None
            )
        return await original(request, **options)

    provider.create_booking = AsyncMock(side_effect=dispatch)
    results = await asyncio.gather(
        *(services.mutations.execute(prepared) for _ in range(12)), return_exceptions=True
    )
    assert sum(getattr(r, "state", None) == ActionState.SUCCEEDED for r in results) == 1
    assert sum(isinstance(r, AuthorizationFailure) for r in results) == 11
    assert provider.create_booking.await_count == 1
    assert provider.create_booking.await_args.kwargs == {"explicit_length": True}


async def test_single_length_event_type_dispatches_without_explicit_length(scheduling):
    services, provider, identity, database = scheduling
    request = REQUEST.model_copy(update={"event_type_id": 2, "duration": 15})
    prepared = await services.mutations.prepare(identity, request)
    await authorize(prepared, database)
    provider.create_booking = AsyncMock(side_effect=provider.create_booking)
    assert (await services.mutations.execute(prepared)).state == ActionState.SUCCEEDED
    assert provider.create_booking.await_args.kwargs == {"explicit_length": False}


@pytest.mark.parametrize("change", ["action_id", "session_id", "mode", "payload_hash"])
async def test_wrong_identity_mode_and_payload_never_dispatch(scheduling, change):
    services, provider, identity, database = scheduling
    prepared = await services.mutations.prepare(identity, REQUEST)
    await authorize(prepared, database)
    values = {
        "action_id": uuid4(),
        "session_id": uuid4(),
        "mode": Mode.LIVE,
        "payload_hash": "wrong",
    }
    provider.create_booking = AsyncMock()
    with pytest.raises(AuthorizationFailure):
        await services.mutations.execute(prepared.model_copy(update={change: values[change]}))
    provider.create_booking.assert_not_awaited()


async def test_fresh_availability_failure_records_known_nondispatch(scheduling):
    services, provider, identity, database = scheduling
    prepared = await services.mutations.prepare(identity, REQUEST)
    await authorize(prepared, database)
    provider.get_available_slots = AsyncMock(return_value=())
    provider.create_booking = AsyncMock()
    result = await services.mutations.execute(prepared)
    assert result.state == ActionState.FAILED and result.error_code == "availability_conflict"
    provider.create_booking.assert_not_awaited()
    async with database.sessions() as db:
        attempt = await db.scalar(
            select(OperationAttempt).where(OperationAttempt.action_id == prepared.action_id)
        )
        assert attempt.details["dispatched"] is False


async def test_timeout_is_durable_unknown_and_never_replayed(scheduling):
    services, provider, identity, database = scheduling
    prepared = await services.mutations.prepare(identity, REQUEST)
    await authorize(prepared, database)
    provider.create_booking = AsyncMock(side_effect=UncertainMutation(http_status=503))
    result = await services.mutations.execute(prepared)
    assert result.state == ActionState.UNKNOWN
    async with database.sessions() as db:
        action = await db.get(Action, prepared.action_id)
        attempt = await db.scalar(
            select(OperationAttempt).where(OperationAttempt.action_id == action.id)
        )
        assert action.state == ActionState.UNKNOWN and attempt.http_status == 503
    with pytest.raises(AuthorizationFailure):
        await services.mutations.execute(prepared)
    assert provider.create_booking.await_count == 1


@pytest.mark.parametrize("state", [ActionState.SUPERSEDED, ActionState.REJECTED])
async def test_superseded_or_rejected_action_never_executes(scheduling, state):
    services, provider, identity, database = scheduling
    prepared = await services.mutations.prepare(identity, REQUEST)
    async with database.sessions() as db, db.begin():
        assert await ActionRepository(db).transition(
            prepared.action_id, identity, Mode.MOCK, ActionState.PENDING, state
        )
    provider.create_booking = AsyncMock()
    with pytest.raises(AuthorizationFailure):
        await services.mutations.execute(prepared)
    provider.create_booking.assert_not_awaited()


async def test_expired_approval_and_duplicate_confirmation(scheduling):
    services, provider, identity, database = scheduling
    services.mutations.clock = lambda: datetime.now(UTC)
    services.mutations.expiration = 1
    prepared = await services.mutations.prepare(identity, REQUEST)
    await authorize(prepared, database)
    async with database.sessions() as db, db.begin():
        repo = ActionRepository(db)
        action = await repo.get(prepared.action_id, identity, Mode.MOCK)
        assert not await repo.confirm(
            action.id, identity, Mode.MOCK, action.payload, explicit_authorization=True
        )
    await asyncio.sleep(1.05)
    with pytest.raises(AuthorizationFailure):
        await services.mutations.execute(prepared)


async def test_changed_booking_after_approval_is_not_cancelled(scheduling):
    services, provider, identity, database = scheduling
    prepared = await services.mutations.prepare(identity, REQUEST)
    await authorize(prepared, database)
    created = await services.mutations.execute(prepared)
    pending = await services.mutations.prepare(
        identity, CancelBookingRequest(uid=created.booking.uid)
    )
    await authorize(pending, database)
    original = provider.get_booking

    async def changed(uid):
        return (await original(uid)).model_copy(update={"title": "Changed externally"})

    provider.get_booking = AsyncMock(side_effect=changed)
    provider.cancel_booking = AsyncMock()
    result = await services.mutations.execute(pending)
    assert result.state == ActionState.FAILED
    provider.cancel_booking.assert_not_awaited()


async def test_mock_isolation_reset_and_conflicting_reservations(scheduling):
    services, provider, identity, database = scheduling
    other = MockCalProvider(provider.redis, uuid4(), lambda: NOW)
    assert not (await other.list_bookings(None, None, 10)).bookings
    results = await asyncio.gather(
        provider.create_booking(REQUEST), provider.create_booking(REQUEST), return_exceptions=True
    )
    assert sum(isinstance(r, AvailabilityConflict) for r in results) == 1
    assert len((await provider.list_bookings(None, None, 10)).bookings) == 1
    await provider.reset()
    assert not (await provider.list_bookings(None, None, 10)).bookings


async def test_interactive_adapter_rejects_then_binds_exact_approved_action(scheduling):
    from app.services.authorization import _approve

    services, provider, identity, database = scheduling
    pending = await services.mutations.prepare(identity, REQUEST)
    assert not await _approve(pending, database.sessions, lambda _: "yes", lambda _: None)
    async with database.sessions() as db:
        assert (await db.get(Action, pending.action_id)).state == ActionState.REJECTED
    pending = await services.mutations.prepare(identity, REQUEST)
    previews = []
    assert await _approve(
        pending, database.sessions, lambda _: f"CONFIRM {pending.action_id}", previews.append
    )
    assert str(pending.action_id) in previews[0] and pending.payload_hash in previews[0]
    assert (await services.mutations.execute(pending)).state == ActionState.SUCCEEDED


async def test_controlled_mock_smoke_uses_new_uid_and_reports_final_state(scheduling):
    from scripts.smoke_cal_lifecycle import run_lifecycle

    services, provider, identity, database = scheduling
    approvals = []

    async def approve(action):
        await authorize(action, database)
        approvals.append(action)
        return True

    output = []
    await run_lifecycle(
        services, identity, 1, ATTENDEE, WINDOW, 30, lambda slots: slots[0], approve, output.append
    )
    assert len(approvals) == 3
    assert "VERIFIED" in output[-1] and "cancelled" in output[-1]


async def test_smoke_stops_after_uncertainty_without_hidden_cleanup(scheduling):
    from scripts.smoke_cal_lifecycle import LifecycleStopped, run_lifecycle

    services, provider, identity, database = scheduling
    provider.create_booking = AsyncMock(side_effect=UncertainMutation())
    provider.cancel_booking = AsyncMock()

    async def approve(action):
        await authorize(action, database)
        return True

    output = []
    with pytest.raises(LifecycleStopped):
        await run_lifecycle(
            services,
            identity,
            1,
            ATTENDEE,
            WINDOW,
            30,
            lambda slots: slots[0],
            approve,
            output.append,
        )
    assert "uncertain" in output[-1]
    provider.cancel_booking.assert_not_awaited()


async def test_mock_catalog_cache_is_account_scoped_and_fresh_path_requeries(scheduling):
    from app.runtime.redis import RuntimeStore

    services, provider, identity, database = scheduling
    cached = SchedulingServices(
        provider,
        database.sessions,
        lambda: NOW,
        cache=RuntimeStore(provider.redis, Mode.MOCK, identity),
    )
    provider.list_event_types = AsyncMock(wraps=provider.list_event_types)
    await cached.event_types.list()
    await cached.event_types.list()
    assert provider.list_event_types.await_count == 1
    await cached.event_types.match(30)
    await cached.event_types.match(30)
    assert provider.list_event_types.await_count == 3
    await cached.event_types.require(1, 30)
    assert provider.list_event_types.await_count == 4


async def test_reserve_competing_slot_after_approval_causes_no_second_dispatch(scheduling):
    services, provider, identity, database = scheduling
    pending = await services.mutations.prepare(identity, REQUEST)
    await authorize(pending, database)
    await provider.create_booking(
        REQUEST
    )  # Synthetic external conflict introduced before execution.
    provider.create_booking = AsyncMock()
    assert (await services.mutations.execute(pending)).state == ActionState.FAILED
    provider.create_booking.assert_not_awaited()


async def test_bound_provider_cannot_prepare_or_execute_for_another_valid_session(scheduling):
    services, provider, identity, database = scheduling
    async with database.sessions() as db, db.begin():
        other = await ConversationRepository(db).create(Mode.MOCK, "UTC")
        other_id = other.id
    with pytest.raises(AuthorizationFailure):
        await services.mutations.prepare(other_id, REQUEST)
    pending = await services.mutations.prepare(identity, REQUEST)
    await authorize(pending, database)
    other_services = SchedulingServices(
        provider, database.sessions, lambda: NOW, session_id=other_id
    )
    with pytest.raises(AuthorizationFailure):
        await other_services.mutations.execute(pending)


async def test_unsupported_event_type_cannot_be_cancelled_even_with_valid_booking(scheduling):
    from app.integrations.cal.errors import UnsupportedEventType

    services, provider, identity, database = scheduling
    pending = await services.mutations.prepare(identity, REQUEST)
    await authorize(pending, database)
    result = await services.mutations.execute(pending)
    actual = await provider.get_booking(result.booking.uid)
    provider.get_booking = AsyncMock(return_value=actual.model_copy(update={"event_type_id": 3}))
    provider.cancel_booking = AsyncMock()
    with pytest.raises(UnsupportedEventType):
        await services.mutations.prepare(identity, CancelBookingRequest(uid=actual.uid))
    provider.cancel_booking.assert_not_awaited()
