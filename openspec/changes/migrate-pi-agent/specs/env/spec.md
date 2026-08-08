# ExecutionEnv Spec

## Overview

The harness tools require a backend-independent execution environment that abstracts
filesystem and shell operations. This abstraction does NOT exist in the Python codebase yet.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    ExecutionEnv                          │
│                    (extends FileSystem + Shell)         │
├─────────────────────────────────────────────────────────┤
│  FileSystem Protocol     │  Shell Protocol              │
│  - readTextFile          │  - exec(cmd, opts)          │
│  - readBinaryFile        │  - cwd                      │
│  - writeFile             │  - cleanup                   │
│  - appendFile            │                              │
│  - renameFile            │                              │
│  - fileInfo              │                              │
│  - listDir               │                              │
│  - canonicalPath         │                              │
│  - exists                │                              │
│  - createDir             │                              │
│  - remove                │                              │
│  - createTempDir         │                              │
│  - createTempFile        │                              │
│  - cleanup               │                              │
└─────────────────────────────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────────────────────┐
│  Concrete Implementations                                  │
├─────────────────────────────────────────────────────────┤
│  AsyncFileSystem (hi_agent/env.py)                     │
│  - Uses aiofiles for file ops                          │
│  - Uses asyncio.subprocess for shell                   │
│  - filelock for concurrency safety                     │
│                                                        │
│  NodeJSEnv (optional)                                  │
│  - For environments that need Node.js                  │
└─────────────────────────────────────────────────────────┘
```

## Result Pattern

All filesystem/shell operations return `Result[T, E]` instead of throwing:

```python
@dataclass
class Result(Generic[T, E]):
    ok: bool
    value: Optional[T] = None  # set when ok=True
    error: Optional[E] = None   # set when ok=False

    def is_ok(self) -> bool: ...
    def is_err(self) -> bool: ...
```

This matches the JS `Result<TValue, TError>` pattern and allows graceful error handling
without exceptions.

## Error Types

```python
class FileError(Exception):
    code: FileErrorCode  # not_found, permission_denied, not_directory, 
                         # is_directory, invalid, not_supported, unknown
    path: Optional[str]

class ExecutionError(Exception):
    code: ExecutionErrorCode  # aborted, timeout, shell_unavailable, 
                               # spawn_error, callback_error, unknown

FileErrorCode = Literal[
    "aborted", "not_found", "permission_denied", "not_directory",
    "is_directory", "invalid", "not_supported", "unknown",
]

ExecutionErrorCode = Literal[
    "aborted", "timeout", "shell_unavailable", "spawn_error",
    "callback_error", "unknown",
]
```

## Filesystem API

Each method takes an optional `AbortSignal` for cancellation:

```python
class FileSystem(Protocol):
    cwd: str

    async def absolute_path(self, path: str) -> Result[str, FileError]: ...
    async def join_path(self, parts: list[str]) -> Result[str, FileError]: ...
    async def read_text_file(self, path: str) -> Result[str, FileError]: ...
    async def read_binary_file(self, path: str) -> Result[bytes, FileError]: ...
    async def read_text_lines(self, path: str, max_lines: int | None = None) -> Result[list[str], FileError]: ...
    async def write_file(self, path: str, content: str | bytes) -> Result[None, FileError]: ...
    async def append_file(self, path: str, content: str | bytes) -> Result[None, FileError]: ...
    async def rename_file(self, src: str, dst: str) -> Result[None, FileError]: ...
    async def file_info(self, path: str) -> Result[FileInfo, FileError]: ...
    async def list_dir(self, path: str) -> Result[list[FileInfo], FileError]: ...
    async def canonical_path(self, path: str) -> Result[str, FileError]: ...
    async def exists(self, path: str) -> Result[bool, FileError]: ...
    async def create_dir(self, path: str, recursive: bool = True) -> Result[None, FileError]: ...
    async def remove(self, path: str, recursive: bool = False, force: bool = False) -> Result[None, FileError]: ...
    async def create_temp_dir(self, prefix: str = "tmp-") -> Result[str, FileError]: ...
    async def create_temp_file(self, prefix: str = "", suffix: str = "") -> Result[str, FileError]: ...
    async def cleanup(self) -> None: ...
```

## Shell API

```python
@dataclass
class ShellExecOptions:
    cwd: Optional[str] = None
    env: Optional[dict[str, str]] = None
    inherit_env: bool = True
    timeout: Optional[float] = None  # seconds
    abort_signal: Optional[asyncio.Event] = None
    on_stdout: Optional[Callable[[str], None]] = None
    on_stderr: Optional[Callable[[str], None]] = None

@dataclass
class ShellResult:
    stdout: str
    stderr: str
    exit_code: int

class Shell(Protocol):
    async def exec(self, command: str, options: ShellExecOptions | None = None) -> Result[ShellResult, ExecutionError]: ...
    async def cleanup(self) -> None: ...
```

## Python Implementation

```python
class AsyncFileSystem:
    """Concrete implementation using aiofiles + asyncio."""

    def __init__(self, cwd: str) -> None:
        self.cwd = cwd
        self._filelocks: dict[str, Any] = {}  # per-path locks

    async def read_text_file(self, path: str) -> Result[str, FileError]:
        # Uses aiofiles, resolves relative to self.cwd
        # Returns err(FileError) on failure
        ...

    async def exec(self, command: str, options: ShellExecOptions | None = None) -> Result[ShellResult, ExecutionError]:
        # Uses asyncio.create_subprocess_shell
        # Respects timeout via asyncio.wait_for
        # Supports on_stdout/on_stderr streaming callbacks
        ...
```

## Integration with hi_coding_agent

The existing `hi_coding_agent` tools (bash, read, write, edit) currently use raw
`subprocess` and `aiofiles` calls. The harness tools wrap the same capabilities
behind the ExecutionEnv protocol.

**Question**: Should `hi_coding_agent` provide its own ExecutionEnv implementation,
or have the tools use the shared `AsyncFileSystem` directly?

**Likely answer**: `hi_coding_agent` should register its concrete tools against
`AgentHarnessTool` interface, using the shared `AsyncFileSystem` as the env.
