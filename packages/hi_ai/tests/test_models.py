from __future__ import annotations

import json

import pytest
from hi_ai.models import (
    ApiType,
    AssistantMessage,
    AuthConfig,
    AuthType,
    Context,
    DoneEvent,
    ErrorEvent,
    ImageContent,
    ImageSource,
    ModelConfig,
    ModelCost,
    ModelCostTier,
    ProviderConfig,
    ProviderType,
    Role,
    StopReason,
    TextContent,
    TextDeltaEvent,
    ThinkingContent,
    ThinkingLevel,
    Tool,
    ToolCall,
    ToolCallEndEvent,
    ToolCallStartEvent,
    ToolResultMessage,
    Usage,
    UserMessage,
    assistant_message,
    content_from_text,
    tool_result_message,
    user_message,
)
from pydantic import BaseModel as PydanticBaseModel
from pydantic import Field


class TestUsage:
    def test_total_tokens_sums_components(self) -> None:
        usage = Usage(
            input_tokens=100,
            output_tokens=50,
            cache_read_tokens=10,
            cache_write_tokens=5,
            reasoning_tokens=20,
        )
        assert usage.total_tokens == 185

    def test_usage_addition(self) -> None:
        a = Usage(input_tokens=10, output_tokens=20)
        b = Usage(input_tokens=5, output_tokens=3, reasoning_tokens=2)
        c = a + b
        assert c.input_tokens == 15
        assert c.output_tokens == 23
        assert c.reasoning_tokens == 2

    def test_usage_defaults_to_zero(self) -> None:
        usage = Usage()
        assert usage.total_tokens == 0


class TestCost:
    def test_tiered_pricing_single_tier(self) -> None:
        cost = ModelCost(
            tiers=[
                ModelCostTier(
                    up_to_tokens=None,
                    input_cost_per_million=3.0,
                    output_cost_per_million=15.0,
                )
            ]
        )
        usage = Usage(input_tokens=1_000_000, output_tokens=500_000)
        breakdown = cost.calculate(usage)
        assert breakdown.input_cost == pytest.approx(3.0)
        assert breakdown.output_cost == pytest.approx(7.5)
        assert breakdown.total_cost == pytest.approx(10.5)

    def test_tiered_pricing_applies_higher_tier(self) -> None:
        cost = ModelCost(
            tiers=[
                ModelCostTier(
                    up_to_tokens=100_000,
                    input_cost_per_million=1.0,
                    output_cost_per_million=5.0,
                ),
                ModelCostTier(
                    up_to_tokens=None,
                    input_cost_per_million=2.0,
                    output_cost_per_million=10.0,
                ),
            ]
        )
        usage = Usage(input_tokens=200_000, output_tokens=100_000)
        breakdown = cost.calculate(usage)
        assert breakdown.input_cost == pytest.approx(0.4)
        assert breakdown.output_cost == pytest.approx(1.0)

    def test_cache_costs(self) -> None:
        cost = ModelCost(
            tiers=[
                ModelCostTier(
                    up_to_tokens=None,
                    input_cost_per_million=3.0,
                    output_cost_per_million=15.0,
                    cache_read_cost_per_million=0.30,
                    cache_write_cost_per_million=3.75,
                )
            ]
        )
        usage = Usage(
            input_tokens=100_000,
            output_tokens=50_000,
            cache_read_tokens=1_000_000,
            cache_write_tokens=100_000,
        )
        breakdown = cost.calculate(usage)
        assert breakdown.cache_read_cost == pytest.approx(0.30)
        assert breakdown.cache_write_cost == pytest.approx(0.375)


class TestContent:
    def test_text_content_serialization(self) -> None:
        c = TextContent(text="hello")
        d = c.model_dump()
        assert d == {"type": "text", "text": "hello"}

    def test_thinking_content(self) -> None:
        c = ThinkingContent(thinking="reasoning", signature="sig")
        assert c.type == "thinking"
        assert c.signature == "sig"

    def test_image_content(self) -> None:
        c = ImageContent(
            source=ImageSource(url="https://example.com/a.png", media_type="image/png")
        )
        d = c.model_dump()
        assert d["type"] == "image"
        assert d["source"]["url"] == "https://example.com/a.png"


class TestMessages:
    def test_user_message_with_string(self) -> None:
        m = UserMessage(content="hi")
        d = m.model_dump()
        assert d["role"] == "user"
        assert d["content"] == "hi"

    def test_user_message_with_content_list(self) -> None:
        m = UserMessage(content=[TextContent(text="hello")])
        d = m.model_dump()
        assert d["role"] == "user"
        assert d["content"][0]["type"] == "text"

    def test_assistant_message_with_tool_calls(self) -> None:
        tc = ToolCall(id="call_1", name="get_weather", arguments={"city": "SF"})
        m = AssistantMessage(
            content=[TextContent(text="Looking up weather")],
            tool_calls=[tc],
            stop_reason=StopReason.TOOL_USE,
        )
        d = m.model_dump()
        assert d["role"] == "assistant"
        assert len(d["tool_calls"]) == 1
        assert d["tool_calls"][0]["name"] == "get_weather"
        assert d["tool_calls"][0]["arguments"]["city"] == "SF"

    def test_tool_result_message(self) -> None:
        m = ToolResultMessage(
            tool_call_id="call_1",
            tool_name="get_weather",
            content="72°F",
            is_error=False,
        )
        d = m.model_dump()
        assert d["role"] == "tool"
        assert d["tool_call_id"] == "call_1"
        assert d["is_error"] is False

    def test_assistant_get_text(self) -> None:
        m = AssistantMessage(content=[TextContent(text="Hello "), TextContent(text="world")])
        assert m.get_text() == "Hello world"

    def test_message_round_trip_json(self) -> None:
        msgs = [
            UserMessage(content="question"),
            AssistantMessage(
                content=[TextContent(text="answer")],
                usage=Usage(input_tokens=10, output_tokens=5),
            ),
            ToolResultMessage(
                tool_call_id="c1", tool_name="fn", content="result"
            ),
        ]
        for m in msgs:
            raw = m.model_dump_json()
            loaded = json.loads(raw)
            assert loaded["role"] == m.role


class TestEvents:
    def test_text_delta_event(self) -> None:
        e = TextDeltaEvent(delta="hello")
        d = e.model_dump()
        assert d["type"] == "text_delta"
        assert d["delta"] == "hello"

    def test_tool_call_events(self) -> None:
        start = ToolCallStartEvent(
            content_index=0, tool_call_id="tc1", tool_name="fn"
        )
        assert start.type == "tool_call_start"

        tc = ToolCall(id="tc1", name="fn", arguments={"x": 1})
        end = ToolCallEndEvent(content_index=0, tool_call=tc)
        assert end.type == "tool_call_end"
        assert end.tool_call.arguments["x"] == 1

    def test_done_event(self) -> None:
        msg = AssistantMessage(content=[TextContent(text="done")])
        e = DoneEvent(message=msg, stop_reason=StopReason.END_TURN)
        assert e.type == "done"

    def test_error_event(self) -> None:
        e = ErrorEvent(error_message="boom", error_type="APIError", retryable=True)
        assert e.type == "error"
        assert e.retryable is True


class TestConfig:
    def test_model_config(self) -> None:
        mc = ModelConfig(
            id="gpt-4o",
            name="GPT-4o",
            provider="openai",
            api=ApiType.OPENAI_RESPONSES,
            context_window=128000,
        )
        assert mc.id == "gpt-4o"
        assert mc.supports_tools is True

    def test_provider_config(self) -> None:
        pc = ProviderConfig(
            id="openai",
            name="OpenAI",
            auth=AuthConfig(type=AuthType.API_KEY, api_key="sk-test"),
            models=[
                ModelConfig(
                    id="gpt-4o",
                    name="GPT-4o",
                    provider="openai",
                    api=ApiType.OPENAI_RESPONSES,
                )
            ],
        )
        assert pc.auth.api_key == "sk-test"
        assert len(pc.models) == 1


class TestTool:
    def test_tool_with_dict_params(self) -> None:
        t = Tool(
            name="search",
            description="Search the web",
            parameters={
                "type": "object",
                "properties": {"q": {"type": "string"}},
                "required": ["q"],
            },
        )
        assert t.name == "search"
        assert "q" in t.parameters["properties"]

    def test_tool_from_pydantic(self) -> None:
        class Params(PydanticBaseModel):
            city: str = Field(description="City name")
            units: str = "metric"

        t = Tool.from_pydantic(Params, name="weather", description="Get weather")
        assert t.name == "weather"
        assert t.parameters["properties"]["city"]["type"] == "string"
        assert "title" not in t.parameters


class TestContext:
    def test_context_creation(self) -> None:
        ctx = Context(
            system_prompt="You are helpful.",
            messages=[user_message("hi")],
            tools=[],
            model="gpt-4o",
            temperature=0.7,
        )
        assert ctx.system_prompt == "You are helpful."
        assert len(ctx.messages) == 1


class TestHelpers:
    def test_content_from_text(self) -> None:
        items = content_from_text("hello")
        assert len(items) == 1
        assert isinstance(items[0], TextContent)

    def test_user_message_helper(self) -> None:
        m = user_message("hi")
        assert m.role == "user"
        assert m.content[0].text == "hi"

    def test_assistant_message_helper(self) -> None:
        m = assistant_message("hello", stop_reason=StopReason.END_TURN)
        assert m.role == "assistant"
        assert m.get_text() == "hello"

    def test_tool_result_message_helper(self) -> None:
        m = tool_result_message("tc1", "fn", "ok", is_error=False)
        assert m.role == "tool"
        assert m.tool_call_id == "tc1"


class TestEnums:
    def test_role_values(self) -> None:
        assert Role.USER.value == "user"
        assert Role.ASSISTANT.value == "assistant"
        assert Role.TOOL.value == "tool"

    def test_stop_reason_values(self) -> None:
        assert StopReason.END_TURN.value == "end_turn"
        assert StopReason.TOOL_USE.value == "tool_use"

    def test_api_type_values(self) -> None:
        assert ApiType.OPENAI_RESPONSES.value == "openai_responses"
        assert ApiType.ANTHROPIC.value == "anthropic"
        assert ApiType.BEDROCK.value == "bedrock"

    def test_provider_type_values(self) -> None:
        assert ProviderType.OPENAI.value == "openai"
        assert ProviderType.ANTHROPIC.value == "anthropic"

    def test_thinking_level(self) -> None:
        assert ThinkingLevel.HIGH.value == "high"
