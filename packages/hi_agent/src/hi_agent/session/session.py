"""Session — durable session management with branching.

Port of pi/packages/agent/src/harness/session/session.ts
"""

from __future__ import annotations

import time
from typing import Any, Optional

from hi_agent.session.types import (
    Entry, EntryType, SessionMetadata, SessionStats,
    ProvisionedEntry, BranchBounds,
)
from hi_agent.session.state import SessionState
from hi_agent.session.uuid import uuid7
from hi_agent.result import Result, ok, err
from hi_agent.session.jsonl_storage import SessionStorage
from hi_agent.session.reducer import reduce_lane_state, LaneState


class Session:
    """Durable session with branching and persistence.

    Manages a DAG of entries persisted as JSONL, with lane-based
    concurrency and crash recovery via the reducer.
    """

    def __init__(self, storage: SessionStorage) -> None:
        self._storage = storage
        self._entries_cache: dict[str, Entry] = {}
        self._loaded = False

    @property
    def storage(self) -> SessionStorage:
        return self._storage

    async def append(self, entry: ProvisionedEntry) -> Entry:
        """Append a new entry to the session."""
        e = Entry(
            id=entry.id or uuid7(),
            type=entry.type,
            parent_id=entry.parent_id,
            seq=entry.seq,
            timestamp=entry.timestamp,
            lane=entry.lane,
            message=entry.message,
            summary=entry.summary,
            tokens_before=entry.tokens_before,
            retained_tail=entry.retained_tail,
            details=entry.details,
            from_id=entry.from_id,
        )
        await self._storage.append(e)
        self._entries_cache[e.id] = e
        return e

    async def append_batch(self, entries: list[Entry]) -> list[Entry]:
        """Append multiple entries atomically."""
        await self._storage.append_batch(entries)
        for e in entries:
            self._entries_cache[e.id] = e
        return entries

    async def get_entry(self, entry_id: str) -> Optional[Entry]:
        """Get a single entry by ID."""
        if entry_id in self._entries_cache:
            return self._entries_cache[entry_id]
        data = await self._storage.read()
        entry = data.get(entry_id)
        if entry:
            self._entries_cache[entry_id] = entry
        return entry

    async def get_entries(self, entry_ids: list[str]) -> list[Entry]:
        """Get multiple entries by ID."""
        data = await self._storage.read()
        return [e for eid in entry_ids if (e := data.get(eid))]

    async def get_lane_state(self, lane: str) -> LaneState:
        """Get reconstructed lane state via reducer."""
        data = await self._storage.read()
        return reduce_lane_state(lane, list(data.values()))

    async def get_leaf(self, lane: str) -> Optional[str]:
        """Get the leaf entry ID for a lane."""
        data = await self._storage.read()
        lane_entries = [e for e in data.values() if e.lane == lane]
        if not lane_entries:
            return None
        # Find the entry with the highest seq
        return max(lane_entries, key=lambda e: e.timestamp).id

    async def get_leaf_entry(self, lane: str) -> Optional[Entry]:
        leaf_id = await self.get_leaf(lane)
        if leaf_id:
            return await self.get_entry(leaf_id)
        return None

    async def branch(self, from_lane: str, name: str = "") -> BranchBounds:
        """Create a new branch from an existing lane."""
        leaf_id = await self.get_leaf(from_lane)
        branch_id = name or uuid7()
        return BranchBounds(
            branch_id=branch_id,
            parent_id=leaf_id or "",
            leaf_id=branch_id,
        )

    async def get_stats(self) -> SessionStats:
        """Get session statistics."""
        data = await self._storage.read()
        stats = SessionStats(
            total_entries=len(data),
            lane_count=len(set(e.lane for e in data.values())),
        )
        return stats

    async def get_metadata(self) -> SessionMetadata:
        """Get session metadata."""
        return SessionMetadata(
            session_id=self._storage.path.stem,
            created_at=0.0,
            updated_at=time.time() * 1000,
            root_entry_id="",
            lanes=[e.lane for e in (await self._storage.read()).values()],
        )

    async def snapshot(self, lane: str) -> SessionState:
        """Create a state snapshot of a lane."""
        data = await self._storage.read()
        lane_entries = [e for e in data.values() if e.lane == lane]
        leaf_id = await self.get_leaf(lane)
        return SessionState(
            lane=lane,
            leaf_id=leaf_id,
            entries=lane_entries,
            stats=await self.get_stats(),
            metadata=await self.get_metadata(),
        )

    async def close(self) -> None:
        await self._storage.cleanup()

    async def cleanup(self) -> None:
        await self._storage.cleanup()
