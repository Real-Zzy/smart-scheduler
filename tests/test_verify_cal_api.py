"""Offline tests for the standalone read-only verification utility."""

import asyncio
import json
from dataclasses import asdict

import httpx
import pytest
import respx

from scripts.verify_cal_api import API_VERSIONS, exit_code, main, verify

BASE = "https://api.cal.com/v2"


def run() -> list:
    return asyncio.run(verify("cal_test_secret"))


@pytest.fixture
def api():
    with respx.mock(assert_all_called=False) as router:
        router.get(f"{BASE}/me").respond(200, json={"status": "success", "data": {"id": 7}})
        router.get(f"{BASE}/event-types").respond(
            200, json={"status": "success", "data": [{"id": 42}]}
        )
        router.get(f"{BASE}/bookings").respond(
            200, json={"status": "success", "data": [{"uid": "account-booking"}]}
        )
        router.get(f"{BASE}/slots").respond(200, json={"status": "success", "data": {}})
        router.get(f"{BASE}/bookings/account-booking").respond(
            200, json={"status": "success", "data": {"uid": "account-booking"}}
        )
        yield router


def test_missing_key_never_sends_requests():
    with respx.mock() as router:
        results = asyncio.run(verify(""))
        assert len(results) == 5
        assert all(r.status == "BLOCKED" for r in results)
        assert exit_code(results) == 2
        assert not router.calls


def test_authenticated_success_and_endpoint_versions(api):
    results = run()
    assert all(r.status == "VERIFIED" for r in results)
    assert exit_code(results) == 0
    for call, check in zip(api.calls, API_VERSIONS, strict=True):
        assert call.request.headers["Authorization"] == "Bearer cal_test_secret"
        assert call.request.headers.get("cal-api-version") == API_VERSIONS[check]
        assert call.request.method == "GET"
    assert api.calls[3].request.url.params["eventTypeId"] == "42"


@pytest.mark.parametrize("code", [401, 403, 429, 500, 302])
def test_http_failures_are_sanitized(api, code):
    api.get(f"{BASE}/me").respond(code, text="cal_private_token private@example.com")
    results = run()
    assert results[0].status == "FAILED"
    assert results[0].http_status == code
    assert exit_code(results) == 1
    assert "private" not in json.dumps([asdict(r) for r in results])
    assert sum(c.request.url.path == "/v2/me" for c in api.calls) == 1


def test_timeout_has_no_retry_or_exception_leak(api):
    api.get(f"{BASE}/me").mock(side_effect=httpx.ReadTimeout("cal_private_token"))
    results = run()
    assert results[0].status == "FAILED"
    assert "cal_private_token" not in results[0].observation
    assert sum(c.request.url.path == "/v2/me" for c in api.calls) == 1


def test_network_error(api):
    api.get(f"{BASE}/me").mock(side_effect=httpx.ConnectError("private connection details"))
    assert run()[0].observation == "Network request failed; details suppressed."


@pytest.mark.parametrize(
    "payload",
    [None, [], {}, {"status": "error", "data": {}}, {"status": "success", "data": "private"}],
)
def test_malformed_schema(api, payload):
    api.get(f"{BASE}/me").respond(200, json=payload)
    assert run()[0].status == "FAILED"


def test_non_json_response(api):
    api.get(f"{BASE}/me").respond(200, text="<html>private</html>")
    assert run()[0].status == "FAILED"


def test_empty_booking_list_is_valid_and_detail_is_skipped(api):
    api.get(f"{BASE}/bookings").respond(200, json={"status": "success", "data": []})
    results = run()
    assert results[2].status == "VERIFIED"
    assert results[4].status == "NOT_TESTED"
    assert exit_code(results) == 0
    assert len(api.calls) == 4


def test_empty_slots_are_valid(api):
    assert run()[3].status == "VERIFIED"


def test_no_event_type_blocks_slots_without_fabricated_id(api):
    api.get(f"{BASE}/event-types").respond(200, json={"status": "success", "data": []})
    results = run()
    assert results[3].status == "BLOCKED"
    assert exit_code(results) == 2
    assert not any(c.request.url.path == "/v2/slots" for c in api.calls)


def test_mutation_flag_is_rejected():
    with pytest.raises(SystemExit) as error:
        main(["--mutate"])
    assert error.value.code == 2


def test_sensitive_success_data_never_appears_in_output(api):
    api.get(f"{BASE}/me").respond(
        200,
        json={
            "status": "success",
            "data": {"id": 7, "email": "private@example.com", "token": "cal_private_token"},
        },
    )
    output = json.dumps([asdict(r) for r in run()])
    for private in [
        "private@example.com",
        "cal_private_token",
        "account-booking",
        "cal_test_secret",
    ]:
        assert private not in output


def test_dotenv_loading_and_environment_precedence(tmp_path, monkeypatch, api, capsys):
    env_file = tmp_path / ".env"
    env_file.write_text("CAL_API_KEY=cal_from_file\n")
    monkeypatch.setenv("CAL_API_KEY", "cal_from_environment")
    monkeypatch.delenv("CAL_API_BASE_URL", raising=False)
    monkeypatch.delenv("HTTP_TIMEOUT_SECONDS", raising=False)
    assert main(["--env-file", str(env_file)]) == 0
    assert api.calls[0].request.headers["Authorization"] == "Bearer cal_from_environment"
    assert "cal_from" not in capsys.readouterr().out
    monkeypatch.delenv("CAL_API_KEY")
    assert main(["--env-file", str(env_file)]) == 0
    assert api.calls[-5].request.headers["Authorization"] == "Bearer cal_from_file"


@pytest.mark.parametrize(
    "url",
    ["http://api.cal.com/v2", "https://secret@api.cal.com/v2", "https://api.cal.com/v2?key=secret"],
)
def test_unsafe_urls_rejected_before_request(url):
    with pytest.raises(ValueError):
        asyncio.run(verify("cal_test_secret", base_url=url))


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf")])
def test_invalid_timeouts(timeout):
    with pytest.raises(ValueError):
        asyncio.run(verify("cal_test_secret", timeout=timeout))
