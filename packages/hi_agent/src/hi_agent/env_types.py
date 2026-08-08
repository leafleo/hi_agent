"""ExecutionEnv: backend-independent filesystem + shell abstraction."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Literal, Protocol, Optional, Union

from hi_agent.result import Result

FileKind = Literal["file", "directory", "symlink"]

FileErrorCode = Literal[
    "aborted",
    "not_found",
    "permission_denied",
    "not_directory",
    "is_directory",
    "invalid",
    "not_supported",
    "unknown",
]

ExecutionErrorCode = Literal[
    "aborted",
    "timeout",
    "shell_unavailable",
    "spawn_error",
    "callback_error",
    "unknown",
]


class FileError(Exception):
    """Filesystem operation error."""
    def __init__(
        self,
        code: FileErrorCode,
        message: str,
        path: Optional[str] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.path = path
        self.__cause__ = cause


class ExecutionError(Exception):
    """Shell execution error."""
    def __init__(
        self,
        code: ExecutionErrorCode,
        message: str,
        cause: Optional[Exception] = None,
    ) -> None:
        super().__init__(message, **({"cause": cause} if cause else {}))
        self.code = code


@dataclass
class FileInfo:
    """Metadata for a filesystem object."""
    name: str
    path: str
    kind: FileKind
    size: int
    mtime_ms: float


@dataclass
class ShellExecOptions:
    """Options for shell execution."""
    cwd: Optional[str] = None
    env: Optional[dict[str, str]] = None
    inherit_env: bool = True
    timeout: Optional[float] = None  # seconds
    abort_signal: Optional[object] = None  # asyncio.Event or similar
    on_stdout: Optional[callable] = None
    on_stderr: Optional[callable] = None


@dataclass
class ShellResult:
    """Result of a shell execution."""
    stdout: str
    stderr: str
    exit_code: int


class FileSystem(Protocol):
    """Backend-independent filesystem capability."""
    cwd: str

    async def absolute_path(self, path: str, abort_signal=None) -> Result[str, FileError]: ...
    async def join_path(self, parts: list[str], abort_signal=None) -> Result[str, FileError]: ...
    async def read_text_file(self, path: str, abort_signal=None) -> Result[str, FileError]: ...
    async def read_text_lines(self, path: str, max_lines=None, abort_signal=None) -> Result[list[str], FileError]: ...
    async def read_binary_file(self, path: str, abort_signal=None) -> Result[bytes, FileError]: ...
    async def write_file(self, path: str, content: str | bytes, abort_signal=None) -> Result[None, FileError]: ...
    async def append_file(self, path: str, content: str | bytes, abort_signal=None) -> Result[None, FileError]: ...
    async def rename_file(self, src: str, dst: str, abort_signal=None) -> Result[None, FileError]: ...
    async def file_info(self, path: str, abort_signal=None) -> Result[FileInfo, FileError]: ...
    async def list_dir(self, path: str, abort_signal=None) -> Result[list[FileInfo], FileError]: ...
    async def canonical_path(self, path: str, abort_signal=None) -> Result[str, FileError]: ...
    async def exists(self, path: str, abort_signal=None) -> Result[bool, FileError]: ...
    async def create_dir(self, path: str, recursive=True, abort_signal=None) -> Result[None, FileError]: ...
    async def remove(self, path: str, recursive=False, force=False, abort_signal=None) -> Result[None, FileError]: ...
    async def create_temp_dir(self, prefix: str = "tmp-", abort_signal=None) -> Result[str, FileError]: ...
    async def create_temp_file(self, prefix: str = "", suffix: str = "", abort_signal=None) -> Result[str, FileError]: ...
    async def cleanup(self) -> None: ...


class Shell(Protocol):
    """Backend-independent shell execution capability."""
    async def exec(self, command: str, options: Optional[ShellExecOptions] = None) -> Result[ShellResult, ExecutionError]: ...
    async def cleanup(self) -> None: ...


class ExecutionEnv(FileSystem, Shell, Protocol):
    """Filesystem + shell environment used by harness tools."""
