"""Explainable heuristic ranking of already validated provider slots only."""

from datetime import datetime, time

from app.domain.time import local_to_utc, timezone
from app.schemas.advanced import SlotRecommendation
from app.schemas.scheduling import AvailableSlot, BookingPage, BookingStatus
from app.services.daily_summary import gaps, minutes


class SlotRankingService:
    def __init__(self, buffer: int = 15, work_start: int = 9, work_end: int = 17):
        self.buffer, self.work_start, self.work_end = buffer, work_start, work_end

    def rank(
        self,
        slots: tuple[AvailableSlot, ...],
        page: BookingPage | None,
        zone: str,
        preference: str | None = None,
    ) -> list[tuple[AvailableSlot, SlotRecommendation]]:
        if not slots:
            return []
        ordered = sorted(slots, key=lambda s: (s.start, s.end))
        span = max((ordered[-1].start - ordered[0].start).total_seconds(), 1)
        known = (
            [
                b
                for b in page.bookings
                if b.status
                in {BookingStatus.ACCEPTED, BookingStatus.PENDING, BookingStatus.AWAITING_HOST}
                and not b.replacement_uid
            ]
            if page
            else []
        )
        ranked = []
        for slot in ordered:
            factors = {"earlier": 1 - (slot.start - ordered[0].start).total_seconds() / span}
            weights = {"earlier": 0.15}
            explanations = []
            if preference in {"morning", "afternoon"}:
                h = slot.start.astimezone(timezone(zone)).hour
                factors["preference"] = float(
                    9 <= h < 12 if preference == "morning" else 12 <= h < 17
                )
                weights["preference"] = 0.4
                if factors["preference"]:
                    explanations.append(f"Matches your flexible {preference} preference.")
            limitations = []
            if page is not None and page.complete:
                distances = [
                    (slot.start - b.end).total_seconds() / 60 for b in known if b.end <= slot.start
                ] + [
                    (b.start - slot.end).total_seconds() / 60 for b in known if b.start >= slot.end
                ]
                gap = min(distances, default=float(self.buffer))
                if any(b.start < slot.end and b.end > slot.start for b in known):
                    gap = 0
                factors["buffer"] = min(1, max(0, gap) / self.buffer)
                weights["buffer"] = 0.25
                day = slot.start.astimezone(timezone(zone)).date()
                a = local_to_utc(datetime.combine(day, time(self.work_start)), zone)
                z = local_to_utc(datetime.combine(day, time(self.work_end)), zone)
                busy = [(b.start, b.end) for b in known]
                before = max((minutes([i]) for i in gaps(a, z, busy)), default=0)
                after = max(
                    (minutes([i]) for i in gaps(a, z, busy + [(slot.start, slot.end)])), default=0
                )
                factors["fragmentation"] = min(1, after / before) if before else 0
                weights["fragmentation"] = 0.2
                if distances:
                    explanations.append(
                        f"Leaves {int(gap)} minutes to the nearest known adjacent meeting."
                    )
                if after:
                    explanations.append(
                        f"Preserves a {int(after)}-minute unallocated work interval "
                        "among known bookings."
                    )
            else:
                limitations.append(
                    "Booking data unavailable or partial; buffer and fragmentation factors omitted."
                )
            if slot == ordered[0]:
                explanations.append("Earliest provider-returned suitable slot.")
            total = sum(factors[k] * weights[k] for k in factors) / sum(weights.values())
            ranked.append(
                (
                    slot,
                    SlotRecommendation(
                        score=round(total, 6),
                        factors={k: round(v, 6) for k, v in factors.items()},
                        explanation=" ".join(explanations)
                        or "Ranked using the documented available heuristic factors.",
                        limitations=limitations
                        + ["Known booking gaps do not establish external calendar availability."],
                    ),
                )
            )
        return sorted(ranked, key=lambda x: (-x[1].score, x[0].start, x[0].end))
