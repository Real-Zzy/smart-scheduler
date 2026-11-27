"""Explicit two-request synthetic OpenAI diagnostic; no Cal.com integration or writes."""

import argparse
import asyncio
import json
import sys
from typing import Any, Literal

from dotenv import dotenv_values

from app.integrations.llm.live import OpenAILLMProvider
from app.integrations.llm.provider import LanguageError
from app.schemas.agent import AgentIntent


async def verify(advanced: bool = False, maximum: int = 5, advanced_only: bool = False) -> int:
    import os

    values = dotenv_values(os.getenv("CALPILOT_ENV_FILE", ".env"))
    key = os.getenv("OPENAI_API_KEY") or values.get("OPENAI_API_KEY") or ""
    model = os.getenv("OPENAI_MODEL") or values.get("OPENAI_MODEL") or ""
    provider = None
    requests = 0
    try:
        provider = OpenAILLMProvider(key, model)
        if not 1 <= maximum <= 5:
            raise ValueError("Diagnostic budget must be from one through five.")
        if provider.chat.root_async_client:
            provider.chat.root_async_client.max_retries = 0

        async def count(request: Any) -> None:
            nonlocal requests
            if requests >= maximum:
                raise LanguageError("diagnostic_budget_exhausted")
            requests += 1

        provider.http.event_hooks["request"] = [count]
        methods: tuple[Literal["json_schema", "function_calling"], ...] = (
            "json_schema",
            "function_calling",
        )
        for method in () if advanced_only else methods:
            result = await provider.extract(
                (
                    "Book a 30 minute meeting tomorrow afternoon with Synthetic "
                    "Founder, founder@example.com."
                ),
                None,
                method,
            )
            assert result.intent == AgentIntent.BOOK and result.parameters.duration == 30
            assert result.parameters.attendee_email == "founder@example.com"
            print(json.dumps({"check": method, "status": "VERIFIED", **provider.last_metadata}))
        if advanced:
            cases = [
                (
                    (
                        "Cancel my meeting with Alex and book a 30 minute meeting "
                        "with Sarah, sarah@example.com at the freed-up time."
                    ),
                    AgentIntent.CANCEL,
                ),
                ("Summarize my schedule tomorrow.", AgentIntent.SUMMARY),
                (
                    (
                        "Book a 30 minute meeting tomorrow with Alex, "
                        "alex@example.com, preferably morning, guests guest@example.com."
                    ),
                    AgentIntent.BOOK,
                ),
            ]
            for prompt, intent in cases:
                result = await provider.extract(prompt, None, "function_calling")
                assert result.intent == intent
                if intent == AgentIntent.CANCEL:
                    assert len(result.tasks) == 2 and result.tasks[1].use_freed_time
                if intent == AgentIntent.BOOK:
                    assert result.parameters.preferred_window == "morning"
                    assert result.parameters.guests == ["guest@example.com"]
                print(
                    json.dumps(
                        {
                            "check": "advanced_" + intent.value,
                            "status": "VERIFIED",
                            **provider.last_metadata,
                        }
                    )
                )
        return 0
    except LanguageError as error:
        print(json.dumps({"status": "BLOCKED", "model": model, "error_code": error.code}))
        return 2
    except Exception:
        print(
            json.dumps(
                {"status": "FAILED", "model": model, "error_code": "diagnostic_contract_mismatch"}
            )
        )
        return 1
    finally:
        print(json.dumps({"actual_requests": requests, "maximum_requests": maximum}))
        if provider:
            await provider.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--advanced",
        action="store_true",
        help="Also verify three synthetic Phase 6 extraction contracts; paid calls.",
    )
    parser.add_argument("--max-requests", type=int, default=5)
    parser.add_argument(
        "--advanced-only", action="store_true", help="Skip the two baseline methods."
    )
    args = parser.parse_args()
    sys.exit(
        asyncio.run(
            verify(args.advanced or args.advanced_only, args.max_requests, args.advanced_only)
        )
    )
