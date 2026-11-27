"""Request-scoped allowlisted execution events; no prompts or provider bodies."""

import time
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any

sink: ContextVar[Callable[[str, dict[str, Any]], None] | None] = ContextVar(
    "event_sink", default=None
)


def emit(kind: str, **data: Any) -> None:
    target = sink.get()
    if target:
        target(kind, data)


def started(name: str) -> float:
    emit("tool_start", name=name)
    return time.monotonic()
