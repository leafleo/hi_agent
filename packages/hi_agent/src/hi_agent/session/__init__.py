"""Session package — types, storage, and operations."""

from hi_agent.session.types import (
    Entry,
    EntryType,
    LaneRecord,
    SessionMetadata,
    SessionStats,
    ProvisionedEntry,
    BranchBounds,
    CompactionEntry,
    BranchSummaryEntry,
    RecordType,
)
from hi_agent.session.uuid import uuid7
from hi_agent.session.state import SessionState
from hi_agent.session.memory import MemorySession
from hi_agent.session.session import Session
from hi_agent.session.jsonl_storage import SessionStorage
from hi_agent.session.search import search_entries, SessionSearchOptions, SearchResultEntry
from hi_agent.session.reducer import (
    reduce_lane_state,
    reduce_lane,
    LaneState,
    LaneReductionResult,
    LaneOperation,
    ToolBatchState,
    EffectiveLaneConfiguration,
    TerminalFailureState,
    RecordLogCorruption,
)

__all__ = [
    "BranchBounds",
    "BranchSummaryEntry",
    "CompactionEntry",
    "EffectiveLaneConfiguration",
    "Entry",
    "EntryType",
    "LaneOperation",
    "LaneRecord",
    "LaneReductionResult",
    "LaneState",
    "MemorySession",
    "ProvisionedEntry",
    "RecordLogCorruption",
    "RecordType",
    "Session",
    "SessionMetadata",
    "SessionSearchOptions",
    "SessionState",
    "SessionStorage",
    "SearchResultEntry",
    "SessionStats",
    "TerminalFailureState",
    "ToolBatchState",
    "uuid7",
    "reduce_lane",
    "reduce_lane_state",
    "search_entries",
]
