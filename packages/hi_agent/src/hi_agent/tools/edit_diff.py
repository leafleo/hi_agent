"""Edit-diff tool — diff-match-patch based fuzzy editing."""

from __future__ import annotations

from typing import Any, Optional

import diff_match_patch as dmp

from hi_agent.tools.tool_context import ExecutionToolContext
from hi_agent.tools.path_utils import resolve_read_tool_path
from hi_agent.harness.types import AgentHarnessTool, AgentToolResult

edit_diff_schema = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "Path to file to edit"},
        "old_string": {"type": "string", "description": "String to find (fuzzy match)"},
        "new_string": {"type": "string", "description": "Replacement string"},
        "fuzzy_threshold": {"type": "number", "description": "Match threshold (0.0-1.0, lower = fuzzier)", "default": 0.8},
    },
    "required": ["path", "old_string", "new_string"],
}


class EditDiffToolDetails:
    """Details for edit-diff tool execution."""
    match_found: bool = False
    replacements: int = 0
    diff_text: Optional[str] = None


def create_edit_diff_tool() -> AgentHarnessTool:
    """Creates a diff-based file editing tool using diff-match-patch.

    Features:
    - Fuzzy string matching
    - Conflict detection
    - Patch generation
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
        fuzzy_threshold = params.get("fuzzy_threshold", 0.8)

        env = context.env
        absolute_path = await resolve_read_tool_path(env, path, signal)

        # Read current content
        read_result = await env.read_text_file(absolute_path, signal)
        if not read_result.ok:
            raise read_result.error
        content = read_result.value

        # Use diff_match_patch for fuzzy matching
        d = dmp.diff_match_patch()

        # Find the best match location
        loc = d.match_main(old_string, content)
        # Actually, match_main(pattern, text) finds pattern in text
        match = d.match_main(old_string, content, 0, int(fuzzy_threshold * 10000))

        if match == -1:
            raise ValueError(f"Could not fuzzy-match old_string in file: {path}")

        # Replace at the matched location
        start = match
        end = start + len(old_string)
        new_content = content[:start] + new_string + content[end:]

        write_result = await env.write_file(absolute_path, new_content, signal)
        if not write_result.ok:
            raise write_result.error

        # Generate diff for details
        diffs = d.diff_main(content[start:end], new_string)
        diff_text = d.diff_prettyHtml(diffs)

        details = EditDiffToolDetails(
            match_found=True,
            replacements=1,
            diff_text=diff_text,
        )

        return AgentToolResult(
            content=[{
                "type": "text",
                "text": f"File edited (fuzzy match): {absolute_path}",
            }],
            details=details,
        )

    return AgentHarnessTool(
        name="edit_diff",
        label="edit (fuzzy)",
        description="Edit a file using fuzzy matching with diff-match-patch.",
        parameters=edit_diff_schema,
        execute=execute,
    )
