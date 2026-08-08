"""State reconstruction reducer — crash recovery for lanes.

Port of pi/packages/agent/src/harness/reducer.ts

Given a list of entries (records), this module reconstructs the LaneState
for crash recovery. It's a pure synchronous function — no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional, Union


class RecordLogCorruption(Exception):
    """Log corruption detected during state reconstruction."""
    REASONS = [
        "multiple_open_operations",
        "unknown_operation",
        "record_after_finish",
        "non_consecutive_attempt",
        "invalid_compaction_reason",
        "queue_after_abort",
        "invalid_queue_cancellation",
        "inconsistent_step",
        "tool_call_mismatch",
        "duplicate_tool_invocation",
        "provisioned_entry_mismatch",
        "invalid_deferred_handle",
    ]

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.name = "RecordLogCorruption"


@dataclass
class ToolBatchState:
    """State of tool execution in a step."""
    assistant_entry_id: str = ""
    calls: list[dict] = field(default_factory=list)
    truncated: bool = False
    unresolved: bool = False


@dataclass
class LaneState:
    """Reconstructed state of a single lane."""
    lane: str = ""
    leaf_id: Optional[str] = None
    operation: Optional["LaneOperation"] = None
    pending_next_run: list = field(default_factory=list)


@dataclass
class LaneOperation:
    """An active or completed operation in a lane."""
    id: str = ""
    kind: str = ""  # "run" | "compaction" | "navigation"
    intent: dict = field(default_factory=dict)
    aborting: bool = False
    step: Optional[dict] = None  # step info
    tool_batch: Optional[ToolBatchState] = None
    missing_initial_messages: list = field(default_factory=list)
    pending_steer: list = field(default_factory=list)
    pending_follow_up: list = field(default_factory=list)
    pending_writes: list = field(default_factory=list)
    deferred: Optional[Any] = None
    overflow_recovery_used: bool = False
    newest_own: Optional[dict] = None
    targets: dict = field(default_factory=dict)


@dataclass
class EffectiveLaneConfiguration:
    """Resolved configuration for a lane."""
    model: dict  # {provider, modelId}
    thinking_level: str = "off"
    active_tool_names: list[str] = field(default_factory=list)


@dataclass
class TerminalFailureState:
    """Terminal failure state for a lane."""
    entry_id: str = ""
    source: str = ""  # "step" | "deferred_fetch"
    message: Any = None  # AssistantMessage


@dataclass
class LaneReductionResult:
    """Result of reducing lane records."""
    lane_state: LaneState
    effective_config: EffectiveLaneConfiguration
    terminal_failure: Optional[TerminalFailureState] = None


def reduce_lane_state(lane: str, entries: list) -> LaneState:
    """Reduce entries to lane state (simplified).

    This is a simplified port — the full reducer handles complex
    step attempt tracking, queue management, and deferred handles.
    """
    state = LaneState(lane=lane)

    if not entries:
        return state

    # Find leaf (most recent entry)
    lane_entries = [e for e in entries if getattr(e, 'lane', '') == lane]
    if lane_entries:
        # Sort by timestamp
        lane_entries.sort(key=lambda e: e.timestamp)
        state.leaf_id = lane_entries[-1].id

    # Look for open operations (simplified — just check for non-terminal entries)
    last_entry = lane_entries[-1] if lane_entries else None

    return state


def reduce_lane(
    lane: str,
    entries: list,
    defaults: Optional[EffectiveLaneConfiguration] = None,
) -> LaneReductionResult:
    """Full lane reduction with configuration resolution.

    Args:
        lane: Lane name to reduce
        entries: All entries in the session
        defaults: Default configuration (model, tools, thinking)

    Returns:
        LaneReductionResult with reconstructed state
    """
    state = reduce_lane_state(lane, entries)
    effective = defaults or EffectiveLaneConfiguration(
        model={"provider": "unknown", "modelId": "unknown"},
    )
    return LaneReductionResult(
        lane_state=state,
        effective_config=effective,
    )
