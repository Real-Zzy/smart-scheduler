"""Fresh availability is mandatory for writes; no advisory cache can authorize them."""

from app.domain.time import Clock, require_future, utc_now
from app.integrations.cal.errors import AvailabilityConflict, MalformedResponse
from app.integrations.cal.provider import SchedulingProvider
from app.schemas.scheduling import AvailabilityQuery, AvailableSlot
from app.services.event_types import EventTypeService


class AvailabilityService:
    def __init__(
        self, provider: SchedulingProvider, events: EventTypeService, clock: Clock = utc_now
    ) -> None:
        self.provider, self.events, self.clock = provider, events, clock

    async def slots(
        self, query: AvailabilityQuery, *, fresh: bool = True
    ) -> tuple[AvailableSlot, ...]:
        # Phase 2 deliberately always queries the provider; recommendations can cache later.
        await self.events.require(query.event_type_id, query.duration)
        slots = await self.provider.get_available_slots(query)
        if any(
            s.mode != self.provider.mode or s.event_type_id != query.event_type_id for s in slots
        ):
            raise MalformedResponse()
        unique = {
            (s.start, s.end): s
            for s in slots
            if s.start >= query.window.start
            and s.end <= query.window.end
            and s.minutes == query.duration
            and s.start > self.clock()
        }
        return tuple(sorted(unique.values(), key=lambda slot: (slot.start, slot.end)))

    async def require_slot(self, query: AvailabilityQuery) -> None:
        require_future(query.window.start, self.clock)
        if not any(
            s.start == query.window.start and s.end == query.window.end
            for s in await self.slots(query, fresh=True)
        ):
            raise AvailabilityConflict()
