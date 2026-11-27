"""Read scheduling facts and validate creation. Writes use MutationExecutionService."""

from app.domain.time import Clock, require_future, utc_now
from app.integrations.cal.client import safe_uid
from app.integrations.cal.errors import (
    InvalidRequest,
    MalformedResponse,
    PermissionFailure,
    SchedulingError,
)
from app.integrations.cal.provider import SchedulingProvider
from app.schemas.scheduling import (
    Booking,
    BookingFilter,
    BookingPage,
    BookingQuery,
    CreateBookingRequest,
    EventType,
)
from app.services.account import AccountService
from app.services.event_types import EventTypeService


class BookingService:
    def __init__(
        self,
        provider: SchedulingProvider,
        account: AccountService,
        events: EventTypeService,
        clock: Clock = utc_now,
    ) -> None:
        self.provider, self.account, self.events, self.clock = provider, account, events, clock

    async def get(self, uid: str) -> Booking:
        result = await self.provider.get_booking(safe_uid(uid))
        profile = await self.account.get(fresh=True)
        if (
            result.uid != uid
            or result.mode != self.provider.mode
            or profile.id not in result.host_ids
        ):
            raise PermissionFailure()
        return result

    async def list(self, query: BookingQuery) -> BookingPage:
        profile = await self.account.get(fresh=True)
        found: dict[str, Booking] = {}
        problems: list[str] = []
        if query.window is not None and any(
            s in {BookingFilter.UPCOMING, BookingFilter.UNCONFIRMED, BookingFilter.RECURRING}
            for s in query.statuses
        ):
            problems.append("provider_status_anchor")
        # Do not forward afterStart/beforeEnd: they can exclude overlapping bookings.
        # Fetch bounded pages and apply half-open interval overlap locally.
        statuses = tuple(dict.fromkeys(query.statuses)) or (None,)
        pages = 0
        for status in statuses:
            cursor = None
            seen: set[str] = set()
            while pages < query.max_pages:
                try:
                    page = await self.provider.list_bookings(status, cursor, query.page_size)
                except SchedulingError:
                    if pages == 0:
                        raise
                    problems.append("provider_error")
                    break
                pages += 1
                if page.mode != self.provider.mode:
                    raise MalformedResponse()
                for item in page.bookings:
                    if item.mode != self.provider.mode or profile.id not in item.host_ids:
                        raise PermissionFailure()
                    if query.window is None or query.window.overlaps(item):
                        found[item.uid] = item
                if page.complete:
                    break
                if not page.next_cursor or page.next_cursor in seen:
                    problems.append("repeated_or_missing_cursor")
                    break
                seen.add(page.next_cursor)
                cursor = page.next_cursor
            else:
                problems.append("page_limit")
                break
            if pages >= query.max_pages and (not page.complete or status != statuses[-1]):
                problems.append("page_limit")
                break
        return BookingPage(
            mode=self.provider.mode,
            bookings=tuple(sorted(found.values(), key=lambda b: (b.start, b.uid))),
            complete=not problems,
            limitation=",".join(dict.fromkeys(problems)) if problems else None,
        )

    async def validate_create(self, request: CreateBookingRequest) -> tuple[int, EventType]:
        require_future(request.start, self.clock)
        profile = await self.account.get(fresh=True)
        event = await self.events.require(request.event_type_id, request.duration)
        if profile.id not in event.owner_ids:
            raise PermissionFailure()
        if any(name not in request.fields for name in event.required_fields):
            raise InvalidRequest()
        return profile.id, event
