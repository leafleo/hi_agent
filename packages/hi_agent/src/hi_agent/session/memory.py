"""In-memory session (non-durable).

Port of pi/packages/agent/src/harness/session/memory.ts
Used for tests and ephemeral runs.
"""

from __future__ import annotations

import time
from typing import Any, Optional

from hi_agent.session.types import (
    Entry, SessionMetadata, SessionStats,
    ProvisionedEntry,
)
from hi_agent.session.uuid import uuid7
from hi_agent.result import Result, ok


class MemorySession:
    """Non-durable session that stores entries in memory.

    Provides the same interface as the JSONL-backed Session but
    without persistence to disk.
    """

    def __init__(self) -> None:
        self._entries: dict[str, Entry] = {}
        self._lanes: dict[str, list[str]] = {}  # lane -> list of entry IDs
        self._leaf: dict[str, Optional[str]] = {}  # lane -> leaf entry ID
        self._stats = SessionStats()
        self._metadata: Optional[SessionMetadata] = None

    @property
    def session_id(self) -> str:
        if self._metadata:
            return self._metadata.session_id
        sid = uuid7()
        self._metadata = SessionMetadata(
            session_id=sid,
            created_at=time.time() * 1000,
            updated_at=time.time() * 1000,
            root_entry_id="",
        )
        return sid

    async def append(self, entry: ProvisionedEntry) -> Entry:
        """Append a new entry to the session."""
        e = Entry(
            id=entry.id,
            type=entry.type,
            parent_id=entry.parent_id,
            seq=entry.seq,
            timestamp=entry.timestamp,
            lane=entry.lane,
        )
        self._entries[e.id] = e
        lane_entries = self._lanes.setdefault(e.lane, [])
        lane_entries.append(e.id)
        self._leaf[e.lane] = e.id
        self._stats.total_entries += 1
        return e

    async def get_leaf(self, lane: str) -> Optional[str]:
        return self._leaf.get(lane)

    async def get_entry(self, entry_id: str) -> Optional[Entry]:
        return self._entries.get(entry_id)

    async def get_entries(self, entry_ids: list[str]) -> list[Entry]:
        return [e for eid in entry_ids if (e := self._entries.get(eid))]

    async def get_lane_entries(self, lane: str) -> list[Entry]:
        ids = self._lanes.get(lane, [])
        return [self._entries[i] for i in ids if i in self._entries]

    async def get_leaf_entry(self, lane: str) -> Optional[Entry]:
        leaf_id = self._leaf.get(lane)
        if leaf_id:
            return self._entries.get(leaf_id)
        return None

    async def get_stats(self) -> SessionStats:
        return self._stats

    async def get_metadata(self) -> Optional[SessionMetadata]:
        return self._metadata

    async def branch(self, name: str = "") -> "MemorySession":
        """Create a branch session."""
        return MemorySession()

    async def close(self) -> None:
        pass

    async def cleanup(self) -> None:
        pass
