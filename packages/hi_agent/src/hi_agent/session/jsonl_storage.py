"""Session persistence via JSONL files.

Port of pi/packages/agent/src/harness/session/jsonl/storage.ts
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from filelock import FileLock

from hi_agent.env_types import FileSystem, FileError
from hi_agent.result import Result, ok, err
from hi_agent.session.types import (
    Entry, LaneRecord, SessionMetadata, SessionStats,
    ProvisionedEntry,
)


class SessionStorage:
    """JSONL-based session storage with filelock concurrency.

    Mirrors the JS JsonlStorage class — appends records as JSON lines,
    reads them back for state reconstruction.
    """

    def __init__(
        self,
        path: str | Path,
        fs: FileSystem,
        *,
        file_lock: FileLock | None = None,
    ) -> None:
        self.path = Path(str(path))
        self.fs = fs
        self._file_lock = file_lock
        self._data: dict[str, Entry] = {}
        self._records: list[LaneRecord] = []
        self._mtime: float = 0.0
        self._dirty = True

    def _get_mtime(self) -> float:
        """Get file modification time."""
        try:
            return self.path.stat().st_mtime
        except FileNotFoundError:
            return 0.0

    def _needs_reload(self) -> bool:
        """Check if we need to reload from disk."""
        if self._dirty:
            return True
        return self._get_mtime() != self._mtime

    async def _load(self) -> dict[str, Entry]:
        """Load entries from JSONL file.

        Handles malformed JSON gracefully — returns last valid snapshot.
        """
        if not self.path.exists():
            return {}

        try:
            content = self.path.read_text(encoding="utf-8")
        except OSError:
            return self._data

        if not content.strip():
            return {}

        try:
            lines = content.strip().split("\n")
            entries: dict[str, Entry] = {}
            for line in lines:
                if not line.strip():
                    continue
                raw = json.loads(line)
                entry = _parse_entry(raw)
                if entry:
                    entries[entry.id] = entry
            return entries
        except json.JSONDecodeError:
            # Malformed JSON — return last valid snapshot
            return self._data

    async def _write_file_sync(self, data: dict[str, Entry]) -> None:
        """Write entries to JSONL file with filelock."""
        import tempfile

        # Write to temp file, then rename for atomicity
        tmp_fd, tmp_path = tempfile.mkstemp(
            dir=str(self.path.parent),
            prefix=f".{self.path.name}.",
            suffix=".tmp",
        )
        try:
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
                for entry in data.values():
                    f.write(json.dumps(_entry_to_dict(entry)) + "\n")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(tmp_path, str(self.path))
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    async def append(self, entry: Entry) -> None:
        """Append a single entry to the JSONL file."""
        if self._file_lock:
            self._file_lock.acquire()
        try:
            data = await self._load() if self._needs_reload() else self._data
            data[entry.id] = entry
            self._data = data
            self._mtime = self._get_mtime()
            await self._write_file_sync(data)
        finally:
            if self._file_lock:
                self._file_lock.release()

    async def append_batch(self, entries: list[Entry]) -> None:
        """Append multiple entries atomically."""
        if self._file_lock:
            self._file_lock.acquire()
        try:
            data = await self._load() if self._needs_reload() else self._data
            for entry in entries:
                data[entry.id] = entry
            self._data = data
            self._mtime = self._get_mtime()
            await self._write_file_sync(data)
        finally:
            if self._file_lock:
                self._file_lock.release()

    async def read(self) -> dict[str, Entry]:
        """Read all entries, with mtime-based cache invalidation."""
        if self._needs_reload():
            self._data = await self._load()
            self._mtime = self._get_mtime()
        return dict(self._data)

    async def read_records(self) -> list[LaneRecord]:
        """Read all lane records from storage."""
        # In the JSONL format, records are stored alongside entries.
        # For the Python implementation, entries serve as the record log.
        if self._needs_reload():
            data = await self._load()
            self._data = data
            self._mtime = self._get_mtime()
        return list(self._records)

    async def clear_cache(self) -> None:
        """Clear in-memory cache, forcing reload on next access."""
        self._data = {}
        self._dirty = True

    async def cleanup(self) -> None:
        """Release resources."""
        pass


def _entry_to_dict(entry: Entry) -> dict:
    """Convert Entry to JSON-serializable dict."""
    result = {
        "id": entry.id,
        "type": entry.type,
        "parentId": entry.parent_id,
        "seq": entry.seq,
        "timestamp": entry.timestamp,
        "lane": entry.lane,
    }
    if entry.message is not None:
        result["message"] = entry.message
    if entry.summary is not None:
        result["summary"] = entry.summary
    if entry.tokens_before is not None:
        result["tokensBefore"] = entry.tokens_before
    if entry.retained_tail is not None:
        result["retainedTail"] = entry.retained_tail
    if entry.details is not None:
        result["details"] = entry.details
    if entry.from_id is not None:
        result["fromId"] = entry.from_id
    return result


def _parse_entry(raw: dict) -> Entry | None:
    """Parse a JSON object into an Entry."""
    try:
        return Entry(
            id=raw.get("id", ""),
            type=raw.get("type", ""),
            parent_id=raw.get("parentId", ""),
            seq=raw.get("seq", []),
            timestamp=raw.get("timestamp", 0.0),
            lane=raw.get("lane", ""),
            message=raw.get("message"),
            summary=raw.get("summary"),
            tokens_before=raw.get("tokensBefore"),
            retained_tail=raw.get("retainedTail"),
            details=raw.get("details"),
            from_id=raw.get("fromId"),
        )
    except (KeyError, TypeError):
        return None
