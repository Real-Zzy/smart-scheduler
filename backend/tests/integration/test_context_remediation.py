"""Reproduce actual structured-output defects against durable production workflows."""

import pytest
from sqlalchemy import select

from app.db.models import Action, OperationAttempt
from app.domain.enums import ActionState
from app.integrations.llm.mock import MockLLMProvider
from app.schemas.agent import (
    AgentIntent,
    ExtractedParameters,
    IntentExtractionResult,
    TemporalExpression,
)
from backend.tests.integration.test_conversation import BOOK, say
from backend.tests.integration.test_conversation import conversation as conversation

pytestmark = pytest.mark.asyncio(loop_scope="session")


async def test_primary_followup_bypasses_bad_model_and_preserves_hard_window(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation

    class Language:
        async def interpret(self, text, active):
            assert "@" not in text, "Bare pending email must not invoke the model"
            return IntentExtractionResult(
                intent=AgentIntent.BOOK,
                parameters=ExtractedParameters(
                    attendee_name="Synthetic Founder",
                    duration=30,
                    guests=["Synthetic Founder"],
                    guests_unresolved=True,
                    temporal=TemporalExpression(day="2026-11-28"),
                    preferred_window="afternoon",
                ),
            )

    agent.llm = Language()
    first = await say(
        agent, sid, "Book a 30 minute meeting tomorrow afternoon with Synthetic Founder"
    )
    assert first.questions == ["attendee_email"]
    slots = await say(agent, sid, "founder@example.com")
    assert slots.slots and all(
        12 <= __import__("datetime").datetime.fromisoformat(s.start).hour < 17 for s in slots.slots
    )
    preview = await say(agent, sid, "2")
    params = preview.preview["parameters"]
    assert (
        params["attendee"]["name"] == "Synthetic Founder"
        and params["attendee"]["email"] == "founder@example.com"
    )
    assert not params["guests"]
    async with db.sessions() as session:
        assert not list(
            await session.scalars(
                select(OperationAttempt).join(Action).where(Action.session_id == sid)
            )
        )
    result = await say(new(), sid, "Confirm")
    assert result.action_state == "SUCCEEDED" and result.bookings[0].booking.start.year == 2030


async def test_guest_removal_material_edit_supersedes_preview_and_cannot_execute_old(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation
    first = await say(agent, sid, BOOK + " guests first@example.com")
    assert first.preview["parameters"]["guests"] == ["first@example.com"]

    class Language:
        async def interpret(self, text, active):
            return IntentExtractionResult(intent=AgentIntent.MODIFY)

    agent.llm = Language()
    updated = await say(agent, sid, "Remove all guests")
    assert updated.preview and not updated.preview["parameters"]["guests"]
    async with db.sessions() as session:
        actions = list(await session.scalars(select(Action).where(Action.session_id == sid)))
        assert {a.state for a in actions} == {ActionState.PENDING, ActionState.SUPERSEDED}
        assert not list(
            await session.scalars(
                select(OperationAttempt).where(
                    OperationAttempt.action_id.in_([a.id for a in actions])
                )
            )
        )
    result = await say(new(), sid, "Confirm")
    assert result.action_state == "SUCCEEDED" and not result.bookings[0].booking.guests


async def test_misrouted_reschedule_reference_preserves_latest_replacement(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation
    await say(agent, sid, BOOK)
    original = await say(agent, sid, "Confirm")

    class Language:
        async def interpret(self, text, active):
            return IntentExtractionResult(
                intent=AgentIntent.RESCHEDULE,
                parameters=ExtractedParameters(
                    attendee_name="Synthetic Founder",
                    temporal=TemporalExpression(offset_minutes=60, relative_to_booking=True),
                ),
            )

    agent.llm = Language()
    preview = await say(agent, sid, "Move my meeting with Synthetic Founder one hour later")
    assert preview.preview["operation"] == "reschedule"
    moved = await say(new(), sid, "Confirm")
    assert moved.bookings[0].booking.previous_uid == original.bookings[0].booking.uid
    cancelled = await say(new(), sid, "Cancel the meeting we just moved")
    assert cancelled.preview["operation"] == "cancel"
    done = await say(new(), sid, "Confirm")
    assert (
        done.bookings[0].booking.uid == moved.bookings[0].booking.uid
        and done.booking_status == "cancelled"
    )


async def test_valid_plan_header_equivalence_still_needs_each_actual_approval(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation
    delegate = MockLLMProvider()

    class Language:
        async def interpret(self, text, active):
            result = await delegate.interpret(text, active)
            if result.tasks:
                result.intent = AgentIntent.UNSUPPORTED
            return result

    agent.llm = Language()
    plan = await say(
        agent,
        sid,
        BOOK + " and book a 30 minute meeting tomorrow at 3 PM with Sarah, sarah@example.com",
    )
    assert plan.plan.status == "waiting_approval"
    next_step = await say(new(), sid, "Confirm")
    assert next_step.plan.ordered_tasks[0].status == "succeeded"
    assert next_step.plan.ordered_tasks[1].status == "waiting_approval"
    final = await say(new(), sid, "Confirm")
    assert final.plan.status == "completed"


async def test_material_target_change_reloads_actual_booking_and_requires_new_approval(
    conversation,  # noqa: F811
):
    from app.schemas.agent import BookingReference

    agent, sid, new, _, db = conversation
    await say(agent, sid, BOOK)
    await say(agent, sid, "Confirm")
    await say(agent, sid, "Book a 30 minute meeting tomorrow at 3 PM with Sarah, sarah@example.com")
    second = await say(agent, sid, "Confirm")

    class Language:
        async def interpret(self, text, active):
            return IntentExtractionResult(
                intent=AgentIntent.MODIFY
                if text.startswith("Actually")
                else AgentIntent.RESCHEDULE,
                parameters=ExtractedParameters(
                    reference=BookingReference(
                        attendee="Sarah" if text.startswith("Actually") else "Synthetic Founder"
                    ),
                    temporal=TemporalExpression(offset_minutes=60, relative_to_booking=True),
                ),
            )

    agent.llm = Language()
    first = await say(agent, sid, "Move my meeting with Synthetic Founder one hour later")
    assert first.preview["operation"] == "reschedule"
    preview = await say(agent, sid, "Actually move my meeting with Sarah one hour later")
    assert preview.preview["operation"] == "reschedule"
    async with db.sessions() as session:
        pending = await session.scalar(
            select(Action).where(Action.session_id == sid, Action.state == ActionState.PENDING)
        )
        assert pending.payload["request"]["uid"] == second.bookings[0].booking.uid
        actions = list(await session.scalars(select(Action).where(Action.session_id == sid)))
        assert sum(a.state == ActionState.SUPERSEDED for a in actions) == 1
    result = await say(new(), sid, "Confirm")
    assert result.bookings[0].booking.previous_uid == second.bookings[0].booking.uid


async def test_new_reschedule_ordinal_retains_displayed_candidate_identity(conversation):  # noqa: F811
    from app.schemas.agent import BookingReference

    agent, sid, new, _, db = conversation
    await say(agent, sid, BOOK)
    original = await say(agent, sid, "Confirm")
    listed = await say(agent, sid, "List my meetings tomorrow")
    assert listed.bookings[0].booking.uid == original.bookings[0].booking.uid

    class Language:
        async def interpret(self, text, active):
            return IntentExtractionResult(
                intent=AgentIntent.RESCHEDULE,
                parameters=ExtractedParameters(
                    reference=BookingReference(text="the first one", ordinal=1),
                    temporal=TemporalExpression(offset_minutes=60, relative_to_booking=True),
                ),
            )

    agent.llm = Language()
    preview = await say(agent, sid, "Move the first one one hour later")
    assert preview.preview["operation"] == "reschedule"
    moved = await say(new(), sid, "Confirm")
    assert moved.bookings[0].booking.previous_uid == original.bookings[0].booking.uid


async def test_missing_am_pm_from_model_still_clarifies_without_preparation(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation

    class Language:
        async def interpret(self, text, active):
            return IntentExtractionResult(
                intent=AgentIntent.BOOK,
                parameters=ExtractedParameters(
                    attendee_name="Alex",
                    attendee_email="alex@example.com",
                    duration=30,
                    temporal=TemporalExpression(day="tomorrow", time="14:00"),
                ),
            )

    agent.llm = Language()
    result = await say(
        agent, sid, "Book a 30 minute meeting tomorrow at 2 with Alex, alex@example.com"
    )
    assert result.status.value == "clarification_required" and result.preview is None
    async with db.sessions() as session:
        assert not list(await session.scalars(select(Action).where(Action.session_id == sid)))
