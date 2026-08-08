from __future__ import annotations

from typing import Any


def get_field(obj: Any, key: str, default: Any = None) -> Any:
    """Get an attribute from an object (pydantic model) or key from a dict."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def has_field(obj: Any, key: str) -> bool:
    if isinstance(obj, dict):
        return key in obj
    return hasattr(obj, key)
