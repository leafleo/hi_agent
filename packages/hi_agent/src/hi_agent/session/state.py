"""Session state snapshots."""

from __future__ import annotations

from typing import Any, Optional

from hi_agent.session.types import Entry, SessionMetadata, SessionStats


class SessionState:
    """Serialized state snapshot of a session lane."""

    def __init__(
        self,
        lane: str,
        leaf_id: Optional[str] = None,
        leaf_entry: Optional[Entry] = None,
        entries: Optional[list[Entry]] = None,
        stats: Optional[SessionStats] = None,
        metadata: Optional[SessionMetadata] = None,
    ) -> None:
        self.lane = lane
        self.leaf_id = leaf_id
        self.leaf_entry = leaf_entry
        self.entries = entries or []
        self.stats = stats or SessionStats()
        self.metadata = metadata

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "lane": self.lane,
            "leafId": self.leaf_id,
            "entries": [self._entry_to_dict(e) if e else None for e in self.entries],
            "stats": self._stats_to_dict(),
            "metadata": self._metadata_to_dict() if self.metadata else None,
        }

    def _entry_to_dict(self, entry: Entry) -> dict:
        return {
            "id": entry.id,
            "type": entry.type,
            "parentId": entry.parent_id,
            "seq": entry.seq,
            "timestamp": entry.timestamp,
            "lane": entry.lane,
        }

    def _stats_to_dict(self) -> dict:
        if not self.stats:
            return {}
        return {
            "totalEntries": self.stats.total_entries,
            "totalTokens": self.stats.total_tokens,
            "totalCost": self.stats.total_cost,
            "laneCount": self.stats.lane_count,
            "compactionCount": self.stats.compaction_count,
            "branchCount": self.stats.branch_count,
        }

    def _metadata_to_dict(self) -> dict:
        if not self.metadata:
            return {}
        return {
            "sessionId": self.metadata.session_id,
            "createdAt": self.metadata.created_at,
            "updatedAt": self.metadata.updated_at,
            "rootEntryId": self.metadata.root_entry_id,
            "lanes": self.metadata.lanes,
        }
