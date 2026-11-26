"""Allowlisted JSON logging; exception strings and request bodies never enter output."""

import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime

correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


class SafeJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "level": record.levelname,
                "event": record.msg,
                "correlation_id": correlation_id.get(),
            }
        )


def configure_logging(level: str) -> None:
    logger = logging.getLogger("calpilot")
    logger.handlers.clear()
    handler = logging.StreamHandler()
    handler.setFormatter(SafeJsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
