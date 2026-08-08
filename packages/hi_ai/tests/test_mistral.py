from __future__ import annotations

import pytest
from hi_ai.config import ProviderSettings
from hi_ai.models import (
    DoneEvent,
    TextDeltaEvent,
    ToolCallStartEvent,
    user_message,
)
from hi_ai.providers.mistral import MistralProvider


def _make_provider(**kwargs) -> MistralProvider:
    return MistralProvider(ProviderSettings(api_key="test-key", **kwargs))


class _MockFunction:
    def __init__(self, name=None, arguments=None):
        self.name = name
        self.arguments = arguments


class _MockToolCall:
    def __init__(self, index=0, id=None, function=None):
        self.index = index
        self.id = id
        self.type = "function"
        self.function = function or _MockFunction()


class _MockDelta:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls


class _MockChoice:
    def __init__(self, delta, finish_reason=None):
        self.delta = delta
        self.finish_reason = finish_reason


class _MockUsage:
    def __init__(self, prompt=0, completion=0):
        self.prompt_tokens = prompt
        self.completion_tokens = completion


class _MockData:
    def __init__(self, choices, usage=None):
        self.choices = choices
        self.usage = usage


class _MockChunk:
    def __init__(self, data):
        self.data = data


class _MockStream:
    def __init__(self, chunks):
        self._chunks = chunks

    def __aiter__(self):
        self._iter = iter(self._chunks)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration


class _MockChat:
    def __init__(self, chunks):
        self._chunks = chunks

    async def stream_async(self, **kwargs):
        return _MockStream(self._chunks)


class _MockClient:
    def __init__(self, chunks):
        self.chat = _MockChat(chunks)


class TestMistralConfig:
    def test_metadata(self) -> None:
        p = _make_provider()
        assert p.id == "mistral"
        assert p.name == "Mistral"

    def test_model_catalog(self) -> None:
        p = _make_provider()
        models = p.get_models()
        ids = {m.id for m in models}
        assert "mistral-large-latest" in ids
        assert "open-mixtral-8x7b" in ids


class TestMistralStreaming:
    @pytest.mark.asyncio
    async def test_text_stream(self) -> None:
        chunks = [
            _MockChunk(
                _MockData(
                    choices=[
                        _MockChoice(
                            delta=_MockDelta(content="Hello"),
                            finish_reason=None,
                        )
                    ],
                )
            ),
            _MockChunk(
                _MockData(
                    choices=[
                        _MockChoice(
                            delta=_MockDelta(content=" world"),
                            finish_reason="stop",
                        )
                    ],
                    usage=_MockUsage(prompt=5, completion=7),
                )
            ),
        ]
        p = _make_provider()
        p._client = _MockClient(chunks)

        events = []
        async for event in p.stream(
            [user_message("hi")],
            model="mistral-large-latest",
        ):
            events.append(event)

        text = "".join(e.delta for e in events if isinstance(e, TextDeltaEvent))
        assert text == "Hello world"
        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert done.message.usage.input_tokens == 5

    @pytest.mark.asyncio
    async def test_tool_calls(self) -> None:
        chunks = [
            _MockChunk(
                _MockData(
                    choices=[
                        _MockChoice(
                            delta=_MockDelta(
                                tool_calls=[
                                    _MockToolCall(
                                        index=0,
                                        id="call_1",
                                        function=_MockFunction(name="search", arguments=""),
                                    )
                                ]
                            ),
                            finish_reason=None,
                        )
                    ]
                )
            ),
            _MockChunk(
                _MockData(
                    choices=[
                        _MockChoice(
                            delta=_MockDelta(
                                tool_calls=[
                                    _MockToolCall(
                                        index=0,
                                        function=_MockFunction(arguments='{"q": "hi"}'),
                                    )
                                ]
                            ),
                            finish_reason="tool_calls",
                        )
                    ]
                )
            ),
        ]
        p = _make_provider()
        p._client = _MockClient(chunks)

        events = []
        async for event in p.stream(
            [user_message("search")],
            model="mistral-large-latest",
        ):
            events.append(event)

        starts = [e for e in events if isinstance(e, ToolCallStartEvent)]
        assert len(starts) == 1
        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert len(done.message.tool_calls) == 1
        assert done.message.tool_calls[0].name == "search"
        assert done.message.tool_calls[0].arguments == {"q": "hi"}
