"""Exact deterministic analytics, ranking and bounded proposed-plan validation."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.domain.enums import Mode
from app.schemas.agent import AgentIntent, TaskProposal
from app.schemas.scheduling import (
    AvailableSlot,
    Booking,
    BookingAttendee,
    BookingPage,
    BookingStatus,
    CreateBookingRequest,
)
from app.services.daily_summary import DailyScheduleSummaryService
from app.services.planning import validate_proposals
from app.services.slot_ranking import SlotRankingService

DAY = date(2030, 1, 8)
BASE = datetime(2030, 1, 8, tzinfo=UTC)
ATTENDEE = BookingAttendee(name="Synthetic", email="synthetic@example.com", timezone="UTC")


def booking(hour, length=60, **kw):
    return Booking(
        mode=Mode.MOCK,
        uid="synthetic_" + str(hour).replace(".", "_"),
        event_type_id=1,
        host_ids=(1,),
        title="Synthetic",
        attendees=(ATTENDEE,),
        start=BASE + timedelta(hours=hour),
        end=BASE + timedelta(hours=hour, minutes=length),
        status=kw.pop("status", BookingStatus.ACCEPTED),
        **kw,
    )


def calculate(values, complete=True, day=DAY, zone="UTC"):
    return DailyScheduleSummaryService.calculate(
        BookingPage(
            mode=Mode.MOCK,
            bookings=tuple(values),
            complete=complete,
            limitation=None if complete else "page_limit",
        ),
        day,
        zone,
        BASE,
    )


def test_summary_overlap_union_adjacency_and_longest_gap():
    result = calculate([booking(9, 90), booking(10, 60), booking(11, 60)])
    assert result.meeting_count == 3 and result.scheduled_minutes == 210
    assert result.occupied_minutes == 180 and result.working_occupied_minutes == 180
    assert len(result.overlaps) == 1 and result.longest_unallocated_minutes == 300
    assert result.unallocated[0].start == BASE + timedelta(hours=12)


def test_midnight_clipping_working_window_and_pending_policy():
    result = calculate(
        [
            booking(-1, 120),
            booking(8, 120),
            booking(16, 120, status=BookingStatus.PENDING),
            booking(12, status=BookingStatus.CANCELLED),
            booking(13, replacement_uid="replacement"),
        ]
    )
    assert result.meeting_count == 3 and result.scheduled_minutes == 300
    assert result.working_occupied_minutes == 120 and result.pending_count == 1
    assert result.longest_unallocated_minutes == 360


def test_empty_and_partial_summary_never_claim_verified_availability():
    empty = calculate([])
    assert empty.meeting_count == empty.occupied_minutes == 0
    assert empty.longest_unallocated_minutes == 480 and empty.complete
    partial = calculate([], False)
    assert not partial.complete and "provisional" in partial.notice
    assert "not verified" in partial.notice


@pytest.mark.parametrize("day", [date(2030, 3, 10), date(2030, 11, 3)])
def test_dst_summary_uses_real_elapsed_instants(day):
    result = calculate([], day=day, zone="America/New_York")
    assert result.longest_unallocated_minutes == 480
    assert result.working_end - result.working_start == timedelta(hours=8)


def test_ranking_only_returns_candidates_and_renormalizes_partial_evidence():
    slots = tuple(
        AvailableSlot(
            mode=Mode.MOCK,
            event_type_id=1,
            start=BASE + timedelta(hours=h),
            end=BASE + timedelta(hours=h, minutes=30),
        )
        for h in [9, 10, 13]
    )
    full = BookingPage(mode=Mode.MOCK, bookings=(booking(10.5),), complete=True)
    ranked = SlotRankingService().rank(slots, full, "UTC", "morning")
    assert {s.start for s, _ in ranked} == {s.start for s in slots}
    assert ranked[0][0] == slots[0]
    assert set(ranked[0][1].factors) == {"earlier", "preference", "buffer", "fragmentation"}
    assert all(0 <= r.score <= 1 for _, r in ranked)
    partial = SlotRankingService().rank(slots, full.model_copy(update={"complete": False}), "UTC")
    assert set(partial[0][1].factors) == {"earlier"} and partial[0][1].score == 1
    assert SlotRankingService().rank((), full, "UTC") == []


def test_plan_rejects_cycles_forward_self_and_excess_tasks():
    task = TaskProposal(intent=AgentIntent.LIST, description="Read schedule")
    validate_proposals([task, task.model_copy(update={"depends_on": [0]})], 5)
    for tasks in (
        [task.model_copy(update={"depends_on": [0]}), task],
        [task, task.model_copy(update={"depends_on": [1]})],
        [task] * 6,
    ):
        with pytest.raises(ValueError):
            validate_proposals(tasks, 5)


def test_primary_and_guest_emails_are_validated_deduplicated_and_bound():
    request = CreateBookingRequest(
        event_type_id=1,
        start=BASE,
        duration=30,
        attendee=ATTENDEE,
        guests=("GUEST@example.com", "guest@example.com", "synthetic@example.com"),
    )
    assert request.guests == ("guest@example.com",)
    with pytest.raises(ValueError):
        request.model_validate({**request.model_dump(), "guests": ["not-an-email"]})
    assert request.model_dump(mode="json")["guests"] == ["guest@example.com"]


@pytest.mark.parametrize("day,hours", [(date(2030, 3, 10), 23), (date(2030, 11, 3), 25)])
def test_full_dst_day_duration_uses_utc_elapsed_time(day, hours):
    from app.domain.time import day_bounds

    a, b = day_bounds(day, "America/New_York")
    item = booking(9).model_copy(update={"start": a, "end": b})
    result = calculate([item], day=day, zone="America/New_York")
    assert result.scheduled_minutes == result.occupied_minutes == hours * 60
    assert result.working_occupied_minutes == 480 and result.longest_unallocated_minutes == 0


@pytest.mark.asyncio
async def test_mock_multi_intent_and_flexible_window_are_not_hard_constraints():
    from app.integrations.llm.mock import MockLLMProvider

    provider = MockLLMProvider()
    pair = await provider.interpret("Book meetings with Alex and Sarah tomorrow afternoon", None)
    assert len(pair.tasks) == 2 and pair.tasks[0].parameters.attendee_name == "Alex"
    assert pair.tasks[1].parameters.attendee_name == "Sarah"
    for task in pair.tasks:
        assert task.parameters.temporal.day == "tomorrow" and not task.parameters.attendee_email
    flexible = await provider.interpret(
        "Book a 30 minute meeting tomorrow with Alex, alex@example.com preferably morning", None
    )
    assert (
        flexible.parameters.preferred_window == "morning"
        and flexible.parameters.temporal.time is None
    )
    invalid = await provider.interpret(
        "Book a meeting with Alex, alex@example.com guests good@example.com, invalid", None
    )
    assert invalid.parameters.guests_unresolved


@pytest.mark.asyncio
async def test_live_guest_request_and_response_contract_are_http_mocked():
    import json

    import respx

    from app.integrations.cal.client import CalClient
    from app.integrations.cal.live import LiveCalProvider
    from backend.tests.unit.scheduling.test_client import BOOKING

    with respx.mock() as router:
        route = router.post("https://api.cal.com/v2/bookings").respond(
            201, json={"status": "success", "data": {**BOOKING, "guests": ["guest@example.com"]}}
        )
        client = CalClient("cal_synthetic_short", "https://api.cal.com/v2/")
        request = CreateBookingRequest(
            event_type_id=1,
            start=datetime.fromisoformat(BOOKING["start"]),
            duration=30,
            attendee=BookingAttendee(
                name="Synthetic Owner", email="owner@example.com", timezone="UTC"
            ),
            guests=("guest@example.com",),
        )
        result = await LiveCalProvider(client, "UTC").create_booking(request)
        assert json.loads(route.calls[0].request.content)["guests"] == ["guest@example.com"]
        assert result.guests == ("guest@example.com",)
        await client.close()
