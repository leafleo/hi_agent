from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from hi_ai.config import ProviderSettings
from hi_ai.models import (
    DoneEvent,
    TextDeltaEvent,
    ToolCallStartEvent,
    user_message,
)
from hi_ai.providers.bedrock import BedrockProvider


def _make_provider(**kwargs) -> BedrockProvider:
    return BedrockProvider(ProviderSettings(api_key="test", region="us-east-1", **kwargs))


class TestBedrockConfig:
    def test_metadata(self) -> None:
        p = _make_provider()
        assert p.id == "bedrock"
        assert p.name == "AWS Bedrock"
        assert p._region == "us-east-1"

    def test_model_catalog(self) -> None:
        p = _make_provider()
        models = p.get_models()
        ids = {m.id for m in models}
        assert "anthropic.claude-3-5-sonnet-20240620-v1:0" in ids
        assert "anthropic.claude-3-haiku-20240307-v1:0" in ids


class TestBedrockStreaming:
    @pytest.mark.asyncio
    async def test_text_stream(self) -> None:
        p = _make_provider()

        mock_events = [
            {"messageStart": {"role": "assistant"}},
            {"contentBlockStart": {"contentBlockIndex": 0, "start": {"text": ""}}},
            {"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": "Hello"}}},
            {"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": " world"}}},
            {"contentBlockStop": {"contentBlockIndex": 0}},
            {
                "messageStop": {"stopReason": "end_turn"},
            },
            {
                "metadata": {
                    "usage": {"inputTokens": 5, "outputTokens": 7},
                }
            },
        ]

        mock_response = {"stream": mock_events}
        mock_client = MagicMock()
        mock_client.converse_stream.return_value = mock_response
        p._client = mock_client

        events = []
        async for event in p.stream(
            [user_message("hi")],
            model="anthropic.claude-3-5-sonnet-20240620-v1:0",
        ):
            events.append(event)

        text = "".join(e.delta for e in events if isinstance(e, TextDeltaEvent))
        assert text == "Hello world"
        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert done.message.usage.input_tokens == 5
        assert done.message.usage.output_tokens == 7

    @pytest.mark.asyncio
    async def test_tool_use(self) -> None:
        p = _make_provider()
        mock_events = [
            {
                "contentBlockStart": {
                    "contentBlockIndex": 0,
                    "start": {
                        "toolUse": {
                            "toolUseId": "tu_1",
                            "name": "search",
                        }
                    },
                }
            },
            {
                "contentBlockDelta": {
                    "contentBlockIndex": 0,
                    "delta": {
                        "toolUse": {
                            "input": '{"q":',
                        }
                    },
                }
            },
            {
                "contentBlockDelta": {
                    "contentBlockIndex": 0,
                    "delta": {
                        "toolUse": {
                            "input": '"hi"}',
                        }
                    },
                }
            },
            {"contentBlockStop": {"contentBlockIndex": 0}},
            {"messageStop": {"stopReason": "tool_use"}},
        ]
        mock_response = {"stream": mock_events}
        mock_client = MagicMock()
        mock_client.converse_stream.return_value = mock_response
        p._client = mock_client

        events = []
        async for event in p.stream(
            [user_message("search")],
            model="anthropic.claude-3-5-sonnet-20240620-v1:0",
        ):
            events.append(event)

        starts = [e for e in events if isinstance(e, ToolCallStartEvent)]
        assert len(starts) == 1
        done = events[-1]
        assert isinstance(done, DoneEvent)
        assert len(done.message.tool_calls) == 1
        assert done.message.tool_calls[0].name == "search"
        assert done.message.tool_calls[0].arguments == {"q": "hi"}


class TestBedrockMessageConversion:
    def test_assistant_with_tool_use(self) -> None:
        from hi_ai.models import AssistantMessage, TextContent, ToolCall
        from hi_ai.providers.bedrock import _message_to_bedrock

        msg = AssistantMessage(
            content=[TextContent(text="ok")],
            tool_calls=[ToolCall(id="tu1", name="fn", arguments={"a": 1})],
        )
        result = _message_to_bedrock(msg)
        assert result["role"] == "assistant"
        assert result["content"][0] == {"text": "ok"}
        assert result["content"][1]["toolUse"]["name"] == "fn"

    def test_tool_result_message(self) -> None:
        from hi_ai.models import ToolResultMessage
        from hi_ai.providers.bedrock import _message_to_bedrock

        msg = ToolResultMessage(
            tool_call_id="tu1",
            tool_name="fn",
            content="result",
            is_error=False,
        )
        result = _message_to_bedrock(msg)
        assert result["role"] == "user"
        assert result["content"][0]["toolResult"]["toolUseId"] == "tu1"
