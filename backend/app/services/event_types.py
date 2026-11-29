"""Finite event type selection and fresh constraint validation."""

from app.integrations.cal.errors import PermissionFailure, UnsupportedEventType
from app.integrations.cal.provider import SchedulingProvider
from app.runtime.redis import RuntimeStore
from app.schemas.scheduling import EventType, EventTypeMatch
from app.services.account import AccountService


class EventTypeService:
    def __init__(
        self,
        provider: SchedulingProvider,
        account: AccountService | None = None,
        cache: RuntimeStore | None = None,
    ) -> None:
        self.provider, self.account, self.cache = provider, account, cache

    async def list(self, *, fresh: bool = False) -> tuple[EventType, ...]:
        identity = (await self.account.get(fresh=fresh)).id if self.account else None
        if not fresh and self.cache is not None and identity is not None:
            cached = await self.cache.get(f"events_{identity}")
            if cached is not None:
                events = tuple(EventType.model_validate(e) for e in cached)
                if any(e.mode != self.provider.mode for e in events):
                    raise PermissionFailure()
                return events
        events = await self.provider.list_event_types()
        if any(e.mode != self.provider.mode for e in events):
            raise PermissionFailure()
        if self.cache is not None and identity is not None:
            await self.cache.put(
                f"events_{identity}", [e.model_dump(mode="json") for e in events], ttl=120
            )
        return events

    async def match(self, duration: int) -> EventTypeMatch:
        events = await self.list(fresh=True)
        matches = tuple(e for e in events if e.supported and e.supports(duration))
        return EventTypeMatch(
            mode=self.provider.mode,
            matches=matches,
            alternatives=events,
            limitation=None if matches else "No supported event type matches this duration.",
        )

    async def owned(self, identity: int) -> tuple[int, EventType]:
        if self.account is None:
            raise PermissionFailure()
        profile = await self.account.get(fresh=True)
        event = await self.provider.get_event_type(identity)
        if (
            event.mode != self.provider.mode
            or event.id != identity
            or not event.supported
            or not event.editable
            or event.owner_id != profile.id
        ):
            raise PermissionFailure()
        return profile.id, event

    async def editable(self) -> tuple[EventType, ...]:
        if self.account is None:
            raise PermissionFailure()
        identity = (await self.account.get(fresh=True)).id
        return tuple(
            e
            for e in await self.list(fresh=True)
            if e.supported and e.editable and e.owner_id == identity
        )

    async def supported(self, identity: int) -> EventType:
        event = next((e for e in await self.list(fresh=True) if e.id == identity), None)
        if event is None or not event.supported:
            raise UnsupportedEventType()
        return event

    async def require(self, identity: int, duration: int) -> EventType:
        event = await self.supported(identity)
        if not event.supports(duration):
            raise UnsupportedEventType()
        return event
