"""Test-process-only fault injection into an explicitly isolated Mock deployment."""

import asyncio
import json
import sys
from unittest.mock import patch
from uuid import UUID

from app.core.config import load_settings
from app.core.resources import Resources, managed_resources
from app.domain.enums import Mode
from app.integrations.cal.errors import UncertainMutation
from app.integrations.cal.mock import MockCalProvider
from app.schemas.agent import UserTurn


async def main():
    settings = load_settings()
    assert settings.app_env.value == "test" and settings.app_mode == Mode.MOCK
    assert (
        not settings.cal_api_key.get_secret_value()
        and not settings.openai_api_key.get_secret_value()
    )
    sid, token = UUID(sys.argv[1]), sys.argv[2]
    async with managed_resources(settings) as r:
        assert isinstance(r, Resources)
        context = json.loads(await r.redis.get("calpilot:web:browser:" + token))
        workspace = UUID(context["workspace"])
        assert await r.redis.sismember(
            f"calpilot:web:workspace:{workspace}:mock:sessions", str(sid)
        )
        agent = r.conversation(workspace)
        preview = await agent.turn(
            sid,
            UserTurn(
                text=(
                    "Book a 30 minute meeting next Monday at 1 PM with "
                    "Synthetic Founder, founder@example.com in UTC"
                )
            ),
        )
        assert preview.preview
        real = MockCalProvider.create_booking
        calls = 0

        async def lost(self, *args, **kwargs):
            nonlocal calls
            calls += 1
            await real(self, *args, **kwargs)
            raise UncertainMutation()

        with patch.object(MockCalProvider, "create_booking", lost):
            result = await agent.turn(sid, UserTurn(text="Confirm"))
        assert result.action_state == "UNKNOWN" and calls == 1
        print("PASS: synthetic uncertain action seeded with one approved Mock dispatch")


asyncio.run(main())
