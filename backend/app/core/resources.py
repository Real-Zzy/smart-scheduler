"""Application-owned infrastructure, injected as a lifespan context for tests."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable
from contextlib import asynccontextmanager
from typing import Protocol, cast

from langgraph.checkpoint.redis.aio import AsyncRedisSaver
from redis.asyncio import Redis

from app.core.config import Settings
from app.db.database import Database
from app.services.scheduling import SchedulingFactory


class HealthResources(Protocol):
    async def check_postgres(self) -> None: ...
    async def check_redis(self) -> None: ...
    async def check_checkpoint(self) -> None: ...


class Resources:
    def __init__(self, settings: Settings) -> None:
        self.database = Database(settings)
        self.redis = Redis.from_url(
            settings.redis_url.get_secret_value(),
            decode_responses=False,
            socket_timeout=settings.http_timeout_seconds,
            socket_connect_timeout=settings.http_timeout_seconds,
        )
        self.scheduling = SchedulingFactory(settings, self.redis, self.database.sessions)
        self.checkpointer = AsyncRedisSaver(
            redis_client=self.redis,
            checkpoint_prefix="calpilot:checkpoint",
            checkpoint_write_prefix="calpilot:checkpoint_write",
        )

    async def check_postgres(self) -> None:
        await self.database.ping()

    async def check_redis(self) -> None:
        await cast(Awaitable[bool], self.redis.ping())

    async def check_checkpoint(self) -> None:
        commands = await self.redis.execute_command(  # type: ignore[no-untyped-call]
            "COMMAND", "INFO", "JSON.GET", "FT.SEARCH"
        )
        if not commands or any(value is None for value in commands.values()):
            raise RuntimeError("Required checkpoint capabilities unavailable.")
        await self.checkpointer.asetup()
        await self.checkpointer.aget_tuple({"configurable": {"thread_id": "calpilot:health"}})

    async def close(self) -> None:
        try:
            await self.scheduling.close()
        finally:
            try:
                await self.redis.aclose()
            finally:
                await self.database.close()


@asynccontextmanager
async def managed_resources(settings: Settings) -> AsyncIterator[HealthResources]:
    resources = Resources(settings)
    try:
        try:
            await asyncio.wait_for(resources.check_checkpoint(), settings.readiness_timeout_seconds)
        except Exception:
            # Start liveness even if dependencies are down; readiness continues to probe.
            logging.getLogger("calpilot").warning("checkpoint_initialization_unavailable")
        yield resources
    finally:
        await resources.close()
