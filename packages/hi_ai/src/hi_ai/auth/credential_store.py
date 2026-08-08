from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable
from typing import Any

from hi_ai.auth.types import Credential, CredentialInfo


class InMemoryCredentialStore:
    """内存凭证存储，per-provider asyncio.Lock 序列化 modify。"""

    def __init__(self) -> None:
        self._credentials: dict[str, Credential] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _get_lock(self, provider_id: str) -> asyncio.Lock:
        if provider_id not in self._locks:
            self._locks[provider_id] = asyncio.Lock()
        return self._locks[provider_id]

    async def read(self, provider_id: str) -> Credential | None:
        return self._credentials.get(provider_id)

    async def list(self) -> list[CredentialInfo]:
        return [
            CredentialInfo(provider_id=pid, type=cred.type)
            for pid, cred in self._credentials.items()
        ]

    async def modify(
        self,
        provider_id: str,
        fn: Callable[[Credential | None], Any],
    ) -> Credential | None:
        async with self._get_lock(provider_id):
            current = self._credentials.get(provider_id)
            result = fn(current)
            if inspect.isawaitable(result):
                result = await result
            if result is not None:
                self._credentials[provider_id] = result
            return result or current

    async def delete(self, provider_id: str) -> None:
        async with self._get_lock(provider_id):
            self._credentials.pop(provider_id, None)
