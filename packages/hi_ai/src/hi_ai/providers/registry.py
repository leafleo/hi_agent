from __future__ import annotations

from typing import Any

from hi_ai.config import ProviderSettings
from hi_ai.exceptions import ConfigurationError
from hi_ai.providers.base import BaseProvider


class ProviderRegistry:
    """Registry for managing provider classes and instances."""

    def __init__(self) -> None:
        self._providers: dict[str, type[BaseProvider]] = {}
        self._defaults: dict[str, dict[str, Any]] = {}

    def register(
        self,
        provider_id: str,
        provider_class: type[BaseProvider],
        *,
        defaults: dict[str, Any] | None = None,
    ) -> None:
        self._providers[provider_id] = provider_class
        if defaults:
            self._defaults[provider_id] = defaults

    def unregister(self, provider_id: str) -> None:
        self._providers.pop(provider_id, None)
        self._defaults.pop(provider_id, None)

    def get_class(self, provider_id: str) -> type[BaseProvider]:
        if provider_id not in self._providers:
            available = ", ".join(sorted(self._providers)) or "(none)"
            raise ConfigurationError(
                f"Provider '{provider_id}' not registered. Available: {available}"
            )
        return self._providers[provider_id]

    def list(self) -> list[str]:
        return sorted(self._providers.keys())

    def has(self, provider_id: str) -> bool:
        return provider_id in self._providers

    def create(
        self,
        provider_id: str,
        config: ProviderSettings | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> BaseProvider:
        cls = self.get_class(provider_id)
        defaults = self._defaults.get(provider_id, {})

        if config is None:
            merged = {**defaults, **kwargs}
            settings = ProviderSettings(**merged)
        elif isinstance(config, ProviderSettings):
            settings = config
        else:
            merged = {**defaults, **config, **kwargs}
            settings = ProviderSettings(**merged)

        if not settings.id:
            settings = settings.model_copy(update={"id": provider_id})

        return cls(settings)

    def get(
        self,
        provider_id: str,
        config: ProviderSettings | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> BaseProvider:
        return self.create(provider_id, config, **kwargs)


_default_registry = ProviderRegistry()


def get_default_registry() -> ProviderRegistry:
    return _default_registry


def register_provider(
    provider_id: str,
    provider_class: type[BaseProvider],
    *,
    defaults: dict[str, Any] | None = None,
) -> None:
    _default_registry.register(provider_id, provider_class, defaults=defaults)


def create_provider(
    provider_id: str,
    config: ProviderSettings | dict[str, Any] | None = None,
    **kwargs: Any,
) -> BaseProvider:
    return _default_registry.create(provider_id, config, **kwargs)
