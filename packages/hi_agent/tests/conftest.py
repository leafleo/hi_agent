"""Shared integration-test fixtures driving a local Ollama model.

The suite skips when Ollama is unreachable or the configured model is
missing. All requests go through the OpenAI-compatible adapter bound to
the local Ollama server.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import AsyncGenerator
from typing import Any

import httpx
import pytest

OLLAMA_BASE_URL = os.environ.get("HI_OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("HI_OLLAMA_MODEL", "qwen2.5:3b")
OPENAI_COMPAT_URL = f"{OLLAMA_BASE_URL}/v1"


def ollama_available() -> bool:
    try:
        r = httpx.get(f"{OPENAI_COMPAT_URL}/models", timeout=3.0)
        if r.status_code != 200:
            return False
        ids = {m.get("id") for m in r.json().get("data", [])}
        return OLLAMA_MODEL in ids
    except Exception:
        return False


ollama_skip = pytest.mark.skipif(
    not ollama_available(),
    reason=f"Ollama unreachable or model {OLLAMA_MODEL} missing",
)


@pytest.fixture
def ollama_model() -> str:
    return OLLAMA_MODEL


@pytest.fixture
def ollama_openai_url() -> str:
    return OPENAI_COMPAT_URL


@pytest.fixture
def ollama_skip_missing() -> bool:
    """True when Ollama is unavailable; tests use it to pytest.skip()."""
    return not ollama_available()


@pytest.fixture
async def agent_env():
    from hi_agent.env import AsyncFileSystem

    tmpdir = tempfile.mkdtemp(prefix="hi-ollama-")
    fs = AsyncFileSystem(cwd=tmpdir)
    yield fs
    await fs.cleanup()


def make_ollama_stream_fn() -> Any:
    """Return a StreamFn(final messages) -> AsyncGenerator[Event] bound to Ollama."""
    from hi_ai.api.openai_completions import OpenAICompletionsApi
    from hi_ai.models import RequestOptions

    api = OpenAICompletionsApi()

    async def _stream(
        model: Any,
        context: Any,
        options: dict[str, Any] | None = None,
    ) -> AsyncGenerator[Any, None]:
        opts = options or {}
        request_options = RequestOptions(
            max_tokens=opts.get("max_tokens", 512),
            temperature=opts.get("temperature", 0.3),
            timeout=opts.get("timeoutMs", 120000) / 1000 if opts.get("timeoutMs") else 120.0,
        )
        async for event in api.stream(
            context.messages,
            model=OLLAMA_MODEL,
            base_url=OPENAI_COMPAT_URL,
            api_key=opts.get("apiKey") or "ollama",
            tools=context.tools,
            system_prompt=context.system_prompt,
            options=request_options,
        ):
            yield event

    return _stream


@pytest.fixture
def ollama_stream_fn():
    return make_ollama_stream_fn()


@pytest.fixture
def ollama_model_config(ollama_model):
    from hi_ai.models import ModelConfig

    return ModelConfig(
        id=ollama_model,
        name=ollama_model,
        provider="openai",
        api="custom",
    )


class OllamaModels:
    """Stub implementing the `.complete()` API used by compaction/harness."""

    def __init__(self, model: str) -> None:
        from hi_ai.api.openai_completions import OpenAICompletionsApi
        from hi_ai.models import RequestOptions, StreamAssembler  # noqa: F401

        self._api = OpenAICompletionsApi()
        self._model = model

    async def complete(
        self,
        messages: list,
        *,
        model: str,
        provider: str | None = None,
        max_tokens: int | None = None,
        signal: Any = None,
        reasoning: str | None = None,
        **kwargs: Any,
    ) -> Any:
        from hi_ai.models import RequestOptions
        from hi_ai.streaming import StreamAssembler

        options = RequestOptions(max_tokens=max_tokens or 512, temperature=0.2)
        assembler = StreamAssembler()
        async for event in (self._fetch(messages, model, options)):
            assembler.handle_event(event)
        return assembler.assemble()

    def _fetch(self, messages, model, options):
        from hi_ai.api.openai_completions import OpenAICompletionsApi

        return OpenAICompletionsApi().stream(
            messages,
            model=self._model,
            base_url=OPENAI_COMPAT_URL,
            api_key="ollama",
            options=options,
        )


@pytest.fixture
def ollama_models(ollama_model):
    return OllamaModels(ollama_model)