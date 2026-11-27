"""Deterministic schedule and recommendation facts, independent of language models."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.scheduling import Booking


class Interval(BaseModel):
    start: datetime
    end: datetime


class DailySummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    day: date
    timezone: str
    complete: bool
    limitation: str | None
    meeting_count: int
    upcoming_count: int
    completed_count: int
    pending_count: int
    scheduled_minutes: float
    occupied_minutes: float
    working_occupied_minutes: float
    working_start: datetime
    working_end: datetime
    unallocated: list[Interval]
    longest_unallocated_minutes: float
    overlaps: list[Interval]
    earliest_start: datetime | None
    latest_end: datetime | None
    upcoming: list[Booking]
    notice: str = (
        "Unallocated time reflects known bookings, not verified external calendar availability."
    )


class SlotRecommendation(BaseModel):
    score: float
    factors: dict[str, float]
    explanation: str
    limitations: list[str]
