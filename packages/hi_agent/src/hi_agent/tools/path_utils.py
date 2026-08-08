"""Path resolution utilities for tools."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from hi_agent.result import Result, ok, err, get_or_throw
from hi_agent.env_types import FileSystem, FileError


async def resolve_read_tool_path(
    env: FileSystem, path: str, signal=None,
) -> str:
    """Resolve a read tool path, returning absolute path."""
    result = await env.absolute_path(path, signal)
    if not result.ok:
        raise result.error
    return result.value


async def resolve_write_tool_path(
    env: FileSystem, path: str, signal=None,
) -> str:
    """Resolve a write tool path, creating parent directories."""
    result = await env.absolute_path(path, signal)
    if not result.ok:
        raise result.error
    abs_path = result.value
    # Ensure parent directory exists
    parent = str(Path(abs_path).parent)
    if parent:
        dir_result = await env.create_dir(parent, recursive=True, abort_signal=signal)
        if not dir_result.ok:
            raise dir_result.error
    return abs_path
