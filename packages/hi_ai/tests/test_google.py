from __future__ import annotations

from typing import ClassVar

import pytest
from hi_ai.config import ProviderSettings
from hi_ai.models import (
    DoneEvent,
    TextDeltaEvent,
    user_message,
)
from hi_ai.providers.google import GoogleProvider


def _make_provider(**kwargs) -> GoogleProvider:
    return GoogleProvider(ProviderSettings(api_key="test-key", **kwargs))


class _MockPart:
    def __init__(self, text: str | None = None, function_call=None) -> None:
        self.text = text
        self.function_call = function_call


class _MockContent:
    def __init__(self, parts) -> None:
        self.parts = parts


class _MockCandidate:
    def __init__(self, content, finish_reason=None) -> None:
        self.content = content
        self.finish_reason = finish_reason


class _MockUsage:
    def __init__(self, prompt=0, candidates=0) -> None:
        self.prompt_token_count = prompt
        self.candidates_token_count = candidates


class _MockChunk:
    def __init__(self, candidates, usage=None) -> None:
        self.candidates = candidates
        self.usage_metadata = usage


class _MockStream:
    def __init__(self, chunks) -> None:
        self._chunks = chunks

    def __aiter__(self):
        self._iter = iter(self._chunks)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration


class _MockAioModels:
    def __init__(self, chunks) -> None:
        self._chunks = chunks

    async def generate_content_stream(self, **kwargs):
        return _MockStream(self._chunks)


class _MockAio:
    def __init__(self, chunks) -> None:
        self.models = _MockAioModels(chunks)


class _MockClient:
    def __init__(self, chunks) -> None:
        self.aio = _MockAio(chunks)


class TestGoogleConfig:
    def test_metadata(self) -> None:
        p = _make_provider()
        assert p.id == "google"
        assert p.name == "Google"

    def test_model_catalog(self) -> None:
        p = _make_provider()
        models = p.get_models()
        ids = {m.id for m in models}
        assert "gemini-1.5-pro" in ids
        assert "gemini-1.5-flash" in ids

    def test_get_model(self) -> None:
        p = _make_provider()
        m = p.get_model("gemini-1.5-pro")
        assert m is not None
        assert m.context_window == 2_097_152


class TestGoogleStreaming:
    @pytest.mark.asyncio
    async def test_text_stream(self) -> None:
        chunks = [
            _MockChunk(
                candidates=[
                    _MockCandidate(
                        content=_MockContent([_MockPart(text="Hello ")]),
                        finish_reason="STOP",
                    )
                ],
                usage=_MockUsage(prompt=3, candidates=2),
            ),
            _MockChunk(
                candidates=[
                    _MockCandidate(
                        content=_MockContent([_MockPart(text="world")]),
                        finish_reason="STOP",
                    )
                ],
            ),
        ]
        p = _make_provider()
        p._client = _MockClient(chunks)

        events = []
        async for event in p.stream(
            [user_message("hi")],
            model="gemini-1.5-flash",
        ):
            events.append(event)

        text = "".join(e.delta for e in events if isinstance(e, TextDeltaEvent))
        assert text == "Hello world"
        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert done.message.usage.input_tokens == 3

    @pytest.mark.asyncio
    async def test_function_call(self) -> None:
        class _FC:
            name: ClassVar[str] = "get_weather"
            args: ClassVar[dict] = {"city": "SF"}

        chunks = [
            _MockChunk(
                candidates=[
                    _MockCandidate(
                        content=_MockContent([_MockPart(function_call=_FC())]),
                        finish_reason="STOP",
                    )
                ],
            ),
        ]
        p = _make_provider()
        p._client = _MockClient(chunks)

        events = []
        async for event in p.stream(
            [user_message("weather")],
            model="gemini-1.5-pro",
        ):
            events.append(event)

        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert len(done.message.tool_calls) == 1
        assert done.message.tool_calls[0].name == "get_weather"
