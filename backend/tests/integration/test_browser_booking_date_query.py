"""Fixed-clock reproduction of cross-conversation UTC/New York week-boundary queries."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.domain.enums import Mode
from backend.tests.integration.test_conversation import conversation as conversation
from backend.tests.integration.test_conversation import say

pytestmark = pytest.mark.asyncio(loop_scope="session")


@pytest.mark.parametrize(
    "instant,relative_includes",
    [
        ("2030-01-07T01:00:00+00:00", False),
        ("2030-07-08T01:00:00+00:00", False),
        ("2030-01-07T12:00:00+00:00", True),
    ],
    ids=["winter_week_boundary", "summer_week_boundary", "same_week_control"],
)
async def test_actual_booking_date_and_utc_find_exact_uid_in_new_conversation(
    conversation,  # noqa: F811
    instant,
    relative_includes,
):
    agent, sid, _, factory, _ = conversation
    now = datetime.fromisoformat(instant)
    scoped = factory.for_workspace(uuid4())
    scoped.clock = lambda: now
    agent.clock, agent.scheduling = scoped.clock, scoped
    assert agent.mode == scoped.settings.app_mode == Mode.MOCK
    try:
        preview = await say(
            agent,
            sid,
            "Book a 30 minute meeting next Monday at 4 PM "
            "with Synthetic Founder, founder@example.com in UTC",
        )
        assert preview.status == "confirmation_required"
        created = await say(agent, sid, "Confirm")
        assert created.action_state == "SUCCEEDED"
        booking = created.bookings[0].booking
        assert booking.status == "accepted"
        new_sid = await agent.create("America/New_York")
        relative = await say(agent, new_sid, "List my meetings next week")
        assert (booking.uid in [b.booking.uid for b in relative.bookings]) == relative_includes
        day = booking.start.astimezone(UTC).date().isoformat()
        actual = await say(agent, new_sid, f"List my meetings on {day} in UTC")
        assert actual.display_timezone == "UTC"
        assert [b.booking for b in actual.bookings] == [booking]
        assert not actual.preview and actual.action_state is None
    finally:
        # This workspace was allocated by this test; never reset an owner namespace.
        await scoped.for_session(sid).provider.reset()
