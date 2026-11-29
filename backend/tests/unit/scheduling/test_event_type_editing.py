"""Strict edit contracts and HTTP-mocked provider operations; no real API calls."""

import json

import pytest
import respx
from pydantic import ValidationError

from app.agent.approval import approves
from app.integrations.cal.client import CalClient
from app.integrations.cal.errors import UncertainMutation
from app.integrations.cal.live import LiveCalProvider
from app.schemas.scheduling import EventTypeSettings, UpdateEventTypeRequest

BASE = "https://api.cal.com/v2/"
SETTINGS = {
    "title": "Synthetic meeting",
    "description": "",
    "duration": 30,
    "durations": [15, 30, 60],
}
EVENT = {
    "id": 1,
    "title": "Synthetic meeting",
    "description": "",
    "lengthInMinutes": 30,
    "lengthInMinutesOptions": [15, 30, 60],
    "ownerId": 1,
}


@pytest.mark.parametrize(
    "changes",
    [
        {"title": "  "},
        {"duration": 60, "durations": [15, 30]},
        {"durations": []},
        {"durations": [30, 30]},
        {"duration": 0},
        {"durations": [30, 1441]},
        {"durations": [True, 30]},
        {"duration": 30.5},
        {"description": "x" * 5001},
        {"extra_field": "not allowed"},
    ],
)
def test_edit_settings_validate_supported_fields_and_lengths(changes):
    with pytest.raises(ValidationError):
        EventTypeSettings.model_validate(SETTINGS | changes)


def test_edit_options_are_canonical_and_book_consent_cannot_authorize_an_edit():
    value = EventTypeSettings.model_validate(
        SETTINGS | {"title": " Synthetic meeting ", "durations": [60, 15, 30]}
    )
    assert value.title == "Synthetic meeting" and value.durations == (15, 30, 60)
    assert not approves("yes, book that time", "synthetic", "edit_event_type")
    assert not approves("confirm cancel", "synthetic", "edit_event_type")
    assert approves("Confirm", "synthetic", "edit_event_type")


@pytest.mark.parametrize(
    "extra,editable",
    [
        ({}, True),
        ({"ownerId": None}, False),
        ({"teamId": 2}, False),
        ({"parentId": 2}, False),
        ({"schedulingType": "ROUND_ROBIN"}, False),
        ({"recurrence": {"disabled": False}}, False),
        ({"seats": {"disabled": False}}, False),
    ],
)
async def test_live_detail_marks_only_ordinary_explicitly_owned_types_editable(extra, editable):
    with respx.mock() as router:
        route = router.get(BASE + "event-types/1").respond(
            200, json={"status": "success", "data": EVENT | extra}
        )
        client = CalClient("cal_synthetic_editor", BASE)
        try:
            event = await LiveCalProvider(client).get_event_type(1)
            assert event.editable == editable
            assert route.calls[0].request.headers["cal-api-version"] == "2026-06-12"
        finally:
            await client.close()


async def test_live_update_sends_only_the_four_approved_fields():
    with respx.mock() as router:
        route = router.patch(BASE + "event-types/1").respond(
            200, json={"status": "success", "data": EVENT}
        )
        client = CalClient("cal_synthetic_editor", BASE)
        try:
            result = await LiveCalProvider(client).update_event_type(
                UpdateEventTypeRequest(event_type_id=1, **SETTINGS)
            )
            assert result.id == 1 and len(route.calls) == 1
            assert json.loads(route.calls[0].request.content) == {
                "title": SETTINGS["title"],
                "description": "",
                "lengthInMinutes": 30,
                "lengthInMinutesOptions": [15, 30, 60],
            }
            assert route.calls[0].request.headers["cal-api-version"] == "2026-06-12"
        finally:
            await client.close()


@pytest.mark.parametrize(
    "status,body", [(500, {}), (408, {}), (302, {}), (200, {"status": "success", "data": {}})]
)
async def test_uncertain_patch_is_never_retried(status, body):
    with respx.mock() as router:
        route = router.patch(BASE + "event-types/1").respond(status, json=body)
        client = CalClient("cal_synthetic_editor", BASE)
        try:
            with pytest.raises(UncertainMutation):
                await LiveCalProvider(client).update_event_type(
                    UpdateEventTypeRequest(event_type_id=1, **SETTINGS)
                )
            assert len(route.calls) == 1
        finally:
            await client.close()
