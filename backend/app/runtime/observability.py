"""Opt-in bounded explicit metadata spans. Private automatic tracing stays disabled."""

import asyncio
import math
import re
import time
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import uuid4

from langsmith.async_client import AsyncClient

from app.schemas.agent import AgentIntent

observer: ContextVar[Callable[[str, dict[str, Any]], None] | None] = ContextVar(
    "sanitized_observer", default=None
)
TOOLS = {
    "list_bookings",
    "get_booking",
    "get_available_slots",
    "diagnose_availability",
    "match_event_types",
    "daily_summary",
    "prepare_action",
    "execute_authorized",
}
STATUSES = {
    "ready",
    "completed",
    "error",
    "clarification_required",
    "confirmation_required",
    "pending",
    "executing",
    "succeeded",
    "failed",
    "rejected",
    "blocked",
    "unknown",
    "waiting_information",
    "waiting_approval",
    "partial_failure",
    "SUCCEEDED",
    "FAILED",
    "UNKNOWN",
    "EXECUTING",
    "RECONCILING",
}


def sanitize(data: dict[str, Any]) -> dict[str, Any]:
    """No arbitrary string, nested object, exception, identifier or environment export."""
    clean: dict[str, Any] = {}
    enums = {
        "intent": {i.value for i in AgentIntent},
        "name": TOOLS,
        "status": STATUSES,
        "mode": {"mock", "live"},
    }
    for key, allowed in enums.items():
        if isinstance(data.get(key), str) and data[key] in allowed:
            clean[key] = data[key]
    for key in [
        "duration_ms",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "task_count",
        "count",
    ]:
        value = data.get(key)
        if (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            and 0 <= value <= 1e12
        ):
            clean[key] = value
    return clean


class Transport(Protocol):
    async def send(self, spans: list[dict[str, Any]]) -> None: ...


class LangSmithTransport:
    def __init__(self, key: str) -> None:
        self.key = key

    async def send(self, spans: list[dict[str, Any]]) -> None:
        # Explicit supported SDK API, fixed destination/project and no ambient headers.
        async with AsyncClient(
            api_url="https://api.smith.langchain.com",
            api_key=self.key,
            timeout_ms=150,
            retry_config={"max_retries": 1},
        ) as client:
            for span in spans[:9]:
                if span["name"] not in {"conversation.turn", "intent.extract"} | {
                    "workflow." + name for name in TOOLS
                } or not valid_reference(span["id"]):
                    raise ValueError("Invalid sanitized span contract.")
                await client.create_run(
                    span["name"],
                    {},
                    "chain",
                    project_name="calpilot-sanitized",
                    id=span["id"],
                    trace_id=spans[0]["id"],
                    parent_run_id=span.get("parent_run_id"),
                    start_time=span["start_time"],
                    end_time=span["end_time"],
                    outputs={},
                    extra={"metadata": sanitize(span["metadata"])},
                )


@dataclass
class Observation:
    mode: str
    started: float = 0

    def __post_init__(self) -> None:
        self.started = time.monotonic()
        self.start_time = datetime.now(UTC)
        self.id = str(uuid4())
        self.pending: dict[str, tuple[float, datetime]] = {}
        self.spans: list[dict[str, Any]] = []
        self.metadata: dict[str, Any] = {"mode": self.mode}

    def event(self, kind: str, data: dict[str, Any]) -> None:
        clean = sanitize(data)
        if kind == "model_usage":
            self.metadata.update(clean)
        phase = data.get("phase")
        name = (
            "intent.extract"
            if kind == "status_update"
            and phase in {"interpretation_started", "interpretation_completed"}
            else data.get("name")
            if kind in {"tool_start", "tool_end"}
            else None
        )
        if name not in TOOLS | {"intent.extract"}:
            return
        if kind == "tool_start" or phase == "interpretation_started":
            self.pending[name] = (time.monotonic(), datetime.now(UTC))
        elif name in self.pending:
            start, wall = self.pending.pop(name)
            if len(self.spans) < 8:
                self.spans.append(
                    {
                        "id": str(uuid4()),
                        "parent_run_id": self.id,
                        "name": name if name == "intent.extract" else "workflow." + name,
                        "start_time": wall,
                        "end_time": datetime.now(UTC),
                        "metadata": {**clean, "duration_ms": (time.monotonic() - start) * 1000},
                    }
                )

    def finish(self, status: str) -> list[dict[str, Any]]:
        metadata = {
            **self.metadata,
            **sanitize({"status": status}),
            "duration_ms": (time.monotonic() - self.started) * 1000,
        }
        return [
            {
                "id": self.id,
                "name": "conversation.turn",
                "start_time": self.start_time,
                "end_time": datetime.now(UTC),
                "metadata": metadata,
            },
            *self.spans,
        ]


class Observability:
    def __init__(self, enabled: bool = False, transport: Transport | None = None):
        self.transport = transport if enabled else None

    async def deliver(self, spans: list[dict[str, Any]]) -> bool:
        if self.transport is None:
            return False
        try:
            async with asyncio.timeout(0.25):
                await self.transport.send(spans)
            return True
        except Exception:
            return False


def valid_reference(value: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f-]{36}", value))
