from __future__ import annotations

from collections.abc import AsyncGenerator, Sequence
from typing import Any

import httpx

from hi_ai.api.base import ApiImplementation
from hi_ai.api.openai_completions import _handle_error
from hi_ai.api.openai_shared import message_to_openai, tool_to_openai_responses
from hi_ai.exceptions import ProviderError
from hi_ai.models import (
    DoneEvent,
    Event,
    RequestOptions,
    StopReason,
    TextDeltaEvent,
    TextEndEvent,
    TextStartEvent,
    ThinkingDeltaEvent,
    Tool,
    ToolCallDeltaEvent,
    ToolCallStartEvent,
    Usage,
)
from hi_ai.streaming import SSEParser, StreamAssembler


class OpenAIResponsesApi(ApiImplementation):
    """OpenAI Responses API 流式实现。

    可被多个 OpenAI 兼容 provider 共享。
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
        payload: dict[str, Any] = {
            "model": model,
            "stream": True,
        }
        input_items: list[dict[str, Any]] = []
        if system_prompt:
            role = "developer" if (compat and compat.supports_developer_role) else "system"
            input_items.append({"role": role, "content": system_prompt})
        for msg in messages:
            converted = message_to_openai(msg)
            if converted:
                input_items.append(converted)
        payload["input"] = input_items

        if tools:
            payload["tools"] = [tool_to_openai_responses(t) for t in tools]
        if options.temperature is not None:
            payload["temperature"] = options.temperature
        if options.max_tokens is not None:
            payload["max_output_tokens"] = options.max_tokens
        if options.reasoning_effort:
            payload["reasoning"] = {"effort": options.reasoning_effort}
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
        tool_index: dict[int, str] = {}
        finish_reason = "stop"

        try:
            async with client.stream("POST", "/responses", json=payload) as resp:
                if resp.status_code != 200:
                    await _handle_error(resp, "openai")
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

                        if evt_type == "response.output_text.delta":
                            if not text_started:
                                text_started = True
                                yield TextStartEvent()
                            delta = data.get("delta", "")
                            assembler.add_text(delta)
                            yield TextDeltaEvent(delta=delta)
                        elif evt_type == "response.output_text.done":
                            if text_started:
                                yield TextEndEvent()
                        elif evt_type == "response.reasoning_summary_text.delta":
                            delta = data.get("delta", "")
                            assembler.add_thinking(delta)
                            yield ThinkingDeltaEvent(delta=delta)
                        elif evt_type == "response.output_item.added":
                            item = data.get("item", {})
                            if item.get("type") == "function_call":
                                call_id = item.get("call_id", item.get("id", ""))
                                name = item.get("name", "")
                                idx = item.get("output_index", 0)
                                tool_index[idx] = call_id
                                assembler.start_tool_call(call_id, name)
                                yield ToolCallStartEvent(
                                    content_index=idx,
                                    tool_call_id=call_id,
                                    tool_name=name,
                                )
                        elif evt_type == "response.function_call_arguments.delta":
                            item_id = data.get("item_id", "")
                            delta = data.get("delta", "")
                            call_id = tool_index.get(
                                data.get("output_index", -1), item_id
                            ) or ""
                            assembler.append_tool_arguments(call_id, delta)
                            yield ToolCallDeltaEvent(
                                content_index=0,
                                tool_call_id=call_id,
                                delta=delta,
                            )
                        elif evt_type == "response.function_call_arguments.done":
                            pass
                        elif evt_type == "response.completed":
                            resp_data = data.get("response", {})
                            usage_data = resp_data.get("usage", {})
                            if usage_data:
                                usage = Usage(
                                    input_tokens=usage_data.get("input_tokens", 0),
                                    output_tokens=usage_data.get("output_tokens", 0),
                                    reasoning_tokens=usage_data.get(
                                        "output_tokens_details", {}
                                    ).get("reasoning_tokens", 0),
                                )
                                assembler.add_usage(usage)
                            status = resp_data.get("status", "completed")
                            if status == "incomplete":
                                finish_reason = "max_tokens"
                        elif evt_type == "response.failed":
                            err = data.get("response", {}).get("error", {})
                            raise ProviderError(err.get("message", "Response failed"))
                        elif evt_type == "error":
                            raise ProviderError(data.get("message", "Stream error"))
        except httpx.HTTPError as e:
            raise ProviderError(f"HTTP error: {e}") from e
        finally:
            await client.aclose()

        assembler.set_stop_reason(
            StopReason.TOOL_USE
            if assembler._tool_calls
            else StopReason.END_TURN
            if finish_reason == "stop"
            else StopReason.MAX_TOKENS
        )
        final = assembler.build()
        yield DoneEvent(message=final, stop_reason=final.stop_reason or StopReason.END_TURN)
