"""Text truncation utilities for shell output and file content."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_MAX_BYTES = 8192
DEFAULT_MAX_LINES = 200


@dataclass
class TruncationResult:
    """Result of text truncation analysis."""
    truncated: bool
    output_lines: int
    content: str
    truncated_by: str | None  # "lines", "bytes", or None
    first_line_exceeds_limit: bool


def format_size(num_bytes: int) -> str:
    """Format byte count as human-readable string."""
    if num_bytes < 1024:
        return f"{num_bytes}B"
    elif num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f}KB"
    else:
        return f"{num_bytes / (1024 * 1024):.1f}MB"


def truncate_head(content: str, max_bytes: int = DEFAULT_MAX_BYTES, max_lines: int = DEFAULT_MAX_LINES) -> TruncationResult:
    """Truncate text to fit within line and byte limits, preserving recent content.

    Unlike JS truncate which truncates from the end, this preserves the HEAD
    (beginning) of the output which is typically what matters for command output.
    """
    lines = content.split("\n")
    total = len(lines)

    if total <= max_lines:
        selected = lines
    else:
        selected = lines[:max_lines]

    joined = "\n".join(selected)
    encoded = joined.encode("utf-8")

    truncated = False
    truncated_by = None

    if len(selected) < total:
        truncated = True
        truncated_by = "lines"

    if len(encoded) > max_bytes:
        # Truncate by bytes
        truncated = True
        truncated_by = "bytes"
        bytes_per_line = len(encoded) / len(selected) if selected else 0
        max_lines_for_bytes = max(1, int(max_bytes / max(1, bytes_per_line)))
        selected = selected[:max_lines_for_bytes]

        # Find first line that exceeds byte limit
        first_line_exceeds = False
        line_byte_count = 0
        for i, line in enumerate(selected):
            line_byte_count += len(line.encode("utf-8")) + 1  # +1 for \n
            if line_byte_count > max_bytes:
                first_line_exceeds = i == 0
                break

        # Re-encode
        joined = "\n".join(selected)
        encoded = joined.encode("utf-8")
        if len(encoded) > max_bytes:
            # Truncate bytes directly
            joined = encoded[:max_bytes].decode("utf-8", errors="replace")
            first_line_exceeds = len(selected) == 1

        return TruncationResult(
            truncated=True,
            output_lines=len(selected),
            content=joined,
            truncated_by="bytes",
            first_line_exceeds_limit=first_line_exceeds,
        )

    first_line_exceeds = len(encoded) > max_bytes and len(lines) == 1

    return TruncationResult(
        truncated=truncated,
        output_lines=len(selected),
        content=joined,
        truncated_by=truncated_by,
        first_line_exceeds_limit=first_line_exceeds,
    )
