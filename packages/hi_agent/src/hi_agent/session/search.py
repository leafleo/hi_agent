"""Session search functionality."""

from __future__ import annotations

from typing import Any, Optional

from hi_agent.session.types import Entry


class SessionSearchOptions:
    """Options for searching session entries."""

    def __init__(
        self,
        query: str,
        limit: int = 20,
        after: Optional[float] = None,
        before: Optional[float] = None,
        types: Optional[list[str]] = None,
    ) -> None:
        self.query = query
        self.limit = limit
        self.after = after
        self.before = before
        self.types = types


class SearchResultEntry:
    """Entry found in search."""

    def __init__(self, entry: Entry, score: float, matches: list[str]) -> None:
        self.entry = entry
        self.score = score
        self.matches = matches


async def search_entries(
    entries: list[Entry], options: SessionSearchOptions,
) -> list[SearchResultEntry]:
    """Search session entries for matching content.

    Simple substring search on message content and summaries.
    """
    results: list[SearchResultEntry] = []
    query_lower = options.query.lower()

    for entry in entries:
        if options.types and entry.type not in options.types:
            continue

        if options.after and entry.timestamp < options.after:
            continue
        if options.before and entry.timestamp > options.before:
            continue

        score = 0.0
        matches = []

        if entry.type == "message" and entry.message:
            msg = entry.message
            if hasattr(msg, 'content') and isinstance(msg.content, str):
                if query_lower in msg.content.lower():
                    score += 1.0
                    matches.append("content")
            elif isinstance(msg.content, list):
                for block in msg.content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        text = block.get("text", "")
                        if query_lower in text.lower():
                            score += 1.0
                            matches.append("content")

        if entry.type == "compaction" and entry.summary:
            if query_lower in entry.summary.lower():
                score += 0.8
                matches.append("summary")

        if entry.type == "branch_summary" and entry.summary:
            if query_lower in entry.summary.lower():
                score += 0.8
                matches.append("summary")

        if score > 0:
            results.append(SearchResultEntry(entry, score, matches))

    results.sort(key=lambda r: r.score, reverse=True)
    return results[:options.limit]
