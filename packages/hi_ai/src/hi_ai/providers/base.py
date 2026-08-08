from __future__ import annotations

import abc
import json
from collections.abc import AsyncGenerator, Sequence
from pathlib import Path
from typing import Any

from hi_ai.config import ProviderSettings
from hi_ai.exceptions import ConfigurationError
from hi_ai.models import (
    AssistantMessage,
    Event,
    ModelInfo,
    RequestOptions,
    StopReason,
    TextContent,
    Tool,
    Usage,
)


class BaseProvider(abc.ABC):
    """Abstract base class for all LLM providers."""

    id: str = ""
    name: str = ""
    api_type: str = ""
    base_url: str = ""

    def __init__(self, config: ProviderSettings | None = None) -> None:
        self.config = config or ProviderSettings()
        if self.config.base_url:
            self.base_url = self.config.base_url

    @abc.abstractmethod
    async def stream(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        tools: Sequence[Tool] | None = None,
        system_prompt: str | None = None,
        options: RequestOptions | None = None,
        **kwargs: Any,
    ) -> AsyncGenerator[Event, None]:
        """Stream events from the LLM. Yields Events; final message in DoneEvent."""
        raise NotImplementedError
        if False:  # pragma: no cover
            yield  # makes this an async generator

    async def stream_simple(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        system_prompt: str | None = None,
        options: RequestOptions | None = None,
        **kwargs: Any,
    ) -> AssistantMessage:
        """Consume stream() and return the final AssistantMessage."""
        from hi_ai.models import DoneEvent

        final: AssistantMessage | None = None
        async for event in self.stream(
            messages,
            model=model,
            system_prompt=system_prompt,
            options=options,
            **kwargs,
        ):
            if isinstance(event, DoneEvent):
                final = event.message
        if final is None:
            final = AssistantMessage(
                content=[TextContent(text="")],
                stop_reason=StopReason.END_TURN,
                usage=Usage(),
            )
        return final

    @abc.abstractmethod
    def get_models(self) -> list[ModelInfo]:
        """Return the list of models supported by this provider."""
        raise NotImplementedError

    def get_model(self, model_id: str) -> ModelInfo | None:
        for m in self.get_models():
            if m.id == model_id:
                return m
        return None

    def _load_model_catalog(self, filename: str) -> list[dict[str, Any]]:
        path = Path(__file__).parent / filename
        if not path.exists():
            return []
        with open(path, encoding="utf-8") as f:
            data: Any = json.load(f)
        if isinstance(data, dict) and "models" in data:
            models = data["models"]
            assert isinstance(models, list)
            return models
        if isinstance(data, list):
            return data
        raise ConfigurationError(f"Invalid model catalog format in {path}")
