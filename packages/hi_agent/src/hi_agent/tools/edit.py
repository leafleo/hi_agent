"""Edit file tool — string replacement based editing."""

from __future__ import annotations

from typing import Any, Optional

import diff_match_patch

from hi_agent.tools.tool_context import ExecutionToolContext
from hi_agent.tools.path_utils import resolve_read_tool_path
from hi_agent.harness.types import AgentHarnessTool, AgentToolResult

edit_schema = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "Path to the file to edit"},
        "old_string": {"type": "string", "description": "String to replace"},
        "new_string": {"type": "string", "description": "Replacement string"},
        "multi_replace": {"type": "boolean", "description": "If true, replace all occurrences"},
    },
    "required": ["path", "old_string", "new_string"],
}


class EditToolDetails:
    replacements: int = 0
    old_length: int = 0
    new_length: int = 0


def create_edit_tool() -> AgentHarnessTool:
    """Creates a file editing tool.

    Features:
    - String replacement (old_string → new_string)
    - Multiple replacements
    - Precise match detection
    """

    async def execute(
        tool_call_id: str,
        params: dict,
        signal: Optional[Any],
        on_update: Optional[callable],
        context: ExecutionToolContext,
    ) -> AgentToolResult:
        path = params.get("path", "")
        old_string = params.get("old_string", "")
        new_string = params.get("new_string", "")
        multi_replace = params.get("multi_replace", False)

        env = context.env
        absolute_path = await resolve_read_tool_path(env, path, signal)

        # Read current content
        read_result = await env.read_text_file(absolute_path, signal)
        if not read_result.ok:
            raise read_result.error
        content = read_result.value

        if old_string not in content:
            raise ValueError(f"old_string not found in file: {path}")

        if not multi_replace:
            # Verify unique match
            count = content.count(old_string)
            if count > 1:
                raise ValueError(
                    f"old_string found {count} times in file. "
                    f"Use multi_replace=true to replace all."
                )

        replacements = content.count(old_string) if multi_replace else 1
        new_content = content.replace(old_string, new_string) if multi_replace else (
            content.replace(old_string, new_string, 1)
        )

        write_result = await env.write_file(absolute_path, new_content, signal)
        if not write_result.ok:
            raise write_result.error

        details = EditToolDetails(
            replacements=replacements,
            old_length=len(old_string),
            new_length=len(new_string),
        )

        return AgentToolResult(
            content=[{
                "type": "text",
                "text": f"File edited: {absolute_path} ({replacements} replacement(s))",
            }],
            details=details,
        )

    return AgentHarnessTool(
        name="edit",
        label="edit",
        description="Edit a file by replacing old_string with new_string.",
        parameters=edit_schema,
        execute=execute,
    )
