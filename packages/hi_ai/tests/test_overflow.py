from __future__ import annotations

import pytest
from hi_ai.overflow import OVERFLOW_PATTERNS, detect_overflow


class TestDetectOverflow:
    @pytest.mark.parametrize(
        "message",
        [
            "prompt is too long: 213462 tokens > 200000 maximum",
            '413 {"error":{"type":"request_too_large","message":"Request exceeds the maximum size"}}',
            "Your input exceeds the context window of this model",
            "Requested token count exceeds the model's maximum context length of 131072 tokens",
            "Input length (265330) exceeds model's maximum context length (262144).",
            "The input token count (1196265) exceeds the maximum number of tokens allowed (1048575)",
            "This model's maximum prompt length is 131072 but the request contains 537812 tokens",
            "Please reduce the length of the messages or completion",
            "This endpoint's maximum context length is 131072 tokens. However, you requested about 537812 tokens",
            "Input length 537812 exceeds the maximum allowed input length of 131072 tokens.",
            "The input (537812 tokens) is longer than the model's context length (131072 tokens).",
            "prompt token count of 537812 exceeds the limit of 131072",
            "the request exceeds the available context size, try increasing it",
            "tokens to keep from the initial prompt is greater than the context length",
            "invalid params, context window exceeds limit",
            "Your request exceeded model token limit: 537812 (requested: 131072)",
            "Prompt has 537812 tokens, but the configured context size is 131072 tokens",
            "too large for model with 131072 maximum context length",
            "model_context_window_exceeded",
            "prompt too long; exceeded max context length by 5000 tokens",
            "Range of input length should be [1, 131072]",
            "context_length_exceeded",
            "too many tokens in the request",
        ],
    )
    def test_overflow_detected(self, message: str) -> None:
        assert detect_overflow(message) is True

    @pytest.mark.parametrize(
        "message",
        [
            "Rate limit exceeded, please retry",
            "Invalid API key",
            "Internal server error",
            "Model not found: gpt-4o",
            "Insufficient quota",
            "Connection timeout",
            "Service unavailable",
            "Bad request: missing required parameter",
            "Unauthorized access",
            "",
        ],
    )
    def test_non_overflow_not_detected(self, message: str) -> None:
        assert detect_overflow(message) is False

    def test_pattern_count(self) -> None:
        """确认有 20+ 种模式。"""
        assert len(OVERFLOW_PATTERNS) >= 20

    def test_case_insensitive(self) -> None:
        assert detect_overflow("PROMPT IS TOO LONG") is True
        assert detect_overflow("Exceeds The Context Window") is True
