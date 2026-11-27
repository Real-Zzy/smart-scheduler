"""Explicit two-request synthetic OpenAI diagnostic; no Cal.com integration or writes."""

import argparse
import asyncio
import json
import sys
from typing import Literal

from dotenv import dotenv_values

from app.integrations.llm.live import OpenAILLMProvider
from app.integrations.llm.provider import LanguageError
from app.schemas.agent import AgentIntent


async def verify(advanced: bool = False) -> int:
    import os

    values = dotenv_values(os.getenv("CALPILOT_ENV_FILE", ".env"))
    key = os.getenv("OPENAI_API_KEY") or values.get("OPENAI_API_KEY") or ""
    model = os.getenv("OPENAI_MODEL") or values.get("OPENAI_MODEL") or ""
    provider = None
    try:
        provider = OpenAILLMProvider(key, model)
        methods: tuple[Literal["json_schema", "function_calling"], ...] = (
            "json_schema",
            "function_calling",
        )
        for method in methods:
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
        if provider:
            await provider.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--advanced",
        action="store_true",
        help="Also verify three synthetic Phase 6 extraction contracts; paid calls.",
    )
    args = parser.parse_args()
    sys.exit(asyncio.run(verify(args.advanced)))
