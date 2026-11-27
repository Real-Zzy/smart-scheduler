"""Browser transport against disposable PostgreSQL/Redis and Mock providers only."""

import json
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from app.db.models import Action, OperationAttempt
from app.main import create_app

pytestmark = pytest.mark.asyncio(loop_scope="session")


@pytest_asyncio.fixture(loop_scope="session")
async def browser(database, database_settings):
    app = create_app(database_settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost:3000",
            headers={"Origin": "http://localhost:3000"},
        ) as client,
    ):
        config = await client.get("/api/v1/config")
        assert config.status_code == 200
        client.headers["X-CSRF-Token"] = config.json()["csrf"]
        yield client, app.state.resources


def events(response):
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    frames = [
        json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")
    ]
    assert frames[0]["type"] == "message_start" and frames[-1]["type"] == "done"
    assert len({e["event_id"] for e in frames}) == len(frames)
    return frames


async def send(client, sid, text, **kwargs):
    response = await client.post(
        "/api/v1/chat/stream",
        json={"session_id": sid, "request_id": str(uuid4()), "text": text, **kwargs},
    )
    frames = events(response)
    return next(e["data"]["response"] for e in reversed(frames) if "response" in e["data"])


async def new(client):
    response = await client.post("/api/v1/sessions", json={"timezone": "UTC"})
    assert response.status_code == 201
    return response.json()["id"]


async def approve(client, sid, operation="confirm"):
    view = (await client.get("/api/v1/sessions/" + sid)).json()
    p = view["pending"]
    assert p
    response = await client.post(
        f"/api/v1/actions/{p['action_id']}/{operation}",
        json={
            **{k: p[k] for k in ("session_id", "mode", "payload_hash", "expires_at")},
            "request_id": str(uuid4()),
        },
    )
    frames = events(response)
    return next(e["data"]["response"] for e in reversed(frames) if "response" in e["data"]), p


async def test_browser_lifecycle_durable_approval_and_shared_workspace(browser):
    c, r = browser
    sid = await new(c)
    result = await send(c, sid, "Book a 30 minute meeting next Monday afternoon in UTC")
    assert result["status"] == "clarification_required"
    result = await send(c, sid, "name is Synthetic Founder, founder@example.com")
    assert result["slots"] and result["candidate_set"]
    stale = await c.post(
        "/api/v1/chat/stream",
        json={
            "session_id": sid,
            "request_id": str(uuid4()),
            "text": "1",
            "candidate_id": "1",
            "candidate_set": "old_set",
        },
    )
    assert stale.status_code == 409
    view = (await c.get("/api/v1/sessions/" + sid)).json()
    result = await send(
        c,
        sid,
        "1",
        candidate_id=result["slots"][0]["candidate_id"],
        candidate_set=view["candidate_set"],
    )
    assert result["preview"]
    async with r.database.sessions() as db:
        ids = list(await db.scalars(select(Action.id).where(Action.session_id == sid)))
        assert not list(
            await db.scalars(select(OperationAttempt).where(OperationAttempt.action_id.in_(ids)))
        )
    # History reload never authorizes; exact current preview survives.
    assert (await c.get("/api/v1/sessions/" + sid + "/messages")).json()[-1]["response"]["preview"]
    result, p = await approve(c, sid)
    assert result["action_state"] == "SUCCEEDED"
    original = result["bookings"][0]["booking"]["uid"]
    other = await new(c)
    result = await send(c, other, "List my meetings next week")
    assert any(b["booking"]["uid"] == original for b in result["bookings"])
    result = await send(c, sid, "Move it one hour later")
    assert result["preview"]
    result, _ = await approve(c, sid)
    assert result["original_start"] and result["original_end"]
    replacement = result["bookings"][0]["booking"]
    assert replacement["uid"] != original and replacement["previous_uid"] == original
    await send(c, sid, "Actually, cancel it")
    result, _ = await approve(c, sid)
    assert result["booking_status"] == "cancelled"
    async with r.database.sessions() as db:
        actions = list(await db.scalars(select(Action).where(Action.session_id == sid)))
        attempts = list(
            await db.scalars(
                select(OperationAttempt).where(
                    OperationAttempt.action_id.in_([a.id for a in actions])
                )
            )
        )
        assert len(actions) == len(attempts) == 3
        assert all(a.confirmation_evidence["source"] == "button" for a in actions)
        assert all(a.details["dispatched"] for a in attempts)


async def test_browser_security_and_wrong_workspace_cannot_authorize(browser):
    c, _ = browser
    sid = await new(c)
    assert (
        await c.post("/api/v1/sessions", json={}, headers={"Origin": "http://evil.example"})
    ).status_code == 403
    assert (
        await c.post("/api/v1/sessions", json={}, headers={"X-CSRF-Token": "wrong"})
    ).status_code == 403
    assert (await c.get("/api/v1/config", headers={"Host": "evil.example"})).status_code == 403
    assert (
        await c.post("/api/v1/chat/stream", json={"session_id": sid, "text": ""})
    ).status_code == 422
    transport = c._transport
    async with httpx.AsyncClient(transport=transport, base_url="http://localhost:3000") as stranger:
        await stranger.get("/api/v1/config")
        assert (await stranger.get("/api/v1/sessions/" + sid)).status_code == 404
    config = (await c.get("/api/v1/config")).json()
    assert set(config) == {
        "mode",
        "timezone",
        "model",
        "cal_configured",
        "model_configured",
        "csrf",
        "provider",
    }
    assert set((await c.get("/api/v1/account")).json()) == {"status", "timezone", "provider"}


async def test_archive_preserves_bookings_and_pagination(browser):
    c, _ = browser
    sid = await new(c)
    await send(
        c,
        sid,
        (
            "Book a 30 minute meeting next Monday at 1 PM with "
            "Synthetic Founder, founder@example.com in UTC"
        ),
    )
    assert (await c.patch("/api/v1/sessions/" + sid, json={"title": "Planning"})).status_code == 204
    assert (await c.get("/api/v1/sessions?limit=1")).status_code == 200
    assert len((await c.get("/api/v1/sessions/" + sid + "/messages?limit=1")).json()) == 1
    assert (await c.delete("/api/v1/sessions/" + sid)).status_code == 204
    assert (await c.get("/api/v1/sessions/" + sid)).status_code == 404
    assert (
        await c.post(
            "/api/v1/chat/stream",
            json={"session_id": sid, "request_id": str(uuid4()), "text": "Confirm"},
        )
    ).status_code == 404
    assert (await c.get("/api/v1/agenda?timezone=America/New_York")).json()["complete"]


async def test_stale_button_duplicate_and_request_replay(browser):
    c, _ = browser
    sid = await new(c)
    await send(
        c,
        sid,
        (
            "Book a 30 minute meeting next Monday at 1 PM with "
            "Synthetic Founder, founder@example.com in UTC"
        ),
    )
    p = (await c.get("/api/v1/sessions/" + sid)).json()["pending"]
    body = {
        **{k: p[k] for k in ("session_id", "mode", "payload_hash", "expires_at")},
        "request_id": str(uuid4()),
    }
    assert (
        await c.post(f"/api/v1/actions/{p['action_id']}/confirm", json={**body, "mode": "live"})
    ).status_code == 409
    await send(c, sid, "Actually, make it 4 PM instead")
    assert (await c.post(f"/api/v1/actions/{p['action_id']}/confirm", json=body)).status_code == 409
    await approve(c, sid)
    payload = {"session_id": sid, "request_id": str(uuid4()), "text": "List my meetings next week"}
    a = events(await c.post("/api/v1/chat/stream", json=payload))
    b = events(await c.post("/api/v1/chat/stream", json=payload))
    assert [e["data"]["response"] for e in a if e["type"] == "response"] == [
        e["data"]["response"] for e in b if e["type"] == "response"
    ]
