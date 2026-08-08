from __future__ import annotations

import re

# 上下文窗口溢出错误检测模式
# 移植自 pi/ai 的 overflow.ts，覆盖 20+ 种 provider 的错误格式
OVERFLOW_PATTERNS: list[re.Pattern[str]] = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"prompt is too long",  # Anthropic token overflow
        r"request_too_large",  # Anthropic request byte-size overflow (HTTP 413)
        r"input is too long for requested model",  # Amazon Bedrock
        r"exceeds the context window",  # OpenAI (Completions & Responses API)
        r"exceeds (?:the )?(?:model'?s )?maximum context length",  # OpenAI-compatible proxies (LiteLLM)
        r"input token count.*exceeds the maximum",  # Google (Gemini)
        r"maximum prompt length is \d+",  # xAI (Grok)
        r"reduce the length of the messages",  # Groq
        r"maximum context length is \d+ tokens",  # OpenRouter (most backends)
        r"exceeds (?:the )?maximum allowed input length of [\d,]+ tokens?",  # OpenRouter/Poolside
        r"input \(\d+ tokens\) is longer than the model'?s context length",  # Together AI
        r"exceeds the limit of \d+",  # GitHub Copilot
        r"exceeds the available context size",  # llama.cpp server
        r"greater than the context length",  # LM Studio
        r"context window exceeds limit",  # MiniMax
        r"exceeded model token limit",  # Kimi For Coding
        r"too large for model with \d+ maximum context length",  # Mistral
        r"prompt has [\d,]+ tokens?, but the configured context size is [\d,]+ tokens?",  # DS4 server
        r"model_context_window_exceeded",  # z.ai non-standard finish_reason
        r"prompt too long; exceeded (?:max )?context length",  # Ollama explicit overflow error
        r"range of input length should be",  # DashScope / Qwen Token Plan
        r"context[_ ]length[_ ]exceeded",  # Generic fallback
        r"too many tokens",  # Generic fallback
    ]
]


def detect_overflow(error_message: str) -> bool:
    """检测错误消息是否表示上下文窗口溢出。

    返回 True 如果匹配任何已知的溢出模式。
    """
    for pattern in OVERFLOW_PATTERNS:
        if pattern.search(error_message):
            return True
    return False
