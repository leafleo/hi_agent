from __future__ import annotations

import pytest
from hi_ai.config import ProviderSettings
from hi_ai.exceptions import ConfigurationError
from hi_ai.models import (
    AssistantMessage,
    ModelInfo,
    StopReason,
    TextContent,
    Usage,
)
from hi_ai.providers import (
    BaseProvider,
    ProviderRegistry,
    create_provider,
    get_default_registry,
)
from hi_ai.providers.registry import register_provider


class DummyProvider(BaseProvider):
    id = "dummy"
    name = "Dummy"
    api_type = "custom"
    base_url = "https://dummy.example.com"

    def __init__(self, config: ProviderSettings | None = None) -> None:
        super().__init__(config)
        self.calls: list[dict] = []

    async def stream(self, messages, *, model, tools=None, system_prompt=None, options=None, **kwargs):
        self.calls.append({"model": model, "messages": list(messages)})
        msg = AssistantMessage(
            content=[TextContent(text="ok")],
            stop_reason=StopReason.END_TURN,
            usage=Usage(input_tokens=1, output_tokens=1),
        )
        from hi_ai.models import DoneEvent, TextDeltaEvent

        yield TextDeltaEvent(delta="ok")
        yield DoneEvent(message=msg, stop_reason=StopReason.END_TURN)

    def get_models(self) -> list[ModelInfo]:
        return [
            ModelInfo(
                id="dummy-1",
                name="Dummy 1",
                provider="dummy",
                context_window=4096,
            )
        ]


class TestProviderRegistry:
    def test_register_and_list(self) -> None:
        reg = ProviderRegistry()
        reg.register("dummy", DummyProvider)
        assert "dummy" in reg.list()
        assert reg.has("dummy")

    def test_get_class_unknown_raises(self) -> None:
        reg = ProviderRegistry()
        with pytest.raises(ConfigurationError):
            reg.get_class("nope")

    def test_create_with_dict_config(self) -> None:
        reg = ProviderRegistry()
        reg.register("dummy", DummyProvider)
        p = reg.create("dummy", {"api_key": "k", "base_url": "https://x"})
        assert isinstance(p, DummyProvider)
        assert p.config.api_key == "k"
        assert p.config.base_url == "https://x"
        assert p.config.id == "dummy"

    def test_create_with_settings(self) -> None:
        reg = ProviderRegistry()
        reg.register("dummy", DummyProvider)
        settings = ProviderSettings(api_key="abc", timeout=30)
        p = reg.create("dummy", settings)
        assert p.config.api_key == "abc"
        assert p.config.timeout == 30

    def test_create_with_kwargs(self) -> None:
        reg = ProviderRegistry()
        reg.register("dummy", DummyProvider)
        p = reg.create("dummy", api_key="kw", region="us-east-1")
        assert p.config.api_key == "kw"
        assert p.config.region == "us-east-1"

    def test_create_merges_defaults(self) -> None:
        reg = ProviderRegistry()
        reg.register("dummy", DummyProvider, defaults={"base_url": "https://default"})
        p = reg.create("dummy", api_key="k")
        assert p.config.base_url == "https://default"
        assert p.config.api_key == "k"

    def test_user_config_overrides_defaults(self) -> None:
        reg = ProviderRegistry()
        reg.register("dummy", DummyProvider, defaults={"base_url": "https://default"})
        p = reg.create("dummy", {"base_url": "https://custom"})
        assert p.config.base_url == "https://custom"

    def test_unregister(self) -> None:
        reg = ProviderRegistry()
        reg.register("dummy", DummyProvider)
        reg.unregister("dummy")
        assert not reg.has("dummy")


class TestDefaultRegistry:
    def test_default_registry_has_builtins(self) -> None:
        reg = get_default_registry()
        provider_ids = reg.list()
        for expected in ("openai", "anthropic", "google", "bedrock", "mistral"):
            assert expected in provider_ids, f"{expected} not in {provider_ids}"

    def test_register_provider_function(self) -> None:
        register_provider("dummy-test", DummyProvider)
        p = create_provider("dummy-test", api_key="k")
        assert isinstance(p, DummyProvider)

    def test_create_provider_alias(self) -> None:
        register_provider("dummy-alias", DummyProvider)
        p = create_provider("dummy-alias", {"timeout": 10})
        assert p.config.timeout == 10


class TestBaseProvider:
    @pytest.mark.asyncio
    async def test_stream_simple_returns_message(self) -> None:
        p = DummyProvider(ProviderSettings())
        msg = await p.stream_simple([], model="dummy-1")
        assert msg.role == "assistant"
        assert msg.get_text() == "ok"
        assert msg.usage is not None
        assert msg.usage.output_tokens == 1

    def test_get_models(self) -> None:
        p = DummyProvider()
        models = p.get_models()
        assert len(models) == 1
        assert models[0].id == "dummy-1"

    def test_get_model_returns_match(self) -> None:
        p = DummyProvider()
        m = p.get_model("dummy-1")
        assert m is not None
        assert m.name == "Dummy 1"

    def test_get_model_returns_none_for_unknown(self) -> None:
        p = DummyProvider()
        assert p.get_model("unknown") is None

    def test_base_provider_is_abstract(self) -> None:
        with pytest.raises(TypeError):
            BaseProvider()
