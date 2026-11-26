"""Real Redis 8 JSON/Search, runtime leases and official AsyncRedisSaver integration."""

import asyncio
from typing import TypedDict
from uuid import uuid4

import pytest
from langgraph.checkpoint.redis.aio import AsyncRedisSaver
from langgraph.graph import END, START, StateGraph
from redis.asyncio import Redis

from app.domain.enums import Mode
from app.runtime.redis import RuntimeStore, thread_id

pytestmark = pytest.mark.asyncio(loop_scope="session")


async def test_runtime_roundtrip_ttl_and_mode_isolation(infrastructure_settings):
    async with Redis.from_url(infrastructure_settings.redis_url.get_secret_value()) as client:
        assert await client.ping()
        identity = uuid4()
        mock = RuntimeStore(client, Mode.MOCK, identity)
        live = RuntimeStore(client, Mode.LIVE, identity)
        await mock.put("context", {"selected": [1, 2]}, ttl=1)
        assert await mock.get("context") == {"selected": [1, 2]}
        assert await live.get("context") is None
        await asyncio.sleep(1.05)
        assert await mock.get("context") is None
        await mock.put("context", {"restored": True})
    async with Redis.from_url(infrastructure_settings.redis_url.get_secret_value()) as client:
        recovered = RuntimeStore(client, Mode.MOCK, identity)
        assert await recovered.get("context") == {"restored": True}
        await recovered.invalidate("context")
        assert await recovered.get("context") is None


async def test_lock_ownership_competition_and_bounded_lease(infrastructure_settings):
    async with Redis.from_url(infrastructure_settings.redis_url.get_secret_value()) as client:
        runtime = RuntimeStore(client, Mode.MOCK, uuid4())
        tokens = await asyncio.gather(*(runtime.acquire("action", 1) for _ in range(8)))
        token = next(t for t in tokens if t is not None)
        assert sum(t is not None for t in tokens) == 1
        assert not await runtime.release("action", "wrong-owner")
        assert await runtime.acquire("action") is None
        await asyncio.sleep(1.05)
        replacement = await runtime.acquire("action")
        assert replacement is not None
        assert not await runtime.release("action", token)
        assert await runtime.release("action", replacement)
        with pytest.raises(ValueError):
            await runtime.acquire("action", 301)


class State(TypedDict):
    value: int


def graph(saver):
    builder = StateGraph(State)
    builder.add_node("increment", lambda state: {"value": state["value"] + 1})
    builder.add_edge(START, "increment")
    builder.add_edge("increment", END)
    return builder.compile(checkpointer=saver)


async def test_official_checkpoint_thread_isolation_and_recovery(infrastructure_settings):
    identity = uuid4()
    config = {"configurable": {"thread_id": thread_id(Mode.MOCK, identity)}}
    other = {"configurable": {"thread_id": thread_id(Mode.LIVE, identity)}}
    url = infrastructure_settings.redis_url.get_secret_value()
    options = {
        "checkpoint_prefix": "calpilot:test_checkpoint",
        "checkpoint_write_prefix": "calpilot:test_checkpoint_write",
    }
    async with AsyncRedisSaver.from_conn_string(url, **options) as saver:
        await saver.asetup()
        assert (await graph(saver).ainvoke({"value": 7}, config))["value"] == 8
        assert (await saver.aget_tuple(config)).checkpoint["channel_values"]["value"] == 8
        assert await saver.aget_tuple(other) is None
    async with AsyncRedisSaver.from_conn_string(url, **options) as restarted:
        recovered = await graph(restarted).aget_state(config)
        assert recovered.values["value"] == 8
        assert await restarted.aget_tuple(other) is None
