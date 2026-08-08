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
    from google import genai
    from google.genai import types as genai_types

    _HAS_GENAI = True
except ImportError:  # pragma: no cover
    genai = None
    genai_types = None
    _HAS_GENAI = False


def _message_to_google(message: Any) -> dict[str, Any] | None:
    if hasattr(message, "role"):
        role = str(message.role)
        content = getattr(message, "content", "")
    elif isinstance(message, dict):
        role = message.get("role", "user")
        content = message.get("content", "")
    else:
        return None

    if role == "assistant":
        parts: list[dict[str, Any]] = []
        if hasattr(message, "content"):
            for item in (message.content if isinstance(message.content, list) else [message.content]):
                if isinstance(item, TextContent):
                    parts.append({"text": item.text})
        if hasattr(message, "tool_calls") and message.tool_calls:
            for tc in message.tool_calls:
                parts.append({
                    "function_call": {
                        "name": tc.name,
                        "args": tc.arguments,
                    }
                })
        return {"role": "model", "parts": parts}
    if role == "tool":
        result_content = content if isinstance(content, str) else ""
        return {
            "role": "user",
            "parts": [
                {
                    "function_response": {
                        "name": getattr(message, "tool_name", message.get("tool_name", "") if isinstance(message, dict) else ""),
                        "response": {"result": result_content},
                    }
                }
            ],
        }
    if isinstance(content, str):
        return {"role": "user", "parts": [{"text": content}]}
    parts = []
    for item in content:
        if isinstance(item, TextContent):
            parts.append({"text": item.text})
    return {"role": "user", "parts": parts}


def _tool_to_google(tool: Tool) -> dict[str, Any]:
    return {
        "function_declarations": [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            }
        ]
    }


class GoogleProvider(BaseProvider):
    id = "google"
    name = "Google"
    provider_type = ProviderType.GOOGLE
    api_type = ApiType.GOOGLE
    base_url = "https://generativelanguage.googleapis.com"

    def __init__(self, config: ProviderSettings | None = None) -> None:
        super().__init__(config)
        self._client = None
        self._vertex = bool(config and config.extra.get("use_vertex"))

    def _get_client(self) -> Any:
        if not _HAS_GENAI:
            raise ProviderError(
                "google-genai package is not installed. "
                "Install it with: pip install google-genai"
            )
        if self._client is None:
            kwargs: dict[str, Any] = {}
            if self._vertex:
                kwargs["vertexai"] = True
                if self.config.project:
                    kwargs["project"] = self.config.project
                if self.config.region:
                    kwargs["location"] = self.config.region
            elif self.config.api_key:
                kwargs["api_key"] = self.config.api_key
            if self.config.base_url and not self._vertex:
                kwargs["http_options"] = {"base_url": self.config.base_url}
            self._client = genai.Client(**kwargs)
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

        client = self._get_client()

        google_messages: list[dict[str, Any]] = []
        for msg in messages:
            converted = _message_to_google(msg)
            if converted:
                google_messages.append(converted)

        config_kwargs: dict[str, Any] = {}
        if system_prompt:
            config_kwargs["system_instruction"] = system_prompt
        if options.temperature is not None:
            config_kwargs["temperature"] = options.temperature
        if options.max_tokens is not None:
            config_kwargs["max_output_tokens"] = options.max_tokens
        if options.top_p is not None:
            config_kwargs["top_p"] = options.top_p
        if options.top_k is not None:
            config_kwargs["top_k"] = options.top_k
        if tools:
            declarations = []
            for t in tools:
                declarations.append({
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                })
            config_kwargs["tools"] = [{"function_declarations": declarations}]

        if _HAS_GENAI:
            gen_config = genai_types.GenerateContentConfig(**config_kwargs)
        else:
            gen_config = config_kwargs

        text_started = False
        try:
            response = await client.aio.models.generate_content_stream(
                model=model,
                contents=google_messages,
                config=gen_config,
            )
            async for chunk in response:
                if not chunk.candidates:
                    continue
                candidate = chunk.candidates[0]

                if candidate.content and candidate.content.parts:
                    for part in candidate.content.parts:
                        if hasattr(part, "text") and part.text:
                            if not text_started:
                                text_started = True
                                yield TextStartEvent()
                            text = part.text
                            assembler.add_text(text)
                            yield TextDeltaEvent(delta=text)
                        if hasattr(part, "function_call") and part.function_call:
                            fc = part.function_call
                            name = getattr(fc, "name", "")
                            args = {}
                            if hasattr(fc, "args"):
                                args = dict(fc.args) if fc.args else {}
                            call_id = f"call_{name}"
                            assembler.start_tool_call(call_id, name)
                            yield ToolCallStartEvent(
                                content_index=0,
                                tool_call_id=call_id,
                                tool_name=name,
                            )
                            tc = ToolCall(id=call_id, name=name, arguments=args)
                            assembler.append_tool_arguments(call_id, json.dumps(args))
                            yield ToolCallEndEvent(content_index=0, tool_call=tc)

                if hasattr(candidate, "finish_reason") and candidate.finish_reason:
                    fr = str(candidate.finish_reason).lower()
                    if "stop" in fr or "unspecified" in fr:
                        assembler.set_stop_reason(StopReason.END_TURN)
                    elif "tool" in fr or "function" in fr:
                        assembler.set_stop_reason(StopReason.TOOL_USE)
                    elif "max" in fr:
                        assembler.set_stop_reason(StopReason.MAX_TOKENS)

                if hasattr(chunk, "usage_metadata") and chunk.usage_metadata:
                    um = chunk.usage_metadata
                    assembler.add_usage(Usage(
                        input_tokens=getattr(um, "prompt_token_count", 0) or 0,
                        output_tokens=getattr(um, "candidates_token_count", 0) or 0,
                    ))
        except Exception as e:
            if "401" in str(e) or "403" in str(e) or "API key" in str(e):
                raise AuthenticationError(str(e), provider="google") from e
            if "429" in str(e) or "quota" in str(e).lower():
                raise RateLimitError(str(e), provider="google") from e
            if "400" in str(e):
                raise InvalidRequestError(str(e), provider="google") from e
            if "500" in str(e) or "503" in str(e):
                raise ServerError(str(e), provider="google") from e
            raise ProviderError(f"Google API error: {e}", provider="google") from e

        if text_started:
            yield TextEndEvent()

        final = assembler.build()
        yield DoneEvent(message=final, stop_reason=final.stop_reason or StopReason.END_TURN)

    def get_models(self) -> list[ModelInfo]:
        catalog = self._load_model_catalog("google_models.json")
        result = []
        for m in catalog:
            result.append(ModelInfo(
                id=m["id"],
                name=m.get("name", m["id"]),
                provider=self.id,
                context_window=m.get("context_window", 1_000_000),
                max_output_tokens=m.get("max_output_tokens"),
                supports_tools=m.get("supports_tools", True),
                supports_vision=m.get("supports_vision", False),
                supports_thinking=m.get("supports_thinking", False),
            ))
        return result
