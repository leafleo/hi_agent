# hi-ai: Unified LLM API client

from __future__ import annotations

from importlib import import_module
from typing import Any

__version__ = "0.1.0"

_MODEL_EXPORTS = {
    "Message",
    "UserMessage",
    "AssistantMessage",
    "ToolResultMessage",
    "Content",
    "TextContent",
    "ThinkingContent",
    "ImageContent",
    "ToolCall",
    "Usage",
    "CostBreakdown",
    "ModelCost",
    "ModelCostTier",
    "ModelConfig",
    "ProviderConfig",
    "Event",
    "TextStartEvent",
    "TextDeltaEvent",
    "TextEndEvent",
    "ThinkingStartEvent",
    "ThinkingDeltaEvent",
    "ThinkingEndEvent",
    "ToolCallStartEvent",
    "ToolCallDeltaEvent",
    "ToolCallEndEvent",
    "DoneEvent",
    "ErrorEvent",
    "Context",
    "Tool",
    "Role",
    "StopReason",
    "ThinkingLevel",
    "ApiType",
    "ProviderType",
}

_EXCEPTION_EXPORTS = {
    "HiAIError",
    "RateLimitError",
    "AuthenticationError",
    "ContextWindowExceededError",
    "ProviderError",
    "StreamError",
    "JSONRepairError",
}

_LAZY_EXPORTS = {
    "UnifiedAPIClient": ("hi_ai.client", "UnifiedAPIClient"),
    "ProviderRegistry": ("hi_ai.providers", "ProviderRegistry"),
    "BaseProvider": ("hi_ai.providers", "BaseProvider"),
    "create_provider": ("hi_ai.providers", "create_provider"),
}

__all__ = tuple(sorted(_MODEL_EXPORTS | _EXCEPTION_EXPORTS | set(_LAZY_EXPORTS.keys())))


def __getattr__(name: str) -> Any:
    if name in _LAZY_EXPORTS:
        module_name, attr = _LAZY_EXPORTS[name]
        module = import_module(module_name)
        value = getattr(module, attr)
        globals()[name] = value
        return value
    if name in _MODEL_EXPORTS:
        module = import_module("hi_ai.models")
        value = getattr(module, name)
        globals()[name] = value
        return value
    if name in _EXCEPTION_EXPORTS:
        module = import_module("hi_ai.exceptions")
        value = getattr(module, name)
        globals()[name] = value
        return value
    raise AttributeError(f"module 'hi_ai' has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
