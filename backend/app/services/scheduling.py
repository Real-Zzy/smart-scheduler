"""Centralized provider and service wiring; no fallback between mock and live."""

from copy import copy
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.domain.enums import Mode
from app.domain.time import Clock, utc_now
from app.integrations.cal.client import CalClient
from app.integrations.cal.live import LiveCalProvider
from app.integrations.cal.mock import MockCalProvider
from app.integrations.cal.provider import SchedulingProvider
from app.runtime.redis import RuntimeStore
from app.services.account import AccountService
from app.services.availability import AvailabilityService
from app.services.availability_diagnostics import AvailabilityDiagnosticService
from app.services.bookings import BookingService
from app.services.cancellation import CancellationService
from app.services.event_types import EventTypeService
from app.services.mutation_execution import MutationExecutionService
from app.services.rescheduling import RescheduleService
from app.services.working_hours import WorkingHoursService


class SchedulingServices:
    def __init__(
        self,
        provider: SchedulingProvider,
        sessions: async_sessionmaker[AsyncSession],
        clock: Clock = utc_now,
        expiration: int = 600,
        cache: RuntimeStore | None = None,
        session_id: UUID | None = None,
    ) -> None:
        self.provider = provider
        self.account = AccountService(provider, cache)
        self.working_hours = WorkingHoursService(provider, self.account)
        self.event_types = EventTypeService(provider, self.account, cache)
        self.availability = AvailabilityService(provider, self.event_types, clock)
        self.bookings = BookingService(provider, self.account, self.event_types, clock)
        self.availability_diagnostics = AvailabilityDiagnosticService(
            provider, self.account, self.bookings
        )
        self.cancellation = CancellationService(self.bookings)
        self.rescheduling = RescheduleService(self.bookings, self.availability)
        self.mutations = MutationExecutionService(
            sessions,
            provider,
            self.bookings,
            self.availability,
            self.cancellation,
            self.rescheduling,
            clock,
            expiration,
            session_id,
        )


class SchedulingFactory:
    def __init__(
        self,
        settings: Settings,
        redis: Redis,
        sessions: async_sessionmaker[AsyncSession],
        clock: Clock = utc_now,
    ) -> None:
        self.workspace_id: UUID | None = None
        self.settings, self.redis, self.sessions, self.clock = settings, redis, sessions, clock
        self.client = (
            CalClient(
                settings.cal_api_key.get_secret_value(),
                settings.cal_api_base_url,
                settings.http_timeout_seconds,
            )
            if settings.app_mode == Mode.LIVE
            else None
        )

    def for_workspace(self, workspace_id: UUID) -> "SchedulingFactory":
        scoped = copy(self)
        scoped.workspace_id = workspace_id
        return scoped

    def for_session(self, session_id: UUID) -> SchedulingServices:
        provider: SchedulingProvider = (
            LiveCalProvider(self.client, self.settings.default_timezone)
            if self.client is not None
            else MockCalProvider(self.redis, session_id, self.clock, workspace_id=self.workspace_id)
        )
        return SchedulingServices(
            provider,
            self.sessions,
            self.clock,
            self.settings.action_expiration_seconds,
            RuntimeStore(self.redis, self.settings.app_mode, session_id),
            session_id,
        )

    async def close(self) -> None:
        if self.client is not None:
            await self.client.close()
