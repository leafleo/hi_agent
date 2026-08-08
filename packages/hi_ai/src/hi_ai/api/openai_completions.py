from __future__ import annotations

import json
from collections.abc import AsyncGenerator, Sequence
from typing import Any

import httpx

from hi_ai.api.base import ApiImplementation
from hi_ai.api.openai_shared import message_to_openai, tool_to_openai_completions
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
    Tool,
    ToolCall,
    ToolCallDeltaEvent,
    ToolCallEndEvent,
    ToolCallStartEvent,
    Usage,
)
from hi_ai.overflow import detect_overflow
from hi_ai.streaming import SSEParser, StreamAssembler


class OpenAICompletionsApi(ApiImplementation):
    """OpenAI Chat Completions API 流式实现。

    可被多个 OpenAI 兼容 provider 共享（OpenAI、DeepSeek、Groq、xAI 等）。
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

        oai_messages: list[dict[str, Any]] = []
        if system_prompt:
            role = "developer" if (compat and compat.supports_developer_role) else "system"
            oai_messages.append({"role": role, "content": system_prompt})
        for msg in messages:
            converted = message_to_openai(msg)
            if converted:
                oai_messages.append(converted)

        payload: dict[str, Any] = {
            "model": model,
            "messages": oai_messages,
            "stream": True,
        }
        # stream_options 取决于 compat
        supports_usage = compat.supports_usage_in_streaming if compat and compat.supports_usage_in_streaming is not None else True
        if supports_usage:
            payload["stream_options"] = {"include_usage": True}

        if tools:
            payload["tools"] = [tool_to_openai_completions(t) for t in tools]
        if options.temperature is not None:
            payload["temperature"] = options.temperature
        if options.max_tokens is not None:
            max_field = "max_completion_tokens" if compat and compat.max_tokens_field == "max_completion_tokens" else "max_tokens"
            payload[max_field] = options.max_tokens
        if options.top_p is not None:
            payload["top_p"] = options.top_p
        if options.stop_sequences:
            payload["stop"] = options.stop_sequences
        if options.extra:
            payload.update(options.extra)

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if options.headers:
            headers.update(options.headers)

        client = httpx.AsyncClient(
            base_url=base_url,
            timeout=options.timeout or 60.0,
            headers=headers,
        )
        text_started = False
        finish_reason = "stop"
        tool_map: dict[int, dict[str, Any]] = {}

        try:
            async with client.stream("POST", "/chat/completions", json=payload) as resp:
                if resp.status_code != 200:
                    await _handle_error(resp, "openai")
                parser = SSEParser()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    for event in parser.feed(line + "\n\n"):
                        data = event.get("data")
                        if not isinstance(data, dict):
                            continue
                        for choice in data.get("choices", []):
                            delta = choice.get("delta", {})
                            fr = choice.get("finish_reason")
                            if fr:
                                finish_reason = fr
                            if delta.get("content"):
                                if not text_started:
                                    text_started = True
                                    yield TextStartEvent()
                                text = delta["content"]
                                assembler.add_text(text)
                                yield TextDeltaEvent(delta=text)
                            if delta.get("tool_calls"):
                                for tc in delta["tool_calls"]:
                                    idx = tc.get("index", 0)
                                    if idx not in tool_map:
                                        fn = tc.get("function", {})
                                        call_id = tc.get("id", f"call_{idx}")
                                        name = fn.get("name", "")
                                        tool_map[idx] = {"id": call_id, "name": name}
                                        assembler.start_tool_call(call_id, name)
                                        yield ToolCallStartEvent(
                                            content_index=idx,
                                            tool_call_id=call_id,
                                            tool_name=name,
                                        )
                                    args_delta = tc.get("function", {}).get("arguments", "")
                                    if args_delta:
                                        call_id = tool_map[idx]["id"]
                                        assembler.append_tool_arguments(call_id, args_delta)
                                        yield ToolCallDeltaEvent(
                                            content_index=idx,
                                            tool_call_id=call_id,
                                            delta=args_delta,
                                        )
                        if data.get("usage"):
                            u = data["usage"]
                            assembler.add_usage(Usage(
                                input_tokens=u.get("prompt_tokens", 0),
                                output_tokens=u.get("completion_tokens", 0),
                            ))
        except httpx.HTTPError as e:
            raise ProviderError(f"HTTP error: {e}") from e
        finally:
            await client.aclose()

        if text_started:
            yield TextEndEvent()
        for idx, info in tool_map.items():
            tc = ToolCall(id=info["id"], name=info["name"], arguments={})
            yield ToolCallEndEvent(content_index=idx, tool_call=tc)

        reason_map = {
            "stop": StopReason.END_TURN,
            "tool_calls": StopReason.TOOL_USE,
            "length": StopReason.MAX_TOKENS,
            "content_filter": StopReason.REFUSAL,
        }
        stop_reason = reason_map.get(finish_reason, StopReason.END_TURN)
        assembler.set_stop_reason(stop_reason)
        final = assembler.build()
        yield DoneEvent(message=final, stop_reason=stop_reason)


async def _handle_error(resp: httpx.Response, provider: str) -> None:
    text = await resp.aread()
    try:
        body = json.loads(text)
    except (json.JSONDecodeError, UnicodeDecodeError):
        body = {}
    msg = body.get("error", {}).get("message", text.decode("utf-8", errors="replace")[:500])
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
