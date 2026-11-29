"""Read-only schedule contracts using synthetic provider responses only."""

from unittest.mock import AsyncMock, MagicMock

import pytest
import respx

from app.domain.enums import Mode
from app.integrations.cal.client import CalClient
from app.integrations.cal.errors import AuthenticationFailure, MalformedResponse, PermissionFailure
from app.integrations.cal.live import LiveCalProvider
from app.integrations.cal.mock import MockCalProvider
from app.schemas.working_hours import AvailabilitySchedule
from app.services.account import AccountService
from app.services.working_hours import WorkingHoursService

BASE = "https://api.cal.com/v2/"
SCHEDULE = {
    "id": 1,
    "ownerId": 1,
    "name": "Synthetic working hours",
    "timeZone": "America/New_York",
    "isDefault": True,
    "availability": [
        {
            "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
            "startTime": "09:00",
            "endTime": "17:00",
        },
    ],
    "overrides": [],
}


async def test_live_schedule_reads_only_versioned_default_and_profile_and_omits_identifiers():
    with respx.mock() as router:
        profile = router.get(BASE + "me").respond(
            200, json={"status": "success", "data": {"id": 1}}
        )
        schedule = router.get(BASE + "schedules/default").respond(
            200, json={"status": "success", "data": SCHEDULE | {"privateAccountData": "ignored"}}
        )
        client = CalClient("cal_synthetic_working_hours", BASE)
        try:
            provider = LiveCalProvider(client)
            result = await WorkingHoursService(provider, AccountService(provider)).get()
            assert result.name == SCHEDULE["name"] and result.timezone == "America/New_York"
            assert len(result.days) == 7 and all(len(d.periods) == 1 for d in result.days[:5])
            assert not result.days[5].periods and not result.days[6].periods
            assert set(result.model_dump()) == {"name", "timezone", "days", "overrides"}
            assert profile.call_count == schedule.call_count == 1
            request = schedule.calls[0].request
            assert request.method == "GET" and not request.url.query
            assert request.headers["cal-api-version"] == "2024-06-11"
            assert not request.content
        finally:
            await client.close()


@pytest.mark.parametrize(
    "data",
    [
        SCHEDULE | {"timeZone": "Invalid/Zone"},
        SCHEDULE
        | {"availability": [{"days": ["Funday"], "startTime": "09:00", "endTime": "17:00"}]},
        SCHEDULE
        | {"availability": [{"days": ["Monday"], "startTime": "25:00", "endTime": "17:00"}]},
        SCHEDULE
        | {"availability": [{"days": ["Monday"], "startTime": "17:00", "endTime": "09:00"}]},
        SCHEDULE
        | {
            "availability": [
                {"days": ["Monday", "Monday"], "startTime": "09:00", "endTime": "17:00"}
            ]
        },
        {k: v for k, v in SCHEDULE.items() if k != "availability"},
        {k: v for k, v in SCHEDULE.items() if k != "overrides"},
    ],
)
async def test_malformed_schedule_never_becomes_default_hours(data):
    with respx.mock() as router:
        router.get(BASE + "schedules/default").respond(
            200, json={"status": "success", "data": data}
        )
        client = CalClient("cal_synthetic_working_hours", BASE)
        try:
            with pytest.raises(MalformedResponse):
                await LiveCalProvider(client).get_default_schedule()
        finally:
            await client.close()


async def test_null_and_permission_failure_do_not_substitute_nine_to_five():
    with respx.mock() as router:
        route = router.get(BASE + "schedules/default").respond(
            200, json={"status": "success", "data": None}
        )
        client = CalClient("cal_synthetic_working_hours", BASE)
        try:
            assert await LiveCalProvider(client).get_default_schedule() is None
            route.respond(401, json={"private": "must not appear"})
            with pytest.raises(AuthenticationFailure, match="^authentication_failure$"):
                await LiveCalProvider(client).get_default_schedule()
            assert route.call_count == 2
        finally:
            await client.close()


async def test_multiple_periods_closed_days_date_overrides_and_schedule_timezone():
    provider = MockCalProvider(MagicMock(), MagicMock())
    initial = await provider.get_default_schedule()
    data = initial.model_dump() | {
        "timezone": "Pacific/Auckland",
        "availability": [
            {"days": ["Monday"], "start": "13:30", "end": "18:00"},
            {"days": ["Monday"], "start": "08:00", "end": "12:00"},
        ],
        "overrides": [
            {"date": "2030-01-02", "start": "00:00", "end": "00:00"},
            {"date": "2030-01-01", "start": "10:00", "end": "14:00"},
        ],
    }
    provider.get_default_schedule = AsyncMock(
        return_value=AvailabilitySchedule.model_validate(data)
    )
    result = await WorkingHoursService(provider, AccountService(provider)).get()
    assert result.timezone == "Pacific/Auckland"
    assert [(p.start, p.end) for p in result.days[0].periods] == [
        ("08:00", "12:00"),
        ("13:30", "18:00"),
    ]
    assert all(not d.periods for d in result.days[1:])
    assert str(result.overrides[0].date) == "2030-01-01"
    assert not result.overrides[1].periods


@pytest.mark.parametrize("changes", [{"owner_id": 2}, {"mode": Mode.LIVE}, {"is_default": False}])
async def test_service_fails_closed_on_other_owners_modes_or_nondefault_schedules(changes):
    provider = MockCalProvider(MagicMock(), MagicMock())
    initial = await provider.get_default_schedule()
    provider.get_default_schedule = AsyncMock(return_value=initial.model_copy(update=changes))
    with pytest.raises(PermissionFailure):
        await WorkingHoursService(provider, AccountService(provider)).get()
