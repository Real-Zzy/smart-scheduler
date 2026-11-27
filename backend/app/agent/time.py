"""Resolve structured temporal meaning using explicit calendar rules, never availability."""

from datetime import datetime, time, timedelta

from app.domain.time import Clock, day_bounds, local_to_utc, timezone
from app.schemas.agent import TemporalExpression
from app.schemas.scheduling import TimeRange

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def resolve(
    value: TemporalExpression,
    zone: str,
    clock: Clock,
    duration: int = 30,
    original: datetime | None = None,
    read: bool = False,
) -> TimeRange:
    zone = value.timezone or zone
    now = clock().astimezone(timezone(zone))
    if value.ambiguous:
        raise ValueError("Please specify AM or PM and an unambiguous date/time.")
    if value.offset_minutes is not None:
        base = original if value.relative_to_booking else clock()
        if base is None:
            raise ValueError("Which verified meeting should be moved?")
        start = base + timedelta(minutes=value.offset_minutes)
        if not read and start <= clock():
            raise ValueError("Please choose a future time.")
        return TimeRange(start=start, end=start + timedelta(minutes=duration))
    name = (value.day or "").lower()
    if not name:
        raise ValueError("Which date should I use?")
    day = now.date()
    week = False
    if name in {"today", "tomorrow", "yesterday"}:
        day += timedelta(days={"today": 0, "tomorrow": 1, "yesterday": -1}[name])
    elif name in {"this week", "next week"}:
        day += timedelta(days=-day.weekday() + (7 if name == "next week" else 0))
        week = True
    elif name.split()[-1] in WEEKDAYS:
        target = WEEKDAYS.index(name.split()[-1])
        if name.startswith("next "):
            day += timedelta(days=7 - day.weekday() + target)
        elif name.startswith("this "):
            day += timedelta(days=target - day.weekday())
        else:
            day += timedelta(days=(target - day.weekday()) % 7)
    else:
        try:
            day = datetime.strptime(name, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("Please use a date, weekday, today, tomorrow or next week.") from None
    start, end = day_bounds(day, zone)
    if week:
        end = day_bounds(day + timedelta(days=7), zone)[0]
    spec = value.time
    if spec:
        if spec in {"morning", "afternoon"}:
            a, b = ("09:00", "12:00") if spec == "morning" else ("12:00", "17:00")
        elif spec.startswith("after "):
            a, b = spec[6:], "23:59"
        elif "-" in spec:
            a, b = spec.split("-", 1)
        else:
            a, b = spec, None
        try:
            start = local_to_utc(datetime.combine(day, time.fromisoformat(a)), zone)
            end = (
                local_to_utc(datetime.combine(day, time.fromisoformat(b)), zone)
                if b
                else start + timedelta(minutes=duration)
            )
        except ValueError as error:
            raise ValueError(str(error)) from None
    if not read and end <= clock():
        raise ValueError("Please choose a future date or time.")
    return TimeRange(start=start, end=end)
