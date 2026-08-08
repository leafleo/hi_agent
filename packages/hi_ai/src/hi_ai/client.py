from __future__ import annotations

from collections.abc import AsyncGenerator, Sequence
from typing import Any

from hi_ai.auth.context import default_auth_context
from hi_ai.auth.resolve import ProviderAuthInfo, resolve_provider_auth
from hi_ai.auth.types import AuthContext, CredentialStore
from hi_ai.config import ProviderSettings
from hi_ai.exceptions import ConfigurationError
from hi_ai.models import (
    AssistantMessage,
    Event,
    RequestOptions,
    Tool,
)
from hi_ai.providers import (
    BaseProvider,
    ProviderRegistry,
    get_default_registry,
)

_MODEL_PREFIX_MAP: list[tuple[tuple[str, ...], str]] = [
    (("gpt-", "o1", "o3", "text-davinci", "ft:gpt"), "openai"),
    (("claude-",), "anthropic"),
    (("gemini-",), "google"),
    (("anthropic.",), "bedrock"),
    (("mistral-", "open-mistral-", "open-mixtral-", "codestral-"), "mistral"),
]


def resolve_provider_for_model(model: str) -> str | None:
    for prefixes, provider_id in _MODEL_PREFIX_MAP:
        for prefix in prefixes:
            if model.startswith(prefix):
                return provider_id
    return None


class UnifiedAPIClient:
    """Model-agnostic LLM client that routes requests to registered providers."""

    def __init__(
        self,
        *,
        registry: ProviderRegistry | None = None,
        providers: dict[str, ProviderSettings | dict[str, Any]] | None = None,
        default_provider: str | None = None,
        timeout: float = 60.0,
        max_retries: int = 2,
        default_headers: dict[str, str] | None = None,
        credentials: CredentialStore | None = None,
        auth_context: AuthContext | None = None,
    ) -> None:
        self.registry = registry or get_default_registry()
        self._provider_configs: dict[str, ProviderSettings] = {}
        self._provider_instances: dict[str, BaseProvider] = {}
        self._default_provider = default_provider
        self._timeout = timeout
        self._max_retries = max_retries
        self._default_headers = default_headers or {}
        self._model_catalog: dict[str, dict[str, Any]] = {}
        self._credentials = credentials
        self._auth_context = auth_context or default_auth_context()

        if providers:
            for pid, cfg in providers.items():
                self.configure_provider(pid, cfg)
        self._load_catalogs()

    def configure_provider(
        self,
        provider_id: str,
        config: ProviderSettings | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        if isinstance(config, ProviderSettings):
            settings = config
        else:
            merged = {
                "timeout": self._timeout,
                "max_retries": self._max_retries,
                "default_headers": dict(self._default_headers),
            }
            if config:
                merged.update(config)
            merged.update(kwargs)
            settings = ProviderSettings(**merged)  # type: ignore[arg-type]
        if not settings.id:
            settings = settings.model_copy(update={"id": provider_id})
        self._provider_configs[provider_id] = settings
        self._provider_instances.pop(provider_id, None)

    def get_provider(self, provider_id: str) -> BaseProvider:
        if provider_id in self._provider_instances:
            return self._provider_instances[provider_id]
        if provider_id in self._provider_configs:
            instance = self.registry.create(provider_id, self._provider_configs[provider_id])
        elif self.registry.has(provider_id):
            instance = self.registry.create(provider_id)
        else:
            available = ", ".join(self.registry.list()) or "(none)"
            raise ConfigurationError(
                f"Provider '{provider_id}' not configured. Available: {available}"
            )
        self._provider_instances[provider_id] = instance
        return instance

    def resolve_model(self, model: str, provider: str | None = None) -> tuple[str, str]:
        if provider:
            return provider, model
        for pid in self._provider_configs:
            p = self.get_provider(pid)
            if p.get_model(model):
                return pid, model
        resolved = resolve_provider_for_model(model)
        if resolved:
            return resolved, model
        if self._default_provider:
            return self._default_provider, model
        raise ConfigurationError(
            f"Cannot resolve provider for model '{model}'. "
            "Specify provider= or configure providers."
        )

    def _build_options(self, **kwargs: Any) -> RequestOptions:
        headers = dict(self._default_headers)
        if kwargs.get("headers"):
            headers.update(kwargs.pop("headers"))
        options_kwargs = {k: v for k, v in kwargs.items() if v is not None}
        options_kwargs["headers"] = headers
        if "timeout" not in options_kwargs:
            options_kwargs["timeout"] = self._timeout
        if "max_retries" not in options_kwargs:
            options_kwargs["max_retries"] = self._max_retries
        return RequestOptions(**options_kwargs)

    async def _resolve_auth(
        self,
        provider_id: str,
        api_key_override: str | None = None,
    ) -> str | None:
        """通过 auth 管道解析 provider 的 api_key。

        优先级：显式 override > CredentialStore > 环境变量 > ambient。
        如果没有 credentials store 且没有 override，回退到 provider config 的 api_key。
        """
        if api_key_override:
            return api_key_override

        if self._credentials is not None:
            overrides = None
            result = await resolve_provider_auth(
                ProviderAuthInfo(provider_id),
                self._credentials,
                self._auth_context,
                overrides,
            )
            if result is not None:
                return result.auth.api_key
            # auth 管道返回 None -> provider 未配置
            raise ConfigurationError(
                f"Provider '{provider_id}' is not configured. "
                "No stored credential, environment variable, or ambient credentials found."
            )

        # 没有 credentials store，回退到 provider config
        prov = self.get_provider(provider_id)
        return prov.config.api_key

    async def stream_chat(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        provider: str | None = None,
        tools: Sequence[Tool] | None = None,
        system_prompt: str | None = None,
        **kwargs: Any,
    ) -> AsyncGenerator[Event, None]:
        provider_id, model_name = self.resolve_model(model, provider)
        api_key_override = kwargs.pop("api_key", None)
        resolved_api_key = await self._resolve_auth(provider_id, api_key_override)
        prov = self.get_provider(provider_id)
        options = self._build_options(**kwargs)
        async for event in prov.stream(
            messages,
            model=model_name,
            tools=tools,
            system_prompt=system_prompt,
            options=options,
            api_key=resolved_api_key,
        ):
            yield event

    async def chat(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        provider: str | None = None,
        tools: Sequence[Tool] | None = None,
        system_prompt: str | None = None,
        **kwargs: Any,
    ) -> AssistantMessage:
        provider_id, model_name = self.resolve_model(model, provider)
        api_key_override = kwargs.pop("api_key", None)
        resolved_api_key = await self._resolve_auth(provider_id, api_key_override)
        prov = self.get_provider(provider_id)
        options = self._build_options(**kwargs)
        return await prov.stream_simple(
            messages,
            model=model_name,
            tools=tools,
            system_prompt=system_prompt,
            options=options,
            api_key=resolved_api_key,
        )

    async def complete(
        self,
        messages: Sequence[Any],
        *,
        model: str,
        provider: str | None = None,
        tools: Sequence[Tool] | None = None,
        system_prompt: str | None = None,
        **kwargs: Any,
    ) -> AssistantMessage:
        return await self.chat(
            messages,
            model=model,
            provider=provider,
            tools=tools,
            system_prompt=system_prompt,
            **kwargs,
        )

    def list_models(self, provider_id: str | None = None) -> list[dict[str, Any]]:
        if provider_id:
            p = self.get_provider(provider_id)
            return [m.model_dump() for m in p.get_models()]
        result = []
        for pid in self.registry.list():
            try:
                p = self.get_provider(pid)
                for m in p.get_models():
                    result.append(m.model_dump())
            except Exception:
                continue
        return result

    def list_providers(self) -> list[str]:
        return self.registry.list()

    def _load_catalogs(self) -> None:
        for pid in self.registry.list():
            try:
                p = self.get_provider(pid)
                for m in p.get_models():
                    self._model_catalog[m.id] = m.model_dump()
            except Exception:
                continue

    def get_model_info(self, model: str) -> dict[str, Any] | None:
        return self._model_catalog.get(model)
