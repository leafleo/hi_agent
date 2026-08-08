"""AgentHarnessTool types and context sources."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, TypeVar, Union, Generic, Callable

from hi_ai.models import Tool, Usage

from hi_agent.types import AgentContext
from hi_agent.env_types import ExecutionEnv

TContext = TypeVar("TContext")
TDetails = TypeVar("TDetails")


@dataclass
class AgentToolResult(Generic[TDetails]):
    """Result returned from agent tool execution."""
    content: list[Any]  # list[TextContent | ImageContent]
    details: TDetails
    usage: Optional[Usage] = None
    added_tool_names: Optional[list[str]] = None
    terminate: Optional[bool] = None


@dataclass
class ToolExecutionResult:
    """Result of a single tool execution within the harness."""
    tool_call_id: str
    result: AgentToolResult


class AgentHarnessTool(Generic[TContext, TDetails]):
    """Tool definition used by AgentHarness with context injection.

    Unlike hi_ai.Tool which has execute(toolCallId, params), this extends
    with context resolution and update callbacks.
    """

    def __init__(
        self,
        name: str,
        label: str,
        description: str,
        parameters: dict[str, Any],
        *,
        prepare_arguments: Optional[Callable[[Any], dict]] = None,
        execute: Callable[..., Any],
        execution_mode: Optional[str] = None,
        context_source: Optional[Union[TContext, Callable[[], Union[TContext, Any]]]] = None,
    ) -> None:
        self.name = name
        self.label = label
        self.description = description
        self.parameters = parameters
        self.prepare_arguments = prepare_arguments
        self.execute = execute
        self.execution_mode = execution_mode
        self.context_source = context_source


AgentHarnessToolContextSource = Union[TContext, Callable[[], Union[TContext, Any]]]
