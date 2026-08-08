from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from hi_ai.models import (
    AssistantMessage,
    ImageContent,
    StopReason,
    TextContent,
    ThinkingContent,
    ToolCall,
    Usage,
)


class SSEParser:
    """Parses Server-Sent Events from a byte/string stream."""

    def __init__(self) -> None:
        self._buffer = ""
        self._event_type = "message"
        self._data_lines: list[str] = []

    def feed(self, chunk: str) -> list[dict[str, Any]]:
        self._buffer += chunk
        events: list[dict[str, Any]] = []
        while "\n\n" in self._buffer or "\r\n\r\n" in self._buffer:
            sep = "\n\n" if "\n\n" in self._buffer else "\r\n\r\n"
            raw_event, self._buffer = self._buffer.split(sep, 1)
            event = self._parse_event(raw_event)
            if event is not None:
                events.append(event)
        return events

    def _parse_event(self, raw: str) -> dict[str, Any] | None:
        data_lines: list[str] = []
        event_type = "message"
        for line in raw.split("\n"):
            line = line.rstrip("\r")
            if not line:
                continue
            if line.startswith(":"):
                continue
            if line.startswith("event:"):
                event_type = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].lstrip())
            elif line.startswith("id:"):
                pass
        if not data_lines:
            return None
        data = "\n".join(data_lines)
        if data.strip() == "[DONE]":
            return {"type": "done", "data": None}
        try:
            parsed = json.loads(data)
        except json.JSONDecodeError:
            return {"type": event_type, "data": data}
        return {"type": event_type, "data": parsed}

    def flush(self) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        if self._buffer.strip():
            event = self._parse_event(self._buffer)
            if event is not None:
                events.append(event)
        self._buffer = ""
        return events


async def parse_sse_stream(
    stream: AsyncIterator[bytes | str],
) -> AsyncIterator[dict[str, Any]]:
    parser = SSEParser()
    async for chunk in stream:
        if isinstance(chunk, bytes):
            chunk = chunk.decode("utf-8", errors="replace")
        for event in parser.feed(chunk):
            if event.get("type") == "done":
                return
            yield event
    for event in parser.flush():
        if event.get("type") == "done":
            return
        yield event


def _stop_reason_from_finish_reason(reason: str | None) -> StopReason:
    mapping = {
        "stop": StopReason.END_TURN,
        "end_turn": StopReason.END_TURN,
        "endTurn": StopReason.END_TURN,
        "tool_use": StopReason.TOOL_USE,
        "tool_calls": StopReason.TOOL_USE,
        "toolUse": StopReason.TOOL_USE,
        "function_call": StopReason.TOOL_USE,
        "max_tokens": StopReason.MAX_TOKENS,
        "length": StopReason.MAX_TOKENS,
        "stop_sequence": StopReason.STOP_SEQUENCE,
        "refusal": StopReason.REFUSAL,
        "error": StopReason.ERROR,
    }
    if reason is None:
        return StopReason.END_TURN
    return mapping.get(reason, StopReason.END_TURN)


class StreamAssembler:
    """Accumulates streaming events into a final AssistantMessage."""

    def __init__(self) -> None:
        self._text_parts: list[str] = []
        self._thinking_parts: list[str] = []
        self._tool_calls: dict[str, dict[str, Any]] = {}
        self._usage: Usage = Usage()
        self._stop_reason: StopReason = StopReason.END_TURN
        self._has_text = False
        self._has_thinking = False

    def add_text(self, delta: str) -> None:
        if not self._has_text:
            self._has_text = True
        self._text_parts.append(delta)

    def add_thinking(self, delta: str) -> None:
        if not self._has_thinking:
            self._has_thinking = True
        self._thinking_parts.append(delta)

    def start_tool_call(self, tool_call_id: str, name: str) -> None:
        self._tool_calls[tool_call_id] = {
            "id": tool_call_id,
            "name": name,
            "arguments_parts": [],
        }

    def append_tool_arguments(self, tool_call_id: str, delta: str) -> None:
        if tool_call_id in self._tool_calls:
            self._tool_calls[tool_call_id]["arguments_parts"].append(delta)

    def add_usage(self, usage: Usage) -> None:
        self._usage = self._usage + usage

    def set_stop_reason(self, reason: StopReason) -> None:
        self._stop_reason = reason

    def handle_event(self, event: Any) -> None:
        """Feed a hi_ai streaming Event (or equivalent dict) into the assembler.

        Compatible with both pydantic event objects (TextDeltaEvent, etc.)
        and plain dicts carrying the same fields.
        """
        etype = getattr(event, "type", None) or (event.get("type") if isinstance(event, dict) else None)
        if etype in ("text_start", "thinking_start"):
            return
        if etype == "text_delta":
            self.add_text(event.delta)
            return
        if etype == "thinking_delta":
            self.add_thinking(event.delta)
            return
        if etype == "tool_call_start":
            self.start_tool_call(event.tool_call_id, event.tool_name)
            return
        if etype == "tool_call_delta":
            tc_id = getattr(event, "tool_call_id", None) or event.get("tool_call_id")
            self.append_tool_arguments(tc_id, event.delta)
            return
        if etype == "tool_call_end":
            tc = getattr(event, "tool_call", None)
            if tc is not None:
                tool_call_id = getattr(tc, "id", None) or (tc.get("id") if isinstance(tc, dict) else None)
                name = getattr(tc, "name", None) or (tc.get("name") if isinstance(tc, dict) else None)
                args = getattr(tc, "arguments", None) or (tc.get("arguments", {}) if isinstance(tc, dict) else {})
                import json as _json
                if tool_call_id not in self._tool_calls:
                    self.start_tool_call(tool_call_id, name or "")
                if tool_call_id in self._tool_calls:
                    raw = _json.dumps(args) if not isinstance(args, str) else args
                    if raw.strip() and raw not in ("{}", "null"):
                        self._tool_calls[tool_call_id]["arguments_parts"] = [raw]
            return
        if etype == "done":
            done_stop = getattr(event, "stop_reason", None) or (event.get("stop_reason") if isinstance(event, dict) else None)
            done_message = getattr(event, "message", None) or (event.get("message") if isinstance(event, dict) else None)
            if done_stop is not None:
                self.set_stop_reason(done_stop)
            if done_message is not None:
                usage = getattr(done_message, "usage", None) or (done_message.get("usage") if isinstance(done_message, dict) else None)
                if usage is not None:
                    self.add_usage(usage)
            return
        if etype == "tool_use_start":
            tool_use_id = getattr(event, "tool_use_id", None) or (event.get("tool_use_id") if isinstance(event, dict) else None)
            name = getattr(event, "tool_name", None) or (event.get("tool_name") if isinstance(event, dict) else None)
            self.start_tool_call(tool_use_id or "", name or "")
            return
        if etype == "tool_use_delta":
            tool_use_id = getattr(event, "tool_use_id", None) or (event.get("tool_use_id") if isinstance(event, dict) else None)
            self.append_tool_arguments(tool_use_id or "", event.get("delta", event.delta))
            return

    def assemble(self) -> AssistantMessage:
        """Alias of build() used by hi_agent's agent loop."""
        return self.build()

    def build(self) -> AssistantMessage:
        content: list[TextContent | ThinkingContent | ImageContent] = []
        if self._has_thinking:
            content.append(ThinkingContent(thinking="".join(self._thinking_parts)))
        if self._has_text:
            content.append(TextContent(text="".join(self._text_parts)))
        tool_calls: list[ToolCall] = []
        for tc in self._tool_calls.values():
            raw_args = "".join(tc["arguments_parts"])
            try:
                args = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError:
                try:
                    from hi_ai.json_repair import repair_json

                    args = json.loads(repair_json(raw_args))
                except Exception:
                    args = {"_raw": raw_args}
            tool_calls.append(ToolCall(id=tc["id"], name=tc["name"], arguments=args))
        return AssistantMessage(
            content=content,
            tool_calls=tool_calls,
            stop_reason=self._stop_reason,
            usage=self._usage,
        )


__all__ = [
    "SSEParser",
    "StreamAssembler",
    "parse_sse_stream",
]
