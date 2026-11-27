"""Account-scoped short-lived profile cache; fresh reads never fall back on failure."""

from app.integrations.cal.errors import PermissionFailure
from app.integrations.cal.provider import SchedulingProvider
from app.runtime.redis import RuntimeStore
from app.schemas.scheduling import AccountProfile


class AccountService:
    def __init__(self, provider: SchedulingProvider, cache: RuntimeStore | None = None) -> None:
        self.provider, self.cache = provider, cache
        self._identity: int | None = None

    async def get(self, *, fresh: bool = False) -> AccountProfile:
        if not fresh and self.cache is not None and self._identity is not None:
            cached = await self.cache.get(f"account_{self._identity}")
            if cached is not None:
                profile = AccountProfile.model_validate(cached)
                if profile.mode != self.provider.mode or profile.id != self._identity:
                    raise PermissionFailure()
                return profile
        profile = await self.provider.get_profile()
        if profile.mode != self.provider.mode:
            raise PermissionFailure()
        self._identity = profile.id
        if self.cache is not None:
            await self.cache.put(f"account_{profile.id}", profile.model_dump(mode="json"), ttl=60)
        return profile
