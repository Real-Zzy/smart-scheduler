"""Creation contracts and HTTP-mocked Cal.com requests; never live provider calls."""

import json

import pytest
import respx
from pydantic import ValidationError

from app.integrations.cal.client import CalClient
from app.integrations.cal.errors import UncertainMutation
from app.integrations.cal.live import LiveCalProvider
from app.schemas.agent import UserTurn
from app.schemas.scheduling import CreateEventTypeRequest, UpdateEventTypeRequest

BASE = "https://api.cal.com/v2/"
SETTINGS = {
    "title": "Synthetic consultation",
    "description": "",
    "slug": "synthetic-consultation",
    "duration": 60,
    "durations": [30, 60],
}
EVENT = {
    "id": 101,
    "title": SETTINGS["title"],
    "description": "",
    "slug": SETTINGS["slug"],
    "lengthInMinutes": 60,
    "lengthInMinutesOptions": [30, 60],
    "ownerId": 1,
}


@pytest.mark.parametrize(
    "slug",
    [
        "",
        "Uppercase",
        "spaces here",
        "../path",
        "https://example.com",
        "-start",
        "end-",
        "two--hyphens",
        "a" * 101,
    ],
)
def test_invalid_creation_slug_is_rejected(slug):
    with pytest.raises(ValidationError):
        CreateEventTypeRequest.model_validate(SETTINGS | {"slug": slug})


def test_one_turn_cannot_submit_creation_and_edit_together():
    with pytest.raises(ValidationError):
        UserTurn(
            text="Review",
            event_type_create=CreateEventTypeRequest(**SETTINGS),
            event_type_edit=UpdateEventTypeRequest(
                event_type_id=1, **{k: v for k, v in SETTINGS.items() if k != "slug"}
            ),
        )


async def test_create_posts_only_five_approved_fields_and_preserves_response_identity():
    with respx.mock() as router:
        route = router.post(BASE + "event-types").respond(
            201, json={"status": "success", "data": EVENT}
        )
        client = CalClient("cal_synthetic_creation", BASE)
        try:
            created = await LiveCalProvider(client).create_event_type(
                CreateEventTypeRequest(**SETTINGS)
            )
            assert created.id == 101 and created.creation_settings() == CreateEventTypeRequest(
                **SETTINGS
            )
            assert len(route.calls) == 1
            assert route.calls[0].request.headers["cal-api-version"] == "2026-06-12"
            assert json.loads(route.calls[0].request.content) == {
                "title": SETTINGS["title"],
                "description": "",
                "slug": SETTINGS["slug"],
                "lengthInMinutes": 60,
                "lengthInMinutesOptions": [30, 60],
            }
        finally:
            await client.close()


@pytest.mark.parametrize(
    "status,body", [(500, {}), (408, {}), (302, {}), (201, {"status": "success", "data": {}})]
)
async def test_uncertain_creation_is_sent_once(status, body):
    with respx.mock() as router:
        route = router.post(BASE + "event-types").respond(status, json=body)
        client = CalClient("cal_synthetic_creation", BASE)
        try:
            with pytest.raises(UncertainMutation):
                await LiveCalProvider(client).create_event_type(CreateEventTypeRequest(**SETTINGS))
            assert len(route.calls) == 1
        finally:
            await client.close()
