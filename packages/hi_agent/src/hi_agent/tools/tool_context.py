"""Tool context — execution environment for tools."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from hi_agent.env_types import ExecutionEnv


class ExecutionToolContext:
    """Filesystem and shell context required by built-in execution tools."""
    def __init__(self, env: ExecutionEnv) -> None:
        self.env = env
