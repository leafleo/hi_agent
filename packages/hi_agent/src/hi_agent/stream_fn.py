"""Default stream function — delegates to hi_ai's UnifiedAPIClient."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any, Optional

from hi_ai.models import Context, Event, ModelConfig

from hi_agent.types import AgentContext, StreamFn

_default_client: Any = None
_default_model: Optional[str] = None


def set_default_client(client: Any) -> None:
    """Set the default unified API client for stream functions."""
    global _default_client
    _default_client = client


def get_default_client() -> Any:
    """Get the default unified API client."""
    return _default_client


def get_default_stream_fn() -> StreamFn:
    """Return a stream function that delegates to the default hi_ai client."""

    async def _stream(
        model: ModelConfig,
        context: AgentContext,
        options: Optional[dict[str, Any]] = None,
    ) -> AsyncGenerator[Event, None]:
        if _default_client is None:
            raise RuntimeError(
                "No default stream function configured. "
                "Set via set_default_client() or pass stream_fn explicitly."
            )

        opts = options or {}
        async for event in _default_client.stream_chat(
            context.messages,
            model=model.id,
            provider=model.provider,
            tools=context.tools,
            system_prompt=context.system_prompt,
            headers=opts.get("headers"),
            timeout=opts.get("timeoutMs", 60000) / 1000 if opts.get("timeoutMs") else None,
            max_retries=opts.get("maxRetries", 2),
            api_key=opts.get("apiKey"),
        ):
            yield event

    return _stream
