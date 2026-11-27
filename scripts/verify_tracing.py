"""Opt-in synthetic metadata-only LangSmith connectivity diagnostic."""

import argparse
import asyncio
import json
import os

from dotenv import dotenv_values

from app.runtime.observability import LangSmithTransport, Observability, Observation


async def verify() -> int:
    values = dotenv_values(os.getenv("CALPILOT_ENV_FILE", ".env"))
    key = os.getenv("LANGSMITH_API_KEY") or values.get("LANGSMITH_API_KEY") or ""
    if not key:
        print(json.dumps({"status": "BLOCKED", "error_code": "tracing_key_required"}))
        return 2
    observation = Observation("mock")
    delivered = await Observability(True, LangSmithTransport(key)).deliver(
        observation.finish("ready")
    )
    print(
        json.dumps({"status": "PASS" if delivered else "FAIL", "trace_reference": observation.id})
    )
    return 0 if delivered else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--send",
        action="store_true",
        required=True,
        help="Explicitly send one synthetic sanitized span.",
    )
    parser.parse_args()
    raise SystemExit(asyncio.run(verify()))
