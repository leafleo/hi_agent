from __future__ import annotations

from collections.abc import AsyncGenerator, Sequence
from typing import Any

from hi_ai.config import ProviderSettings
from hi_ai.events import Event
from hi_ai.models import ModelInfo
from hi_ai.providers.base import BaseProvider
from hi_ai.providers.request_options import RequestOptions
from hi_ai.tools import Tool


def create_provider(
    id: str,
    *,
    base_url: str = "",
    api_key: str | None = None,
    models: list[ModelInfo] | None = None,
    stream_fn: Any = None,
    get_models_fn: Any = None,
    name: str | None = None,
) -> BaseProvider:
    """从配置零件构建 Provider 实例（薄工厂模式）。

    - id: provider ID
    - base_url: provider base URL
    - api_key: 默认 API key（可通过 auth 管道覆盖）
    - models: 模型列表
    - stream_fn: 自定义 stream 函数（用于不支持 ApiImplementation 委托的场景）
    - get_models_fn: 自定义 get_models 函数
    - name: 显示名（默认 id）
    """
    provider_name = name or id

    class _GenericProvider(BaseProvider):
        def __init__(
            self,
            config: ProviderSettings,
            *,
            _models: list[ModelInfo],
            _stream: Any = None,
            _get_models: Any = None,
        ) -> None:
            super().__init__(config)
            self._models = _models
            self._stream = _stream
            self._get_models = _get_models

        async def stream(
            self,
            messages: Sequence[Any],
            *,
            model: str,
            tools: Sequence[Tool] | None = None,
            system_prompt: str | None = None,
            options: RequestOptions | None = None,
            api_key: str | None = None,
            **kwargs: Any,
        ) -> AsyncGenerator[Event, None]:
            if self._stream is not None:
                async for event in self._stream(
                    messages,
                    model=model,
                    tools=tools,
                    system_prompt=system_prompt,
                    options=options,
                    api_key=api_key,
                    **kwargs,
                ):
                    yield event
            else:
                raise NotImplementedError("No stream function provided")

        def get_models(self) -> list[ModelInfo]:
            if self._get_models is not None:
                return list(self._get_models(self))
            return list(self._models)

    instance = _GenericProvider(
        ProviderSettings(api_key=api_key, base_url=base_url, id=id),
        _models=models or [],
        _stream=stream_fn,
        _get_models=get_models_fn,
    )
    instance.id = id
    instance.name = provider_name
    instance.base_url = base_url

    return instance
