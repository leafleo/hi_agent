"""File mutation queue — serializes file operations to prevent races."""

from __future__ import annotations

import asyncio
from typing import Optional


class FileMutationQueue:
    """Serializes file mutations to prevent race conditions.

    All file write/edit operations go through this queue, ensuring
    atomic and ordered file modifications.
    """

    def __init__(self) -> None:
        self._queue: asyncio.Queue = asyncio.Queue()
        self._current_state: dict[str, str] = {}  # path -> current known state
        self._pending: dict[str, bool] = {}  # path -> pending flag

    async def enqueue(self, path: str, operation: callable) -> Any:
        """Enqueue a file mutation operation."""
        future = asyncio.Future()
        await self._queue.put((path, operation, future))
        return await future

    async def process(self) -> None:
        """Process queued mutations."""
        while not self._queue.empty():
            path, operation, future = await self._queue.get()
            try:
                result = await operation(path, self._current_state.get(path))
                self._current_state[path] = result
                future.set_result(result)
            except Exception as e:
                future.set_exception(e)
            finally:
                self._pending.pop(path, None)
                self._queue.task_done()

    @property
    def current_state(self) -> dict[str, str]:
        return dict(self._current_state)

    def has_pending(self, path: str) -> bool:
        return self._pending.get(path, False)

    async def drain(self) -> None:
        """Process all pending mutations."""
        await self.process()

    async def close(self) -> None:
        """Close the queue."""
        await self.drain()
