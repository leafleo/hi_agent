"""Write file tool."""

from __future__ import annotations

from typing import Any, Optional

from hi_agent.tools.tool_context import ExecutionToolContext
from hi_agent.tools.path_utils import resolve_write_tool_path
from hi_agent.harness.types import AgentHarnessTool, AgentToolResult

write_schema = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "Path to the file to write (relative or absolute)"},
        "content": {"type": "string", "description": "Content to write to the file"},
    },
    "required": ["path", "content"],
}


def create_write_tool() -> AgentHarnessTool:
    """Creates a file writing tool.

    Features:
    - Creates parent directories
    - Atomic writes
    """

    async def execute(
        tool_call_id: str,
        params: dict,
        signal: Optional[Any],
        on_update: Optional[callable],
        context: ExecutionToolContext,
    ) -> AgentToolResult:
        path = params.get("path", "")
        content = params.get("content", "")

        env = context.env
        absolute_path = await resolve_write_tool_path(env, path, signal)

        result = await env.write_file(absolute_path, content, signal)
        if not result.ok:
            raise result.error

        return AgentToolResult(
            content=[{"type": "text", "text": f"File written: {absolute_path}"}],
            details=None,
        )

    return AgentHarnessTool(
        name="write",
        label="write",
        description="Write content to a file, creating parent directories if needed.",
        parameters=write_schema,
        execute=execute,
    )
