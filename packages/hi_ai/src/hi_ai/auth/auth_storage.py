from __future__ import annotations

import asyncio
import inspect
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from hi_ai.auth.types import ApiKeyCredential, Credential, CredentialInfo, OAuthCredential

try:
    from filelock import FileLock

    _HAS_FILELOCK = True
except ImportError:
    _HAS_FILELOCK = False

_AUTH_FILE_MODE = 0o600
_DIR_MODE = 0o700


class FileAuthStorage:
    """文件凭证存储，~/.hi/auth.json，filelock 跨进程锁，0600 权限。"""

    def __init__(self, auth_path: str | None = None) -> None:
        if auth_path is None:
            auth_path = str(Path.home() / ".hi" / "auth.json")
        self._auth_path = str(Path(auth_path).expanduser())
        self._lock = asyncio.Lock()
        self._data: dict[str, Credential] | None = None
        self._mtime: float | None = None

    @property
    def auth_path(self) -> str:
        return self._auth_path

    def _ensure_parent_dir(self) -> None:
        parent = Path(self._auth_path).parent
        parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(parent, _DIR_MODE)
        except OSError:
            pass

    def _ensure_file_exists(self) -> None:
        path = Path(self._auth_path)
        if not path.exists():
            self._ensure_parent_dir()
            path.write_text("{}", encoding="utf-8")
            try:
                os.chmod(self._auth_path, _AUTH_FILE_MODE)
            except OSError:
                pass

    def _read_file_sync(self) -> dict[str, Credential]:
        """同步读取并解析 auth.json，malformed JSON 时保留最后有效快照。"""
        path = Path(self._auth_path)
        if not path.exists():
            return {}
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            return self._data or {}
        if not content.strip():
            return {}
        try:
            raw = json.loads(content)
        except json.JSONDecodeError:
            # malformed JSON: 保留最后有效内存快照
            return self._data or {}
        if not isinstance(raw, dict):
            return self._data or {}

        result: dict[str, Credential] = {}
        for provider_id, entry in raw.items():
            if not isinstance(entry, dict):
                continue
            cred_type = entry.get("type")
            if cred_type == "oauth":
                result[provider_id] = OAuthCredential(
                    access=entry.get("access", ""),
                    refresh=entry.get("refresh", ""),
                    expires=entry.get("expires", 0.0),
                )
            else:
                result[provider_id] = ApiKeyCredential(
                    key=entry.get("key"),
                    env=entry.get("env"),
                )
        return result

    def _write_file_sync(self, data: dict[str, Credential]) -> None:
        self._ensure_parent_dir()
        self._ensure_file_exists()
        raw: dict[str, Any] = {}
        for provider_id, cred in data.items():
            raw[provider_id] = cred.model_dump()
        content = json.dumps(raw, indent=2, ensure_ascii=False)
        Path(self._auth_path).write_text(content, encoding="utf-8")
        try:
            os.chmod(self._auth_path, _AUTH_FILE_MODE)
        except OSError:
            pass

    def _get_mtime(self) -> float | None:
        try:
            return Path(self._auth_path).stat().st_mtime
        except OSError:
            return None

    def _needs_reload(self) -> bool:
        if self._data is None:
            return True
        return self._get_mtime() != self._mtime
        return False

    async def _load(self) -> dict[str, Credential]:
        if not self._needs_reload():
            return self._data  # type: ignore[return-value]
        data = await asyncio.to_thread(self._read_file_sync)
        self._data = data
        self._mtime = self._get_mtime()
        return data

    def _get_lock_path(self) -> str:
        return self._auth_path + ".lock"

    async def read(self, provider_id: str) -> Credential | None:
        async with self._lock:
            data = await self._load()
            return data.get(provider_id)

    async def list(self) -> list[CredentialInfo]:
        async with self._lock:
            data = await self._load()
            return [
                CredentialInfo(provider_id=pid, type=cred.type)
                for pid, cred in data.items()
            ]

    async def modify(
        self,
        provider_id: str,
        fn: Callable[[Credential | None], Any],
    ) -> Credential | None:
        async with self._lock:
            data = await self._load()
            current = data.get(provider_id)
            result = fn(current)
            if inspect.isawaitable(result):
                result = await result
            if result is not None:
                data[provider_id] = result
            else:
                data.pop(provider_id, None)

            # 用 filelock 做跨进程写入
            lock_path = self._get_lock_path()
            await asyncio.to_thread(self._write_with_filelock, data, lock_path)

            self._data = data
            self._mtime = self._get_mtime()
            return result or current

    def _write_with_filelock(self, data: dict[str, Credential], lock_path: str) -> None:
        if _HAS_FILELOCK:
            with FileLock(lock_path, timeout=30):
                self._write_file_sync(data)
        else:
            self._write_file_sync(data)

    async def delete(self, provider_id: str) -> None:
        async def remove(_: Credential | None) -> Credential | None:
            return None

        await self.modify(provider_id, remove)
