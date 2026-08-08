from __future__ import annotations

from hi_ai.providers.base import BaseProvider
from hi_ai.providers.registry import (
    ProviderRegistry,
    create_provider,
    get_default_registry,
    register_provider,
)

__all__ = [
    "BaseProvider",
    "ProviderRegistry",
    "create_provider",
    "get_default_registry",
    "register_provider",
]


def _register_builtin_providers() -> None:
    from importlib import import_module

    from hi_ai.providers.registry import _default_registry

    builtins = [
        ("hi_ai.providers.openai", "OpenAIProvider", "openai"),
        ("hi_ai.providers.anthropic", "AnthropicProvider", "anthropic"),
        ("hi_ai.providers.google", "GoogleProvider", "google"),
        ("hi_ai.providers.bedrock", "BedrockProvider", "bedrock"),
        ("hi_ai.providers.mistral", "MistralProvider", "mistral"),
    ]
    for module_name, class_name, provider_id in builtins:
        if _default_registry.has(provider_id):
            continue
        try:
            module = import_module(module_name)
        except ImportError:
            continue
        cls = getattr(module, class_name, None)
        if cls is not None:
            _default_registry.register(provider_id, cls)


_register_builtin_providers()
