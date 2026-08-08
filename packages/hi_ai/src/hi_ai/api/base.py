from __future__ import annotations

import abc
from collections.abc import AsyncGenerator, Sequence
from typing import Any

from hi_ai.models import Event, RequestOptions, Tool


class ApiImplementation(abc.ABC):
    """API 流式实现抽象基类，与具体 provider 无关。

    pi/ai 的 api/*.ts 模块的 Python 等价物。
    一个 ApiImplementation 实例可被多个 provider 共享（如 27 个
    OpenAI 兼容 provider 共用一个 OpenAICompletionsApi）。
    """

    @abc.abstractmethod
    async def stream(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        base_url: str,
        api_key: str | None,
        tools: Sequence[Tool] | None = None,
        system_prompt: str | None = None,
        options: RequestOptions | None = None,
        compat: Any = None,
        **kwargs: Any,
    ) -> AsyncGenerator[Event, None]:
        """流式调用 LLM API。

        - model: 模型 ID
        - base_url: provider 的 base URL（从 Provider 配置传入）
        - api_key: auth 解析后的 API key
        - compat: provider 兼容配置（OpenAICompletionsCompat 等）
        """
        raise NotImplementedError
        if False:  # pragma: no cover
            yield  # 使其成为 async generator
