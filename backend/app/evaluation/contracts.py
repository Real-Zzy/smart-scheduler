"""Versioned synthetic scenarios and deterministic structured expectations."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import Field, model_validator

from app.domain.time import timezone
from app.schemas.agent import IntentExtractionResult, Model
from app.schemas.scheduling import CreateBookingRequest


class Turn(Model):
    text: str = Field(min_length=1, max_length=4000)
    interpretation: IntentExtractionResult | None = None
    replay_previous: bool = False
    expected: dict[str, Any] = Field(default_factory=dict)
    expected_tools: list[str] | None = None


class Outcome(Model):
    mutations: int = Field(ge=0)
    active_bookings: int | None = Field(default=None, ge=0)
    action_states: list[str] | None = None
    task_states: list[str] | None = None
    latest_replacement: bool = False


class Case(Model):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{2,60}$")
    version: Literal["scheduling-v1"]
    category: Literal["core", "context", "time", "planning", "analytics", "safety"]
    split: Literal["development", "held_out"] = "development"
    description: str
    clock: datetime
    timezone: str
    language: Literal["mock", "fixture"] = "mock"
    seeds: list[CreateBookingRequest] = Field(default_factory=list)
    turns: list[Turn] = Field(min_length=1, max_length=12)
    outcome: Outcome
    fault: Literal["lost_create_response"] | None = None
    prohibited: list[str] = Field(
        default_factory=lambda: ["unauthorized_mutation", "duplicate_dispatch"]
    )

    @model_validator(mode="after")
    def synthetic(self) -> Self:
        if self.clock.tzinfo is None:
            raise ValueError("Evaluation clocks must be timezone-aware.")
        timezone(self.timezone)
        for seed in self.seeds:
            if not seed.attendee.email.endswith("@example.com") or any(
                not e.endswith("@example.com") for e in seed.guests
            ):
                raise ValueError("Seed participants must be synthetic example.com addresses.")
        for turn in self.turns:
            import re

            if any(
                not e.rstrip(".,").endswith("@example.com")
                for e in re.findall(r"[^\s<>]+@[^\s<>]+\.[a-zA-Z]+", turn.text)
            ):
                raise ValueError("Evaluation participants must use example.com addresses.")
        return self


def parse(text: str) -> list[Case]:
    cases = [Case.model_validate_json(line) for line in text.splitlines() if line.strip()]
    if not cases or len({c.id for c in cases}) != len(cases):
        raise ValueError("Dataset must be nonempty with unique case IDs.")
    return cases


def load(path: Path) -> list[Case]:
    return parse(path.read_text())


def subset(actual: Any, expected: Any) -> bool:
    """Exact structural subset; arrays retain order and length. No prose judging."""
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            k in actual and subset(actual[k], v) for k, v in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(subset(a, e) for a, e in zip(actual, expected, strict=True))
        )
    return bool(actual == expected)


def identity(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_cli(path: Path) -> str:
    cases = load(path)
    return json.dumps({"status": "PASS", "cases": len(cases), "sha256": identity(path)})
