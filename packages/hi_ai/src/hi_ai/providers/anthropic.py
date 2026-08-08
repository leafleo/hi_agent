from __future__ import annotations

from collections.abc import AsyncGenerator, Sequence
from typing import Any

from hi_ai.api.anthropic_messages import AnthropicMessagesApi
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


class AnthropicProvider(BaseProvider):
    """Anthropic provider -- 薄工厂，委托 API 实现处理流式。"""

    id = "anthropic"
    name = "Anthropic"
    provider_type = ProviderType.ANTHROPIC
    api_type = ApiType.ANTHROPIC
    base_url = "https://api.anthropic.com"

    def __init__(self, config: ProviderSettings | None = None) -> None:
        super().__init__(config)
        self._api = AnthropicMessagesApi()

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
        api_key = kwargs.pop("api_key", self.config.api_key)
        oauth_token = None
        if self.config.auth_type.value == "oauth":
            oauth_token = self.config.extra.get("oauth_token")

        async for event in self._api.stream(
            messages,
            model=model,
            base_url=self.base_url,
            api_key=api_key,
            tools=tools,
            system_prompt=system_prompt,
            options=options,
            oauth_token=oauth_token,
        ):
            yield event

    def get_models(self) -> list[ModelInfo]:
        catalog = self._load_model_catalog("anthropic_models.json")
        result = []
        for m in catalog:
            result.append(ModelInfo(
                id=m["id"],
                name=m.get("name", m["id"]),
                provider=self.id,
                context_window=m.get("context_window", 200000),
                max_output_tokens=m.get("max_output_tokens"),
                supports_tools=m.get("supports_tools", True),
                supports_vision=m.get("supports_vision", False),
                supports_thinking=m.get("supports_thinking", False),
            ))
        return result
