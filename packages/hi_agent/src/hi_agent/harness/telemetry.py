"""Telemetry context and span types for harness operations."""

from __future__ import annotations

from typing import Any, Optional


# Simplified telemetry — uses Python logging with contextvars
import logging

logger = logging.getLogger("hi_agent")


class TelemetryContext:
    """Context for telemetry/spans.

    Simplified Python equivalent of pi-telemetry's memory-based context.
    """

    def __init__(self) -> None:
        self._attrs: dict[str, Any] = {}

    def set_attribute(self, key: str, value: Any) -> None:
        self._attrs[key] = value

    def get_attribute(self, key: str) -> Optional[Any]:
        return self._attrs.get(key)

    @property
    def attributes(self) -> dict[str, Any]:
        return dict(self._attrs)


NOOP_TELEMETRY_CONTEXT = TelemetryContext()


class InMemoryTelemetryContext(TelemetryContext):
    """In-memory telemetry context."""

    def __init__(self) -> None:
        super().__init__()


# Telemetry span names
AGENT_START = "agent.start"
AGENT_END = "agent.end"
TURN_START = "turn.start"
TURN_END = "turn.end"
TOOL_EXECUTION = "tool.execution"
COMPACTION = "compaction"
SESSION_READ = "session.read"
SESSION_WRITE = "session.write"
