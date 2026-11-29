"""Explicit creation with disposable infrastructure and synthetic Mock providers only."""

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
from app.schemas.scheduling import BookingQuery, CreateEventTypeRequest, UpdateEventTypeRequest
from backend.tests.integration.test_conversation import NOW, say
from backend.tests.integration.test_conversation import conversation as conversation
from backend.tests.integration.test_web import browser as browser

pytestmark = pytest.mark.asyncio(loop_scope="session")


def draft(**changes):
    return CreateEventTypeRequest.model_validate(
        {
            "title": "Synthetic consultation",
            "description": "Synthetic only",
            "slug": "synthetic-consultation",
            "duration": 60,
            "durations": [30, 60],
        }
        | changes
    )


async def prepare(agent, sid, request=None, rid=None):
    return await agent.turn(
        sid,
        UserTurn(
            request_id=rid or uuid4(),
            text="Review new event type.",
            event_type_create=request or draft(),
        ),
    )


async def test_creation_is_separately_approved_verified_and_not_a_booking(conversation):  # noqa: F811
    agent, sid, _, factory, db = conversation
    agent.llm.interpret = AsyncMock(
        side_effect=AssertionError("Creation must not invoke inference")
    )
    services = factory.for_session(sid)
    before = await services.event_types.list(fresh=True)
    rid = uuid4()
    review = await prepare(agent, sid, rid=rid)
    assert review.preview["operation"] == "create_event_type"
    assert review.preview["parameters"] == draft().model_dump(mode="json")
    assert await prepare(agent, sid, rid=rid) == review
    assert await services.event_types.list(fresh=True) == before
    for text in ['"Confirm"', "yes, book that time", "confirm cancel"]:
        response = await say(agent, sid, text)
        assert response.approval_action_id == review.approval_action_id
    async with db.sessions() as session:
        pending = await session.get(Action, review.approval_action_id)
        assert pending.confirmed_at is None and pending.state == ActionState.PENDING
        assert not list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id == pending.id)
            )
        )
    consent = UserTurn(text="Confirm")
    saved = await agent.turn(sid, consent)
    assert saved.action_state == "SUCCEEDED" and saved.event_type.slug == draft().slug
    assert "requires separate approval" in saved.text
    assert saved.bookings == [] and saved.booking_status is None
    assert (await agent.turn(sid, consent)) == saved
    events = await services.event_types.list(fresh=True)
    assert len(events) == len(before) + 1 and events[: len(before)] == before
    created = next(e for e in events if e.slug == draft().slug)
    assert created.creation_settings() == draft()
    assert (await services.event_types.owned(created.id))[1] == created
    assert created.id in [e.id for e in (await services.event_types.match(60)).matches]
    assert not (await services.bookings.list(BookingQuery())).bookings
    async with db.sessions() as session:
        action = await session.get(Action, review.approval_action_id)
        attempts = list(
            await session.scalars(
                select(OperationAttempt).where(OperationAttempt.action_id == action.id)
            )
        )
        assert len(attempts) == 1 and action.external_booking_uid is None
        assert attempts[0].details["verified_response"] == {"event_type_id": created.id}
    duplicate = await prepare(agent, sid)
    assert duplicate.preview is None and "already in use" in duplicate.text


@pytest.mark.parametrize("decision", ["reject", "expire", "slug_conflict"])
async def test_creation_refusal_expiry_and_fresh_conflict_do_not_dispatch(
    conversation,  # noqa: F811
    monkeypatch,
    decision,
):
    agent, sid, _, factory, db = conversation
    pending = await prepare(agent, sid)
    if decision == "slug_conflict":
        await factory.for_session(sid).provider.create_event_type(draft())
    write = AsyncMock(side_effect=AssertionError("No creation dispatch is allowed"))
    monkeypatch.setattr(MockCalProvider, "create_event_type", write)
    if decision == "expire":
        later = NOW + timedelta(minutes=11)
        agent.clock = factory.clock = lambda: later
    await say(agent, sid, "No" if decision == "reject" else "Confirm")
    write.assert_not_awaited()
    async with db.sessions() as session:
        action = await session.get(Action, pending.approval_action_id)
        assert (
            action.state
            == {
                "reject": ActionState.REJECTED,
                "expire": ActionState.EXPIRED,
                "slug_conflict": ActionState.FAILED,
            }[decision]
        )


@pytest.mark.parametrize("apply", [False, True])
async def test_uncertain_creation_never_retries_or_adopts_a_similar_type(
    conversation,  # noqa: F811
    monkeypatch,
    apply,
):
    agent, sid, _, _, db = conversation
    original = MockCalProvider.create_event_type
    calls = 0

    async def lost(self, request):
        nonlocal calls
        calls += 1
        if apply:
            await original(self, request)
        raise UncertainMutation()

    pending = await prepare(agent, sid)
    monkeypatch.setattr(MockCalProvider, "create_event_type", lost)
    result = await say(agent, sid, "Confirm")
    assert result.action_state == "UNKNOWN"
    recovery = await agent.recovery(sid).reconcile(pending.approval_action_id)
    assert recovery.state == ActionState.UNKNOWN and not recovery.causal_proof
    assert (await prepare(agent, sid)).preview is None and calls == 1
    async with db.sessions() as session:
        action = await session.get(Action, pending.approval_action_id)
        assert action.state == ActionState.UNKNOWN


async def test_creation_payload_is_bound_to_identity_and_cannot_replace_pending_edit(conversation):  # noqa: F811
    agent, sid, _, _, _ = conversation
    rid = uuid4()
    await prepare(agent, sid, rid=rid)
    mismatched = await prepare(agent, sid, draft(slug="different-slug"), rid)
    assert mismatched.error_code == "request_identity_mismatch"
    assert (await prepare(agent, sid)).preview is None
    await say(agent, sid, "No")
    edit = UpdateEventTypeRequest(
        event_type_id=1, title="Changed", description="", duration=30, durations=(30,)
    )
    await agent.turn(sid, UserTurn(text="Review event type changes.", event_type_edit=edit))
    assert (await prepare(agent, sid)).preview is None


async def test_creation_restores_the_same_preview_after_checkpoint_loss(conversation):  # noqa: F811
    agent, sid, _, factory, db = conversation
    pending = await prepare(agent, sid)
    async with db.sessions() as session, session.begin():
        task = await session.scalar(
            select(Task).where(Task.session_id == sid, Task.parameters.has_key("agent_state"))
        )
        ctx = dict(task.parameters["agent_state"])
        ctx["graph_run"] = None
        task.parameters = {"agent_state": ctx}
    restored = await say(agent, sid, "Confirm")
    assert (
        restored.preview == pending.preview
        and restored.approval_action_id == pending.approval_action_id
    )
    assert len(await factory.for_session(sid).provider.list_event_types()) == 3
    assert (await say(agent, sid, "Confirm")).action_state == "SUCCEEDED"


async def test_summary_counts_all_types_and_creation_enforces_browser_consent(browser):  # noqa: F811
    client, _ = browser
    assert (await client.get("/api/v1/event-types/summary")).json() == {"total": 3}
    session = (await client.post("/api/v1/sessions", json={"timezone": "UTC"})).json()
    sid = session["id"]
    body = {
        "session_id": sid,
        "text": "Review new event type.",
        "event_type_create": draft().model_dump(mode="json"),
    }
    assert (
        await client.post("/api/v1/chat/stream", json=body, headers={"X-CSRF-Token": "wrong"})
    ).status_code == 403
    bad = body | {"session_id": str(uuid4())}
    assert (await client.post("/api/v1/chat/stream", json=bad)).status_code == 404
    assert "confirmation_required" in (await client.post("/api/v1/chat/stream", json=body)).text
    assert (await client.get("/api/v1/event-types/summary")).json() == {"total": 3}
    pending = (await client.get(f"/api/v1/sessions/{sid}")).json()["pending"]
    confirmation = {
        "session_id": sid,
        "request_id": str(uuid4()),
        "mode": "mock",
        "payload_hash": "0" * 64,
        "expires_at": pending["expires_at"],
    }
    path = f"/api/v1/actions/{pending['action_id']}/confirm"
    assert (await client.post(path, json=confirmation)).status_code == 409
    confirmation["payload_hash"] = pending["payload_hash"]
    assert "Event type created and verified" in (await client.post(path, json=confirmation)).text
    assert (await client.get("/api/v1/event-types/summary")).json() == {"total": 4}
    assert (await client.post(path, json=confirmation)).status_code == 409


async def test_unverifiable_create_keeps_its_actual_receipt_without_retry(
    conversation,  # noqa: F811
    monkeypatch,
):
    from app.integrations.cal.errors import ProviderUnavailable

    agent, sid, _, _, db = conversation
    review = await prepare(agent, sid)
    monkeypatch.setattr(
        MockCalProvider, "get_event_type", AsyncMock(side_effect=ProviderUnavailable())
    )
    assert (await say(agent, sid, "Confirm")).action_state == "UNKNOWN"
    async with db.sessions() as session:
        attempts = list(
            await session.scalars(
                select(OperationAttempt).where(
                    OperationAttempt.action_id == review.approval_action_id
                )
            )
        )
        assert len(attempts) == 1
        assert attempts[0].details["verified_response"]["event_type_id"] > 0
    assert (await prepare(agent, sid)).preview is None


async def test_new_mock_types_are_shared_only_in_their_explicit_workspace(conversation):  # noqa: F811
    _, sid, _, factory, _ = conversation
    workspace = factory.for_workspace(uuid4())
    provider = workspace.for_session(sid).provider
    created = await provider.create_event_type(draft())
    assert (await workspace.for_session(uuid4()).provider.get_event_type(created.id)) == created
    assert len(await factory.for_session(sid).provider.list_event_types()) == 3
    assert (
        len(await factory.for_workspace(uuid4()).for_session(sid).provider.list_event_types()) == 3
    )
    await provider.reset()


async def test_creation_history_prevents_downgrading_the_new_revision(
    conversation,  # noqa: F811
    database_settings,
):
    from sqlalchemy import text

    from backend.tests.integration.conftest import migration

    agent, sid, _, _, db = conversation
    review = await prepare(agent, sid)
    await say(agent, sid, "No")
    with pytest.raises(AssertionError):
        migration(database_settings, "downgrade", "0002")
    async with db.sessions() as session:
        assert await session.scalar(text("SELECT version_num FROM alembic_version")) == "0003"
        assert (await session.get(Action, review.approval_action_id)).state == ActionState.REJECTED
