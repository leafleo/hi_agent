"""Shell output formatting utilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from hi_agent.utils.truncate import format_size, TruncationResult


@dataclass
class ShellOutput:
    """Formatted shell output."""
    stdout: str
    stderr: str
    exit_code: int
    truncated: bool = False
    truncation_info: Optional[TruncationResult] = None
    full_output_path: Optional[str] = None
    duration_ms: Optional[float] = None


def format_shell_error(exit_code: int, stderr: str) -> str:
    """Format error output for tool result."""
    if exit_code == 0:
        return ""

    lines = stderr.strip().split("\n") if stderr.strip() else []
    if lines:
        return f"Command failed with code {exit_code}: " + "; ".join(lines)
    return f"Command failed with code {exit_code}"


def truncate_shell_output(
    stdout: str,
    stderr: str,
    max_bytes: int = 8192,
    max_lines: int = 200,
) -> tuple[str, str, bool, Optional[str]]:
    """Truncate shell output to fit within byte/line limits."""
    from hi_agent.utils.truncate import truncate_head

    stdout_result = truncate_head(stdout, max_bytes, max_lines)
    stderr_result = truncate_head(stderr, max_bytes, max_lines)

    truncated = stdout_result.truncated or stderr_result.truncated
    truncated_by = stdout_result.truncated_by or stderr_result.truncated_by

    return stdout_result.content, stderr_result.content, truncated, truncated_by


def detect_shell_timeout(stderr: str, exit_code: int) -> bool:
    """Detect if an error was caused by a timeout."""
    if exit_code == 124:
        return True
    if "timeout" in stderr.lower() or "timed out" in stderr.lower():
        return True
    return False
