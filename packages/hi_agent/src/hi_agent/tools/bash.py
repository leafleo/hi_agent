"""Bash execution tool."""

from __future__ import annotations

import asyncio
import os
from typing import Any, Optional

from hi_agent.tools.tool_context import ExecutionToolContext
from hi_agent.utils.truncate import DEFAULT_MAX_BYTES, DEFAULT_MAX_LINES, truncate_head, format_size, TruncationResult
from hi_agent.env_types import ShellExecOptions, ShellResult, ExecutionError, ExecutionErrorCode
from hi_agent.harness.types import AgentHarnessTool, AgentToolResult

MAX_TIMEOUT_SECONDS = 2_147_483_647 / 1000
BASH_UPDATE_THROTTLE_MS = 100

bash_schema = {
    "type": "object",
    "properties": {
        "command": {"type": "string", "description": "Bash command to execute"},
        "timeout": {"type": "number", "description": "Timeout in seconds (optional, no default)"}
    },
    "required": ["command"],
}


class BashToolDetails:
    truncation: Optional[TruncationResult] = None
    full_output_path: Optional[str] = None


class BashExecution:
    command: str
    cwd: str
    env: dict[str, str]
    inherit_env: bool


class BashToolOptions:
    command_prefix: Optional[str] = None
    prepare: Optional[callable] = None


def create_bash_tool(
    options: Optional[BashToolOptions] = None,
) -> AgentHarnessTool:
    """Creates a bash execution tool.

    Features:
    - Command execution with cwd/env inheritance
    - Output truncation (lines, bytes)
    - Streaming progress updates
    - Command prefix (e.g., for sandboxing)
    - Throttled updates
    """

    opt = options or BashToolOptions()

    async def execute(
        tool_call_id: str,
        params: dict,
        signal: Optional[asyncio.Event],
        on_update: Optional[callable],
        context: ExecutionToolContext,
    ) -> AgentToolResult:
        command = params.get("command", "")
        timeout = params.get("timeout")

        # Validate timeout
        if timeout is not None:
            if not isinstance(timeout, (int, float)) or timeout <= 0:
                raise ValueError("Invalid timeout: must be a finite number of seconds")
            if timeout > MAX_TIMEOUT_SECONDS:
                raise ValueError(f"Invalid timeout: maximum is {MAX_TIMEOUT_SECONDS} seconds")

        # Apply command prefix
        if opt.command_prefix:
            command = f"{opt.command_prefix} {command}"

        # Run command
        env = context.env
        exec_opts = ShellExecOptions(
            timeout=timeout,
            abort_signal=signal,
            on_stdout=lambda chunk: _emit_progress(chunk, on_update) if on_update else None,
            on_stderr=lambda chunk: _emit_progress(chunk, on_update) if on_update else None,
        )

        result = await env.exec(command, exec_opts)
        if not result.ok:
            raise result.error

        shell_result = result.value

        # Truncate output
        from hi_agent.utils.truncate import truncate_head
        truncated = False
        truncation_info = None

        stdout_trunc = truncate_head(shell_result.stdout)
        if stdout_trunc.truncated:
            truncated = True
            truncation_info = stdout_trunc

        content = [{
            "type": "text",
            "text": stdout_trunc.content,
        }]

        if shell_result.stderr:
            stderr_trunc = truncate_head(shell_result.stderr)
            content.append({
                "type": "text",
                "text": stderr_trunc.content,
            })

        if shell_result.exit_code != 0:
            content.append({
                "type": "text",
                "text": f"\nCommand exited with code {shell_result.exit_code}",
            })

        details = BashToolDetails()
        if truncation_info:
            details.truncation = truncation_info

        return AgentToolResult(
            content=content,
            details=details,
        )

    return AgentHarnessTool(
        name="bash",
        label="bash",
        description=f"Execute a bash command. Output truncated to {DEFAULT_MAX_LINES} lines or {format_size(DEFAULT_MAX_BYTES)} (whichever is hit first). Timeout optional (no default).",
        parameters=bash_schema,
        execute=execute,
    )


def _emit_progress(chunk: str, on_update: Optional[callable]) -> None:
    """Emit progress update, throttled."""
    if on_update:
        on_update({
            "content": [{"type": "text", "text": chunk}],
            "details": None,
        })
