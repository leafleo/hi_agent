"""AsyncFileSystem — concrete ExecutionEnv using aiofiles + asyncio subprocess."""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from pathlib import Path

import aiofiles

from hi_agent.env_types import (
    FileInfo, FileError, FileKind, FileSystem, FileErrorCode,
    ShellExecOptions, ShellResult, ExecutionError,
)
from hi_agent.result import Result, ok, err


class AsyncFileSystem(FileSystem):
    """Concrete async filesystem + shell implementation.

    Uses aiofiles for file operations and asyncio for subprocess execution.
    All operations return Result[T, FileError] and never raise.
    """

    def __init__(self, cwd: str | None = None) -> None:
        self.cwd = cwd or os.getcwd()

    def _resolve(self, path: str) -> str:
        """Resolve a path relative to cwd."""
        p = Path(path)
        if not p.is_absolute():
            p = Path(self.cwd) / p
        return str(p.resolve())

    async def absolute_path(self, path: str, abort_signal=None) -> Result[str, FileError]:
        try:
            return ok(self._resolve(path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def join_path(self, parts: list[str], abort_signal=None) -> Result[str, FileError]:
        try:
            joined = str(Path(*parts))
            if not os.path.isabs(joined):
                joined = str(Path(self.cwd) / joined)
            return ok(joined)
        except Exception as e:
            return err(FileError("invalid", str(e)))

    async def read_text_file(self, path: str, abort_signal=None) -> Result[str, FileError]:
        try:
            real_path = self._resolve(path)
            async with aiofiles.open(real_path, mode="r", encoding="utf-8") as f:
                content = await f.read()
            return ok(content)
        except FileNotFoundError:
            return err(FileError("not_found", f"File not found: {path}", path=path))
        except PermissionError:
            return err(FileError("permission_denied", f"Permission denied: {path}", path=path))
        except IsADirectoryError:
            return err(FileError("is_directory", f"Is a directory: {path}", path=path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def read_text_lines(
        self, path: str, max_lines: int | None = None, abort_signal=None
    ) -> Result[list[str], FileError]:
        try:
            real_path = self._resolve(path)
            lines: list[str] = []
            async with aiofiles.open(real_path, mode="r", encoding="utf-8") as f:
                async for line in f:
                    lines.append(line.rstrip("\n"))
                    if max_lines is not None and len(lines) >= max_lines:
                        break
            return ok(lines)
        except FileNotFoundError:
            return err(FileError("not_found", f"File not found: {path}", path=path))
        except PermissionError:
            return err(FileError("permission_denied", f"Permission denied: {path}", path=path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def read_binary_file(self, path: str, abort_signal=None) -> Result[bytes, FileError]:
        try:
            real_path = self._resolve(path)
            async with aiofiles.open(real_path, mode="rb") as f:
                content = await f.read()
            return ok(content)
        except FileNotFoundError:
            return err(FileError("not_found", f"File not found: {path}", path=path))
        except PermissionError:
            return err(FileError("permission_denied", f"Permission denied: {path}", path=path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def write_file(self, path: str, content: str | bytes, abort_signal=None) -> Result[None, FileError]:
        try:
            real_path = self._resolve(path)
            os.makedirs(os.path.dirname(real_path), exist_ok=True)
            mode = "wb" if isinstance(content, bytes) else "w"
            encoding = None if isinstance(content, bytes) else "utf-8"
            async with aiofiles.open(real_path, mode=mode, encoding=encoding) as f:
                await f.write(content)
            return ok(None)
        except PermissionError:
            return err(FileError("permission_denied", f"Permission denied: {path}", path=path))
        except IsADirectoryError:
            return err(FileError("is_directory", f"Is a directory: {path}", path=path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def append_file(self, path: str, content: str | bytes, abort_signal=None) -> Result[None, FileError]:
        try:
            real_path = self._resolve(path)
            os.makedirs(os.path.dirname(real_path), exist_ok=True)
            mode = "ab" if isinstance(content, bytes) else "a"
            encoding = None if isinstance(content, bytes) else "utf-8"
            async with aiofiles.open(real_path, mode=mode, encoding=encoding) as f:
                await f.write(content)
            return ok(None)
        except PermissionError:
            return err(FileError("permission_denied", f"Permission denied: {path}", path=path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def rename_file(self, src: str, dst: str, abort_signal=None) -> Result[None, FileError]:
        try:
            src_path = self._resolve(src)
            dst_path = self._resolve(dst)
            os.rename(src_path, dst_path)
            return ok(None)
        except FileNotFoundError:
            return err(FileError("not_found", f"Source not found: {src}", path=src))
        except PermissionError:
            return err(FileError("permission_denied", f"Permission denied: {src}", path=src))
        except Exception as e:
            return err(FileError("unknown", str(e)))

    async def file_info(self, path: str, abort_signal=None) -> Result[FileInfo, FileError]:
        try:
            real_path = self._resolve(path)
            stat = os.stat(real_path)
            if os.path.islink(real_path):
                kind: FileKind = "symlink"
            elif os.path.isdir(real_path):
                kind = "directory"
            elif os.path.isfile(real_path):
                kind = "file"
            else:
                kind = "file"

            return ok(FileInfo(
                name=os.path.basename(real_path),
                path=real_path,
                kind=kind,
                size=stat.st_size,
                mtime_ms=stat.st_mtime * 1000,
            ))
        except FileNotFoundError:
            return err(FileError("not_found", f"Not found: {path}", path=path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def list_dir(self, path: str, abort_signal=None) -> Result[list[FileInfo], FileError]:
        try:
            real_path = self._resolve(path)
            entries = []
            for entry in os.listdir(real_path):
                full_path = os.path.join(real_path, entry)
                stat = os.stat(full_path)
                if os.path.islink(full_path):
                    kind: FileKind = "symlink"
                elif os.path.isdir(full_path):
                    kind = "directory"
                else:
                    kind = "file"
                entries.append(FileInfo(
                    name=entry,
                    path=full_path,
                    kind=kind,
                    size=stat.st_size,
                    mtime_ms=stat.st_mtime * 1000,
                ))
            return ok(entries)
        except FileNotFoundError:
            return err(FileError("not_found", f"Directory not found: {path}", path=path))
        except NotADirectoryError:
            return err(FileError("not_directory", f"Not a directory: {path}", path=path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def canonical_path(self, path: str, abort_signal=None) -> Result[str, FileError]:
        try:
            real_path = self._resolve(path)
            return ok(os.path.realpath(real_path))
        except FileNotFoundError:
            return err(FileError("not_found", f"Not found: {path}", path=path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def exists(self, path: str, abort_signal=None) -> Result[bool, FileError]:
        try:
            real_path = self._resolve(path)
            return ok(os.path.exists(real_path))
        except Exception as e:
            return err(FileError("unknown", str(e), path=path, cause=e))

    async def create_dir(self, path: str, recursive: bool = True, abort_signal=None) -> Result[None, FileError]:
        try:
            real_path = self._resolve(path)
            os.makedirs(real_path, exist_ok=recursive)
            return ok(None)
        except Exception as e:
            return err(FileError("unknown", str(e)))

    async def remove(self, path: str, recursive: bool = False, force: bool = False, abort_signal=None) -> Result[None, FileError]:
        try:
            real_path = self._resolve(path)
            if recursive:
                shutil.rmtree(real_path, ignore_errors=force)
            else:
                os.remove(real_path)
            return ok(None)
        except FileNotFoundError:
            if force:
                return ok(None)
            return err(FileError("not_found", f"Not found: {path}", path=path))
        except Exception as e:
            return err(FileError("unknown", str(e)))

    async def create_temp_dir(self, prefix: str = "tmp-", abort_signal=None) -> Result[str, FileError]:
        try:
            tempdir = tempfile.mkdtemp(prefix=prefix)
            return ok(tempdir)
        except Exception as e:
            return err(FileError("unknown", str(e)))

    async def create_temp_file(self, prefix: str = "", suffix: str = "", abort_signal=None) -> Result[str, FileError]:
        try:
            fd, path = tempfile.mkstemp(prefix=prefix, suffix=suffix)
            os.close(fd)
            return ok(path)
        except Exception as e:
            return err(FileError("unknown", str(e)))

    async def cleanup(self) -> None:
        """Best-effort cleanup of resources."""
        pass

    # Shell implementation
    from hi_agent.env_types import ShellExecOptions, ShellResult, ExecutionError, ExecutionErrorCode

    async def exec(self, command: str, options: ShellExecOptions | None = None) -> Result[ShellResult, ExecutionError]:
        opts = options or ShellExecOptions()
        cwd = opts.cwd or self.cwd
        env = os.environ.copy()
        if opts.inherit_env:
            if opts.env:
                env.update(opts.env)
        else:
            env = opts.env or {}

        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                cwd=cwd,
                env=env,
                stdout=asyncio.subprocess.PIPE if not opts.on_stdout else asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE if not opts.on_stderr else asyncio.subprocess.PIPE,
            )

            try:
                stdout_b, stderr_b = await asyncio.wait_for(
                    proc.communicate(), timeout=opts.timeout
                )
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                return err(ExecutionError("timeout", f"Command timed out after {opts.timeout}s"))

            stdout = stdout_b.decode("utf-8", errors="replace")
            stderr = stderr_b.decode("utf-8", errors="replace")

            # Stream output if callbacks provided
            if opts.on_stdout and stdout:
                for chunk in stdout.split("\n"):
                    if chunk:
                        opts.on_stdout(chunk)
            if opts.on_stderr and stderr:
                for chunk in stderr.split("\n"):
                    if chunk:
                        opts.on_stderr(chunk)

            return ok(ShellResult(
                stdout=stdout,
                stderr=stderr,
                exit_code=proc.returncode or 0,
            ))
        except FileNotFoundError as e:
            return err(ExecutionError("spawn_error", str(e), cause=e))
        except Exception as e:
            return err(ExecutionError("unknown", str(e), cause=e))
