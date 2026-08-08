from __future__ import annotations

from collections.abc import AsyncGenerator, Sequence
from typing import Any, ClassVar

from hi_ai.api.openai_completions import OpenAICompletionsApi
from hi_ai.api.openai_responses import OpenAIResponsesApi
from hi_ai.config import ProviderSettings
from hi_ai.models import (
    ApiType,
    Event,
    ModelInfo,
    ProviderType,
    RequestOptions,
    Tool,
)
from hi_ai.providers.base import BaseProvider


class OpenAIProvider(BaseProvider):
    """OpenAI provider -- 薄工厂，委托 API 实现处理流式。"""

    id = "openai"
    name = "OpenAI"
    provider_type = ProviderType.OPENAI
    api_type = ApiType.OPENAI_RESPONSES
    base_url = "https://api.openai.com/v1"

    RESPONSES_MODELS: ClassVar[set[str]] = {"gpt-4o", "gpt-4o-mini", "o1-preview", "o1-mini", "o3-mini", "o1"}
    COMPLETIONS_MODELS: ClassVar[set[str]] = {"gpt-4-turbo", "gpt-3.5-turbo", "gpt-4"}

    def __init__(self, config: ProviderSettings | None = None) -> None:
        super().__init__(config)
        self._responses_api = OpenAIResponsesApi()
        self._completions_api = OpenAICompletionsApi()

    def _use_responses_api(self, model: str, explicit_api: str | None = None) -> bool:
        if explicit_api == "responses":
            return True
        if explicit_api == "completions":
            return False
        return model not in self.COMPLETIONS_MODELS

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
        options = options or RequestOptions()
        api = kwargs.pop("api", None)
        api_key = kwargs.pop("api_key", self.config.api_key)

        if self._use_responses_api(model, api):
            async for event in self._responses_api.stream(
                messages,
                model=model,
                base_url=self.base_url,
                api_key=api_key,
                tools=tools,
                system_prompt=system_prompt,
                options=options,
            ):
                yield event
        else:
            async for event in self._completions_api.stream(
                messages,
                model=model,
                base_url=self.base_url,
                api_key=api_key,
                tools=tools,
                system_prompt=system_prompt,
                options=options,
            ):
                yield event

    def get_models(self) -> list[ModelInfo]:
        catalog = self._load_model_catalog("openai_models.json")
        result = []
        for m in catalog:
            result.append(ModelInfo(
                id=m["id"],
                name=m.get("name", m["id"]),
                provider=self.id,
                context_window=m.get("context_window", 128000),
                max_output_tokens=m.get("max_output_tokens"),
                supports_tools=m.get("supports_tools", True),
                supports_vision=m.get("supports_vision", False),
                supports_thinking=m.get("supports_thinking", False),
            ))
        return result
