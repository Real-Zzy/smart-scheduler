"""Owner acceptance regressions using isolated synthetic state only."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from app.db.models import Action, OperationAttempt
from app.domain.enums import ActionState, Mode
from app.integrations.cal.mock import MockCalProvider
from app.schemas.scheduling import BookingPage, EventType
from app.services.availability import AvailabilityService
from app.services.bookings import BookingService
from backend.tests.integration.test_conversation import BOOK, NOW, say
from backend.tests.integration.test_conversation import conversation as conversation
from backend.tests.integration.test_web import browser as browser

pytestmark = pytest.mark.asyncio(loop_scope="session")


async def test_recent_query_reads_latest_replacement_without_model_or_today(conversation):  # noqa: F811
    agent, sid, _, _, db = conversation
    await say(agent, sid, BOOK)
    created = await say(agent, sid, "Confirm")
    await say(agent, sid, "Move it one hour later")
    moved = await say(agent, sid, "Confirm")

    class NoInference:
        async def interpret(self, text, active):
            raise AssertionError("Recent booking read must not invoke inference")

    agent.llm = NoInference()
    result = await say(
        agent, sid, "please check if the meeting I just booked exists in the calendar"
    )
    assert result.bookings[0].booking.uid == moved.bookings[0].booking.uid
    assert result.bookings[0].booking.previous_uid == created.bookings[0].booking.uid
    assert [t.name for t in result.tool_results] == ["get_booking"]
    async with db.sessions() as session:
        actions = list(await session.scalars(select(Action).where(Action.session_id == sid)))
        assert len(actions) == 2 and all(a.state == ActionState.SUCCEEDED for a in actions)


async def test_expired_cancel_prepares_new_target_without_carrying_old_consent(conversation):  # noqa: F811
    agent, sid, _, factory, db = conversation
    await say(agent, sid, BOOK)
    created = await say(agent, sid, "Confirm")
    old_id = (await say(agent, sid, "Cancel it")).approval_action_id
    assert old_id
    later = NOW + timedelta(minutes=11)
    agent.clock = lambda: later
    factory.clock = lambda: later
    refreshed = await say(agent, sid, "Refresh preview")
    assert refreshed.status == "confirmation_required" and refreshed.approval_action_id != old_id
    async with db.sessions() as session:
        old = await session.get(Action, old_id)
        new = await session.get(Action, refreshed.approval_action_id)
        assert old.state == ActionState.EXPIRED and old.confirmed_at is None
        assert new.state == ActionState.PENDING and new.confirmed_at is None
        assert new.payload["request"]["uid"] == created.bookings[0].booking.uid
        assert not list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id.in_([old.id, new.id]))
            )
        )
    assert (await say(agent, sid, "Confirm")).booking_status == "cancelled"


async def test_selected_agenda_date_uses_timezone_and_dst_boundaries(browser, monkeypatch):  # noqa: F811
    client, _ = browser
    listing = AsyncMock(return_value=BookingPage(mode=Mode.MOCK, bookings=()))
    monkeypatch.setattr(BookingService, "list", listing)
    for day, start, hours in [
        ("2030-03-10", datetime(2030, 3, 10, 5, tzinfo=UTC), 23),
        ("2030-11-03", datetime(2030, 11, 3, 4, tzinfo=UTC), 25),
        ("2031-07-15", datetime(2031, 7, 15, 4, tzinfo=UTC), 24),
    ]:
        result = await client.get(
            "/api/v1/agenda", params={"day": day, "timezone": "America/New_York"}
        )
        assert result.status_code == 200
        window = listing.call_args.args[0].window
        assert window.start == start and window.end - start == timedelta(hours=hours)
    assert (await client.get("/api/v1/agenda?day=not-a-date")).status_code == 422


async def test_refresh_preview_never_retries_an_uncertain_mutation(conversation, monkeypatch):  # noqa: F811
    from app.integrations.cal.errors import UncertainMutation
    from app.integrations.cal.mock import MockCalProvider

    agent, sid, _, _, db = conversation
    calls = 0

    async def uncertain(*args, **kwargs):
        nonlocal calls
        calls += 1
        raise UncertainMutation()

    monkeypatch.setattr(MockCalProvider, "create_booking", uncertain)
    await say(agent, sid, BOOK)
    result = await say(agent, sid, "Confirm")
    assert result.action_state == "UNKNOWN"
    refreshed = await say(agent, sid, "Refresh preview")
    assert refreshed.preview is None and calls == 1
    async with db.sessions() as session:
        actions = list(await session.scalars(select(Action).where(Action.session_id == sid)))
        assert len(actions) == 1 and actions[0].state == ActionState.UNKNOWN


async def test_expired_booking_refresh_preserves_intended_date_across_midnight(conversation):  # noqa: F811
    agent, sid, _, factory, db = conversation
    old_id = (await say(agent, sid, BOOK)).approval_action_id
    later = NOW + timedelta(hours=17)
    agent.clock = lambda: later
    factory.clock = lambda: later
    refreshed = await say(agent, sid, "Refresh preview")
    assert refreshed.status == "confirmation_required"
    async with db.sessions() as session:
        old = await session.get(Action, old_id)
        new = await session.get(Action, refreshed.approval_action_id)
        assert new.payload["request"]["start"] == old.payload["request"]["start"]
        assert new.confirmed_at is None and old.state == ActionState.EXPIRED


async def test_redisplayed_cancel_keeps_identity_and_accepts_scoped_text(conversation):  # noqa: F811
    agent, sid, _, _, db = conversation
    await say(agent, sid, BOOK)
    await say(agent, sid, "Confirm")
    initial = await say(agent, sid, "Cancel it")
    redisplayed = await say(agent, sid, '"confirm cancel"')
    assert redisplayed.approval_action_id == initial.approval_action_id
    assert redisplayed.preview == initial.preview
    async with db.sessions() as session:
        action = await session.get(Action, initial.approval_action_id)
        assert action.state == ActionState.PENDING and action.confirmed_at is None
    result = await say(agent, sid, "confirm cancel")
    assert result.action_state == "SUCCEEDED" and result.booking_status == "cancelled"
    async with db.sessions() as session:
        actions = list(await session.scalars(select(Action).where(Action.session_id == sid)))
        assert len(actions) == 2 and all(a.state == ActionState.SUCCEEDED for a in actions)


async def test_cancel_phrase_cannot_confirm_booking_preview(conversation):  # noqa: F811
    agent, sid, _, _, db = conversation
    initial = await say(agent, sid, BOOK)
    await say(agent, sid, "confirm cancel")
    async with db.sessions() as session:
        action = await session.get(Action, initial.approval_action_id)
        assert action.state == ActionState.PENDING and action.confirmed_at is None
        assert not list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id == action.id)
            )
        )


@pytest.mark.parametrize("catalog", ["empty", "short", "unsupported"])
async def test_missing_duration_explains_configuration_without_unusable_choices(
    conversation,  # noqa: F811
    monkeypatch,
    catalog,
):
    agent, sid, _, _, db = conversation
    events = {
        "empty": (),
        "short": (
            EventType(mode=Mode.MOCK, id=10, title="Short meeting", duration=15),
            EventType(mode=Mode.MOCK, id=11, title="Half-hour meeting", duration=30),
        ),
        "unsupported": (
            EventType(
                mode=Mode.MOCK, id=12, title="Unsupported hour", duration=60, supported=False
            ),
        ),
    }[catalog]
    monkeypatch.setattr(MockCalProvider, "list_event_types", AsyncMock(return_value=events))
    availability = AsyncMock(side_effect=AssertionError("No event type has been selected"))
    monkeypatch.setattr(AvailabilityService, "slots", availability)
    result = await say(agent, sid, BOOK.replace("30 minute", "60 minute"))
    assert result.status == "clarification_required"
    assert "No compatible Cal.com event type" in result.text and "60-minute" in result.text
    assert "To keep 60 minutes, create or update an event type in Cal.com" in result.text
    assert "Choose an event type" not in result.text
    if catalog == "short":
        assert (
            "Available event types: Short meeting (15 minutes); Half-hour meeting (30 minutes)"
            in result.text
        )
        assert "These do not support 60 minutes" in result.text
    else:
        assert "No supported event types are currently available" in result.text
    assert not result.slots and result.preview is None and result.approval_action_id is None
    availability.assert_not_awaited()
    async with db.sessions() as session:
        assert not list(await session.scalars(select(Action).where(Action.session_id == sid)))


@pytest.mark.parametrize("preference", ["", " event type named Missing option"])
async def test_event_choices_include_only_compatible_requested_durations(
    conversation,  # noqa: F811
    monkeypatch,
    preference,
):
    agent, sid, _, _, db = conversation
    events = (
        EventType(mode=Mode.MOCK, id=10, title="Short meeting", duration=15),
        EventType(mode=Mode.MOCK, id=11, title="Flexible meeting", duration=30, durations=(30, 60)),
        EventType(mode=Mode.MOCK, id=12, title="Hour meeting", duration=60),
        EventType(mode=Mode.MOCK, id=13, title="Unsupported hour", duration=60, supported=False),
    )
    monkeypatch.setattr(MockCalProvider, "list_event_types", AsyncMock(return_value=events))
    availability = AsyncMock(side_effect=AssertionError("Event type selection is ambiguous"))
    monkeypatch.setattr(AvailabilityService, "slots", availability)
    result = await say(agent, sid, BOOK.replace("30 minute", "60 minute") + preference)
    assert result.status == "clarification_required"
    assert "Flexible meeting (60 minutes)" in result.text
    assert "Hour meeting (60 minutes)" in result.text
    assert "Short meeting" not in result.text and "Unsupported hour" not in result.text
    assert "30 minutes" not in result.text
    availability.assert_not_awaited()
    async with db.sessions() as session:
        assert not list(await session.scalars(select(Action).where(Action.session_id == sid)))
