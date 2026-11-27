"""Deterministic temporal semantics and bounded complete/partial listing behavior."""

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.domain.enums import Mode
from app.domain.time import day_bounds, local_to_utc, require_future, to_utc
from app.integrations.cal.errors import ProviderUnavailable, UnsupportedEventType
from app.schemas.scheduling import (
    AccountProfile,
    Booking,
    BookingAttendee,
    BookingPage,
    BookingQuery,
    BookingStatus,
    EventType,
    TimeRange,
)
from app.services.scheduling import SchedulingServices

NOW = datetime(2030, 1, 1, tzinfo=UTC)


def test_timezone_conversion_and_dst_boundaries():
    assert local_to_utc(datetime(2030, 1, 7, 9), "America/New_York").hour == 14
    assert local_to_utc(datetime(2030, 1, 7, 9), "Asia/Tokyo").hour == 0
    start, end = day_bounds(date(2026, 3, 8), "America/New_York")
    assert (end - start).total_seconds() == 23 * 3600
    start, end = day_bounds(date(2026, 11, 1), "America/New_York")
    assert (end - start).total_seconds() == 25 * 3600
    with pytest.raises(ValueError, match="ambiguous"):
        local_to_utc(datetime(2026, 11, 1, 1, 30), "America/New_York")
    assert local_to_utc(datetime(2026, 11, 1, 1, 30), "America/New_York", 0) != local_to_utc(
        datetime(2026, 11, 1, 1, 30), "America/New_York", 1
    )
    with pytest.raises(ValueError, match="does not exist"):
        local_to_utc(datetime(2026, 3, 8, 2, 30), "America/New_York")


def test_invalid_time_ranges_and_past_validation():
    with pytest.raises(ValueError):
        to_utc(datetime(2030, 1, 1))
    with pytest.raises(ValidationError):
        TimeRange(start="2030-01-01T00:00:00", end="2030-01-02T00:00:00Z")
    with pytest.raises(ValidationError):
        TimeRange(start=NOW, end=NOW)
    with pytest.raises(ValueError):
        require_future(NOW, lambda: NOW)


def booking(uid="sample", start="2030-01-07T09:00:00Z", end="2030-01-07T10:00:00Z"):
    return Booking(
        mode=Mode.MOCK,
        uid=uid,
        event_type_id=1,
        start=start,
        end=end,
        status=BookingStatus.ACCEPTED,
        attendees=(BookingAttendee(name="Example", email="test@example.com", timezone="UTC"),),
        host_ids=(1,),
    )


def services(pages):
    provider = AsyncMock()
    provider.mode = Mode.MOCK
    provider.get_profile.return_value = AccountProfile(mode=Mode.MOCK, id=1, timezone="UTC")
    provider.list_event_types.return_value = (
        EventType(
            mode=Mode.MOCK, id=1, title="Meeting", duration=30, durations=(15, 30), owner_ids=(1,)
        ),
    )
    provider.list_bookings.side_effect = pages
    return SchedulingServices(provider, AsyncMock(), clock=lambda: NOW), provider


async def test_multiple_pages_dedup_sort_and_overlap_semantics():
    first = booking()
    second = booking("other", "2030-01-07T11:00:00Z", "2030-01-07T12:00:00Z")
    service, provider = services(
        [
            BookingPage(mode=Mode.MOCK, bookings=(first,), complete=False, next_cursor="next"),
            BookingPage(mode=Mode.MOCK, bookings=(first, second)),
        ]
    )
    query = BookingQuery(window=TimeRange(start="2030-01-07T09:30:00Z", end="2030-01-07T11:00:00Z"))
    result = await service.bookings.list(query)
    assert result.complete and result.bookings == (first,)
    assert provider.list_bookings.await_args_list[1].args[1] == "next"


@pytest.mark.parametrize(
    "pages,limit,reason",
    [
        ([BookingPage(mode=Mode.MOCK, complete=False, next_cursor="same")] * 2, 10, "repeated"),
        ([BookingPage(mode=Mode.MOCK, complete=False, next_cursor="next")], 1, "page_limit"),
        (
            [
                BookingPage(mode=Mode.MOCK, complete=False, next_cursor="next"),
                ProviderUnavailable(),
            ],
            10,
            "provider_error",
        ),
    ],
)
async def test_partial_results_are_explicit(pages, limit, reason):
    service, _ = services(pages)
    result = await service.bookings.list(BookingQuery(max_pages=limit))
    assert not result.complete and reason in result.limitation


async def test_empty_and_multiple_status_queries():
    from app.schemas.scheduling import BookingFilter

    service, provider = services([BookingPage(mode=Mode.MOCK), BookingPage(mode=Mode.MOCK)])
    result = await service.bookings.list(
        BookingQuery(statuses=(BookingFilter.PAST, BookingFilter.UPCOMING))
    )
    assert result.complete and not result.bookings
    assert [c.args[0] for c in provider.list_bookings.await_args_list] == [
        BookingFilter.PAST,
        BookingFilter.UPCOMING,
    ]


async def test_event_matching_reports_alternatives_without_inventing_types():
    service, _ = services([])
    assert (await service.event_types.match(15)).matches
    result = await service.event_types.match(60)
    assert not result.matches and result.alternatives and result.limitation
    with pytest.raises(UnsupportedEventType):
        await service.event_types.require(999, 30)


async def test_documented_status_anchor_cannot_claim_complete_arbitrary_overlap():
    from app.schemas.scheduling import BookingFilter

    service, _ = services([BookingPage(mode=Mode.MOCK)])
    page = await service.bookings.list(
        BookingQuery(
            statuses=(BookingFilter.UPCOMING,),
            window=TimeRange(start="2030-01-07T09:00:00Z", end="2030-01-07T10:00:00Z"),
        )
    )
    assert not page.complete and "provider_status_anchor" in page.limitation
