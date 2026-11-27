"""Advanced shared workflows with real disposable PostgreSQL/Redis and synthetic providers."""

import pytest
from sqlalchemy import select

from app.db.models import Action, OperationAttempt
from app.schemas.agent import UserTurn
from backend.tests.integration.test_conversation import BOOK, say
from backend.tests.integration.test_conversation import conversation as conversation

pytestmark = pytest.mark.asyncio(loop_scope="session")


async def test_two_read_tasks_persist_and_duplicate_turn_replays(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation
    turn = UserTurn(text="Show my schedule today and tomorrow")
    result = await agent.turn(sid, turn)
    assert result.plan and result.plan.status == "completed", result
    assert len(result.plan.ordered_tasks) == 2
    assert all(t.status == "succeeded" for t in result.plan.ordered_tasks)
    repeated = await new().turn(sid, turn)
    assert repeated == result
    async with db.sessions() as session:
        assert not list(await session.scalars(select(Action).where(Action.session_id == sid)))


async def test_independent_writes_need_separate_approvals_after_restart(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation
    text = BOOK + " and book a 30 minute meeting tomorrow at 3 PM with Sarah, sarah@example.com"
    first = await say(agent, sid, text)
    assert first.plan and first.plan.status == "waiting_approval", first
    second = await say(new(), sid, "Confirm")
    assert second.plan and second.plan.ordered_tasks[0].status == "succeeded", second
    assert second.plan.ordered_tasks[1].status == "waiting_approval"
    async with db.sessions() as session:
        actions = list(await session.scalars(select(Action).where(Action.session_id == sid)))
        attempts = list(
            await session.scalars(
                select(OperationAttempt).where(
                    OperationAttempt.action_id.in_([a.id for a in actions])
                )
            )
        )
        assert len(actions) == 2 and len(attempts) == 1
    final = await say(new(), sid, "Confirm")
    assert final.plan.status == "completed", final
    assert [t.status for t in final.plan.ordered_tasks] == ["succeeded", "succeeded"]


async def test_cancel_then_book_freed_time_uses_verified_snapshot(conversation):  # noqa: F811
    agent, sid, new, factory, db = conversation
    await say(agent, sid, BOOK)
    original = await say(agent, sid, "Confirm")
    plan = await say(
        agent,
        sid,
        (
            "Cancel my meeting with Synthetic Founder and book a 30 "
            "minute meeting with Sarah, sarah@example.com at the freed-up time"
        ),
    )
    assert plan.plan and plan.preview and plan.preview["operation"] == "cancel", plan
    next_step = await say(new(), sid, "Confirm")
    assert next_step.plan.ordered_tasks[0].status == "succeeded", next_step
    assert next_step.preview and next_step.preview["operation"] == "book", next_step
    assert next_step.preview["parameters"]["start"] == original.bookings[
        0
    ].booking.start.isoformat().replace("+00:00", "Z")
    completed = await say(new(), sid, "Confirm")
    assert completed.plan.status == "completed", completed
    assert completed.bookings[0].booking.attendees[0].email == "sarah@example.com"


async def test_rejected_prerequisite_blocks_dependent_and_keeps_plan(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation
    await say(agent, sid, BOOK)
    await say(agent, sid, "Confirm")
    await say(
        agent,
        sid,
        (
            "Cancel my meeting with Synthetic Founder and book a 30 "
            "minute meeting with Sarah, sarah@example.com at the freed-up time"
        ),
    )
    result = await say(new(), sid, "No")
    assert result.plan and result.plan.status == "partial_failure", result
    assert [t.status for t in result.plan.ordered_tasks] == ["rejected", "blocked"]


async def test_task_clarification_and_later_update_do_not_share_attendees(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation
    plan = await say(
        agent,
        sid,
        (
            "Book a 30 minute meeting tomorrow at 1 PM with Alex and "
            "book a 30 minute meeting tomorrow at 3 PM with Sarah"
        ),
    )
    assert plan.plan.status == "waiting_information"
    plan = await say(new(), sid, "For task 2, email sarah@example.com")
    assert plan.plan.ordered_tasks[0].parameters.attendee_email is None
    assert plan.plan.ordered_tasks[1].parameters.attendee_email == "sarah@example.com"
    preview = await say(new(), sid, "email alex@example.com")
    assert preview.preview["parameters"]["attendee"]["email"] == "alex@example.com"
    next_step = await say(new(), sid, "Confirm")
    assert next_step.preview["parameters"]["attendee"]["email"] == "sarah@example.com"


async def test_unknown_prerequisite_remains_blocked_without_redispatch(conversation, monkeypatch):  # noqa: F811
    from app.integrations.cal.errors import UncertainMutation
    from app.integrations.cal.mock import MockCalProvider

    agent, sid, new, _, db = conversation
    await say(agent, sid, BOOK)
    await say(agent, sid, "Confirm")
    await say(
        agent,
        sid,
        (
            "Cancel my meeting with Synthetic Founder and book a 30 "
            "minute meeting with Sarah, sarah@example.com at the freed-up time"
        ),
    )
    real = MockCalProvider.cancel_booking

    async def lost(self, *args, **kwargs):
        await real(self, *args, **kwargs)
        raise UncertainMutation()

    monkeypatch.setattr(MockCalProvider, "cancel_booking", lost)
    result = await say(new(), sid, "Confirm")
    assert result.plan.status == "unknown"
    assert [t.status for t in result.plan.ordered_tasks] == ["unknown", "blocked"]
    result = await say(new(), sid, "Confirm")
    assert result.plan.status == "unknown" and result.preview is None
    recovered = await say(new(), sid, "reconcile")
    assert recovered.plan.ordered_tasks[0].status == "succeeded", recovered
    assert recovered.preview and recovered.preview["operation"] == "book"
    async with db.sessions() as session:
        actions = list(await session.scalars(select(Action).where(Action.session_id == sid)))
        mutations = list(
            await session.scalars(
                select(OperationAttempt).where(
                    OperationAttempt.action_id.in_([a.id for a in actions])
                )
            )
        )
        assert sum(a.details.get("kind") == "mutation" for a in mutations) == 2


async def test_plan_guest_material_preview_and_reschedule_preservation(conversation):  # noqa: F811
    agent, sid, _, _, db = conversation
    preview = await say(agent, sid, BOOK + " guests guest@example.com, guest@example.com")
    assert preview.preview["parameters"]["guests"] == ["guest@example.com"]
    created = await say(agent, sid, "Confirm")
    assert created.bookings[0].booking.guests == ("guest@example.com",)
    await say(agent, sid, "Move it one hour later")
    moved = await say(agent, sid, "Confirm")
    assert moved.bookings[0].booking.guests == ("guest@example.com",)


async def test_plan_scoped_orphan_preparation_recovers_without_duplicate(conversation, monkeypatch):  # noqa: F811
    from datetime import timedelta

    from backend.tests.integration.test_conversation import NOW

    agent, sid, new, factory, db = conversation
    factory.settings = factory.settings.model_copy(update={"action_expiration_seconds": 3600})
    original_save = agent._save

    class ProcessStopped(BaseException):
        pass

    async def interrupt(root, ctx):
        if ctx.pending:
            raise ProcessStopped()
        await original_save(root, ctx)

    monkeypatch.setattr(agent, "_save", interrupt)
    with pytest.raises(ProcessStopped):
        await say(
            agent,
            sid,
            BOOK + " and book a 30 minute meeting tomorrow at 3 PM with Sarah, sarah@example.com",
        )
    restored = new()
    restored.clock = lambda: NOW + timedelta(seconds=901)
    result = await say(restored, sid, "Confirm")
    assert result.preview and result.plan.status == "waiting_approval", result
    async with db.sessions() as session:
        actions = list(await session.scalars(select(Action).where(Action.session_id == sid)))
        assert len(actions) == 1
        assert not list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id == actions[0].id)
            )
        )
    result = await say(restored, sid, "Confirm")
    assert result.plan.ordered_tasks[0].status == "succeeded", result
    assert result.plan.ordered_tasks[1].status == "waiting_approval"


async def test_prefixed_confirmation_is_not_whole_user_authorization(conversation):  # noqa: F811
    agent, sid, _, _, db = conversation
    await say(
        agent,
        sid,
        BOOK + " and book a 30 minute meeting tomorrow at 3 PM with Sarah, sarah@example.com",
    )
    result = await say(agent, sid, "Task 1 Confirm")
    assert result.plan.status == "waiting_approval"
    async with db.sessions() as session:
        ids = list(await session.scalars(select(Action.id).where(Action.session_id == sid)))
        assert not list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id.in_(ids))
            )
        )


async def test_reschedule_plan_passes_latest_replacement_to_dependent_cancel(conversation):  # noqa: F811
    agent, sid, new, _, db = conversation
    await say(agent, sid, BOOK)
    created = await say(agent, sid, "Confirm")
    original = created.bookings[0].booking.uid
    preview = await say(agent, sid, "Move it one hour later and cancel it after that")
    assert preview.plan.status == "waiting_approval", preview
    approval = UserTurn(text="Confirm")
    next_step = await new().turn(sid, approval)
    replacement = next_step.plan.ordered_tasks[0].outcome_booking
    assert replacement.uid != original and replacement.previous_uid == original
    assert next_step.preview["operation"] == "cancel"
    async with db.sessions() as session:
        action = await session.get(Action, next_step.plan.ordered_tasks[1].related_action_id)
        assert action.payload["request"]["uid"] == replacement.uid
    assert await new().turn(sid, approval) == next_step
    final = await say(new(), sid, "Confirm")
    assert final.plan.status == "completed" and final.booking_status == "cancelled"
    assert final.bookings[0].booking.uid == replacement.uid


async def test_edit_active_plan_preview_supersedes_only_current_action(conversation):  # noqa: F811
    from app.domain.enums import ActionState

    agent, sid, new, _, db = conversation
    first = await say(
        agent,
        sid,
        BOOK + " and book a 30 minute meeting tomorrow at 3 PM with Sarah, sarah@example.com",
    )
    old = first.plan.ordered_tasks[0].related_action_id
    edited = await say(new(), sid, "For task 1, actually make it 4 PM instead")
    assert edited.plan.status == "waiting_approval", edited
    assert edited.plan.ordered_tasks[0].related_action_id != old
    async with db.sessions() as session:
        previous = await session.get(Action, old)
        assert previous.state == ActionState.SUPERSEDED
        assert not list(
            await session.scalars(select(OperationAttempt).where(OperationAttempt.action_id == old))
        )
    next_step = await say(new(), sid, "Confirm")
    assert next_step.plan.ordered_tasks[0].outcome_booking.start.hour == 16
    assert next_step.preview["parameters"]["attendee"]["email"] == "sarah@example.com"
