from __future__ import annotations

import json
from unittest.mock import patch

import pytest
from hi_ai.api.openai_completions import OpenAICompletionsApi
from hi_ai.api.openai_responses import OpenAIResponsesApi
from hi_ai.config import ProviderSettings
from hi_ai.exceptions import AuthenticationError, RateLimitError
from hi_ai.models import (
    DoneEvent,
    RequestOptions,
    TextDeltaEvent,
    user_message,
)
from hi_ai.providers.openai import OpenAIProvider


def _make_provider(**kwargs) -> OpenAIProvider:
    settings = ProviderSettings(
        api_key="sk-test",
        base_url="https://api.openai.com/v1",
        **kwargs,
    )
    return OpenAIProvider(settings)


class _MockStream:
    def __init__(self, lines: list[str], status: int = 200) -> None:
        self._lines = lines
        self.status_code = status

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def aread(self) -> bytes:
        return json.dumps({"error": {"message": "test error"}}).encode()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class _MockAsyncClient:
    """模拟 httpx.AsyncClient，返回预设的 stream 响应。"""

    def __init__(self, lines: list[str], status: int = 200) -> None:
        self._lines = lines
        self._status = status

    def stream(self, method: str, url: str, **kwargs):
        return _MockStream(self._lines, self._status)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def aclose(self):
        pass


class TestOpenAIProviderConfig:
    def test_provider_metadata(self) -> None:
        p = _make_provider()
        assert p.id == "openai"
        assert p.name == "OpenAI"
        assert p.api_type.value == "openai_responses"

    def test_model_catalog_loaded(self) -> None:
        p = _make_provider()
        models = p.get_models()
        ids = {m.id for m in models}
        assert "gpt-4o" in ids
        assert "gpt-4o-mini" in ids
        assert "gpt-3.5-turbo" in ids

    def test_get_model(self) -> None:
        p = _make_provider()
        m = p.get_model("gpt-4o")
        assert m is not None
        assert m.context_window == 128000
        assert m.supports_tools is True

    def test_use_responses_api_default(self) -> None:
        p = _make_provider()
        assert p._use_responses_api("gpt-4o") is True

    def test_use_completions_for_legacy(self) -> None:
        p = _make_provider()
        assert p._use_responses_api("gpt-3.5-turbo") is False

    def test_explicit_api_override(self) -> None:
        p = _make_provider()
        assert p._use_responses_api("gpt-4o", explicit_api="completions") is False
        assert p._use_responses_api("gpt-3.5-turbo", explicit_api="responses") is True


class TestOpenAICompletionsStreaming:
    @pytest.mark.asyncio
    async def test_stream_text_completions(self) -> None:
        sse_lines = [
            'data: {"choices":[{"delta":{"content":"Hello"},"finish_reason":null}]}',
            'data: {"choices":[{"delta":{"content":" world"},"finish_reason":"stop"}]}',
            'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":5}}',
            "data: [DONE]",
        ]
        mock_client = _MockAsyncClient(sse_lines)

        with patch("httpx.AsyncClient", return_value=mock_client):
            p = _make_provider()
            events = []
            async for event in p.stream(
                [user_message("hi")],
                model="gpt-3.5-turbo",
                options=RequestOptions(),
            ):
                events.append(event)

        types = [type(e).__name__ for e in events]
        assert "TextDeltaEvent" in types
        assert isinstance(events[-1], DoneEvent)
        text = "".join(e.delta for e in events if isinstance(e, TextDeltaEvent))
        assert text == "Hello world"
        assert events[-1].message.usage.input_tokens == 10

    @pytest.mark.asyncio
    async def test_stream_tool_calls_completions(self) -> None:
        sse_lines = [
            'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"get_weather","arguments":""}}]},"finish_reason":null}]}',
            'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"{\\"city\\":"}}]},"finish_reason":null}]}',
            'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"\\"SF\\"}"}}]},"finish_reason":"tool_calls"}]}',
            "data: [DONE]",
        ]
        mock_client = _MockAsyncClient(sse_lines)

        with patch("httpx.AsyncClient", return_value=mock_client):
            p = _make_provider()
            events = []
            async for event in p.stream(
                [user_message("weather in sf")],
                model="gpt-3.5-turbo",
            ):
                events.append(event)

        from hi_ai.models import ToolCallStartEvent

        tool_starts = [e for e in events if isinstance(e, ToolCallStartEvent)]
        assert len(tool_starts) == 1
        assert tool_starts[0].tool_name == "get_weather"
        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert done.message.stop_reason == "tool_use"
        assert len(done.message.tool_calls) == 1
        assert done.message.tool_calls[0].arguments == {"city": "SF"}


class TestOpenAIResponsesStreaming:
    @pytest.mark.asyncio
    async def test_stream_text_responses(self) -> None:
        sse_lines = [
            'event: response.output_text.delta\ndata: {"type":"response.output_text.delta","delta":"Hello"}',
            'event: response.output_text.delta\ndata: {"type":"response.output_text.delta","delta":"!"}',
            'event: response.completed\ndata: {"type":"response.completed","response":{"status":"completed","usage":{"input_tokens":3,"output_tokens":2}}}',
        ]
        mock_client = _MockAsyncClient(sse_lines)

        with patch("httpx.AsyncClient", return_value=mock_client):
            p = _make_provider()
            events = []
            async for event in p.stream([user_message("hi")], model="gpt-4o"):
                events.append(event)

        text = "".join(e.delta for e in events if isinstance(e, TextDeltaEvent))
        assert text == "Hello!"
        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert done.message.usage.input_tokens == 3


class TestOpenAIErrors:
    @pytest.mark.asyncio
    async def test_401_raises_authentication_error(self) -> None:
        mock_client = _MockAsyncClient([], status=401)

        with patch("httpx.AsyncClient", return_value=mock_client):
            p = _make_provider()
            with pytest.raises(AuthenticationError):
                async for _ in p.stream([user_message("hi")], model="gpt-4o"):
                    pass

    @pytest.mark.asyncio
    async def test_429_raises_rate_limit(self) -> None:
        mock_client = _MockAsyncClient([], status=429)

        with patch("httpx.AsyncClient", return_value=mock_client):
            p = _make_provider()
            with pytest.raises(RateLimitError):
                async for _ in p.stream([user_message("hi")], model="gpt-4o"):
                    pass


class TestAPIImplementationDirect:
    """直接测试 API 实现模块。"""

    @pytest.mark.asyncio
    async def test_completions_api_directly(self) -> None:
        sse_lines = [
            'data: {"choices":[{"delta":{"content":"direct"},"finish_reason":"stop"}]}',
            "data: [DONE]",
        ]
        mock_client = _MockAsyncClient(sse_lines)

        api = OpenAICompletionsApi()
        with patch("httpx.AsyncClient", return_value=mock_client):
            events = []
            async for event in api.stream(
                [user_message("hi")],
                model="gpt-3.5-turbo",
                base_url="https://api.openai.com/v1",
                api_key="sk-test",
            ):
                events.append(event)

        text = "".join(e.delta for e in events if isinstance(e, TextDeltaEvent))
        assert text == "direct"

    @pytest.mark.asyncio
    async def test_responses_api_directly(self) -> None:
        sse_lines = [
            'event: response.output_text.delta\ndata: {"type":"response.output_text.delta","delta":"resp"}',
            'event: response.completed\ndata: {"type":"response.completed","response":{"status":"completed","usage":{"input_tokens":1,"output_tokens":1}}}',
        ]
        mock_client = _MockAsyncClient(sse_lines)

        api = OpenAIResponsesApi()
        with patch("httpx.AsyncClient", return_value=mock_client):
            events = []
            async for event in api.stream(
                [user_message("hi")],
                model="gpt-4o",
                base_url="https://api.openai.com/v1",
                api_key="sk-test",
            ):
                events.append(event)

        text = "".join(e.delta for e in events if isinstance(e, TextDeltaEvent))
        assert text == "resp"
