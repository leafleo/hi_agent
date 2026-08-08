from __future__ import annotations

from enum import Enum
from typing import Annotated, Any, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class Role(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"
    SYSTEM = "system"
    DEVELOPER = "developer"


class StopReason(str, Enum):
    END_TURN = "end_turn"
    TOOL_USE = "tool_use"
    MAX_TOKENS = "max_tokens"
    STOP_SEQUENCE = "stop_sequence"
    REFUSAL = "refusal"
    ERROR = "error"


class ThinkingLevel(str, Enum):
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ApiType(str, Enum):
    OPENAI_RESPONSES = "openai_responses"
    OPENAI_COMPLETIONS = "openai_completions"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    BEDROCK = "bedrock"
    MISTRAL = "mistral"
    CUSTOM = "custom"


class ProviderType(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    BEDROCK = "bedrock"
    MISTRAL = "mistral"
    CUSTOM = "custom"


class AuthType(str, Enum):
    API_KEY = "api_key"
    OAUTH = "oauth"
    NONE = "none"


class ImageSourceType(str, Enum):
    URL = "url"
    BASE64 = "base64"
    FILE = "file"


class ImageSource(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    type: ImageSourceType = ImageSourceType.URL
    url: str | None = None
    media_type: str | None = None
    data: str | None = None


class TextContent(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    type: Literal["text"] = "text"
    text: str


class ThinkingContent(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    type: Literal["thinking"] = "thinking"
    thinking: str
    signature: str | None = None


class ImageContent(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    type: Literal["image"] = "image"
    source: ImageSource


Content = Annotated[
    TextContent | ThinkingContent | ImageContent,
    Field(discriminator="type"),
]


class ToolCall(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class Usage(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_tokens
            + self.cache_write_tokens
            + self.reasoning_tokens
        )

    def __add__(self, other: Usage) -> Usage:
        if not isinstance(other, Usage):
            return NotImplemented
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens + other.cache_write_tokens,
            reasoning_tokens=self.reasoning_tokens + other.reasoning_tokens,
        )


class ModelCostTier(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    up_to_tokens: int | None = None
    input_cost_per_million: float
    output_cost_per_million: float
    cache_read_cost_per_million: float = 0.0
    cache_write_cost_per_million: float = 0.0


class ModelCost(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    tiers: list[ModelCostTier] = Field(default_factory=list)

    def _select_tier(self, input_tokens: int) -> ModelCostTier:
        if not self.tiers:
            return ModelCostTier(
                input_cost_per_million=0.0,
                output_cost_per_million=0.0,
            )
        for tier in self.tiers:
            if tier.up_to_tokens is None or input_tokens <= tier.up_to_tokens:
                return tier
        return self.tiers[-1]

    def calculate(self, usage: Usage) -> CostBreakdown:
        tier = self._select_tier(usage.input_tokens)
        input_cost = (usage.input_tokens / 1_000_000) * tier.input_cost_per_million
        output_cost = (usage.output_tokens / 1_000_000) * tier.output_cost_per_million
        cache_read_cost = (
            (usage.cache_read_tokens / 1_000_000) * tier.cache_read_cost_per_million
        )
        cache_write_cost = (
            (usage.cache_write_tokens / 1_000_000) * tier.cache_write_cost_per_million
        )
        return CostBreakdown(
            input_cost=round(input_cost, 6),
            output_cost=round(output_cost, 6),
            cache_read_cost=round(cache_read_cost, 6),
            cache_write_cost=round(cache_write_cost, 6),
        )


class CostBreakdown(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    input_cost: float = 0.0
    output_cost: float = 0.0
    cache_read_cost: float = 0.0
    cache_write_cost: float = 0.0

    @property
    def total_cost(self) -> float:
        return round(
            self.input_cost
            + self.output_cost
            + self.cache_read_cost
            + self.cache_write_cost,
            6,
        )


class AuthConfig(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    type: AuthType = AuthType.API_KEY
    api_key: str | None = None
    token: str | None = None


class ModelConfig(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str
    name: str
    provider: str
    api: ApiType
    base_url: str | None = None
    context_window: int = 128_000
    max_tokens: int | None = None
    cost: ModelCost | None = None
    supports_tools: bool = True
    supports_vision: bool = False
    supports_thinking: bool = False
    reasoning: bool = False
    thinking_level_map: dict[str, int] | None = None
    deprecated: bool = False
    compat: dict[str, Any] | None = None


class ProviderConfig(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str
    name: str
    auth: AuthConfig = Field(default_factory=lambda: AuthConfig())
    base_url: str | None = None
    models: list[ModelConfig] = Field(default_factory=list)


class UserMessage(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    role: Literal["user"] = "user"
    content: str | list[Content]
    name: str | None = None


class AssistantMessage(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    role: Literal["assistant"] = "assistant"
    content: list[Content] = Field(default_factory=list)
    tool_calls: list[ToolCall] = Field(default_factory=list)
    stop_reason: StopReason | None = None
    usage: Usage | None = None
    model: str | None = None

    def get_text(self) -> str:
        parts: list[str] = []
        for c in self.content:
            if isinstance(c, TextContent) or (
                isinstance(c, dict) and c.get("type") == "text"
            ):
                parts.append(c.text if isinstance(c, TextContent) else c["text"])
        return "".join(parts)


class ToolResultMessage(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    role: Literal["tool"] = "tool"
    tool_call_id: str
    tool_name: str
    content: str | list[Content]
    is_error: bool = False


Message = Annotated[
    UserMessage | AssistantMessage | ToolResultMessage,
    Field(discriminator="role"),
]


class _EventBase(BaseModel):
    model_config = ConfigDict(use_enum_values=True)


class TextStartEvent(_EventBase):
    type: Literal["text_start"] = "text_start"
    content_index: int = 0


class TextDeltaEvent(_EventBase):
    type: Literal["text_delta"] = "text_delta"
    content_index: int = 0
    delta: str


class TextEndEvent(_EventBase):
    type: Literal["text_end"] = "text_end"
    content_index: int = 0


class ThinkingStartEvent(_EventBase):
    type: Literal["thinking_start"] = "thinking_start"
    content_index: int = 0
    signature: str | None = None


class ThinkingDeltaEvent(_EventBase):
    type: Literal["thinking_delta"] = "thinking_delta"
    content_index: int = 0
    delta: str


class ThinkingEndEvent(_EventBase):
    type: Literal["thinking_end"] = "thinking_end"
    content_index: int = 0


class ToolCallStartEvent(_EventBase):
    type: Literal["tool_call_start"] = "tool_call_start"
    content_index: int
    tool_call_id: str
    tool_name: str


class ToolCallDeltaEvent(_EventBase):
    type: Literal["tool_call_delta"] = "tool_call_delta"
    content_index: int
    tool_call_id: str
    delta: str


class ToolCallEndEvent(_EventBase):
    type: Literal["tool_call_end"] = "tool_call_end"
    content_index: int
    tool_call: ToolCall


class DoneEvent(_EventBase):
    type: Literal["done"] = "done"
    message: AssistantMessage
    stop_reason: StopReason = StopReason.END_TURN


class ErrorEvent(_EventBase):
    type: Literal["error"] = "error"
    error_message: str
    error_type: str | None = None
    retryable: bool = False


Event = Annotated[
    TextStartEvent | TextDeltaEvent | TextEndEvent | ThinkingStartEvent | ThinkingDeltaEvent | ThinkingEndEvent | ToolCallStartEvent | ToolCallDeltaEvent | ToolCallEndEvent | DoneEvent | ErrorEvent,
    Field(discriminator="type"),
]


class Tool(BaseModel):
    model_config = ConfigDict(use_enum_values=True, arbitrary_types_allowed=True)

    name: str
    description: str
    parameters: dict[str, Any]

    @classmethod
    def from_pydantic(
        cls,
        model_class: type[BaseModel],
        *,
        name: str,
        description: str,
    ) -> Tool:
        schema = model_class.model_json_schema()
        schema.pop("title", None)
        return cls(name=name, description=description, parameters=schema)


class RequestOptions(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    temperature: float | None = None
    max_tokens: int | None = None
    top_p: float | None = None
    top_k: int | None = None
    stop_sequences: list[str] | None = None
    thinking: ThinkingLevel | None = None
    thinking_budget: int | None = None
    reasoning_effort: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    timeout: float | None = None
    max_retries: int | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class Context(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    system_prompt: str | None = None
    messages: list[Any] = Field(default_factory=list)
    tools: list[Tool] = Field(default_factory=list)
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    top_p: float | None = None
    stop_sequences: list[str] | None = None
    thinking: ThinkingLevel | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelInfo(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str
    name: str
    provider: str
    context_window: int
    max_output_tokens: int | None = None
    supports_tools: bool = True
    supports_vision: bool = False
    supports_thinking: bool = False


class StreamChunk(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    type: str
    data: dict[str, Any] = Field(default_factory=dict)


class ProviderResponse(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    message: AssistantMessage
    usage: Usage | None = None
    raw: dict[str, Any] | None = None


def content_from_text(text: str) -> list[Content]:
    return [TextContent(text=text)]


def user_message(text: str, *, images: list[ImageContent] | None = None) -> UserMessage:
    content: list[Content] = [TextContent(text=text)]
    if images:
        content.extend(images)
    return UserMessage(content=content)


def assistant_message(
    text: str = "",
    *,
    tool_calls: list[ToolCall] | None = None,
    stop_reason: StopReason | None = None,
    usage: Usage | None = None,
) -> AssistantMessage:
    content: list[Content] = []
    if text:
        content.append(TextContent(text=text))
    return AssistantMessage(
        content=content,
        tool_calls=tool_calls or [],
        stop_reason=stop_reason,
        usage=usage,
    )


def tool_result_message(
    tool_call_id: str,
    tool_name: str,
    result: str | list[Content],
    *,
    is_error: bool = False,
) -> ToolResultMessage:
    return ToolResultMessage(
        tool_call_id=tool_call_id,
        tool_name=tool_name,
        content=result,
        is_error=is_error,
    )
