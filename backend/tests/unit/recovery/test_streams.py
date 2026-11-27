"""Incremental event delivery and disconnect lifetime without real external calls."""

import asyncio
from uuid import uuid4

import pytest

from app.runtime.events import emit
from app.runtime.streams import StreamTasks
from app.schemas.agent import AgentResponse


@pytest.mark.asyncio
async def test_progress_precedes_completion_and_disconnect_keeps_tracked_turn():
    manager = StreamTasks()
    release = asyncio.Event()
    finished = asyncio.Event()

    async def execute():
        emit("tool_start", name="list_bookings")
        await release.wait()
        finished.set()
        return AgentResponse(text="Actual completed response.")

    stream = manager.start(uuid4(), uuid4(), execute)
    assert "message_start" in await anext(stream)
    assert "tool_start" in await anext(stream)
    assert not finished.is_set()
    await stream.aclose()
    release.set()
    await manager.close()
    assert finished.is_set() and not manager.tasks


def test_tool_events_use_matching_names_and_only_observed_durations():
    from unittest.mock import Mock

    from app.agent.tools import SchedulingTools
    from app.runtime.events import sink

    observed = []
    token = sink.set(lambda kind, data: observed.append((kind, data)))
    try:
        tools = SchedulingTools(Mock())
        tools.start("prepare_action")
        tools.record("prepare_book")
        tools.record("no_observed_start")
    finally:
        sink.reset(token)
    assert observed[0][1]["name"] == observed[1][1]["name"] == "prepare_action"
    assert observed[1][1]["duration_ms"] >= 0
    assert "duration_ms" not in observed[2][1]
