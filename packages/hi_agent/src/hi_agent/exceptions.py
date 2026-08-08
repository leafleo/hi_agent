"""Compaction-specific exceptions."""

from __future__ import annotations


class CompactionError(Exception):
    """Error from compaction operations."""
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.name = "CompactionError"


CompactionErrorCode = str  # "aborted" | "summarization_failed"
