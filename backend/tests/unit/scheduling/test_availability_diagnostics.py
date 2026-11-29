"""Evidence-grounded empty-slot diagnosis using synthetic data and HTTP mocks only."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
import respx

from app.domain.enums import Mode
from app.integrations.cal.client import CalClient
from app.integrations.cal.errors import MalformedResponse, PermissionFailure, ProviderUnavailable
from app.integrations.cal.live import LiveCalProvider
from app.schemas.scheduling import (
    AccountProfile,
    AvailabilityQuery,
    Booking,
    BookingPage,
    TimeRange,
)
from app.schemas.working_hours import AvailabilitySchedule
from app.services.availability_diagnostics import AvailabilityDiagnosticService

BASE = "https://api.cal.com/v2/"


def query(start="2030-01-08T13:00:00Z", end=None, duration=30, **changes):
    start = datetime.fromisoformat(start)
    end = datetime.fromisoformat(end) if end else start + timedelta(minutes=duration)
    return AvailabilityQuery(
        event_type_id=1, window=TimeRange(start=start, end=end), duration=duration, **changes
    )


def schedule(**changes):
    data = dict(
        id=2,
        owner_id=1,
        mode="mock",
        name="Synthetic event-specific schedule",
        timezone="UTC",
        is_default=False,
        availability=[
            dict(
                days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                start="09:00",
                end="17:00",
            )
        ],
        overrides=[],
    )
    return AvailabilitySchedule.model_validate(data | changes)


def booking(start="2030-01-08T13:00:00Z", end=None, **changes):
    start = datetime.fromisoformat(start)
    return Booking(
        mode="mock",
        uid="synthetic_private_uid",
        event_type_id=1,
        start=start,
        end=datetime.fromisoformat(end) if end else start + timedelta(minutes=30),
        status=changes.pop("status", "accepted"),
        host_ids=(1,),
        attendees=(),
        **changes,
    )


def setup(hours=None, values=(), complete=True):
    provider = MagicMock(mode=Mode.MOCK)
    provider.get_event_schedule = AsyncMock(return_value=hours or schedule())
    account = MagicMock()
    account.get = AsyncMock(return_value=AccountProfile(mode="mock", id=1, timezone="UTC"))
    bookings = MagicMock()
    bookings.list = AsyncMock(
        return_value=BookingPage(mode="mock", bookings=values, complete=complete)
    )
    return AvailabilityDiagnosticService(provider, account, bookings)


def codes(result):
    return [f.code for f in result.findings]


async def test_all_verified_reasons_are_listed_without_private_identifiers():
    service = setup(values=(booking("2030-01-08T18:00:00Z"),))
    result = await service.diagnose(
        query("2030-01-08T18:00:00Z", "2030-01-08T18:15:00Z", duration=60)
    )
    assert codes(result) == ["window_too_short", "outside_working_hours", "booking_conflict"]
    assert "15 minutes" in result.text() and "requires 60 minutes" in result.text()
    assert "09:00–17:00" in result.text() and "time zone: UTC" in result.text()
    assert "synthetic_private_uid" not in result.text() and "owner_id" not in result.text()
    service.provider.get_event_schedule.assert_awaited_once_with(1)
    service.account.get.assert_awaited_once_with(fresh=True)


async def test_short_window_inside_hours_is_not_outside_working_hours():
    result = await setup().diagnose(query(end="2030-01-08T13:15:00Z", duration=60))
    assert codes(result) == ["window_too_short"]


async def test_actual_event_schedule_can_differ_from_default_hours():
    hours = schedule(availability=[dict(days=["Tuesday"], start="18:00", end="22:00")])
    result = await setup(hours).diagnose(query())
    assert codes(result) == ["outside_working_hours"] and "18:00–22:00" in result.text()
    result = await setup(hours).diagnose(query("2030-01-08T19:00:00Z"))
    assert not result.findings and "exact reason is unknown" in result.text()


async def test_overlap_in_a_broad_window_does_not_claim_every_start_is_blocked():
    result = await setup(values=(booking(),)).diagnose(
        query("2030-01-08T09:00:00Z", "2030-01-08T17:00:00Z")
    )
    assert codes(result) == ["booking_conflict"]
    assert "does not establish that every possible start time is blocked" in result.text()


@pytest.mark.parametrize(
    "changes",
    [
        {"status": "cancelled"},
        {"status": "rejected"},
        {"replacement_uid": "replacement_uid"},
    ],
)
async def test_inactive_or_superseded_bookings_are_not_conflicts(changes):
    result = await setup(values=(booking(**changes),)).diagnose(query())
    assert not result.findings and "unknown" in result.text()


async def test_rescheduling_excludes_the_original_but_keeps_other_active_bookings():
    original = booking()
    other = booking().model_copy(update={"uid": "other_uid", "status": "awaiting_host"})
    result = await setup(values=(original, other)).diagnose(
        query(booking_uid_to_reschedule=original.uid)
    )
    assert codes(result) == ["booking_conflict"] and "1 active" in result.text()
    result = await setup(values=(original,)).diagnose(query(booking_uid_to_reschedule=original.uid))
    assert not result.findings and "unknown" in result.text()


async def test_adjacent_bookings_do_not_overlap_and_partial_results_remain_partial():
    before = booking("2030-01-08T12:30:00Z")
    after = booking("2030-01-08T13:30:00Z")
    result = await setup(values=(before, after), complete=False).diagnose(query())
    assert not result.findings and "incomplete" in result.text() and "unknown" in result.text()
    result = await setup(values=(booking(),), complete=False).diagnose(query())
    assert codes(result) == ["booking_conflict"] and result.unverified


@pytest.mark.parametrize("failed", ["schedule", "bookings", "both"])
async def test_read_failures_preserve_other_evidence_without_guessing_or_leaking(failed):
    service = setup(values=(booking("2030-01-08T18:00:00Z"),))
    if failed in {"schedule", "both"}:
        service.provider.get_event_schedule.side_effect = ProviderUnavailable()
    if failed in {"bookings", "both"}:
        service.bookings.list.side_effect = ProviderUnavailable()
    result = await service.diagnose(query("2030-01-08T18:00:00Z"))
    assert result.unverified
    assert ("outside_working_hours" in codes(result)) == (failed == "bookings")
    assert ("booking_conflict" in codes(result)) == (failed == "schedule")
    if failed == "both":
        assert "exact reason is unknown" in result.text()


@pytest.mark.parametrize("changes", [{"owner_id": 2}, {"mode": "live"}])
async def test_foreign_or_cross_mode_schedule_is_unknown_not_outside_hours(changes):
    result = await setup(schedule(**changes)).diagnose(query("2030-01-08T18:00:00Z"))
    assert not result.findings and result.unverified


async def test_closed_date_override_replaces_weekly_hours_and_open_override_opens_weekend():
    closed = schedule(overrides=[dict(date="2030-01-08", start="00:00", end="00:00")])
    assert codes(await setup(closed).diagnose(query())) == ["outside_working_hours"]
    opened = schedule(overrides=[dict(date="2030-01-12", start="10:00", end="14:00")])
    assert not (await setup(opened).diagnose(query("2030-01-12T12:00:00Z"))).findings


async def test_split_shifts_and_adjacent_intervals_use_continuous_duration():
    hours = schedule(
        availability=[
            dict(days=["Tuesday"], start="09:00", end="12:00"),
            dict(days=["Tuesday"], start="13:00", end="17:00"),
        ]
    )
    assert codes(await setup(hours).diagnose(query("2030-01-08T11:45:00Z"))) == [
        "outside_working_hours"
    ]
    adjacent = schedule(
        availability=[
            dict(days=["Tuesday"], start="09:00", end="12:00"),
            dict(days=["Tuesday"], start="12:00", end="17:00"),
        ]
    )
    assert not (await setup(adjacent).diagnose(query("2030-01-08T11:45:00Z"))).findings


async def test_schedule_timezone_is_not_the_query_timezone():
    hours = schedule(timezone="America/New_York")
    assert codes(await setup(hours).diagnose(query("2030-01-08T13:00:00Z"))) == [
        "outside_working_hours"
    ]
    assert not (await setup(hours).diagnose(query("2030-01-08T14:00:00Z"))).findings


async def test_midnight_and_dst_boundaries_do_not_use_naive_wall_duration():
    hours = schedule(
        availability=[
            dict(days=["Tuesday"], start="23:00", end="24:00"),
            dict(days=["Wednesday"], start="00:00", end="01:00"),
        ]
    )
    assert not (await setup(hours).diagnose(query("2030-01-08T23:30:00Z", duration=60))).findings
    ambiguous = schedule(
        timezone="America/New_York",
        availability=[dict(days=["Sunday"], start="01:30", end="04:00")],
    )
    result = await setup(ambiguous).diagnose(query("2030-11-03T06:00:00Z"))
    assert not result.findings and result.unverified


SCHEDULE_DATA = dict(
    id=2,
    ownerId=1,
    name="Synthetic",
    timeZone="UTC",
    isDefault=False,
    availability=[dict(days=["Tuesday"], startTime="18:00", endTime="22:00")],
    overrides=[],
)
EVENT_DATA = dict(id=1, title="Synthetic meeting", ownerId=1, lengthInMinutes=30, scheduleId=2)


async def test_live_event_specific_schedule_binding_uses_only_versioned_gets():
    with respx.mock() as router:
        event = router.get(BASE + "event-types/1").respond(
            200, json={"status": "success", "data": EVENT_DATA}
        )
        hours = router.get(BASE + "schedules/2").respond(
            200, json={"status": "success", "data": SCHEDULE_DATA}
        )
        client = CalClient("cal_synthetic_diagnosis", BASE)
        try:
            value = await LiveCalProvider(client).get_event_schedule(1)
            assert value.id == 2 and value.availability[0].start == "18:00"
            assert event.calls[0].request.headers["cal-api-version"] == "2026-06-12"
            assert hours.calls[0].request.headers["cal-api-version"] == "2024-06-11"
            assert all(c.request.method == "GET" for c in router.calls)
        finally:
            await client.close()


async def test_only_explicit_null_binding_uses_default_and_missing_binding_is_unknown():
    with respx.mock() as router:
        event = router.get(BASE + "event-types/1").respond(
            200, json={"status": "success", "data": EVENT_DATA | {"scheduleId": None}}
        )
        default = router.get(BASE + "schedules/default").respond(
            200, json={"status": "success", "data": SCHEDULE_DATA | {"isDefault": True}}
        )
        client = CalClient("cal_synthetic_diagnosis", BASE)
        try:
            assert (await LiveCalProvider(client).get_event_schedule(1)).is_default
            event.respond(
                200,
                json={
                    "status": "success",
                    "data": {k: v for k, v in EVENT_DATA.items() if k != "scheduleId"},
                },
            )
            with pytest.raises(MalformedResponse):
                await LiveCalProvider(client).get_event_schedule(1)
            assert default.call_count == 1
        finally:
            await client.close()


@pytest.mark.parametrize("changes", [{"id": 3}, {"ownerId": 2}])
async def test_wrong_schedule_id_or_owner_cannot_explain_availability(changes):
    with respx.mock() as router:
        router.get(BASE + "event-types/1").respond(
            200, json={"status": "success", "data": EVENT_DATA}
        )
        router.get(BASE + "schedules/2").respond(
            200, json={"status": "success", "data": SCHEDULE_DATA | changes}
        )
        client = CalClient("cal_synthetic_diagnosis", BASE)
        try:
            with pytest.raises(PermissionFailure):
                await LiveCalProvider(client).get_event_schedule(1)
        finally:
            await client.close()
