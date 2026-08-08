"""Event proxy — forwarding and filtering utilities for AgentEvents."""

from __future__ import annotations

from typing import Any, AsyncIterator, Callable


class EventProxy:
    """Forwards AgentEvents to multiple consumers with optional filtering.

    This mirrors the JS proxy.ts pattern of event forwarding, adapted for
    Python's async generator model.
    """

    def __init__(self, source: AsyncIterator[dict]) -> None:
        self._source = source
        self._consumers: list[tuple[Callable[[dict], bool], list]] = []
        self._done = False
        self._final_messages: list[Any] = []

    async def proxy(self) -> AsyncIterator[dict]:
        """Consume the source and forward events to all registered consumers."""
        if self._done:
            return

        async for event in self._source:
            if event.get("type") == "agent_end":
                self._final_messages = event.get("messages", [])

            for predicate, buffer in self._consumers:
                if predicate(event):
                    buffer.append(event)

            yield event

        self._done = True

    def subscribe(
        self, predicate: Callable[[dict], bool] | None = None
    ) -> list:
        """Subscribe to filtered events. Returns a buffer list that gets populated."""
        buf: list[dict] = []
        pred = predicate if predicate else lambda e: True
        self._consumers.append((pred, buf))
        return buf

    @property
    def final_messages(self) -> list[Any]:
        """Get final messages from the agent_end event."""
        return self._final_messages


async def proxy_events(
    source: AsyncIterator[dict],
    filter_fn: Callable[[dict], bool] | None = None,
) -> AsyncIterator[dict]:
    """Simple async generator that filters events from a source."""
    async for event in source:
        if filter_fn is None or filter_fn(event):
            yield event
