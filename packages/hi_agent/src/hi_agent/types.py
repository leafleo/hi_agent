from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Generic, Literal, Optional, Protocol, TypeVar, Union

from hi_ai.models import (
    AssistantMessage,
    Content,
    ImageContent,
    Message,
    ModelConfig,
    TextContent,
    ThinkingContent,
    ToolCall,
    ToolResultMessage,
    Usage,
)

ThinkingLevel = Optional[str]

ToolExecutionMode = Literal["sequential", "parallel"]
QueueMode = Literal["all", "one-at-a-time"]

AgentMessage = Message

TDetails = TypeVar("TDetails")
T = TypeVar("T")


class AgentToolResult(Generic[T]):
    """Result produced by a tool execution."""

    content: list[Union[TextContent, ImageContent]]
    details: Any
    usage: Optional[Usage] = None
    added_tool_names: Optional[list[str]] = None
    terminate: Optional[bool] = None


# --- Custom message types (declared in messages.py via declaration merging) ---
# In Python, we use a Protocol-based extensibility approach instead.

class CustomAgentMessage(Protocol):
    """Base protocol for custom agent messages."""
    role: str
    timestamp: float


# --- Before/After Tool Call ---

class BeforeToolCallResult:
    """Result returned from beforeToolCall hook."""
    def __init__(
        self,
        block: bool = False,
        reason: Optional[str] = None,
        terminate: bool = False,
    ) -> None:
        self.block = block
        self.reason = reason
        self.terminate = terminate


class BeforeToolCallContext:
    """Context passed to beforeToolCall."""
    def __init__(
        self,
        assistant_message: AssistantMessage,
        tool_call: ToolCall,
        args: Any,
        context: "AgentContext",
    ) -> None:
        self.assistant_message = assistant_message
        self.tool_call = tool_call
        self.args = args
        self.context = context


AfterToolCallResult = Optional[dict[str, Any]]

class AfterToolCallContext:
    """Context passed to afterToolCall."""
    def __init__(
        self,
        assistant_message: AssistantMessage,
        tool_call: ToolCall,
        args: Any,
        result: AgentToolResult,
        is_error: bool,
        context: "AgentContext",
    ) -> None:
        self.assistant_message = assistant_message
        self.tool_call = tool_call
        self.args = args
        self.result = result
        self.is_error = is_error
        self.context = context


# --- Turn lifecycle ---

class ShouldStopAfterTurnContext:
    """Context passed to shouldStopAfterTurn."""
    def __init__(
        self,
        message: AssistantMessage,
        tool_results: list[ToolResultMessage],
        context: "AgentContext",
        new_messages: list[AgentMessage],
    ) -> None:
        self.message = message
        self.tool_results = tool_results
        self.context = context
        self.new_messages = new_messages


class AgentLoopTurnUpdate:
    """Replacement runtime state for next turn."""
    def __init__(
        self,
        context: Optional["AgentContext"] = None,
        model: Optional[ModelConfig] = None,
        thinking_level: Optional[ThinkingLevel] = None,
    ) -> None:
        self.context = context
        self.model = model
        self.thinking_level = thinking_level


PrepareNextTurnContext = ShouldStopAfterTurnContext


# --- AgentContext ---

class AgentContext:
    """Snapshot of context passed to the provider."""
    def __init__(
        self,
        system_prompt: str,
        messages: list[AgentMessage],
        tools: Optional[list["AgentTool"]] = None,
        env: Optional[Any] = None,
    ) -> None:
        self.system_prompt = system_prompt
        self.messages = messages
        self.tools = tools
        self.env = env


# --- AgentLoopConfig ---

class AgentLoopConfig:
    """Configuration for an agent loop run."""
    def __init__(
        self,
        *,
        model: ModelConfig,
        convert_to_llm: Callable[[list[AgentMessage]], Awaitable[list[Message]]],
        transform_context: Optional[Callable[[list[AgentMessage], Any], Awaitable[list[AgentMessage]]]] = None,
        get_api_key: Optional[Callable[[str], Awaitable[Optional[str]]]] = None,
        should_stop_after_turn: Optional[Callable[[ShouldStopAfterTurnContext], Awaitable[bool]]] = None,
        prepare_next_turn: Optional[Callable[[PrepareNextTurnContext], Awaitable[Optional[AgentLoopTurnUpdate]]]] = None,
        get_steering_messages: Optional[Callable[[], Awaitable[list[AgentMessage]]]] = None,
        get_follow_up_messages: Optional[Callable[[], Awaitable[list[AgentMessage]]]] = None,
        tool_execution: ToolExecutionMode = "parallel",
        before_tool_call: Optional[Callable[[BeforeToolCallContext, Optional[Any]], Awaitable[Optional[BeforeToolCallResult]]]] = None,
        after_tool_call: Optional[Callable[[AfterToolCallContext, Optional[Any]], Awaitable[AfterToolCallResult]]] = None,
        # Request options
        transport: Optional[str] = None,
        timeout_ms: Optional[int] = None,
        max_retries: Optional[int] = None,
        max_retry_delay_ms: Optional[int] = None,
        headers: Optional[dict[str, str]] = None,
        metadata: Optional[dict[str, Any]] = None,
        cache_retention: Optional[str] = None,
        api_key: Optional[str] = None,
        signal: Optional[Any] = None,
        reasoning: Optional[ThinkingLevel] = None,
        max_turns: Optional[int] = None,
    ) -> None:
        self.model = model
        self.convert_to_llm = convert_to_llm
        self.transform_context = transform_context
        self.get_api_key = get_api_key
        self.should_stop_after_turn = should_stop_after_turn
        self.prepare_next_turn = prepare_next_turn
        self.get_steering_messages = get_steering_messages
        self.get_follow_up_messages = get_follow_up_messages
        self.tool_execution = tool_execution
        self.before_tool_call = before_tool_call
        self.after_tool_call = after_tool_call
        self.transport = transport
        self.timeout_ms = timeout_ms
        self.max_retries = max_retries
        self.max_retry_delay_ms = max_retry_delay_ms
        self.headers = headers
        self.metadata = metadata
        self.cache_retention = cache_retention
        self.api_key = api_key
        self.signal = signal
        self.reasoning = reasoning
        self.max_turns = max_turns


StreamFn = Callable[
    [ModelConfig, AgentContext, Optional[dict]],
    Any  # returns AsyncGenerator[Event, None]
]


AgentEventSink = Callable[[dict], Awaitable[None]]


# --- AgentEvent ---

from typing import Literal


# Using dict-based events for flexibility, matching the JS discriminated union
AgentEvent = dict[str, Any]
