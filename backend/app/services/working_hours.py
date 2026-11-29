"""Fresh owner-scoped schedule reads; never substitute summary working-window settings."""

from app.integrations.cal.errors import PermissionFailure
from app.integrations.cal.provider import SchedulingProvider
from app.schemas.working_hours import (
    WEEKDAYS,
    DateWorkingHours,
    DayWorkingHours,
    WorkingHoursView,
    WorkingPeriod,
)
from app.services.account import AccountService


class WorkingHoursService:
    def __init__(self, provider: SchedulingProvider, account: AccountService) -> None:
        self.provider, self.account = provider, account

    async def get(self) -> WorkingHoursView | None:
        account = await self.account.get(fresh=True)
        schedule = await self.provider.get_default_schedule()
        if schedule is None:
            return None
        if (
            schedule.mode != self.provider.mode
            or schedule.owner_id != account.id
            or not schedule.is_default
        ):
            raise PermissionFailure()

        def periods(rules: list[WorkingPeriod]) -> tuple[WorkingPeriod, ...]:
            return tuple(
                WorkingPeriod(start=start, end=end)
                for start, end in sorted({(r.start, r.end) for r in rules if r.start != r.end})
            )

        return WorkingHoursView(
            name=schedule.name,
            timezone=schedule.timezone,
            days=tuple(
                DayWorkingHours(
                    day=day,
                    periods=periods([r for r in schedule.availability if day in r.days]),
                )
                for day in WEEKDAYS
            ),
            overrides=tuple(
                DateWorkingHours(
                    date=day, periods=periods([r for r in schedule.overrides if r.date == day])
                )
                for day in sorted({r.date for r in schedule.overrides})
            ),
        )
