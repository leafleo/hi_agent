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
    import boto3
    from botocore.config import Config as BotoConfig
    from botocore.exceptions import ClientError, NoCredentialsError

    _HAS_BOTO3 = True
except ImportError:  # pragma: no cover
    boto3 = None
    BotoConfig = None
    ClientError = Exception
    NoCredentialsError = Exception
    _HAS_BOTO3 = False


def _get_attr(obj: Any, key: str, default: Any = None) -> Any:
    if hasattr(obj, key):
        return getattr(obj, key)
    if isinstance(obj, dict):
        return obj.get(key, default)
    return default


def _message_to_bedrock(message: Any) -> dict[str, Any] | None:
    role = _get_attr(message, "role", "user")
    content = _get_attr(message, "content", "")

    if role == "assistant":
        blocks: list[dict[str, Any]] = []
        items = content if isinstance(content, list) else [content]
        for item in items:
            if isinstance(item, TextContent):
                blocks.append({"text": item.text})
        tool_calls = _get_attr(message, "tool_calls")
        if tool_calls:
            for tc in tool_calls:
                blocks.append({
                    "toolUse": {
                        "toolUseId": tc.id,
                        "name": tc.name,
                        "input": tc.arguments,
                    }
                })
        return {"role": "assistant", "content": blocks}
    if role == "tool":
        result_text = content if isinstance(content, str) else ""
        return {
            "role": "user",
            "content": [
                {
                    "toolResult": {
                        "toolUseId": _get_attr(message, "tool_call_id", ""),
                        "content": [{"text": result_text}],
                        "status": "error" if _get_attr(message, "is_error", False) else "success",
                    }
                }
            ],
        }
    if isinstance(content, str):
        return {"role": "user", "content": [{"text": content}]}
    blocks = []
    for item in content:
        if isinstance(item, TextContent):
            blocks.append({"text": item.text})
    return {"role": "user", "content": blocks}


def _tool_to_bedrock(tool: Tool) -> dict[str, Any]:
    return {
        "toolSpec": {
            "name": tool.name,
            "description": tool.description,
            "inputSchema": {"json": tool.parameters},
        }
    }


class BedrockProvider(BaseProvider):
    id = "bedrock"
    name = "AWS Bedrock"
    provider_type = ProviderType.BEDROCK
    api_type = ApiType.BEDROCK

    def __init__(self, config: ProviderSettings | None = None) -> None:
        super().__init__(config)
        self._client = None
        self._region = config.region if config else "us-east-1"

    def _get_client(self) -> Any:
        if not _HAS_BOTO3:
            raise ProviderError(
                "boto3 package is not installed. Install it with: pip install boto3"
            )
        if self._client is None:
            kwargs: dict[str, Any] = {
                "service_name": "bedrock-runtime",
                "region_name": self._region,
            }
            if self.config.api_key and self.config.extra.get("aws_secret_key"):
                kwargs["aws_access_key_id"] = self.config.api_key
                kwargs["aws_secret_access_key"] = self.config.extra["aws_secret_key"]
                if self.config.extra.get("aws_session_token"):
                    kwargs["aws_session_token"] = self.config.extra["aws_session_token"]
            if self.config.base_url:
                kwargs["endpoint_url"] = self.config.base_url
            if self.config.timeout:
                kwargs["config"] = BotoConfig(
                    read_timeout=self.config.timeout,
                    connect_timeout=self.config.timeout,
                )
            self._client = boto3.client(**kwargs)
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

        bedrock_messages: list[dict[str, Any]] = []
        for msg in messages:
            converted = _message_to_bedrock(msg)
            if converted:
                bedrock_messages.append(converted)

        system_blocks = []
        if system_prompt:
            system_blocks.append({"text": system_prompt})

        inference_config: dict[str, Any] = {}
        if options.temperature is not None:
            inference_config["temperature"] = options.temperature
        if options.max_tokens is not None:
            inference_config["maxTokens"] = options.max_tokens
        if options.top_p is not None:
            inference_config["topP"] = options.top_p
        if options.stop_sequences:
            inference_config["stopSequences"] = options.stop_sequences

        additional_fields: dict[str, Any] = {}
        if options.top_k is not None:
            additional_fields["inferenceConfig"] = {
                "topK": options.top_k,
            }

        tool_config = None
        if tools:
            tool_config = {
                "tools": [_tool_to_bedrock(t) for t in tools],
            }

        request: dict[str, Any] = {
            "modelId": model,
            "messages": bedrock_messages,
        }
        if system_blocks:
            request["system"] = system_blocks
        if inference_config:
            request["inferenceConfig"] = inference_config
        if tool_config:
            request["toolConfig"] = tool_config
        if additional_fields:
            request["additionalModelRequestFields"] = additional_fields

        client = self._get_client()
        text_started = False

        try:
            import asyncio

            def _call() -> Any:
                return client.converse_stream(**request)

            response = await asyncio.to_thread(_call)
            stream = response["stream"]

            for event in stream:
                if "messageStart" in event:
                    pass
                if "contentBlockStart" in event:
                    block = event["contentBlockStart"]
                    start = block.get("start", {})
                    if "toolUse" in start:
                        tu = start["toolUse"]
                        call_id = tu.get("toolUseId", "")
                        name = tu.get("name", "")
                        assembler.start_tool_call(call_id, name)
                        yield ToolCallStartEvent(
                            content_index=block.get("contentBlockIndex", 0),
                            tool_call_id=call_id,
                            tool_name=name,
                        )
                if "contentBlockDelta" in event:
                    block = event["contentBlockDelta"]
                    delta = block.get("delta", {})
                    idx = block.get("contentBlockIndex", 0)
                    if "text" in delta:
                        if not text_started:
                            text_started = True
                            yield TextStartEvent(content_index=idx)
                        text = delta["text"]
                        assembler.add_text(text)
                        yield TextDeltaEvent(content_index=idx, delta=text)
                    if "toolUse" in delta:
                        tu_delta = delta["toolUse"]
                        input_delta = tu_delta.get("input", "")
                        for call_id in list(assembler._tool_calls.keys()):
                            assembler.append_tool_arguments(call_id, input_delta)
                if "contentBlockStop" in event:
                    idx = event["contentBlockStop"].get("contentBlockIndex", 0)
                    if text_started:
                        yield TextEndEvent(content_index=idx)
                        text_started = False
                    for call_id, tc_info in list(assembler._tool_calls.items()):
                        raw_args = "".join(tc_info["arguments_parts"])
                        try:
                            args = json.loads(raw_args) if raw_args.strip() else {}
                        except json.JSONDecodeError:
                            try:
                                from hi_ai.json_repair import repair_json
                                args = json.loads(repair_json(raw_args))
                            except Exception:
                                args = {"_raw": raw_args}
                        tc = ToolCall(id=call_id, name=tc_info["name"], arguments=args)
                        yield ToolCallEndEvent(content_index=idx, tool_call=tc)
                if "messageStop" in event:
                    reason = event["messageStop"].get("stopReason", "end_turn")
                    reason_map = {
                        "end_turn": StopReason.END_TURN,
                        "tool_use": StopReason.TOOL_USE,
                        "max_tokens": StopReason.MAX_TOKENS,
                        "stop_sequence": StopReason.STOP_SEQUENCE,
                        "content_filtered": StopReason.REFUSAL,
                    }
                    assembler.set_stop_reason(
                        reason_map.get(reason, StopReason.END_TURN)
                    )
                if "metadata" in event:
                    meta = event["metadata"]
                    usage_data = meta.get("usage", {})
                    assembler.add_usage(Usage(
                        input_tokens=usage_data.get("inputTokens", 0),
                        output_tokens=usage_data.get("outputTokens", 0),
                    ))
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code", "")
            msg = str(e)
            if "401" in code or "403" in code or "UnrecognizedClient" in code:
                raise AuthenticationError(msg, provider="bedrock") from e
            if "429" in code or "Throttling" in code:
                raise RateLimitError(msg, provider="bedrock") from e
            if "400" in code or "Validation" in code:
                raise InvalidRequestError(msg, provider="bedrock") from e
            if "500" in code or "503" in code:
                raise ServerError(msg, provider="bedrock") from e
            raise ProviderError(msg, provider="bedrock") from e
        except NoCredentialsError as e:
            raise AuthenticationError(
                "AWS credentials not found", provider="bedrock"
            ) from e

        final = assembler.build()
        yield DoneEvent(message=final, stop_reason=final.stop_reason or StopReason.END_TURN)

    def get_models(self) -> list[ModelInfo]:
        catalog = self._load_model_catalog("bedrock_models.json")
        result = []
        for m in catalog:
            result.append(ModelInfo(
                id=m["id"],
                name=m.get("name", m["id"]),
                provider=self.id,
                context_window=m.get("context_window", 200000),
                max_output_tokens=m.get("max_output_tokens"),
                supports_tools=m.get("supports_tools", True),
                supports_vision=m.get("supports_vision", False),
                supports_thinking=m.get("supports_thinking", False),
            ))
        return result
