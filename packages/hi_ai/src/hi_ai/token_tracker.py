from __future__ import annotations

from typing import Any

try:
    import tiktoken

    _HAS_TIKTOKEN = True
except ImportError:  # pragma: no cover
    tiktoken = None  # type: ignore[assignment]
    _HAS_TIKTOKEN = False

from hi_ai.models import Usage

_OPENAI_PREFIXES = ("gpt-", "o1", "o3", "text-embedding", "ft:gpt")
_DEFAULT_ENCODING = "cl100k_base"
_FALLBACK_ENCODING = "cl100k_base"


def _is_openai_model(model: str) -> bool:
    return any(model.startswith(p) for p in _OPENAI_PREFIXES)


def _estimate_chars(text: str) -> int:
    return max(1, len(text) // 4)


def _encoding_for_model(model: str) -> Any:
    if not _HAS_TIKTOKEN:
        return None
    try:
        return tiktoken.encoding_for_model(model)
    except KeyError:
        try:
            return tiktoken.get_encoding(_DEFAULT_ENCODING)
        except Exception:
            return None


def _extract_text_from_content(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if hasattr(item, "text"):
                parts.append(item.text)
            elif isinstance(item, dict):
                if "text" in item:
                    parts.append(str(item["text"]))
            else:
                parts.append(str(item))
        return "".join(parts)
    return str(content)


def count_messages_tokens(messages: list[Any], model: str = "gpt-4o") -> int:
    """Count tokens in a list of messages. Uses tiktoken for OpenAI models,
    character approximation otherwise."""
    if not messages:
        return 0

    if _is_openai_model(model) and _HAS_TIKTOKEN:
        enc = _encoding_for_model(model)
        if enc is not None:
            total = 0
            for msg in messages:
                if hasattr(msg, "content"):
                    text = _extract_text_from_content(msg.content)
                elif isinstance(msg, dict):
                    text = _extract_text_from_content(msg.get("content"))
                else:
                    text = str(msg)
                total += len(enc.encode(text))
                total += 4
            total += 2
            return total

    total = 0
    for msg in messages:
        if hasattr(msg, "content"):
            text = _extract_text_from_content(msg.content)
        elif isinstance(msg, dict):
            text = _extract_text_from_content(msg.get("content"))
        else:
            text = str(msg)
        total += _estimate_chars(text)
        total += 1
    return total


def count_text_tokens(text: str, model: str = "gpt-4o") -> int:
    if not text:
        return 0
    if _is_openai_model(model) and _HAS_TIKTOKEN:
        enc = _encoding_for_model(model)
        if enc is not None:
            return len(enc.encode(text))
    return _estimate_chars(text)


class TokenTracker:
    """Tracks token usage across requests and streams."""

    def __init__(self, model: str = "gpt-4o") -> None:
        self.model = model
        self.input_tokens = 0
        self.output_tokens = 0
        self.cache_read_tokens = 0
        self.cache_write_tokens = 0
        self.reasoning_tokens = 0

    def count_tokens(self, messages: list[Any], model: str | None = None) -> int:
        return count_messages_tokens(messages, model or self.model)

    def count_text(self, text: str, model: str | None = None) -> int:
        return count_text_tokens(text, model or self.model)

    def add_usage(self, usage: Usage) -> None:
        self.input_tokens += usage.input_tokens
        self.output_tokens += usage.output_tokens
        self.cache_read_tokens += usage.cache_read_tokens
        self.cache_write_tokens += usage.cache_write_tokens
        self.reasoning_tokens += usage.reasoning_tokens

    def add_input(self, text: str | list[Any], model: str | None = None) -> int:
        if isinstance(text, str):
            n = self.count_text(text, model)
        else:
            n = self.count_tokens(text, model)
        self.input_tokens += n
        return n

    def add_output(self, text: str, model: str | None = None) -> int:
        n = self.count_text(text, model)
        self.output_tokens += n
        return n

    @property
    def total_tokens(self) -> int:
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_tokens
            + self.cache_write_tokens
            + self.reasoning_tokens
        )

    def to_usage(self) -> Usage:
        return Usage(
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            cache_read_tokens=self.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens,
            reasoning_tokens=self.reasoning_tokens,
        )

    def reset(self) -> None:
        self.input_tokens = 0
        self.output_tokens = 0
        self.cache_read_tokens = 0
        self.cache_write_tokens = 0
        self.reasoning_tokens = 0
