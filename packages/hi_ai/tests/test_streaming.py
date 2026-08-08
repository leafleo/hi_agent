from __future__ import annotations

from hi_ai.models import (
    StopReason,
    TextContent,
    ThinkingContent,
    Usage,
)
from hi_ai.streaming import SSEParser, StreamAssembler


class TestSSEParser:
    def test_parse_single_event(self) -> None:
        parser = SSEParser()
        events = parser.feed('data: {"hello": "world"}\n\n')
        assert len(events) == 1
        assert events[0]["data"] == {"hello": "world"}

    def test_parse_multiple_events(self) -> None:
        parser = SSEParser()
        events = parser.feed(
            'data: {"a": 1}\n\ndata: {"b": 2}\n\n'
        )
        assert len(events) == 2
        assert events[0]["data"]["a"] == 1
        assert events[1]["data"]["b"] == 2

    def test_parse_done_signal(self) -> None:
        parser = SSEParser()
        events = parser.feed("data: [DONE]\n\n")
        assert len(events) == 1
        assert events[0]["type"] == "done"
        assert events[0]["data"] is None

    def test_skip_comments(self) -> None:
        parser = SSEParser()
        events = parser.feed(": this is a comment\n\ndata: {}\n\n")
        assert len(events) == 1

    def test_skip_empty_lines(self) -> None:
        parser = SSEParser()
        events = parser.feed("\n\ndata: {}\n\n")
        assert len(events) == 1

    def test_partial_chunks(self) -> None:
        parser = SSEParser()
        events1 = parser.feed('data: {"hel')
        assert len(events1) == 0
        events2 = parser.feed('lo": "world"}\n\n')
        assert len(events2) == 1
        assert events2[0]["data"] == {"hello": "world"}

    def test_custom_event_type(self) -> None:
        parser = SSEParser()
        events = parser.feed("event: ping\ndata: {}\n\n")
        assert events[0]["type"] == "ping"

    def test_multiline_data(self) -> None:
        parser = SSEParser()
        events = parser.feed("data: line1\ndata: line2\n\n")
        assert events[0]["data"] == "line1\nline2"

    def test_flush_buffer(self) -> None:
        parser = SSEParser()
        parser.feed("data: partial")
        events = parser.flush()
        assert len(events) == 1


class TestStreamAssembler:
    def test_accumulates_text(self) -> None:
        a = StreamAssembler()
        a.add_text("Hello ")
        a.add_text("world")
        msg = a.build()
        assert msg.get_text() == "Hello world"

    def test_accumulates_thinking(self) -> None:
        a = StreamAssembler()
        a.add_thinking("thinking...")
        msg = a.build()
        assert len(msg.content) == 1
        assert isinstance(msg.content[0], ThinkingContent)
        assert msg.content[0].thinking == "thinking..."

    def test_tool_calls_parsed(self) -> None:
        a = StreamAssembler()
        a.start_tool_call("tc1", "search")
        a.append_tool_arguments("tc1", '{"q":')
        a.append_tool_arguments("tc1", '"hi"}')
        msg = a.build()
        assert len(msg.tool_calls) == 1
        assert msg.tool_calls[0].name == "search"
        assert msg.tool_calls[0].arguments == {"q": "hi"}

    def test_tool_call_malformed_json_repaired(self) -> None:
        a = StreamAssembler()
        a.start_tool_call("tc1", "fn")
        a.append_tool_arguments("tc1", '{"name": "test", "args": {"a": 1')
        msg = a.build()
        assert len(msg.tool_calls) == 1
        assert msg.tool_calls[0].id == "tc1"

    def test_usage_accumulation(self) -> None:
        a = StreamAssembler()
        a.add_usage(Usage(input_tokens=10, output_tokens=5))
        a.add_usage(Usage(input_tokens=3, output_tokens=2, reasoning_tokens=1))
        msg = a.build()
        assert msg.usage.input_tokens == 13
        assert msg.usage.output_tokens == 7
        assert msg.usage.reasoning_tokens == 1

    def test_stop_reason(self) -> None:
        a = StreamAssembler()
        a.set_stop_reason(StopReason.TOOL_USE)
        msg = a.build()
        assert msg.stop_reason == StopReason.TOOL_USE

    def test_content_ordering_thinking_first(self) -> None:
        a = StreamAssembler()
        a.add_text("answer")
        a.add_thinking("reasoning")
        msg = a.build()
        assert isinstance(msg.content[0], ThinkingContent)
        assert isinstance(msg.content[1], TextContent)

    def test_empty_assembler(self) -> None:
        a = StreamAssembler()
        msg = a.build()
        assert msg.content == []
        assert msg.tool_calls == []
        assert msg.usage.total_tokens == 0
