"""Results and outcomes for harness operations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Generic, Optional, TypeVar, Union

T = TypeVar("T")
E = TypeVar("E")

from hi_agent.result import Result, ok, err


@dataclass
class OperationError:
    """Error from a harness operation."""
    code: str
    message: str


# RunOutcome types
@dataclass
class RunCompleted:
    kind: str = "completed"
    leaf_id: str = ""
    final_entry_id: str = ""
    final_message: Any = None


@dataclass
class RunAborted:
    kind: str = "aborted"
    leaf_id: str = ""
    final_entry_id: str = ""
    final_message: Any = None


@dataclass
class RunFailed:
    kind: str = "failed"
    leaf_id: str = ""
    error: OperationError = field(default_factory=lambda: OperationError(code="", message=""))
    final_entry_id: Optional[str] = None
    final_message: Optional[Any] = None


@dataclass
class RunSuspended:
    kind: str = "suspended"
    leaf_id: str = ""
    final_entry_id: str = ""
    deferred: Any = None  # DeferredHandle


RunOutcome = Union[RunCompleted, RunAborted, RunFailed, RunSuspended]


# CompactionOutcome types
@dataclass
class CompactionCompleted:
    kind: str = "completed"
    leaf_id: str = ""
    entry: Any = None  # CompactionEntry


@dataclass
class CompactionDeclined:
    kind: str = "declined"
    leaf_id: str = ""


@dataclass
class CompactionAborted:
    kind: str = "aborted"
    leaf_id: str = ""


@dataclass
class CompactionFailed:
    kind: str = "failed"
    leaf_id: str = ""
    error: OperationError = field(default_factory=lambda: OperationError(code="", message=""))


CompactionOutcome = Union[CompactionCompleted, CompactionDeclined, CompactionAborted, CompactionFailed]
