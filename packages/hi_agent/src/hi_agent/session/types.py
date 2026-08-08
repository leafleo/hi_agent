"""Session data model — entries, records, and types.

Port of pi/packages/agent/src/harness/session/types.ts
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional, Union
from enum import Enum


class EntryType(str, Enum):
    MESSAGE = "message"
    COMPACTION = "compaction"
    BRANCH_SUMMARY = "branch_summary"
    THINKING_LEVEL_CHANGE = "thinking_level_change"
    MODEL_CHANGE = "model_change"
    ACTIVE_TOOLS_CHANGE = "active_tools_change"
    CUSTOM = "custom"


class RecordType(str, Enum):
    """Lane record types for durable logging."""
    OPERATION_STARTED = "operation_started"
    STEP_ATTEMPT = "step_attempt"
    STEP_END = "step_end"
    TOOL_STARTED = "tool_started"
    TOOL_ENDED = "tool_ended"
    QUEUE_ENQUEUED = "queue_enqueued"
    QUEUE_CANCELLED = "queue_cancelled"
    DEFERRED_WRITE = "deferred_write"
    PROVISIONED_ENTRY = "provisioned_entry"
    BRANCH_NAVIGATION = "branch_navigation"
    COMPACTION = "compaction"
    BRANCH_SUMMARY = "branch_summary"
    THINKING_LEVEL = "thinking_level"
    MODEL_CHANGE = "model_change"
    ACTIVE_TOOLS = "active_tools"
    CUSTOM = "custom"
    FINISH = "finish"
    ABORT = "abort"


@dataclass
class Entry:
    """A single entry in the session DAG."""
    id: str  # UUID v7
    type: str  # EntryType
    parent_id: str  # previous entry in same lane
    seq: list[int]  # position vector
    timestamp: float  # ms since epoch
    lane: str

    # Type-specific fields
    # For message: message object
    # For compaction: summary, tokens_before, retained_tail, details
    # For branch_summary: summary, from_id
    # For changes: stored value
    message: Optional[Any] = None
    summary: Optional[str] = None
    tokens_before: Optional[int] = None
    retained_tail: Optional[list] = None
    details: Optional[Any] = None
    from_id: Optional[str] = None


@dataclass
class BranchBounds:
    """Bounds for a branch."""
    branch_id: str
    parent_id: str
    leaf_id: str


@dataclass
class CompactionEntry(Entry):
    """Entry type for compaction summaries."""
    summary: str = ""
    tokens_before: int = 0
    retained_tail: list = field(default_factory=list)
    details: Optional[dict] = None


@dataclass
class BranchSummaryEntry(Entry):
    """Entry type for branch summaries."""
    summary: str = ""
    from_id: str = ""


@dataclass
class LaneRecord:
    """A single record in the durable lane log."""
    lane: str
    seq: int  # position in lane log
    run_id: Optional[str] = None
    # Record-specific fields follow...
    record_type: str = ""


@dataclass
class OperationStartedRecord(LaneRecord):
    """Record marking the start of an operation."""
    operation_id: str = ""
    operation_kind: str = ""  # "run" | "compaction" | "navigation"
    intent: dict = field(default_factory=dict)


@dataclass
class StepAttemptRecord(LaneRecord):
    """Record of a step attempt within an operation."""
    step_kind: str = ""  # "assistant" | "compaction" | "branch_summary"
    attempt: int = 0
    model: Optional[dict] = None


@dataclass
class StepEndRecord(LaneRecord):
    """Record marking end of a step."""
    step_kind: str = ""
    result_entry_id: str = ""
    compaction_reason: Optional[str] = None
    aborted: bool = False


@dataclass
class ToolStartedRecord(LaneRecord):
    """Record marking tool execution start."""
    tool_call_id: str = ""
    tool_name: str = ""


@dataclass
class ToolEndedRecord(LaneRecord):
    """Record marking tool execution end."""
    tool_call_id: str = ""
    tool_name: str = ""
    is_error: bool = False
    terminate: bool = False


@dataclass
class QueueEnqueuedRecord(LaneRecord):
    """Record of a queued message."""
    queue_kind: str = ""  # "steer" | "followUp" | "nextRun"
    entry_id: str = ""


@dataclass
class QueueCancelledRecord(LaneRecord):
    """Record of a cancelled queued message."""
    queue_kind: str = ""
    entry_id: str = ""


@dataclass
class WriteDeferredRecord(LaneRecord):
    """Record writing a deferred handle."""
    deferred_id: str = ""
    root_entry_id: str = ""


@dataclass
class ProvisionedEntry:
    """An entry that was provisioned (written but not yet recorded)."""
    id: str
    type: str
    parent_id: str
    seq: list[int]
    timestamp: float
    lane: str
    message: Optional[Any] = None
    # ... other fields as needed


@dataclass
class SessionMetadata:
    """Metadata for a session."""
    session_id: str
    created_at: float
    updated_at: float
    root_entry_id: str
    lanes: list[str] = field(default_factory=list)


@dataclass
class SessionStats:
    """Statistics about a session."""
    total_entries: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    lane_count: int = 0
    compaction_count: int = 0
    branch_count: int = 0
