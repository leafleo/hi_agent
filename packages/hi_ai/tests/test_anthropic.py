from __future__ import annotations

import json
from unittest.mock import patch

import pytest
from hi_ai.api.anthropic_messages import AnthropicMessagesApi
from hi_ai.config import ProviderSettings
from hi_ai.exceptions import AuthenticationError, RateLimitError
from hi_ai.models import (
    DoneEvent,
    TextDeltaEvent,
    user_message,
)
from hi_ai.providers.anthropic import AnthropicProvider


def _make_provider(**kwargs) -> AnthropicProvider:
    return AnthropicProvider(ProviderSettings(api_key="test-key", **kwargs))


class _MockStream:
    def __init__(self, lines: list[str], status: int = 200) -> None:
        self._lines = lines
        self.status_code = status

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def aread(self) -> bytes:
        return json.dumps({"error": {"message": "err"}}).encode()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class _MockAsyncClient:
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


class TestAnthropicConfig:
    def test_metadata(self) -> None:
        p = _make_provider()
        assert p.id == "anthropic"
        assert p.name == "Anthropic"
        assert p.api_type.value == "anthropic"

    def test_model_catalog(self) -> None:
        p = _make_provider()
        models = p.get_models()
        ids = {m.id for m in models}
        assert "claude-3-5-sonnet-20241022" in ids
        assert "claude-3-opus-20240229" in ids


class TestAnthropicStreaming:
    @pytest.mark.asyncio
    async def test_text_stream(self) -> None:
        sse_lines = [
            'event: message_start\ndata: {"type":"message_start","message":{"usage":{"input_tokens":5,"output_tokens":0}}}',
            'event: content_block_start\ndata: {"type":"content_block_start","index":0,"content_block":{"type":"text"}}',
            'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hi"}}',
            'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":" there"}}',
            'event: content_block_stop\ndata: {"type":"content_block_stop","index":0}',
            'event: message_delta\ndata: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":7}}',
        ]
        mock_client = _MockAsyncClient(sse_lines)

        with patch("httpx.AsyncClient", return_value=mock_client):
            p = _make_provider()
            events = []
            async for event in p.stream(
                [user_message("hi")],
                model="claude-3-5-sonnet-20241022",
            ):
                events.append(event)

        text = "".join(e.delta for e in events if isinstance(e, TextDeltaEvent))
        assert text == "Hi there"
        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert done.message.usage.input_tokens == 5
        assert done.message.usage.output_tokens == 7

    @pytest.mark.asyncio
    async def test_tool_use(self) -> None:
        sse_lines = [
            'event: content_block_start\ndata: {"type":"content_block_start","index":0,"content_block":{"type":"tool_use","id":"tu_1","name":"search"}}',
            'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,"delta":{"type":"input_json_delta","partial_json":"{\\"q\\":"}}',
            'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,"delta":{"type":"input_json_delta","partial_json":"\\"hi\\"}"}}',
            'event: content_block_stop\ndata: {"type":"content_block_stop","index":0}',
            'event: message_delta\ndata: {"type":"message_delta","delta":{"stop_reason":"tool_use"},"usage":{"output_tokens":5}}',
        ]
        mock_client = _MockAsyncClient(sse_lines)

        with patch("httpx.AsyncClient", return_value=mock_client):
            p = _make_provider()
            events = []
            async for event in p.stream([user_message("search")], model="claude-3-5-sonnet-20241022"):
                events.append(event)

        from hi_ai.models import ToolCallStartEvent

        starts = [e for e in events if isinstance(e, ToolCallStartEvent)]
        assert len(starts) == 1
        assert starts[0].tool_name == "search"
        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert done.message.tool_calls[0].arguments == {"q": "hi"}


class TestAnthropicErrors:
    @pytest.mark.asyncio
    async def test_401(self) -> None:
        mock_client = _MockAsyncClient([], status=401)
        with patch("httpx.AsyncClient", return_value=mock_client):
            p = _make_provider()
            with pytest.raises(AuthenticationError):
                async for _ in p.stream([user_message("x")], model="claude-3-5-sonnet-20241022"):
                    pass

    @pytest.mark.asyncio
    async def test_429(self) -> None:
        mock_client = _MockAsyncClient([], status=429)
        with patch("httpx.AsyncClient", return_value=mock_client):
            p = _make_provider()
            with pytest.raises(RateLimitError):
                async for _ in p.stream([user_message("x")], model="claude-3-5-sonnet-20241022"):
                    pass


class TestAPIImplementationDirect:
    @pytest.mark.asyncio
    async def test_anthropic_api_directly(self) -> None:
        sse_lines = [
            'event: content_block_start\ndata: {"type":"content_block_start","index":0,"content_block":{"type":"text"}}',
            'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"direct"}}',
            'event: content_block_stop\ndata: {"type":"content_block_stop","index":0}',
            'event: message_delta\ndata: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":1}}',
        ]
        mock_client = _MockAsyncClient(sse_lines)

        api = AnthropicMessagesApi()
        with patch("httpx.AsyncClient", return_value=mock_client):
            events = []
            async for event in api.stream(
                [user_message("hi")],
                model="claude-3-5-sonnet-20241022",
                base_url="https://api.anthropic.com",
                api_key="test-key",
            ):
                events.append(event)

        text = "".join(e.delta for e in events if isinstance(e, TextDeltaEvent))
        assert text == "direct"
