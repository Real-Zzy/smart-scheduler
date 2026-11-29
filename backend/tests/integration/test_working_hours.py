"""Workspace-guarded read-only hours against disposable infrastructure and Mock data."""

from unittest.mock import AsyncMock

import pytest
from sqlalchemy import func, select

from app.db.models import Action, Message, Session, Task
from app.integrations.cal.errors import PermissionFailure
from app.integrations.cal.mock import MockCalProvider
from backend.tests.integration.test_web import browser as browser

pytestmark = pytest.mark.asyncio(loop_scope="session")


async def counts(resources):
    async with resources.database.sessions() as db:
        return [
            await db.scalar(select(func.count()).select_from(model))
            for model in (Session, Message, Task, Action)
        ]


async def test_hours_are_available_without_creating_conversations_or_actions(browser):  # noqa: F811
    client, resources = browser
    before = await counts(resources)
    response = await client.get("/api/v1/working-hours")
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    hours = response.json()
    assert set(hours) == {"name", "timezone", "days", "overrides"}
    assert hours["timezone"] == "UTC"
    assert [d["day"] for d in hours["days"]] == [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    assert all(d["periods"] == [{"start": "09:00", "end": "17:00"}] for d in hours["days"][:5])
    assert all(not d["periods"] for d in hours["days"][5:])
    assert await counts(resources) == before
    cookies = dict(client.cookies)
    client.cookies.clear()
    try:
        assert (await client.get("/api/v1/working-hours")).status_code == 403
    finally:
        client.cookies.update(cookies)


async def test_missing_hours_and_failed_reads_are_safe(browser, monkeypatch):  # noqa: F811
    client, _ = browser
    monkeypatch.setattr(MockCalProvider, "get_default_schedule", AsyncMock(return_value=None))
    response = await client.get("/api/v1/working-hours")
    assert response.status_code == 200 and response.json() is None
    read = AsyncMock(side_effect=PermissionFailure())
    monkeypatch.setattr(MockCalProvider, "get_default_schedule", read)
    response = await client.get("/api/v1/working-hours")
    assert response.status_code == 503
    assert "owner_id" not in response.text and "09:00" not in response.text
    assert read.await_count == 1


async def test_working_hours_route_has_no_write_operations(browser):  # noqa: F811
    client, _ = browser
    for method in ("post", "put", "patch", "delete"):
        assert (await getattr(client, method)("/api/v1/working-hours")).status_code == 405
