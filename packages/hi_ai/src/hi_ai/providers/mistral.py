from __future__ import annotations

import json
from collections.abc import AsyncGenerator, Sequence
from typing import Any

from hi_ai.config import ProviderSettings
from hi_ai.exceptions import (
    AuthenticationError,
    InvalidRequestError,
    ProviderError,
    RateLimitError,
    ServerError,
)
from hi_ai.models import (
    ApiType,
    DoneEvent,
    Event,
    ModelInfo,
    ProviderType,
    RequestOptions,
    StopReason,
    TextContent,
    TextDeltaEvent,
    TextEndEvent,
    TextStartEvent,
    Tool,
    ToolCall,
    ToolCallEndEvent,
    ToolCallStartEvent,
    Usage,
)
from hi_ai.providers.base import BaseProvider
from hi_ai.streaming import StreamAssembler

try:
    from mistralai import Mistral

    _HAS_MISTRAL = True
except ImportError:  # pragma: no cover
    Mistral = None  # type: ignore[assignment,misc]
    _HAS_MISTRAL = False


def _message_to_mistral(message: Any) -> dict[str, Any] | None:
    if hasattr(message, "role"):
        role = str(message.role)
        content = getattr(message, "content", "")
    elif isinstance(message, dict):
        role = message.get("role", "user")
        content = message.get("content", "")
    else:
        return None

    if role == "assistant":
        text = ""
        tool_calls = []
        if hasattr(message, "content"):
            items = message.content if isinstance(message.content, list) else [message.content]
            for item in items:
                if isinstance(item, TextContent):
                    text += item.text
        if hasattr(message, "tool_calls") and message.tool_calls:
            for tc in message.tool_calls:
                tool_calls.append({
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.name,
                        "arguments": json.dumps(tc.arguments),
                    },
                })
        msg: dict[str, Any] = {"role": "assistant"}
        if text:
            msg["content"] = text
        if tool_calls:
            msg["tool_calls"] = tool_calls
        return msg
    if role == "tool":
        result = content if isinstance(content, str) else ""
        return {
            "role": "tool",
            "tool_call_id": getattr(message, "tool_call_id", message.get("tool_call_id", "") if isinstance(message, dict) else ""),
            "content": result,
            "name": getattr(message, "tool_name", message.get("tool_name", "") if isinstance(message, dict) else ""),
        }
    if isinstance(content, str):
        return {"role": "user", "content": content}
    parts = []
    for item in content:
        if isinstance(item, TextContent):
            parts.append({"type": "text", "text": item.text})
    return {"role": "user", "content": parts}


def _tool_to_mistral(tool: Tool) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }


class MistralProvider(BaseProvider):
    id = "mistral"
    name = "Mistral"
    provider_type = ProviderType.MISTRAL
    api_type = ApiType.MISTRAL
    base_url = "https://api.mistral.ai"

    def __init__(self, config: ProviderSettings | None = None) -> None:
        super().__init__(config)
        self._client: Any = None

    def _get_client(self) -> Any:
        if not _HAS_MISTRAL:
            raise ProviderError(
                "mistralai package is not installed. "
                "Install it with: pip install mistralai"
            )
        if self._client is None:
            kwargs: dict[str, Any] = {"api_key": self.config.api_key}
            if self.config.base_url:
                kwargs["server_url"] = self.config.base_url
            if self.config.timeout:
                kwargs["timeout"] = self.config.timeout
            if self.config.max_retries is not None:
                kwargs["max_retries"] = self.config.max_retries
            self._client = Mistral(**kwargs)
        return self._client

    async def stream(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        tools: Sequence[Tool] | None = None,
        system_prompt: str | None = None,
        options: RequestOptions | None = None,
        **kwargs: Any,
    ) -> AsyncGenerator[Event, None]:
        options = options or RequestOptions()
        assembler = StreamAssembler()

        mistral_messages: list[dict[str, Any]] = []
        if system_prompt:
            mistral_messages.append({"role": "system", "content": system_prompt})
        for msg in messages:
            converted = _message_to_mistral(msg)
            if converted:
                mistral_messages.append(converted)

        params: dict[str, Any] = {
            "model": model,
            "messages": mistral_messages,
        }
        if tools:
            params["tools"] = [_tool_to_mistral(t) for t in tools]
        if options.temperature is not None:
            params["temperature"] = options.temperature
        if options.max_tokens is not None:
            params["max_tokens"] = options.max_tokens
        if options.top_p is not None:
            params["top_p"] = options.top_p
        if options.stop_sequences:
            params["stop"] = options.stop_sequences
        if options.extra:
            params.update(options.extra)

        client = self._get_client()
        text_started = False
        tool_state: dict[int, dict[str, Any]] = {}

        try:
            response = await client.chat.stream_async(**params)
            async for chunk in response:
                for choice in chunk.data.choices:
                    delta = choice.delta
                    if delta.content:
                        if not text_started:
                            text_started = True
                            yield TextStartEvent()
                        text = delta.content
                        assembler.add_text(text)
                        yield TextDeltaEvent(delta=text)

                    if delta.tool_calls:
                        for tc in delta.tool_calls:
                            idx = tc.index if hasattr(tc, "index") else 0
                            fn = tc.function
                            if idx not in tool_state:
                                call_id = tc.id or f"call_{idx}"
                                name = fn.name if hasattr(fn, "name") else ""
                                tool_state[idx] = {"id": call_id, "name": name}
                                assembler.start_tool_call(call_id, name)
                                yield ToolCallStartEvent(
                                    content_index=idx,
                                    tool_call_id=call_id,
                                    tool_name=name,
                                )
                            args = fn.arguments if hasattr(fn, "arguments") else ""
                            if args:
                                call_id = tool_state[idx]["id"]
                                assembler.append_tool_arguments(call_id, args)
                    finish_reason = choice.finish_reason
                    if finish_reason:
                        reason_map = {
                            "stop": StopReason.END_TURN,
                            "tool_calls": StopReason.TOOL_USE,
                            "length": StopReason.MAX_TOKENS,
                            "content_filter": StopReason.REFUSAL,
                        }
                        assembler.set_stop_reason(
                            reason_map.get(finish_reason, StopReason.END_TURN)
                        )

                if chunk.data.usage:
                    assembler.add_usage(Usage(
                        input_tokens=chunk.data.usage.prompt_tokens or 0,
                        output_tokens=chunk.data.usage.completion_tokens or 0,
                    ))
        except Exception as e:
            msg = str(e)
            if "401" in msg or "403" in msg or "unauthorized" in msg.lower():
                raise AuthenticationError(msg, provider="mistral") from e
            if "429" in msg or "rate" in msg.lower():
                raise RateLimitError(msg, provider="mistral") from e
            if "400" in msg:
                raise InvalidRequestError(msg, provider="mistral") from e
            if "500" in msg or "503" in msg:
                raise ServerError(msg, provider="mistral") from e
            raise ProviderError(f"Mistral API error: {msg}", provider="mistral") from e

        if text_started:
            yield TextEndEvent()

        for idx, info in tool_state.items():
            call_id = info["id"]
            tc_info = assembler._tool_calls.get(call_id)
            if tc_info:
                raw_args = "".join(tc_info["arguments_parts"])
                try:
                    args = json.loads(raw_args) if raw_args.strip() else {}
                except json.JSONDecodeError:
                    try:
                        from hi_ai.json_repair import repair_json
                        args = json.loads(repair_json(raw_args))
                    except Exception:
                        args = {"_raw": raw_args}
                tc = ToolCall(id=call_id, name=info["name"], arguments=args)
                yield ToolCallEndEvent(content_index=idx, tool_call=tc)

        final = assembler.build()
        yield DoneEvent(message=final, stop_reason=final.stop_reason or StopReason.END_TURN)

    def get_models(self) -> list[ModelInfo]:
        catalog = self._load_model_catalog("mistral_models.json")
        result = []
        for m in catalog:
            result.append(ModelInfo(
                id=m["id"],
                name=m.get("name", m["id"]),
                provider=self.id,
                context_window=m.get("context_window", 32000),
                max_output_tokens=m.get("max_output_tokens"),
                supports_tools=m.get("supports_tools", True),
                supports_vision=m.get("supports_vision", False),
                supports_thinking=m.get("supports_thinking", False),
            ))
        return result
