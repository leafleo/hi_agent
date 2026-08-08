"""Agent state management."""

from __future__ import annotations

from typing import Any, Optional

from hi_ai.models import ModelConfig

from hi_agent.types import AgentMessage, ThinkingLevel

DEFAULT_MODEL = ModelConfig(
    id="unknown",
    name="unknown",
    provider="unknown",
    api="custom",
)

DEFAULT_THINKING_LEVEL: ThinkingLevel = None


class AgentState:
    """Mutable agent runtime state.

    NOT a pydantic model — frequent mutations with copy-on-assign
    semantics for tools and messages arrays.
    """

    def __init__(
        self,
        *,
        system_prompt: str = "",
        model: ModelConfig = DEFAULT_MODEL,
        thinking_level: ThinkingLevel = DEFAULT_THINKING_LEVEL,
        tools: list[Any] | None = None,
        messages: list[AgentMessage] | None = None,
    ) -> None:
        self._system_prompt = system_prompt
        self._model = model
        self._thinking_level = thinking_level
        self._tools: list[Any] = list(tools) if tools else []
        self._messages: list[AgentMessage] = list(messages) if messages else []
        self.is_streaming: bool = False
        self.streaming_message: Optional[Any] = None
        self.pending_tool_calls: set[str] = set()
        self.error_message: Optional[str] = None

    @property
    def system_prompt(self) -> str:
        return self._system_prompt

    @system_prompt.setter
    def system_prompt(self, value: str) -> None:
        self._system_prompt = value

    @property
    def model(self) -> ModelConfig:
        return self._model

    @model.setter
    def model(self, value: ModelConfig) -> None:
        self._model = value

    @property
    def thinking_level(self) -> ThinkingLevel:
        return self._thinking_level

    @thinking_level.setter
    def thinking_level(self, value: ThinkingLevel) -> None:
        self._thinking_level = value

    @property
    def tools(self) -> list[Any]:
        return self._tools

    @tools.setter
    def tools(self, value: list[Any]) -> None:
        self._tools = list(value)

    @property
    def messages(self) -> list[AgentMessage]:
        return self._messages

    @messages.setter
    def messages(self, value: list[AgentMessage]) -> None:
        self._messages = list(value)


EMPTY_USAGE = {
    "input": 0,
    "output": 0,
    "cacheRead": 0,
    "cacheWrite": 0,
    "totalTokens": 0,
    "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": 0},
}
