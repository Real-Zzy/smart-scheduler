"""Deterministic timezone operations; natural-language interpretation belongs to Phase 3."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class Clock(Protocol):
    def __call__(self) -> datetime: ...


def utc_now() -> datetime:
    return datetime.now(UTC)


def timezone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ValueError, ZoneInfoNotFoundError):
        raise ValueError("Use a valid IANA timezone.") from None


def to_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("A timezone-aware timestamp is required.")
    return value.astimezone(UTC)


def local_to_utc(value: datetime, name: str, fold: int | None = None) -> datetime:
    if value.tzinfo is not None:
        raise ValueError("Provide a naive wall-clock time and an explicit timezone.")
    zone = timezone(name)
    candidates = [value.replace(tzinfo=zone, fold=i).astimezone(UTC) for i in [0, 1]]
    valid = [candidate.astimezone(zone).replace(tzinfo=None) == value for candidate in candidates]
    if not any(valid):
        raise ValueError("This local time does not exist due to a timezone transition.")
    if candidates[0] != candidates[1] and all(valid) and fold is None:
        raise ValueError("This local time is ambiguous; select fold 0 or 1.")
    if fold not in {None, 0, 1}:
        raise ValueError("Fold must be 0 or 1.")
    index = fold if fold is not None else valid.index(True)
    if not valid[index]:
        raise ValueError("Invalid local time selection.")
    return candidates[index]


def day_bounds(day: date, name: str) -> tuple[datetime, datetime]:
    return (
        local_to_utc(datetime.combine(day, time.min), name, 0),
        local_to_utc(datetime.combine(day + timedelta(days=1), time.min), name, 0),
    )


def require_future(value: datetime, clock: Clock) -> None:
    if to_utc(value) <= to_utc(clock()):
        raise ValueError("The requested time must be in the future.")
