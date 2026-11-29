"""Bounded read-only findings after an empty slot result; never authorize a write."""

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.domain.time import local_to_utc, timezone
from app.integrations.cal.errors import PermissionFailure, SchedulingError
from app.integrations.cal.provider import SchedulingProvider
from app.schemas.scheduling import AvailabilityQuery, BookingQuery, BookingStatus
from app.schemas.working_hours import WEEKDAYS, AvailabilitySchedule
from app.services.account import AccountService
from app.services.bookings import BookingService


@dataclass(frozen=True)
class Finding:
    code: str
    message: str


@dataclass(frozen=True)
class AvailabilityDiagnosis:
    findings: tuple[Finding, ...]
    unverified: tuple[str, ...]

    def text(self) -> str:
        lines = ["No available slot was returned for that window."]
        if self.findings:
            lines.append("Verified findings:")
            lines.extend("- " + item.message for item in self.findings)
        else:
            lines.append("The exact reason is unknown; no specific blocker could be verified.")
        lines.extend(self.unverified)
        lines.append(
            "Cal.com slot results do not identify every blocking rule. External calendar "
            "conflicts or other booking rules may also apply. Please provide another date "
            "or time window."
        )
        return "\n".join(lines)


def stamp(value: datetime, zone: str) -> str:
    return value.astimezone(timezone(zone)).strftime("%b %d, %Y %I:%M %p %Z")


def wall_instant(day: date, value: str, zone: str) -> datetime:
    actual_day = day + timedelta(days=1) if value == "24:00" else day
    wall = time.min if value == "24:00" else time.fromisoformat(value)
    # Ambiguous/nonexistent DST boundaries remain unverified, never guessed.
    return local_to_utc(datetime.combine(actual_day, wall), zone)


def working_intervals(
    schedule: AvailabilitySchedule, query: AvailabilityQuery
) -> tuple[list[tuple[datetime, datetime]], list[str]]:
    zone = timezone(schedule.timezone)
    day = query.window.start.astimezone(zone).date()
    last = (query.window.end - timedelta(microseconds=1)).astimezone(zone).date()
    intervals: list[tuple[datetime, datetime]] = []
    descriptions: list[str] = []
    while day <= last:
        override = [r for r in schedule.overrides if r.date == day]
        periods = (
            [(r.start, r.end) for r in override]
            if override
            else [
                (r.start, r.end) for r in schedule.availability if WEEKDAYS[day.weekday()] in r.days
            ]
        )
        periods = [(a, b) for a, b in periods if a != b]
        if len(descriptions) < 7:
            hours = ", ".join(f"{a}–{b}" for a, b in periods) or "unavailable"
            descriptions.append(f"{day.isoformat()} ({WEEKDAYS[day.weekday()]}): {hours}")
        for start, end in periods:
            a = wall_instant(day, start, schedule.timezone)
            b = wall_instant(day, end, schedule.timezone)
            a, b = max(a, query.window.start), min(b, query.window.end)
            if a < b:
                intervals.append((a, b))
        day += timedelta(days=1)
    merged: list[tuple[datetime, datetime]] = []
    for a, b in sorted(intervals):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    if (last - query.window.start.astimezone(zone).date()).days >= 7:
        descriptions.append("Additional dates were checked; only the first seven are shown")
    return merged, descriptions


class AvailabilityDiagnosticService:
    def __init__(
        self, provider: SchedulingProvider, account: AccountService, bookings: BookingService
    ) -> None:
        self.provider, self.account, self.bookings = provider, account, bookings

    async def diagnose(self, query: AvailabilityQuery) -> AvailabilityDiagnosis:
        findings: list[Finding] = []
        unverified: list[str] = []
        short = query.window.minutes < query.duration
        if short:
            findings.append(
                Finding(
                    "window_too_short",
                    f"Window too short: the requested window is {query.window.minutes:g} minutes, "
                    f"but the meeting requires {query.duration} minutes.",
                )
            )
        try:
            async with asyncio.timeout(8):
                profile = await self.account.get(fresh=True)
                schedule = await self.provider.get_event_schedule(query.event_type_id)
                if schedule is None:
                    raise ValueError("No verified schedule")
                if schedule.mode != self.provider.mode or schedule.owner_id != profile.id:
                    raise PermissionFailure()
                intervals, descriptions = working_intervals(schedule, query)
                longest = max(((b - a).total_seconds() / 60 for a, b in intervals), default=0)
                required = query.window.minutes if short else query.duration
                if longest < required:
                    findings.append(
                        Finding(
                            "outside_working_hours",
                            f"Outside working hours: no continuous {required:g}-minute period "
                            "within "
                            "the requested window fits this event type's actual schedule. "
                            f"Requested: {stamp(query.window.start, query.timezone)} – "
                            f"{stamp(query.window.end, query.timezone)}. "
                            + "; ".join(descriptions)
                            + f". Schedule time zone: {schedule.timezone.replace('_', ' ')}.",
                        )
                    )
        except (SchedulingError, ValueError, TimeoutError):
            unverified.append("The event type's actual working hours could not be verified.")
        try:
            async with asyncio.timeout(8):
                page = await self.bookings.list(BookingQuery(window=query.window, max_pages=3))
                if page.mode != self.provider.mode:
                    raise PermissionFailure()
                conflicts = [
                    b
                    for b in page.bookings
                    if b.uid != query.booking_uid_to_reschedule
                    and not b.replacement_uid
                    and b.status
                    in {BookingStatus.ACCEPTED, BookingStatus.PENDING, BookingStatus.AWAITING_HOST}
                    and query.window.overlaps(b)
                ]
                if conflicts:
                    times = "; ".join(
                        f"{stamp(b.start, query.timezone)} – {stamp(b.end, query.timezone)}"
                        for b in conflicts[:3]
                    )
                    if len(conflicts) > 3:
                        times += f"; {len(conflicts) - 3} additional overlapping booking(s)"
                    suffix = (
                        " A booking overlaps part of the search window; this does not establish "
                        "that every possible start time is blocked."
                        if query.window.minutes > query.duration
                        else ""
                    )
                    findings.append(
                        Finding(
                            "booking_conflict",
                            f"Existing booking conflict: {len(conflicts)} active Cal.com "
                            "booking(s) "
                            f"overlap the requested window. {times}." + suffix,
                        )
                    )
                if not page.complete:
                    unverified.append(
                        "Booking results are incomplete; "
                        "additional conflicts could not be verified."
                    )
        except (SchedulingError, ValueError, TimeoutError):
            unverified.append("Existing booking conflicts could not be verified.")
        return AvailabilityDiagnosis(tuple(findings), tuple(unverified))
