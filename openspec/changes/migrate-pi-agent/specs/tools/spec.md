# Tools & ExecutionEnv Spec

## ExecutionEnv Abstraction

The harness tools require a backend-independent execution environment.
This does NOT exist in the Python codebase yet.

```python
class FileMode(enum.Enum):
    """File permission modes."""
    r = "r"
    w = "w"
    # etc

class FileKind(enum.Enum):
    file = "file"
    directory = "directory"
    symlink = "symlink"

class FileError(Exception):
    code: FileErrorCode  # not_found, permission_denied, etc
    path: Optional[str]
    # etc

@dataclass
class FileInfo:
    name: str
    path: str
    kind: FileKind
    size: int
    mtime_ms: float

class FileSystem(Protocol):
    """Backend-independent filesystem capability."""
    cwd: str

    async def absolute_path(self, path: str, signal=None) -> Result[str, FileError]: ...
    async def join_path(self, parts: list[str], signal=None) -> Result[str, FileError]: ...
    async def read_text_file(self, path: str, signal=None) -> Result[str, FileError]: ...
    async def read_text_lines(self, path: str, options=None, signal=None) -> Result[list[str], FileError]: ...
    async def read_binary_file(self, path: str, signal=None) -> Result[bytes, FileError]: ...
    async def write_file(self, path: str, content: str | bytes, signal=None) -> Result[None, FileError]: ...
    async def append_file(self, path: str, content: str | bytes, signal=None) -> Result[None, FileError]: ...
    async def rename_file(self, src: str, dst: str, signal=None) -> Result[None, FileError]: ...
    async def file_info(self, path: str, signal=None) -> Result[FileInfo, FileError]: ...
    async def list_dir(self, path: str, signal=None) -> Result[list[FileInfo], FileError]: ...
    async def canonical_path(self, path: str, signal=None) -> Result[str, FileError]: ...
    async def exists(self, path: str, signal=None) -> Result[bool, FileError]: ...
    async def create_dir(self, path: str, options=None, signal=None) -> Result[None, FileError]: ...
    async def remove(self, path: str, options=None, signal=None) -> Result[None, FileError]: ...
    async def create_temp_dir(self, prefix: str = "tmp-", signal=None) -> Result[str, FileError]: ...
    async def create_temp_file(self, options=None, signal=None) -> Result[str, FileError]: ...
    async def cleanup(self) -> None: ...

class ExecutionError(Exception):
    code: ExecutionErrorCode  # aborted, timeout, shell_unavailable, etc

class ShellExecOptions:
    cwd: Optional[str] = None
    env: Optional[dict[str, str]] = None
    inherit_env: bool = True
    timeout: Optional[float] = None
    abort_signal: Optional[AbortSignal] = None
    on_stdout: Optional[Callable[[str], None]] = None
    on_stderr: Optional[Callable[[str], None]] = None

@dataclass
class ShellResult:
    stdout: str
    stderr: str
    exit_code: int

class Shell(Protocol):
    """Backend-independent shell execution capability."""
    async def exec(self, command: str, options: ShellExecOptions | None = None) -> Result[ShellResult, ExecutionError]: ...
    async def cleanup(self) -> None: ...

class ExecutionEnv(FileSystem, Shell):
    """Filesystem + shell environment used by harness tools."""
    # Concrete implementation in hi_agent/env.py using aiofiles + asyncio subprocess
```

## Concrete Implementation

```python
class NodeJSEnv(ExecutionEnv):
    """Node.js-compatible execution environment (from harness/env/nodejs.ts)."""

class AsyncFileSystem(ExecutionEnv):
    """Default async filesystem + shell using aiofiles + asyncio.subprocess."""
    # This is the implementation hi_coding_agent would use
```

## Tool Functions

Each tool is a factory function that creates an `AgentHarnessTool`:

### Bash Tool (`create_bash_tool`)

```python
class BashPrepare(TypedDict):
    """Context for bash tool — called before execution."""
    ...

def create_bash_tool(
    options: Optional[BashToolOptions] = None
) -> AgentHarnessTool:
    """Creates a bash execution tool.
    
    Features:
    - Command execution with cwd/env inheritance
    - Output truncation (lines, bytes)
    - Streaming progress updates
    - Command prefix (e.g., for sandboxing)
    - Throttled updates (100ms)
    """
```

### Read Tool (`create_read_tool`)

```python
def create_read_tool(
    options: Optional[ReadToolOptions] = None
) -> AgentHarnessTool:
    """Creates a file reading tool.
    
    Features:
    - Text files with line/range support
    - Image files (jpg, png, gif, webp, bmp) → base64
    - Output truncation (lines, bytes)
    - Continuation hints
    """
```

### Write Tool (`create_write_tool`)

```python
def create_write_tool() -> AgentHarnessTool:
    """Creates a file writing tool.
    
    Features:
    - Creates parent directories
    - Atomic writes
    """
```

### Edit Tool (`create_edit_tool`)

```python
def create_edit_tool() -> AgentHarnessTool:
    """Creates a file editing tool.
    
    Features:
    - String replacement (old_string → new_string)
    - Multiple replacements
    - Precise position tracking
    """
```

### Edit-Diff Tool (`create_edit_diff_tool`)

```python
def create_edit_diff_tool() -> AgentHarnessTool:
    """Creates a diff-based file editing tool.
    
    Features:
    - diff-match-patch for patch generation
    - Fuzzy matching for similar strings
    - Conflict detection and resolution
    """
```

### File Mutation Queue (`FileMutationQueue`)

```python
class FileMutationQueue:
    """Serializes file mutations to prevent race conditions.
    
    JS: file-mutation-queue.ts (56 lines)
    A queue that processes file write/edit operations one at a time,
    tracking the current state of each file.
    """
```

### Image Tool

```python
def detect_supported_image_mime_type(data: bytes) -> str | None:
    """Detect image type from file header bytes."""

def encode_base64(data: bytes) -> str:
    """Base64 encode for LLM image content."""
```

## Tool Execution Context

```python
class ExecutionToolContext(TypedDict):
    """Context injected into harness tools per execution."""
    env: ExecutionEnv
```

## AgentHarnessTool Type

```python
class AgentHarnessTool(AgentTool):
    """Tool executed by the harness with per-turn context resolution."""
    
    context_source: AgentHarnessToolContextSource
    # execute() receives resolved context from context_source
```

## Tool Result

```python
@dataclass
class AgentToolResult:
    """Result from a tool execution."""
    content: list[TextContent | ImageContent]
    details: Any  # arbitrary structured data for UI/logging
    usage: Optional[Usage] = None
    added_tool_names: Optional[list[str]] = None  # tools introduced by this result
    terminate: Optional[bool] = None  # hint to stop after this batch
```
