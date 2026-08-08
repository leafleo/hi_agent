from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict


class ThinkingFormat(str, Enum):
    """OpenAI 兼容 provider 的 thinking 参数格式。"""

    OPENAI = "openai"
    OPENROUTER = "openrouter"
    DEEPSEEK = "deepseek"
    TOGETHER = "together"
    BASETEN = "baseten"
    ZAI = "zai"
    QWEN = "qwen"
    CHAT_TEMPLATE = "chat-template"
    QWEN_CHAT_TEMPLATE = "qwen-chat-template"
    STRING_THINKING = "string-thinking"
    ANT_LING = "ant-ling"


class OpenAICompletionsCompat(BaseModel):
    """OpenAI Completions API 兼容配置。

    控制 OpenAI 兼容 provider 的行为差异。
    初期实现核心字段，其余按需添加。
    """

    model_config = ConfigDict(use_enum_values=True)

    supports_store: bool | None = None
    supports_developer_role: bool | None = None
    supports_reasoning_effort: bool | None = None
    supports_usage_in_streaming: bool | None = None
    supports_finish_reason: bool | None = None
    max_tokens_field: str | None = None  # "max_completion_tokens" | "max_tokens"
    requires_tool_result_name: bool | None = None
    requires_assistant_after_tool_result: bool | None = None
    requires_thinking_as_text: bool | None = None
    thinking_format: ThinkingFormat | None = None
    supports_strict_mode: bool | None = None
    cache_control_format: str | None = None  # "anthropic" 等
    send_session_affinity_headers: bool | None = None
    supports_long_cache_retention: bool | None = None


class OpenAIResponsesCompat(BaseModel):
    """OpenAI Responses API 兼容配置。"""

    model_config = ConfigDict(use_enum_values=True)

    supports_developer_role: bool | None = None
    supports_strict_mode: bool | None = None
    supports_openai_grammar_tools: bool | None = None
    supports_tool_search: bool | None = None
    supports_explicit_prompt_cache_mode: bool | None = None
    supports_long_cache_retention: bool | None = None


class AnthropicMessagesCompat(BaseModel):
    """Anthropic Messages API 兼容配置。"""

    model_config = ConfigDict(use_enum_values=True)

    supports_eager_tool_input_streaming: bool | None = None
    supports_long_cache_retention: bool | None = None
    send_session_affinity_headers: bool | None = None
    supports_cache_control_on_tools: bool | None = None
    supports_temperature: bool | None = None
    force_adaptive_thinking: bool | None = None
    allow_empty_signature: bool | None = None
    supports_strict_tools: bool | None = None
    supports_tool_references: bool | None = None


class BedrockCompat(BaseModel):
    """AWS Bedrock 兼容配置。"""

    model_config = ConfigDict(use_enum_values=True)

    supports_strict_mode: bool | None = None


def compat_from_dict(data: dict[str, Any], api_type: str) -> Any:
    """根据 api_type 创建对应的 compat 模型。"""
    if api_type in ("openai-completions", "openai_completions"):
        return OpenAICompletionsCompat(**data)
    if api_type in ("openai-responses", "openai_responses", "azure-openai-responses"):
        return OpenAIResponsesCompat(**data)
    if api_type in ("anthropic-messages", "anthropic_messages", "anthropic"):
        return AnthropicMessagesCompat(**data)
    if api_type in ("bedrock-converse-stream", "bedrock"):
        return BedrockCompat(**data)
    return None
