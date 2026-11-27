"""No private data export, no automatic tracing and bounded best-effort delivery."""

import asyncio
import json

import httpx2
import pytest

from app.runtime.observability import LangSmithTransport, Observability, Observation, sanitize


def test_trace_metadata_drops_nested_bodies_identifiers_and_arbitrary_strings():
    private = {
        "prompt": "private",
        "email": "private@example.com",
        "uid": "private_booking",
        "name": "private title",
        "status": "private error",
        "intent": "injected",
        "duration_ms": float("nan"),
        "input_tokens": True,
        "output_tokens": 13,
        "response": {"api_key": "private"},
        "mode": "mock",
    }
    assert sanitize(private) == {"output_tokens": 13, "mode": "mock"}


def test_spans_require_actual_start_end_and_bound_retained_children():
    o = Observation("mock")
    o.event("tool_end", {"name": "get_booking", "uid": "private"})
    assert not o.spans
    for _ in range(20):
        o.event("tool_start", {"name": "get_booking"})
        o.event("tool_end", {"name": "get_booking", "raw": "private"})
    spans = o.finish("completed")
    assert len(spans) == 9 and all(s["metadata"]["duration_ms"] >= 0 for s in spans)
    assert "private" not in json.dumps(spans, default=str)


@pytest.mark.asyncio
async def test_disabled_tracing_never_constructs_network_transport():
    class Forbidden:
        async def send(self, spans):
            raise AssertionError("must not be called")

    assert not await Observability(False, Forbidden()).deliver(Observation("mock").finish("ready"))


@pytest.mark.asyncio
async def test_tracing_exception_and_timeout_do_not_escape_or_leave_a_queue():
    class Failing:
        async def send(self, spans):
            raise RuntimeError("private provider error")

    class Slow:
        async def send(self, spans):
            await asyncio.sleep(60)

    spans = Observation("mock").finish("ready")
    assert not await Observability(True, Failing()).deliver(spans)
    assert not await Observability(True, Slow()).deliver(spans)


@pytest.mark.asyncio
async def test_supported_langsmith_transport_sends_only_explicit_sanitized_spans(monkeypatch):
    captured = []
    original = httpx2.AsyncClient

    def handle(request):
        captured.append(request)
        return httpx2.Response(202, json={})

    monkeypatch.setattr(
        "langsmith.async_client.httpx.AsyncClient",
        lambda **kwargs: original(transport=httpx2.MockTransport(handle), **kwargs),
    )
    o = Observation("mock")
    assert await Observability(True, LangSmithTransport("synthetic")).deliver(o.finish("ready"))
    payload = json.loads(captured[0].content)
    assert payload["inputs"] == payload["outputs"] == {}
    assert payload["session_name"] == "calpilot-sanitized"
    assert payload["extra"]["metadata"]["mode"] == "mock"
    assert not {"prompt", "response", "email", "booking_uid"} & payload.keys()


def test_real_token_counts_are_allowed_but_mock_has_no_fabricated_usage():
    mock = Observation("mock").finish("ready")[0]["metadata"]
    assert "input_tokens" not in mock
    o = Observation("live")
    o.event(
        "model_usage",
        {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120, "raw": "secret"},
    )
    assert o.finish("completed")[0]["metadata"]["total_tokens"] == 120
