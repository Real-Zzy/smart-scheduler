"""Empty-slot diagnostics through the shared graph and web transport, Mock only."""

from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from app.db.models import Action, OperationAttempt
from app.integrations.cal.errors import ProviderUnavailable
from app.integrations.cal.mock import MockCalProvider
from app.schemas.agent import (
    AgentIntent,
    BookingReference,
    ExtractedParameters,
    IntentExtractionResult,
    TemporalExpression,
)
from app.services.availability_diagnostics import AvailabilityDiagnosticService
from backend.tests.integration.test_conversation import BOOK, say
from backend.tests.integration.test_conversation import conversation as conversation
from backend.tests.integration.test_web import browser as browser
from backend.tests.integration.test_web import new, send

pytestmark = pytest.mark.asyncio(loop_scope="session")


async def test_outside_hours_and_failed_reads_only_clarify_never_prepare(conversation, monkeypatch):  # noqa: F811
    agent, sid, _, _, db = conversation
    result = await say(agent, sid, BOOK.replace("1 PM", "6 PM"))
    assert result.status == "clarification_required" and "Outside working hours" in result.text
    assert "09:00–17:00" in result.text and "time zone: UTC" in result.text
    assert result.preview is None and result.approval_action_id is None
    assert any(t.name == "diagnose_availability" for t in result.tool_results)
    monkeypatch.setattr(
        MockCalProvider, "get_event_schedule", AsyncMock(side_effect=ProviderUnavailable())
    )
    monkeypatch.setattr(
        MockCalProvider, "list_bookings", AsyncMock(side_effect=ProviderUnavailable())
    )
    result = await say(agent, sid, BOOK.replace("1 PM", "6 PM"))
    assert "exact reason is unknown" in result.text
    assert "could not be verified" in result.text and result.preview is None
    async with db.sessions() as session:
        assert not list(await session.scalars(select(Action).where(Action.session_id == sid)))


async def test_booking_overlap_is_grounded_without_preparing_another_action(conversation):  # noqa: F811
    agent, sid, _, factory, db = conversation
    await say(agent, sid, BOOK)
    created = await say(agent, sid, "Confirm")
    uid = created.bookings[0].booking.uid
    result = await say(agent, sid, BOOK)
    assert "Existing booking conflict" in result.text and "1 active" in result.text
    assert uid not in result.text and result.preview is None
    assert (await factory.for_session(sid).bookings.get(uid)).status == "accepted"
    async with db.sessions() as session:
        actions = list(await session.scalars(select(Action).where(Action.session_id == sid)))
        assert len(actions) == 1
        assert (
            len(
                list(
                    await session.scalars(
                        select(OperationAttempt).where(OperationAttempt.action_id == actions[0].id)
                    )
                )
            )
            == 1
        )


async def test_reschedule_excludes_original_and_never_writes(conversation, monkeypatch):  # noqa: F811
    agent, sid, _, factory, db = conversation
    await say(agent, sid, BOOK)
    created = await say(agent, sid, "Confirm")
    original = created.bookings[0].booking
    monkeypatch.setattr(MockCalProvider, "get_available_slots", AsyncMock(return_value=()))
    agent.llm.interpret = AsyncMock(
        return_value=IntentExtractionResult(
            intent=AgentIntent.RESCHEDULE,
            parameters=ExtractedParameters(
                reference=BookingReference(pronoun=True),
                temporal=TemporalExpression(day="tomorrow", time="13:00"),
            ),
        )
    )
    diagnose = AvailabilityDiagnosticService.diagnose
    queries = []

    async def spy(self, query):
        queries.append(query)
        return await diagnose(self, query)

    monkeypatch.setattr(AvailabilityDiagnosticService, "diagnose", spy)
    result = await say(agent, sid, "Reschedule it to tomorrow at 1 PM")
    assert queries[0].booking_uid_to_reschedule == original.uid
    assert "exact reason is unknown" in result.text and "booking conflict:" not in result.text
    assert (
        result.preview is None
        and (await factory.for_session(sid).bookings.get(original.uid)) == original
    )
    async with db.sessions() as session:
        assert len(list(await session.scalars(select(Action).where(Action.session_id == sid)))) == 1


async def test_nonempty_slots_do_not_invoke_diagnostics(conversation, monkeypatch):  # noqa: F811
    agent, sid, _, _, _ = conversation
    diagnose = AsyncMock(side_effect=AssertionError("No diagnosis for nonempty slots"))
    monkeypatch.setattr(AvailabilityDiagnosticService, "diagnose", diagnose)
    result = await say(agent, sid, BOOK)
    assert result.status == "confirmation_required"
    diagnose.assert_not_awaited()


async def test_web_stream_and_durable_history_include_only_grounded_diagnostic_text(browser):  # noqa: F811
    client, resources = browser
    sid = await new(client)
    result = await send(
        client,
        sid,
        "Book a 30 minute meeting tomorrow at 11 PM with Synthetic, synthetic@example.com in UTC",
    )
    assert (
        result["status"] == "clarification_required" and "Outside working hours" in result["text"]
    )
    assert result["preview"] is None and result["action_state"] is None
    history = (await client.get(f"/api/v1/sessions/{sid}/messages")).json()
    assert history[-1]["response"]["text"] == result["text"]
    assert all(
        t["name"] in {"match_event_types", "get_available_slots", "diagnose_availability"}
        for t in result["tool_results"]
    )
    async with resources.database.sessions() as db:
        assert not list(await db.scalars(select(Action).where(Action.session_id == sid)))
