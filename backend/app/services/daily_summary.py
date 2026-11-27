"""DST-aware interval analytics on actual provider records; never availability inference."""

from datetime import date, datetime, time

from app.domain.time import Clock, day_bounds, local_to_utc, utc_now
from app.schemas.advanced import DailySummary, Interval
from app.schemas.scheduling import BookingPage, BookingQuery, BookingStatus, TimeRange
from app.services.bookings import BookingService


def union(intervals: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    result: list[tuple[datetime, datetime]] = []
    for start, end in sorted(intervals):
        if end <= start:
            continue
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(end, result[-1][1]))
        else:
            result.append((start, end))
    return result


def minutes(intervals: list[tuple[datetime, datetime]]) -> float:
    return round(sum((b - a).total_seconds() / 60 for a, b in intervals), 3)


def gaps(
    start: datetime, end: datetime, intervals: list[tuple[datetime, datetime]]
) -> list[tuple[datetime, datetime]]:
    result = []
    cursor = start
    for a, b in union(
        [(max(start, a), min(end, b)) for a, b in intervals if a < end and b > start]
    ):
        if a > cursor:
            result.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < end:
        result.append((cursor, end))
    return result


class DailyScheduleSummaryService:
    def __init__(
        self,
        bookings: BookingService,
        clock: Clock = utc_now,
        work_start: int = 9,
        work_end: int = 17,
    ):
        if not 0 <= work_start < work_end <= 23:
            raise ValueError("Working hours must be an increasing local window.")
        self.bookings, self.clock, self.work_start, self.work_end = (
            bookings,
            clock,
            work_start,
            work_end,
        )

    async def summarize(self, day: date, zone: str) -> DailySummary:
        a, b = day_bounds(day, zone)
        page = await self.bookings.list(BookingQuery(window=TimeRange(start=a, end=b)))
        return self.calculate(page, day, zone, self.clock(), self.work_start, self.work_end)

    @staticmethod
    def calculate(
        page: BookingPage,
        day: date,
        zone: str,
        now: datetime,
        work_start: int = 9,
        work_end: int = 17,
    ) -> DailySummary:
        a, b = day_bounds(day, zone)
        active = [
            x
            for x in page.bookings
            if x.status
            in {BookingStatus.ACCEPTED, BookingStatus.PENDING, BookingStatus.AWAITING_HOST}
            and not x.replacement_uid
            and x.start < b
            and x.end > a
        ]
        active.sort(key=lambda x: (x.start, x.uid))
        intervals = [(max(a, x.start), min(b, x.end)) for x in active]
        occupied = union(intervals)
        wa = local_to_utc(datetime.combine(day, time(work_start)), zone)
        wb = local_to_utc(datetime.combine(day, time(work_end)), zone)
        work = union([(max(wa, x), min(wb, y)) for x, y in occupied if x < wb and y > wa])
        free = gaps(wa, wb, occupied)
        intersections = union(
            [
                (max(x[0], y[0]), min(x[1], y[1]))
                for i, x in enumerate(intervals)
                for y in intervals[i + 1 :]
                if max(x[0], y[0]) < min(x[1], y[1])
            ]
        )
        return DailySummary(
            day=day,
            timezone=zone,
            complete=page.complete,
            limitation=page.limitation,
            meeting_count=len(active),
            upcoming_count=sum(x.end > now for x in active),
            completed_count=sum(x.end <= now for x in active),
            pending_count=sum(x.status != BookingStatus.ACCEPTED for x in active),
            scheduled_minutes=minutes(intervals),
            occupied_minutes=minutes(occupied),
            working_occupied_minutes=minutes(work),
            working_start=wa,
            working_end=wb,
            unallocated=[Interval(start=x, end=y) for x, y in free],
            longest_unallocated_minutes=max((minutes([x]) for x in free), default=0),
            overlaps=[Interval(start=x, end=y) for x, y in intersections],
            earliest_start=active[0].start if active else None,
            latest_end=max((x.end for x in active), default=None),
            upcoming=[x for x in active if x.end > now][:20],
            notice=(
                (
                    "Partial booking data: counts and occupied durations are "
                    "lower bounds; unallocated intervals and missing overlaps are provisional. "
                )
                if not page.complete
                else ""
            )
            + (
                "Unallocated time reflects known bookings, "
                "not verified external calendar availability."
            ),
        )
