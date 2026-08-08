from __future__ import annotations

import json
from collections.abc import AsyncGenerator, Sequence
from typing import Any

import httpx

from hi_ai.api.anthropic_shared import (
    message_to_anthropic,
    tool_to_anthropic,
)
from hi_ai.api.base import ApiImplementation
from hi_ai.exceptions import (
    AuthenticationError,
    ContextWindowExceededError,
    InvalidRequestError,
    ProviderError,
    RateLimitError,
    ServerError,
)
from hi_ai.models import (
    DoneEvent,
    Event,
    RequestOptions,
    StopReason,
    TextDeltaEvent,
    TextEndEvent,
    TextStartEvent,
    ThinkingDeltaEvent,
    ThinkingEndEvent,
    ThinkingStartEvent,
    Tool,
    ToolCall,
    ToolCallDeltaEvent,
    ToolCallEndEvent,
    ToolCallStartEvent,
    Usage,
)
from hi_ai.overflow import detect_overflow
from hi_ai.streaming import SSEParser, StreamAssembler

ANTHROPIC_API_VERSION = "2023-06-01"


class AnthropicMessagesApi(ApiImplementation):
    """Anthropic Messages API 流式实现。

    可被多个 Anthropic 兼容 provider 共享。
    """

    async def stream(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        base_url: str,
        api_key: str | None,
        tools: Sequence[Tool] | None = None,
        system_prompt: str | None = None,
        options: RequestOptions | None = None,
        compat: Any = None,
        **kwargs: Any,
    ) -> AsyncGenerator[Event, None]:
        options = options or RequestOptions()
        assembler = StreamAssembler()

        anth_messages: list[dict[str, Any]] = []
        for msg in messages:
            converted = message_to_anthropic(msg)
            if converted:
                anth_messages.append(converted)

        payload: dict[str, Any] = {
            "model": model,
            "messages": anth_messages,
            "max_tokens": options.max_tokens or 4096,
            "stream": True,
        }
        if system_prompt:
            payload["system"] = system_prompt
        if tools:
            payload["tools"] = [tool_to_anthropic(t) for t in tools]
        if options.temperature is not None:
            payload["temperature"] = options.temperature
        if options.top_p is not None:
            payload["top_p"] = options.top_p
        if options.stop_sequences:
            payload["stop_sequences"] = options.stop_sequences
        if options.thinking and options.thinking != "none":
            thinking_config: dict[str, Any] = {"type": "enabled"}
            if options.thinking_budget:
                thinking_config["budget_tokens"] = options.thinking_budget
            payload["thinking"] = thinking_config
        if options.extra:
            payload.update(options.extra)

        headers: dict[str, str] = {
            "x-api-key": api_key or "",
            "anthropic-version": ANTHROPIC_API_VERSION,
            "content-type": "application/json",
        }
        oauth_token = kwargs.get("oauth_token")
        if oauth_token:
            headers["Authorization"] = f"Bearer {oauth_token}"
            headers.pop("x-api-key", None)
        if options.headers:
            headers.update(options.headers)

        client = httpx.AsyncClient(
            base_url=base_url,
            timeout=options.timeout or 60.0,
            headers=headers,
        )
        text_started = False
        thinking_started = False
        tool_state: dict[str, dict[str, Any]] = {}
        stop_reason = "end_turn"

        try:
            async with client.stream("POST", "/v1/messages", json=payload) as resp:
                if resp.status_code != 200:
                    await _handle_error(resp, "anthropic")
                parser = SSEParser()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    for event in parser.feed(line + "\n\n"):
                        etype = event.get("type")
                        data = event.get("data", {})
                        if not isinstance(data, dict):
                            continue
                        evt_type = data.get("type", etype)

                        if evt_type == "message_start":
                            msg = data.get("message", {})
                            u = msg.get("usage", {})
                            assembler.add_usage(Usage(
                                input_tokens=u.get("input_tokens", 0),
                                output_tokens=u.get("output_tokens", 0),
                                cache_read_tokens=u.get("cache_read_input_tokens", 0),
                                cache_write_tokens=u.get("cache_creation_input_tokens", 0),
                            ))
                        elif evt_type == "content_block_start":
                            idx = data.get("index", 0)
                            block = data.get("content_block", {})
                            btype = block.get("type")
                            if btype == "text":
                                text_started = True
                                yield TextStartEvent(content_index=idx)
                            elif btype == "thinking":
                                thinking_started = True
                                yield ThinkingStartEvent(content_index=idx)
                            elif btype == "tool_use":
                                tool_id = block.get("id", "")
                                tool_name = block.get("name", "")
                                tool_state[tool_id] = {"name": tool_name, "args_parts": []}
                                assembler.start_tool_call(tool_id, tool_name)
                                yield ToolCallStartEvent(
                                    content_index=idx,
                                    tool_call_id=tool_id,
                                    tool_name=tool_name,
                                )
                        elif evt_type == "content_block_delta":
                            delta = data.get("delta", {})
                            dtype = delta.get("type")
                            idx = data.get("index", 0)
                            if dtype == "text_delta":
                                text = delta.get("text", "")
                                assembler.add_text(text)
                                yield TextDeltaEvent(content_index=idx, delta=text)
                            elif dtype == "thinking_delta":
                                text = delta.get("thinking", "")
                                assembler.add_thinking(text)
                                yield ThinkingDeltaEvent(content_index=idx, delta=text)
                            elif dtype == "input_json_delta":
                                partial = delta.get("partial_json", "")
                                for tid, info in tool_state.items():
                                    info["args_parts"].append(partial)
                                    assembler.append_tool_arguments(tid, partial)
                                    yield ToolCallDeltaEvent(
                                        content_index=idx,
                                        tool_call_id=tid,
                                        delta=partial,
                                    )
                        elif evt_type == "content_block_stop":
                            idx = data.get("index", 0)
                            if text_started:
                                yield TextEndEvent(content_index=idx)
                                text_started = False
                            if thinking_started:
                                yield ThinkingEndEvent(content_index=idx)
                                thinking_started = False
                            for tid, info in tool_state.items():
                                raw_args = "".join(info["args_parts"])
                                try:
                                    args = json.loads(raw_args) if raw_args.strip() else {}
                                except json.JSONDecodeError:
                                    try:
                                        from hi_ai.json_repair import repair_json
                                        args = json.loads(repair_json(raw_args))
                                    except Exception:
                                        args = {"_raw": raw_args}
                                tc = ToolCall(id=tid, name=info["name"], arguments=args)
                                yield ToolCallEndEvent(content_index=idx, tool_call=tc)
                            tool_state.clear()
                        elif evt_type == "message_delta":
                            delta = data.get("delta", {})
                            if "stop_reason" in delta:
                                stop_reason = delta["stop_reason"]
                            u = data.get("usage", {})
                            assembler.add_usage(Usage(
                                output_tokens=u.get("output_tokens", 0),
                            ))
                        elif evt_type == "error":
                            err = data.get("error", {})
                            raise ProviderError(err.get("message", "Anthropic error"))
        except httpx.HTTPError as e:
            raise ProviderError(f"HTTP error: {e}") from e
        finally:
            await client.aclose()

        reason_map = {
            "end_turn": StopReason.END_TURN,
            "tool_use": StopReason.TOOL_USE,
            "max_tokens": StopReason.MAX_TOKENS,
            "stop_sequence": StopReason.STOP_SEQUENCE,
        }
        sr = reason_map.get(stop_reason, StopReason.END_TURN)
        assembler.set_stop_reason(sr)
        final = assembler.build()
        yield DoneEvent(message=final, stop_reason=sr)


async def _handle_error(resp: httpx.Response, provider: str) -> None:
    text = await resp.aread()
    try:
        body = json.loads(text)
    except (json.JSONDecodeError, UnicodeDecodeError):
        body = {}
    err = body.get("error", {})
    msg = err.get("message", text.decode("utf-8", errors="replace")[:500])
    if detect_overflow(msg):
        raise ContextWindowExceededError(msg, status_code=resp.status_code, provider=provider)
    if resp.status_code == 401:
        raise AuthenticationError(msg, status_code=resp.status_code, provider=provider)
    if resp.status_code == 429:
        raise RateLimitError(msg, status_code=resp.status_code, provider=provider)
    if resp.status_code == 400:
        raise InvalidRequestError(msg, status_code=resp.status_code, provider=provider)
    if resp.status_code >= 500:
        raise ServerError(msg, status_code=resp.status_code, provider=provider)
    raise ProviderError(msg, status_code=resp.status_code, provider=provider)
