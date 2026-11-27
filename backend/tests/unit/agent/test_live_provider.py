"""Real LangChain/OpenAI serialization with mocked HTTP, never paid inference."""

import json

import httpx
import pytest
import respx

from app.integrations.llm.live import OpenAILLMProvider
from app.integrations.llm.provider import LanguageError
from app.schemas.agent import AgentIntent, IntentExtractionResult


@respx.mock
async def test_native_typed_tool_request_and_usage():
    parsed = IntentExtractionResult(intent=AgentIntent.LIST)
    route = respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "id": "synthetic",
                "object": "chat.completion",
                "created": 1,
                "model": "gpt-5.4-mini",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "synthetic-call",
                                    "type": "function",
                                    "function": {
                                        "name": "IntentExtractionResult",
                                        "arguments": parsed.model_dump_json(),
                                    },
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
                "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
            },
        )
    )
    provider = OpenAILLMProvider("synthetic-key", "gpt-5.4-mini")
    try:
        result = await provider.interpret("List tomorrow", None)
        assert result.intent == AgentIntent.LIST
        body = json.loads(route.calls[0].request.content)
        assert body["reasoning_effort"] == "none" and "temperature" not in body
        assert len(body["tools"]) == 1 and body["tools"][0]["function"]["strict"]
        assert provider.last_metadata["usage"]["total_tokens"] == 30
    finally:
        await provider.close()
    assert provider.http.is_closed


@pytest.mark.parametrize(
    "status,code",
    [
        (401, "language_provider_unavailable"),
        (404, "language_provider_unavailable"),
        (429, "language_rate_limited"),
        (500, "language_provider_unavailable"),
    ],
)
@respx.mock
async def test_sanitized_provider_failures(status, code):
    route = respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=httpx.Response(
            status,
            json={
                "error": {"message": "PRIVATE secret content", "type": "error", "code": "synthetic"}
            },
        )
    )
    provider = OpenAILLMProvider("synthetic-key", "synthetic-model", timeout=0.1)
    try:
        with pytest.raises(LanguageError) as error:
            await provider.interpret("synthetic", None)
        assert error.value.code == code
        assert "PRIVATE" not in str(error.value) and route.call_count <= 2
    finally:
        await provider.close()


@respx.mock
async def test_timeout_is_bounded_and_no_fallback():
    respx.post("https://api.openai.com/v1/chat/completions").mock(
        side_effect=httpx.ReadTimeout("PRIVATE")
    )
    provider = OpenAILLMProvider("synthetic", "synthetic-model", timeout=0.1)
    try:
        with pytest.raises(LanguageError, match="language_timeout"):
            await provider.interpret("Book a meeting", None)
    finally:
        await provider.close()


@pytest.mark.parametrize(
    "message",
    [
        {"role": "assistant", "content": "not valid structured output"},
        {"role": "assistant", "content": None, "refusal": "synthetic refusal"},
    ],
)
@respx.mock
async def test_refusal_and_invalid_output(message):
    respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={
                "id": "synthetic",
                "created": 1,
                "model": "synthetic-model",
                "object": "chat.completion",
                "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            },
        )
    )
    provider = OpenAILLMProvider("synthetic", "synthetic-model")
    try:
        with pytest.raises(LanguageError, match="invalid_language_output"):
            await provider.interpret("List tomorrow", None)
    finally:
        await provider.close()


def test_model_configuration_is_not_silently_replaced():
    with pytest.raises(LanguageError):
        OpenAILLMProvider("synthetic", "")
