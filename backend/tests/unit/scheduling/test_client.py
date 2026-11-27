"""Finite HTTP operations and failure semantics using only mocked external requests."""

import json

import httpx
import pytest
import respx

from app.integrations.cal.client import ENDPOINTS, CalClient, Operation, retry_after, valid_base_url
from app.integrations.cal.errors import (
    AuthenticationFailure,
    BookingNotFound,
    InvalidRequest,
    MalformedResponse,
    NetworkTimeout,
    PermissionFailure,
    ProviderRejected,
    ProviderUnavailable,
    RateLimited,
    UncertainMutation,
)
from app.integrations.cal.live import LiveCalProvider
from app.schemas.scheduling import (
    AvailabilityQuery,
    BookingAttendee,
    BookingFilter,
    CancelBookingRequest,
    CreateBookingRequest,
    RescheduleBookingRequest,
    TimeRange,
)

BASE = "https://api.cal.com/v2/"
BOOKING = {
    "uid": "test-booking",
    "eventTypeId": 1,
    "status": "accepted",
    "start": "2030-01-07T09:00:00Z",
    "end": "2030-01-07T09:30:00Z",
    "hosts": [{"id": 1}],
    "attendees": [{"name": "Synthetic Owner", "email": "owner@example.com", "timeZone": "UTC"}],
}


async def no_sleep(delay):
    pass


def client(**options):
    return CalClient("cal_synthetic_short", BASE, sleep=no_sleep, **options)


@pytest.mark.parametrize("operation", list(Operation))
async def test_auth_versions_fixed_paths_and_cleanup(operation):
    method, path, version = ENDPOINTS[operation]
    path = path.replace("{uid}", "test-booking")
    with respx.mock() as router:
        route = router.request(method, BASE + path).respond(
            200, json={"status": "success", "data": {}}
        )
        api = client()
        await api.request(operation, uid="test-booking")
        request = route.calls[0].request
        assert request.headers["Authorization"] == "Bearer cal_synthetic_short"
        assert request.headers.get("cal-api-version") == version
        assert len(route.calls) == 1
        await api.close()
        assert api.http.is_closed


@pytest.mark.parametrize(
    "status,error",
    [
        (400, InvalidRequest),
        (401, AuthenticationFailure),
        (403, PermissionFailure),
        (404, BookingNotFound),
        (429, RateLimited),
        (503, ProviderUnavailable),
        (302, ProviderRejected),
    ],
)
async def test_normalized_errors_and_safe_read_retry_limits(status, error):
    with respx.mock() as router:
        route = router.get(BASE + "me").respond(
            status, text="private response cal_secret owner@example.com"
        )
        api = client()
        try:
            with pytest.raises(error) as caught:
                await api.request(Operation.PROFILE)
            assert "private" not in str(caught.value)
            assert "owner@example.com" not in repr(caught.value)
            assert len(route.calls) == (3 if status in {429, 503} else 1)
        finally:
            await api.close()


async def test_retry_after_then_success():
    delays = []

    async def sleep(delay):
        delays.append(delay)

    with respx.mock() as router:
        route = router.get(BASE + "me").mock(
            side_effect=[
                httpx.Response(429, headers={"Retry-After": "2"}),
                httpx.Response(200, json={"status": "success", "data": {"id": 1}}),
            ]
        )
        api = CalClient("synthetic", BASE, sleep=sleep)
        try:
            await api.request(Operation.PROFILE)
            assert delays == [2]
            assert len(route.calls) == 2
        finally:
            await api.close()
    assert retry_after("not-a-date") is None
    assert retry_after("NaN") is None


async def test_retry_after_exceeding_budget_is_not_shortened():
    with respx.mock() as router:
        route = router.get(BASE + "me").respond(429, headers={"Retry-After": "1000"})
        api = client(budget=1)
        try:
            with pytest.raises(RateLimited):
                await api.request(Operation.PROFILE)
            assert len(route.calls) == 1
        finally:
            await api.close()


@pytest.mark.parametrize(
    "operation,error,count",
    [(Operation.PROFILE, NetworkTimeout, 3), (Operation.CREATE, UncertainMutation, 1)],
)
async def test_timeouts_and_never_replay_mutations(operation, error, count):
    method, path, _ = ENDPOINTS[operation]
    with respx.mock() as router:
        route = router.request(method, BASE + path).mock(
            side_effect=httpx.ReadTimeout("private secret")
        )
        api = client()
        try:
            with pytest.raises(error):
                await api.request(operation)
            assert len(route.calls) == count
        finally:
            await api.close()


@pytest.mark.parametrize("code", [302, 408, 500, 502, 503, 504])
async def test_mutation_nonfinal_responses_are_uncertain_and_not_retried(code):
    with respx.mock() as router:
        route = router.post(BASE + "bookings").respond(code)
        api = client()
        try:
            with pytest.raises(UncertainMutation):
                await api.request(Operation.CREATE)
            assert len(route.calls) == 1
        finally:
            await api.close()


@pytest.mark.parametrize("value", [[], {}, {"status": "error", "data": {}}, None])
async def test_invalid_envelopes(value):
    with respx.mock() as router:
        router.get(BASE + "me").respond(200, json=value)
        api = client()
        try:
            with pytest.raises(MalformedResponse):
                await api.request(Operation.PROFILE)
        finally:
            await api.close()


@pytest.mark.parametrize(
    "url",
    [
        "http://api.cal.com/v2",
        "https://private@api.cal.com/v2",
        "https://api.cal.com/v2?token=private",
        "https://api.cal.com/other",
    ],
)
def test_unsafe_base_urls_rejected(url):
    with pytest.raises(ValueError):
        valid_base_url(url)


async def test_redirect_and_path_injection_never_reach_other_host():
    with respx.mock() as router:
        route = router.get(BASE + "me").respond(
            302, headers={"Location": "https://untrusted.example/me"}
        )
        api = client()
        try:
            with pytest.raises(ProviderRejected):
                await api.request(Operation.PROFILE)
            with pytest.raises(InvalidRequest):
                await api.request(Operation.BOOKING, uid="../me?secret=1")
            assert len(router.calls) == 1 and len(route.calls) == 1
        finally:
            await api.close()


async def test_live_adapter_all_contracts_and_serialization():
    with respx.mock() as router:
        router.get(BASE + "me").respond(
            200, json={"status": "success", "data": {"id": 1, "timeZone": "UTC", "extra": True}}
        )
        router.get(BASE + "event-types").respond(
            200,
            json={
                "status": "success",
                "data": [
                    {
                        "id": 1,
                        "title": "Meeting",
                        "lengthInMinutes": 30,
                        "lengthInMinutesOptions": [15, 30],
                        "ownerId": 1,
                        "seats": {"disabled": True},
                        "bookingFields": [{"field": "email", "required": True}],
                    }
                ],
            },
        )
        route = router.get(BASE + "bookings").respond(
            200,
            json={
                "status": "success",
                "data": [BOOKING],
                "pagination": {"hasMore": False, "nextCursor": None},
            },
        )
        router.get(BASE + "bookings/test-booking").respond(
            200, json={"status": "success", "data": BOOKING}
        )
        slots = router.get(BASE + "slots").respond(
            200,
            json={
                "status": "success",
                "data": {"2030-01-07": [{"start": BOOKING["start"], "end": BOOKING["end"]}]},
            },
        )
        create = router.post(BASE + "bookings").respond(
            201, json={"status": "success", "data": BOOKING}
        )
        cancel = router.post(BASE + "bookings/test-booking/cancel").respond(
            200, json={"status": "success", "data": BOOKING | {"status": "cancelled"}}
        )
        move = router.post(BASE + "bookings/test-booking/reschedule").respond(
            201,
            json={
                "status": "success",
                "data": BOOKING | {"uid": "replacement", "rescheduledFromUid": "test-booking"},
            },
        )
        api = client()
        provider = LiveCalProvider(api)
        try:
            assert (await provider.get_profile()).id == 1
            assert (await provider.list_event_types())[0].supports(15)
            assert (await provider.list_bookings(BookingFilter.UPCOMING, "opaque", 10)).complete
            assert route.calls[0].request.url.params["cursor"] == "opaque"
            assert (await provider.get_booking("test-booking")).uid == "test-booking"
            query = AvailabilityQuery(
                event_type_id=1,
                window=TimeRange(start=BOOKING["start"], end=BOOKING["end"]),
                duration=30,
                booking_uid_to_reschedule="test-booking",
            )
            assert len(await provider.get_available_slots(query)) == 1
            assert slots.calls[0].request.url.params["format"] == "range"
            assert slots.calls[0].request.url.params["bookingUidToReschedule"] == "test-booking"
            request = CreateBookingRequest(
                event_type_id=1,
                start=BOOKING["start"],
                duration=30,
                attendee=BookingAttendee(
                    name="Synthetic Owner", email="owner@example.com", timezone="UTC"
                ),
            )
            assert (await provider.create_booking(request)).status.value == "accepted"
            assert json.loads(create.calls[0].request.content)["attendee"]["timeZone"] == "UTC"
            assert (
                await provider.cancel_booking(CancelBookingRequest(uid="test-booking"))
            ).status.value == "cancelled"
            assert (
                await provider.reschedule_booking(
                    RescheduleBookingRequest(
                        uid="test-booking", start=BOOKING["start"], duration=30
                    )
                )
            ).uid == "replacement"
            assert len(cancel.calls) == len(move.calls) == 1
        finally:
            await api.close()


@pytest.mark.parametrize("explicit_length", [False, True])
async def test_length_is_sent_only_for_multiple_length_event_types(explicit_length):
    with respx.mock() as router:
        create = router.post(BASE + "bookings").respond(
            201, json={"status": "success", "data": BOOKING}
        )
        move = router.post(BASE + "bookings/test-booking/reschedule").respond(
            201, json={"status": "success", "data": BOOKING}
        )
        api = client()
        provider = LiveCalProvider(api)
        attendee = BookingAttendee(
            name="Synthetic Owner", email="owner@example.com", timezone="UTC"
        )
        try:
            await provider.create_booking(
                CreateBookingRequest(
                    event_type_id=1, start=BOOKING["start"], duration=30, attendee=attendee
                ),
                explicit_length=explicit_length,
            )
            await provider.reschedule_booking(
                RescheduleBookingRequest(uid="test-booking", start=BOOKING["start"], duration=30),
                explicit_length=explicit_length,
            )
        finally:
            await api.close()
    for route in (create, move):
        body = json.loads(route.calls[0].request.content)
        assert ("lengthInMinutes" in body) is explicit_length


async def test_default_booking_fields_keep_event_type_supported():
    default_fields = [
        {"field": "name", "slug": "name", "required": True},
        {"field": "email", "slug": "email", "required": True},
        {"field": "title", "slug": "title", "required": True, "hidden": True},
        {"field": "notes", "slug": "notes", "required": False},
    ]
    visible_title = [{"field": "title", "slug": "title", "required": True}]
    events = [
        {"id": 1, "title": "Default", "lengthInMinutes": 30, "bookingFields": default_fields},
        {"id": 2, "title": "Visible", "lengthInMinutes": 30, "bookingFields": visible_title},
    ]
    with respx.mock() as router:
        router.get(BASE + "event-types").respond(200, json={"status": "success", "data": events})
        api = client()
        try:
            default, visible = await LiveCalProvider(api).list_event_types()
        finally:
            await api.close()
    assert default.supported and default.required_fields == ()
    assert not visible.supported and visible.required_fields == ("title",)


@pytest.mark.parametrize(
    "data",
    [
        {"hasMore": True, "nextCursor": None},
        {"hasMore": False},
        {"hasMore": "false", "nextCursor": None},
    ],
)
async def test_malformed_cursor_metadata(data):
    with respx.mock() as router:
        router.get(BASE + "bookings").respond(
            200, json={"status": "success", "data": [], "pagination": data}
        )
        api = client()
        try:
            with pytest.raises(MalformedResponse):
                await LiveCalProvider(api).list_bookings(None, None, 10)
        finally:
            await api.close()


async def test_unknown_status_is_not_invented_and_malformed_write_is_uncertain():
    with respx.mock() as router:
        router.get(BASE + "bookings/test-booking").respond(
            200, json={"status": "success", "data": BOOKING | {"status": "new-unknown-state"}}
        )
        router.post(BASE + "bookings/test-booking/cancel").respond(
            200, json={"status": "success", "data": {"private": "bad"}}
        )
        api = client()
        try:
            with pytest.raises(MalformedResponse):
                await LiveCalProvider(api).get_booking("test-booking")
            with pytest.raises(UncertainMutation):
                await LiveCalProvider(api).cancel_booking(CancelBookingRequest(uid="test-booking"))
        finally:
            await api.close()


async def test_transient_read_recovers_without_retrying_business_failures():
    with respx.mock() as router:
        route = router.get(BASE + "me").mock(
            side_effect=[
                httpx.Response(503),
                httpx.Response(200, json={"status": "success", "data": {"id": 1}}),
            ]
        )
        api = client()
        try:
            assert (await api.request(Operation.PROFILE))["data"]["id"] == 1
            assert len(route.calls) == 2
        finally:
            await api.close()


@pytest.mark.parametrize(
    "operation,exception,calls",
    [(Operation.PROFILE, ProviderUnavailable, 3), (Operation.CREATE, UncertainMutation, 1)],
)
async def test_interrupted_network_never_replays_writes(operation, exception, calls):
    method, path, _ = ENDPOINTS[operation]
    with respx.mock() as router:
        route = router.request(method, BASE + path).mock(
            side_effect=httpx.ConnectError("private diagnostics")
        )
        api = client()
        try:
            with pytest.raises(exception):
                await api.request(operation)
            assert len(route.calls) == calls
        finally:
            await api.close()


async def test_non_json_response_and_correlation_header():
    from app.core.logging import correlation_id

    with respx.mock() as router:
        route = router.get(BASE + "me").respond(200, text="<html>private</html>")
        api = client()
        token = correlation_id.set("unit-request")
        try:
            with pytest.raises(MalformedResponse):
                await api.request(Operation.PROFILE)
            assert route.calls[0].request.headers["X-Request-ID"] == "unit-request"
        finally:
            correlation_id.reset(token)
            await api.close()
