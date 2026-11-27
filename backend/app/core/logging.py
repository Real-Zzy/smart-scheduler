"""Allowlisted JSON logging; exception strings and request bodies never enter output."""

import json
import logging
import math
from contextvars import ContextVar
from datetime import UTC, datetime

correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


class SafeJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "event": record.msg,
            "correlation_id": correlation_id.get(),
        }
        for name in ("duration_ms", "attempt_count"):
            value = getattr(record, name, None)
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value >= 0
            ):
                data[name] = value
        return json.dumps(data)


def configure_logging(level: str) -> None:
    logger = logging.getLogger("calpilot")
    logger.handlers.clear()
    handler = logging.StreamHandler()
    handler.setFormatter(SafeJsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
