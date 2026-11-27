"""Managed cleanup and readiness capability behavior without network dependencies."""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.core.resources import Resources, managed_resources
from app.domain.enums import Mode
from app.runtime.redis import RuntimeStore


async def test_unavailable_checkpoint_does_not_leak_resources(monkeypatch):
    fake = MagicMock()
    fake.check_checkpoint = AsyncMock(side_effect=RuntimeError("private details"))
    fake.close = AsyncMock()
    monkeypatch.setattr("app.core.resources.Resources", lambda _: fake)
    async with managed_resources(
        Settings(_env_file=None, postgres_password="unit-test-only")
    ) as resource:
        assert resource is fake
    fake.close.assert_awaited_once()


async def test_cleanup_disposes_database_even_if_redis_close_fails():
    resources = object.__new__(Resources)
    resources.scheduling = MagicMock()
    resources.scheduling.close = AsyncMock()
    resources.redis = MagicMock()
    resources.redis.aclose = AsyncMock(side_effect=RuntimeError("close failed"))
    resources.database = MagicMock()
    resources.database.close = AsyncMock()
    with pytest.raises(RuntimeError):
        await resources.close()
    resources.database.close.assert_awaited_once()


async def test_runtime_rejects_invalid_keys_and_leases_without_contacting_redis():
    client = AsyncMock()
    runtime = RuntimeStore(client, Mode.MOCK, uuid4())
    with pytest.raises(ValueError):
        await runtime.put("unsafe:other-session", {})
    with pytest.raises(ValueError):
        await runtime.put("context", {}, ttl=0)
    with pytest.raises(ValueError):
        await runtime.acquire("action", 0)
    client.set.assert_not_called()
