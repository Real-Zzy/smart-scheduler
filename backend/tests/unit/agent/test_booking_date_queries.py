"""Synthetic date-query regressions without Docker, paid inference or provider IO."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agent.time import resolve
from app.domain.enums import Mode
from app.integrations.llm.mock import MockLLMProvider
from app.schemas.agent import TemporalExpression
from app.schemas.scheduling import AccountProfile, Booking, BookingPage, BookingQuery
from app.services.account import AccountService
from app.services.bookings import BookingService
from app.services.event_types import EventTypeService


@pytest.mark.parametrize(
    "instant,relative_includes",
    [
        ("2030-01-07T01:00:00+00:00", False),
        ("2030-07-08T01:00:00+00:00", False),
        ("2030-01-07T12:00:00+00:00", True),
    ],
    ids=["winter_week_boundary", "summer_week_boundary", "same_week_control"],
)
async def test_actual_booking_date_utc_query_retains_exact_identity(instant, relative_includes):
    now = datetime.fromisoformat(instant)

    def clock():
        return now

    window = resolve(
        TemporalExpression(day="next Monday", time="16:00", timezone="UTC"),
        "America/New_York",
        clock,
    )
    booking = Booking(
        mode=Mode.MOCK,
        uid="synthetic_verified_uid",
        event_type_id=1,
        start=window.start,
        end=window.end,
        status="accepted",
        host_ids=(1,),
        attendees=(),
    )
    provider = MagicMock(mode=Mode.MOCK)
    provider.get_profile = AsyncMock(
        return_value=AccountProfile(mode=Mode.MOCK, id=1, timezone="America/New_York")
    )
    provider.list_bookings = AsyncMock(
        return_value=BookingPage(mode=Mode.MOCK, bookings=(booking,))
    )
    service = BookingService(provider, AccountService(provider), EventTypeService(provider), clock)
    language = MockLLMProvider()
    relative = await language.interpret("List my meetings next week", None)
    relative_window = resolve(relative.parameters.temporal, "America/New_York", clock, read=True)
    old_result = await service.list(BookingQuery(window=relative_window))
    assert (booking.uid in [b.uid for b in old_result.bookings]) == relative_includes
    actual_date = booking.start.astimezone(UTC).date().isoformat()
    explicit = await language.interpret(f"List my meetings on {actual_date} in UTC", None)
    assert explicit.parameters.temporal.timezone == "UTC"
    explicit_window = resolve(explicit.parameters.temporal, "America/New_York", clock, read=True)
    result = await service.list(BookingQuery(window=explicit_window))
    assert result.bookings == (booking,)
    assert result.complete
