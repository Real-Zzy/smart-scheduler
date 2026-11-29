"""Owned event-type edits through the shared graph using isolated Mock data only."""

from datetime import timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db.models import Action, OperationAttempt, Task
from app.domain.enums import ActionState
from app.integrations.cal.errors import UncertainMutation
from app.integrations.cal.mock import MockCalProvider
from app.schemas.agent import UserTurn
from app.schemas.scheduling import BookingQuery, UpdateEventTypeRequest
from backend.tests.integration.test_conversation import BOOK, NOW, say
from backend.tests.integration.test_conversation import conversation as conversation
from backend.tests.integration.test_web import browser as browser

pytestmark = pytest.mark.asyncio(loop_scope="session")


def edit(**changes):
    return UpdateEventTypeRequest(
        event_type_id=1,
        title="Updated founder meeting",
        description="An ordinary synthetic meeting",
        duration=60,
        durations=(30, 60),
        **changes,
    )


async def prepare(agent, sid, request=None):
    return await agent.turn(
        sid, UserTurn(text="Review event type changes.", event_type_edit=request or edit())
    )


async def test_edit_requires_exact_consent_and_verifies_saved_settings(conversation):  # noqa: F811
    agent, sid, _, factory, db = conversation
    agent.llm.interpret = AsyncMock(side_effect=AssertionError("The editor must not use inference"))
    services = factory.for_session(sid)
    before = await services.provider.get_event_type(1)
    await services.event_types.match(30)
    preview = await prepare(agent, sid)
    assert preview.status == "confirmation_required" and preview.approval_action_id
    assert preview.preview["before"]["title"] == before.title
    assert preview.preview["after"]["duration"] == 60
    assert (
        "event_type_id" not in preview.preview["after"]
        and "owner_id" not in preview.preview["before"]
    )
    assert await services.provider.get_event_type(1) == before
    for text in ['"Confirm"', "yes, book that time", "confirm cancel"]:
        result = await say(agent, sid, text)
        assert result.approval_action_id == preview.approval_action_id
        assert await services.provider.get_event_type(1) == before
    async with db.sessions() as session:
        action = await session.get(Action, preview.approval_action_id)
        assert action.state == ActionState.PENDING and action.confirmed_at is None
        assert not list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id == action.id)
            )
        )
    confirm = UserTurn(text="Confirm")
    saved = await agent.turn(sid, confirm)
    assert saved.action_state == "SUCCEEDED" and saved.event_type.title == edit().title
    assert saved.bookings == [] and saved.booking_status is None
    assert "owner_id" not in saved.event_type.model_dump()
    assert await agent.turn(sid, confirm) == saved
    actual = await services.provider.get_event_type(1)
    assert actual.settings().model_dump() == edit().model_dump(exclude={"event_type_id"})
    assert 1 not in [e.id for e in (await services.event_types.match(15)).matches]
    assert not (await services.bookings.list(BookingQuery())).bookings
    async with db.sessions() as session:
        action = await session.get(Action, preview.approval_action_id)
        assert action.state == ActionState.SUCCEEDED and action.external_booking_uid is None
        attempts = list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id == action.id)
            )
        )
        assert len(attempts) == 1 and action.confirmation_evidence["source"] == "text"


@pytest.mark.parametrize("decision", ["reject", "expire", "changed"])
async def test_rejected_expired_or_stale_edit_never_dispatches(conversation, monkeypatch, decision):  # noqa: F811
    agent, sid, _, factory, db = conversation
    services = factory.for_session(sid)
    before = await services.provider.get_event_type(1)
    pending = await prepare(agent, sid)
    write = AsyncMock(side_effect=AssertionError("No edit may be dispatched"))
    monkeypatch.setattr(MockCalProvider, "update_event_type", write)
    if decision == "reject":
        result = await say(agent, sid, "No")
        expected = ActionState.REJECTED
    else:
        if decision == "expire":
            later = NOW + timedelta(minutes=11)
            agent.clock = factory.clock = lambda: later
            expected = ActionState.EXPIRED
        else:
            current = before.model_copy(update={"description": "Changed outside the preview"})
            monkeypatch.setattr(MockCalProvider, "get_event_type", AsyncMock(return_value=current))
            expected = ActionState.FAILED
        result = await say(agent, sid, "Confirm")
    assert result.event_type is None
    write.assert_not_awaited()
    async with db.sessions() as session:
        action = await session.get(Action, pending.approval_action_id)
        assert action.state == expected
        attempts = list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id == action.id)
            )
        )
        assert all(not row.details.get("dispatch_intent") for row in attempts)


async def test_uncertain_edit_is_not_retried_or_reconciled_as_a_booking(conversation, monkeypatch):  # noqa: F811
    agent, sid, _, _, db = conversation
    pending = await prepare(agent, sid)
    write = AsyncMock(side_effect=UncertainMutation())
    monkeypatch.setattr(MockCalProvider, "update_event_type", write)
    assert (await say(agent, sid, "Confirm")).action_state == "UNKNOWN"
    recovery = await agent.recovery(sid).reconcile(pending.approval_action_id)
    assert recovery.state == ActionState.UNKNOWN
    assert recovery.reason == "event_type_edit_requires_manual_review"
    assert (await prepare(agent, sid)).preview is None
    assert write.await_count == 1
    async with db.sessions() as session:
        action = await session.get(Action, pending.approval_action_id)
        assert action.state == ActionState.UNKNOWN


@pytest.mark.parametrize("change", ["foreign", "unsupported"])
async def test_editor_refuses_foreign_or_nonordinary_types(conversation, monkeypatch, change):  # noqa: F811
    agent, sid, _, factory, db = conversation
    event = await factory.for_session(sid).provider.get_event_type(1)
    event = event.model_copy(
        update={"owner_id": 99} if change == "foreign" else {"editable": False}
    )
    monkeypatch.setattr(MockCalProvider, "get_event_type", AsyncMock(return_value=event))
    result = await prepare(agent, sid)
    assert result.preview is None
    async with db.sessions() as session:
        assert not list(await session.scalars(select(Action).where(Action.session_id == sid)))


async def test_edit_payload_is_bound_to_request_identity_and_pending_operation(conversation):  # noqa: F811
    agent, sid, _, _, db = conversation
    rid = uuid4()
    first = await agent.turn(
        sid, UserTurn(request_id=rid, text="Review event type changes.", event_type_edit=edit())
    )
    changed = edit().model_copy(update={"title": "Different edit"})
    repeated = await agent.turn(
        sid, UserTurn(request_id=rid, text="Review event type changes.", event_type_edit=changed)
    )
    assert repeated.error_code == "request_identity_mismatch"
    assert (await prepare(agent, sid, changed)).preview is None
    await say(agent, sid, "No")
    booking = await say(agent, sid, BOOK)
    assert booking.approval_action_id
    assert (await prepare(agent, sid)).preview is None
    async with db.sessions() as session:
        action = await session.get(Action, first.approval_action_id)
        assert action.state == ActionState.REJECTED


async def test_editor_catalog_and_confirmation_enforce_browser_ownership(browser):  # noqa: F811
    client, resources = browser
    config = (await client.get("/api/v1/config")).json()
    headers = {"X-CSRF-Token": config["csrf"]}
    created = await client.post("/api/v1/sessions", json={"timezone": "UTC"}, headers=headers)
    sid = created.json()["id"]
    catalog = await client.get("/api/v1/event-types", params={"session_id": sid})
    assert catalog.status_code == 200 and len(catalog.json()) == 2
    assert set(catalog.json()[0]) == {"id", "title", "description", "duration", "durations"}
    assert (
        await client.get("/api/v1/event-types", params={"session_id": str(uuid4())})
    ).status_code == 404
    body = {
        "session_id": sid,
        "text": "Review event type changes.",
        "event_type_edit": edit().model_dump(mode="json"),
    }
    assert (
        await client.post("/api/v1/chat/stream", json=body, headers={"X-CSRF-Token": "wrong"})
    ).status_code == 403
    preview = await client.post("/api/v1/chat/stream", json=body, headers=headers)
    assert preview.status_code == 200 and "confirmation_required" in preview.text
    session = (await client.get(f"/api/v1/sessions/{sid}")).json()
    pending = session["pending"]
    tampered = {
        "session_id": sid,
        "request_id": str(uuid4()),
        "mode": "mock",
        "payload_hash": "0" * 64,
        "expires_at": pending["expires_at"],
    }
    assert (
        await client.post(
            f"/api/v1/actions/{pending['action_id']}/confirm", json=tampered, headers=headers
        )
    ).status_code == 409
    tampered["payload_hash"] = pending["payload_hash"]
    saved = await client.post(
        f"/api/v1/actions/{pending['action_id']}/confirm", json=tampered, headers=headers
    )
    assert "Event type changes saved and verified" in saved.text
    assert (
        await client.post(
            f"/api/v1/actions/{pending['action_id']}/confirm", json=tampered, headers=headers
        )
    ).status_code == 409
    assert (await client.get("/api/v1/event-types", params={"session_id": sid})).json()[0][
        "title"
    ] == edit().title


async def test_editing_a_type_preserves_existing_mock_booking_and_latest_uid(conversation):  # noqa: F811
    agent, sid, _, factory, _ = conversation
    await say(agent, sid, BOOK)
    created = await say(agent, sid, "Confirm")
    original = created.bookings[0].booking
    await prepare(agent, sid)
    assert (await say(agent, sid, "Confirm")).event_type is not None
    actual = await factory.for_session(sid).bookings.get(original.uid)
    assert actual == original and actual.minutes == 30
    recent = await say(agent, sid, "check if the meeting I just booked exists")
    assert recent.bookings[0].booking == original


async def test_mock_catalog_edits_share_only_the_explicit_workspace(conversation):  # noqa: F811
    agent, sid, _, factory, _ = conversation
    workspace = factory.for_workspace(uuid4())
    provider = workspace.for_session(sid).provider
    changed = await provider.update_event_type(edit())
    assert (await workspace.for_session(uuid4()).provider.get_event_type(1)) == changed
    assert (
        await factory.for_workspace(uuid4()).for_session(sid).provider.get_event_type(1)
    ).title == "Founder meeting"
    assert (await factory.for_session(sid).provider.get_event_type(1)).title == "Founder meeting"
    await provider.reset()


async def test_saved_but_unverifiable_settings_remain_unknown_without_retry(
    conversation,  # noqa: F811
    monkeypatch,
):
    agent, sid, _, _, _ = conversation
    original_write = MockCalProvider.update_event_type

    async def unexpected(self, request):
        saved = await original_write(self, request)
        return saved.model_copy(update={"title": "Different provider result"})

    write = AsyncMock(side_effect=unexpected)

    # Preserve method binding while counting actual internal dispatches.
    async def dispatch(self, request):
        return await write(self, request)

    await prepare(agent, sid)
    monkeypatch.setattr(MockCalProvider, "update_event_type", dispatch)
    result = await say(agent, sid, "Confirm")
    assert result.action_state == "UNKNOWN" and result.event_type is None
    await say(agent, sid, "Refresh preview")
    assert write.await_count == 1


async def test_new_migration_refuses_downgrade_with_durable_edit_history(
    conversation,  # noqa: F811
    database_settings,
):
    from backend.tests.integration.conftest import migration

    agent, sid, _, _, db = conversation
    preview = await prepare(agent, sid)
    await say(agent, sid, "No")
    with pytest.raises(AssertionError):
        migration(database_settings, "downgrade", "0001")
    async with db.sessions() as session:
        action = await session.get(Action, preview.approval_action_id)
        assert action.state == ActionState.REJECTED


async def test_lost_checkpoint_redisplays_the_same_edit_before_any_execution(conversation):  # noqa: F811
    agent, sid, _, factory, db = conversation
    initial = await prepare(agent, sid)
    async with db.sessions() as session, session.begin():
        task = await session.scalar(
            select(Task).where(Task.session_id == sid, Task.parameters.has_key("agent_state"))
        )
        context = dict(task.parameters["agent_state"])
        context["graph_run"] = None
        task.parameters = {"agent_state": context}
    restored = await say(agent, sid, "Confirm")
    assert restored.approval_action_id == initial.approval_action_id
    assert restored.preview == initial.preview and restored.event_type is None
    assert (await factory.for_session(sid).provider.get_event_type(1)).title == "Founder meeting"
    assert (await say(agent, sid, "Confirm")).action_state == "SUCCEEDED"
