"""Small Redis runtime helper; leases are advisory, never execution authorization."""

import json
import re
from collections.abc import Awaitable
from typing import Any, cast
from uuid import UUID, uuid4

from redis.asyncio import Redis

from app.domain.enums import Mode

RELEASE = (
    "if redis.call('get', KEYS[1]) == ARGV[1] then "
    "return redis.call('del', KEYS[1]) else return 0 end"
)


def thread_id(mode: Mode, session_id: UUID) -> str:
    return f"calpilot:{mode.value}:{session_id}"


class RuntimeStore:
    def __init__(self, client: Redis, mode: Mode, session_id: UUID) -> None:
        self.client = client
        self.prefix = thread_id(mode, session_id)

    def key(self, name: str) -> str:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", name):
            raise ValueError("Invalid runtime key name.")
        return f"{self.prefix}:{name}"

    async def put(self, name: str, value: Any, ttl: int = 300) -> None:
        if not 1 <= ttl <= 86400:
            raise ValueError("TTL must be between 1 and 86400 seconds.")
        await self.client.set(self.key(name), json.dumps(value, allow_nan=False), ex=ttl)

    async def get(self, name: str) -> Any:
        value = await self.client.get(self.key(name))
        return json.loads(value) if value is not None else None

    async def invalidate(self, name: str) -> None:
        await self.client.delete(self.key(name))

    async def acquire(self, name: str, lease_seconds: int = 30) -> str | None:
        if not 1 <= lease_seconds <= 300:
            raise ValueError("Lock lease must be between 1 and 300 seconds.")
        token = uuid4().hex
        success = await self.client.set(self.key("lock_" + name), token, nx=True, ex=lease_seconds)
        return token if success else None

    async def release(self, name: str, token: str) -> bool:
        return bool(
            await cast(
                Awaitable[Any], self.client.eval(RELEASE, 1, self.key("lock_" + name), token)
            )
        )
