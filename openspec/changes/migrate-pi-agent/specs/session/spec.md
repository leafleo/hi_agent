# Session & Persistence Spec

## Session Data Model

The session is a **directed acyclic graph (DAG)** of entries, persisted as JSONL.

```
┌─────────────────────────────────────────────────────────────┐
│                    Session Entry Types                        │
├─────────────────────────────────────────────────────────────┤
│  message           │ A user/assistant/toolResult message   │
│  compaction        │ Summary of compacted history          │
│  branch_summary    │ Summary of a returned-from branch     │
│  thinking_level_change │ Thinking level state change     │
│  model_change      │ Model switch state change             │
│  active_tools_change │ Tool set change state change        │
│  custom            │ Custom state change                   │
└─────────────────────────────────────────────────────────────┘

Each entry has:
  id: str          (UUID v7)
  parentId: str    (previous entry in same lane, or parent entry for root)
  seq: list[int]   (position vector — one seq per ancestor lane)
  timestamp: int   (ms since epoch)
  lane: str        (which lane this entry belongs to)
```

### Entry Sequence Visualization

```
Root (seq=[0])
  ├── msg1 (seq=[0, 1])
  ├── msg2 (seq=[0, 2])
  ├── compaction1 (seq=[0, 3])
  │     retainedTail: [msg2]
  ├── msg3 (seq=[0, 4])
  │
  └── Branch: "retry-attempt"
        root_entry_id: compaction1.id
        ├── branch_summary1 (seq=[1, 0])  ← summary of what was here
        └── msg_retried (seq=[1, 1])
```

## Lane Model

```
Lane: str
  ├── idle: LeafId points to last entry, no operations
  ├── run: Active agent loop
  │     open_operations: set of OperationStartedRecord
  │     step: current step (assistant/compaction/branch_summary)
  │     toolBatch: pending tool calls
  │     pendingSteer: queued steering messages
  │     pendingFollowUp: queued follow-up messages
  │     deferred: DeferredHandle (for suspend/resume)
  │
  ├── compaction: Active context compaction
  └── navigation: Branch/summary traversal
```

## Public API

```python
class Session:
    """Durable session with branching and persistence."""

    def __init__(self, root: SessionStorage) -> None:
    async def append(self, entry: ProvisionedEntry) -> Entry: ...
    async def branch(self, name: str = "") -> BranchSession: ...
    async def collect_entries(self, entry_ids: list[str]) -> CollectEntriesResult: ...
    async def get_lane_state(self, lane: str) -> LaneState: ...
    async def set_lane_active(self, lane: str) -> ActiveLane: ...
    async def get_stats(self) -> SessionStats: ...
    async def close(self) -> None: ...

class SessionStorage:
    """JSONL file storage with append durability."""

    def __init__(self, path: Path, fs: FileSystem) -> None:
    async def append(self, records: LaneRecord[]) -> None: ...
    async def read_all(self) -> list[LaneRecord]: ...
    async def read_since(self, seq: int) -> list[LaneRecord]: ...

class DeferredHandle:
    """Handle for a suspended operation that can be resumed."""
    id: str
    lane: str
    session_id: str
    root_entry_id: str
```

## JSONL Format

```json
{"id": "01234567-...", "type": "message", "parentId": "...", "seq": [0,1],
 "timestamp": 1700000000000, "lane": "main", "message": {...}}
{"id": "01234568-...", "type": "compaction", "parentId": "...", "seq": [0,2],
 "timestamp": 1700000001000, "lane": "main", "summary": "...", "tokensBefore": 10000,
 "retainedTail": [...], "details": {...}}
```

## SessionSearch

```python
@dataclass
class SessionSearchOptions:
    query: str
    limit: int = 20
    after: float | None = None  # timestamp cursor
    before: float | None = None
    types: list[str] | None = None  # filter by entry type

async def search_entries(
    session: Session, options: SessionSearchOptions
) -> list[SearchResultEntry]: ...
```

## In-Memory Session (for tests / ephemeral)

```python
class MemorySession(Session):
    """Non-durable session that stores records in memory."""
    # Used by agent-harness for ephemeral runs, and tests
```

## State Snapshot

```python
class SessionState(pydantic.BaseModel):
    """Serialized state of a session lane snapshot."""
    lane: str
    leaf_id: Optional[str]
    leaf_entry: Optional[Entry]
    entries: list[Entry]  # recent window
    stats: SessionStats
```

## Migration Notes

- JS uses `@earendil-works/pi-ai`'s `uuidv7` — Python: `uuid7` library
- JS `Result<T, E>` pattern → Python: use exceptions or return `tuple[T, E | None]`
- The reducer (state reconstruction) is pure/synchronous — can be ported directly
- Session JSONL format should match JS for cross-compatibility
