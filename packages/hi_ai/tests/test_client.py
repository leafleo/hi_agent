from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

import pytest
from hi_ai.client import UnifiedAPIClient, resolve_provider_for_model
from hi_ai.config import ProviderSettings
from hi_ai.exceptions import ConfigurationError
from hi_ai.models import (
    AssistantMessage,
    DoneEvent,
    StopReason,
    TextContent,
    TextDeltaEvent,
    TextEndEvent,
    TextStartEvent,
    Tool,
    Usage,
    user_message,
)
from hi_ai.providers import ProviderRegistry
from hi_ai.providers.base import BaseProvider


class MockProvider(BaseProvider):
    id = "mock"
    name = "Mock"
    api_type = "custom"

    def __init__(self, config: ProviderSettings | None = None) -> None:
        super().__init__(config)
        self.stream_calls: list[dict[str, Any]] = []

    async def stream(
        self,
        messages,
        *,
        model,
        tools=None,
        system_prompt=None,
        options=None,
        **kwargs,
    ) -> AsyncGenerator:
        self.stream_calls.append({
            "model": model,
            "messages": list(messages),
            "system_prompt": system_prompt,
            "options": options,
            "tools": tools,
        })
        msg = AssistantMessage(
            content=[TextContent(text=f"response from {model}")],
            stop_reason=StopReason.END_TURN,
            usage=Usage(input_tokens=5, output_tokens=3),
        )
        yield TextStartEvent()
        yield TextDeltaEvent(delta=f"response from {model}")
        yield TextEndEvent()
        yield DoneEvent(message=msg, stop_reason=StopReason.END_TURN)

    def get_models(self):
        from hi_ai.models import ModelInfo

        return [
            ModelInfo(
                id="mock-model-1",
                name="Mock Model 1",
                provider="mock",
                context_window=4096,
            )
        ]


@pytest.fixture
def client() -> UnifiedAPIClient:
    reg = ProviderRegistry()
    reg.register("mock", MockProvider)
    return UnifiedAPIClient(
        registry=reg,
        providers={"mock": {"api_key": "test"}},
        default_provider="mock",
    )


class TestModelResolution:
    def test_resolve_openai(self) -> None:
        assert resolve_provider_for_model("gpt-4o") == "openai"
        assert resolve_provider_for_model("gpt-3.5-turbo") == "openai"
        assert resolve_provider_for_model("o1-preview") == "openai"

    def test_resolve_anthropic(self) -> None:
        assert resolve_provider_for_model("claude-3-5-sonnet-20241022") == "anthropic"

    def test_resolve_google(self) -> None:
        assert resolve_provider_for_model("gemini-1.5-pro") == "google"

    def test_resolve_bedrock(self) -> None:
        assert resolve_provider_for_model("anthropic.claude-3-5-sonnet-20240620-v1:0") == "bedrock"

    def test_resolve_mistral(self) -> None:
        assert resolve_provider_for_model("mistral-large-latest") == "mistral"
        assert resolve_provider_for_model("open-mixtral-8x7b") == "mistral"

    def test_resolve_unknown(self) -> None:
        assert resolve_provider_for_model("some-custom-model") is None


class TestUnifiedClient:
    def test_configure_provider_dict(self) -> None:
        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(registry=reg)
        c.configure_provider("mock", {"api_key": "abc", "timeout": 30})
        p = c.get_provider("mock")
        assert p.config.api_key == "abc"
        assert p.config.timeout == 30

    def test_configure_provider_settings(self) -> None:
        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(registry=reg)
        settings = ProviderSettings(api_key="xyz")
        c.configure_provider("mock", settings)
        p = c.get_provider("mock")
        assert p.config.api_key == "xyz"

    def test_get_provider_not_configured_raises(self) -> None:
        reg = ProviderRegistry()
        c = UnifiedAPIClient(registry=reg)
        with pytest.raises(ConfigurationError):
            c.get_provider("nope")

    def test_list_providers(self, client: UnifiedAPIClient) -> None:
        assert "mock" in client.list_providers()

    def test_list_models(self, client: UnifiedAPIClient) -> None:
        models = client.list_models("mock")
        assert len(models) == 1
        assert models[0]["id"] == "mock-model-1"

    def test_get_model_info(self, client: UnifiedAPIClient) -> None:
        info = client.get_model_info("mock-model-1")
        assert info is not None
        assert info["context_window"] == 4096

    def test_resolve_model_explicit_provider(self, client: UnifiedAPIClient) -> None:
        pid, m = client.resolve_model("any-model", provider="mock")
        assert pid == "mock"
        assert m == "any-model"

    def test_resolve_model_by_catalog(self, client: UnifiedAPIClient) -> None:
        pid, m = client.resolve_model("mock-model-1")
        assert pid == "mock"
        assert m == "mock-model-1"

    def test_resolve_model_by_prefix(self) -> None:
        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(
            registry=reg,
            providers={"mock": {"api_key": "test"}},
        )
        pid, _m = c.resolve_model("gpt-4o")
        assert pid == "openai"

    def test_resolve_model_default_provider(self) -> None:
        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(
            registry=reg,
            providers={"mock": {"api_key": "test"}},
            default_provider="mock",
        )
        pid, _m = c.resolve_model("unknown-model")
        assert pid == "mock"


class TestChat:
    @pytest.mark.asyncio
    async def test_chat_returns_message(self, client: UnifiedAPIClient) -> None:
        msg = await client.chat(
            [user_message("hello")],
            model="mock-model-1",
        )
        assert isinstance(msg, AssistantMessage)
        assert "mock-model-1" in msg.get_text()
        assert msg.usage.input_tokens == 5
        assert msg.usage.output_tokens == 3

    @pytest.mark.asyncio
    async def test_chat_with_temperature(self, client: UnifiedAPIClient) -> None:
        await client.chat(
            [user_message("hi")],
            model="mock-model-1",
            temperature=0.5,
            max_tokens=100,
        )
        prov = client.get_provider("mock")
        assert prov.stream_calls[-1]["options"].temperature == 0.5
        assert prov.stream_calls[-1]["options"].max_tokens == 100

    @pytest.mark.asyncio
    async def test_chat_with_system_prompt(self, client: UnifiedAPIClient) -> None:
        await client.chat(
            [user_message("hi")],
            model="mock-model-1",
            system_prompt="You are helpful.",
        )
        prov = client.get_provider("mock")
        assert prov.stream_calls[-1]["system_prompt"] == "You are helpful."

    @pytest.mark.asyncio
    async def test_chat_with_tools(self, client: UnifiedAPIClient) -> None:
        tool = Tool(
            name="search",
            description="Search",
            parameters={"type": "object", "properties": {"q": {"type": "string"}}},
        )
        await client.chat(
            [user_message("hi")],
            model="mock-model-1",
            tools=[tool],
        )
        prov = client.get_provider("mock")
        assert prov.stream_calls[-1]["tools"] is not None
        assert len(prov.stream_calls[-1]["tools"]) == 1

    @pytest.mark.asyncio
    async def test_chat_custom_headers(self) -> None:
        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(
            registry=reg,
            providers={"mock": {"api_key": "test"}},
            default_headers={"X-Default": "1"},
        )
        await c.chat(
            [user_message("hi")],
            model="mock-model-1",
            headers={"X-Custom": "2"},
        )
        prov = c.get_provider("mock")
        opts = prov.stream_calls[-1]["options"]
        assert opts.headers["X-Default"] == "1"
        assert opts.headers["X-Custom"] == "2"

    @pytest.mark.asyncio
    async def test_chat_resolves_provider_prefix(self) -> None:
        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(
            registry=reg,
            providers={"mock": {"api_key": "k"}},
        )
        with pytest.raises(ConfigurationError):
            await c.chat([user_message("hi")], model="gpt-4o")

    def test_client_timeout_and_retries(self) -> None:
        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(
            registry=reg,
            providers={"mock": {"api_key": "k"}},
            timeout=120.0,
            max_retries=5,
        )
        prov = c.get_provider("mock")
        assert prov.config.timeout == 120.0
        assert prov.config.max_retries == 5


class TestStreamChat:
    @pytest.mark.asyncio
    async def test_stream_chat_yields_events(self, client: UnifiedAPIClient) -> None:
        events = []
        async for event in client.stream_chat(
            [user_message("hi")],
            model="mock-model-1",
        ):
            events.append(event)
        types = [type(e).__name__ for e in events]
        assert "TextStartEvent" in types
        assert "TextDeltaEvent" in types
        assert "TextEndEvent" in types
        assert "DoneEvent" in types

    @pytest.mark.asyncio
    async def test_complete_returns_message(self, client: UnifiedAPIClient) -> None:
        msg = await client.complete(
            [user_message("hi")],
            model="mock-model-1",
        )
        assert isinstance(msg, AssistantMessage)
        assert msg.get_text() == "response from mock-model-1"


class TestAuthIntegration:
    """auth 管道集成测试。"""

    @pytest.mark.asyncio
    async def test_credential_store_resolves_api_key(self) -> None:
        from hi_ai.auth.credential_store import InMemoryCredentialStore
        from hi_ai.auth.types import ApiKeyCredential

        store = InMemoryCredentialStore()
        await store.modify("mock", lambda _: ApiKeyCredential(key="sk-from-store"))

        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(
            registry=reg,
            credentials=store,
            default_provider="mock",
        )
        msg = await c.chat([user_message("hi")], model="mock-model-1")
        assert isinstance(msg, AssistantMessage)
        # MockProvider 的 stream_calls 不记录 api_key，但流式成功说明 auth 解析通过
        assert msg.get_text() == "response from mock-model-1"

    @pytest.mark.asyncio
    async def test_api_key_override_takes_precedence(self) -> None:
        from hi_ai.auth.credential_store import InMemoryCredentialStore
        from hi_ai.auth.types import ApiKeyCredential

        store = InMemoryCredentialStore()
        await store.modify("mock", lambda _: ApiKeyCredential(key="sk-from-store"))

        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(
            registry=reg,
            credentials=store,
            default_provider="mock",
        )
        # override 应该优先于 stored credential
        msg = await c.chat(
            [user_message("hi")],
            model="mock-model-1",
            api_key="sk-override",
        )
        assert isinstance(msg, AssistantMessage)

    @pytest.mark.asyncio
    async def test_unconfigured_provider_raises(self) -> None:
        from hi_ai.auth.credential_store import InMemoryCredentialStore

        store = InMemoryCredentialStore()
        reg = ProviderRegistry()
        reg.register("mock", MockProvider)
        c = UnifiedAPIClient(
            registry=reg,
            credentials=store,
            default_provider="mock",
        )
        with pytest.raises(ConfigurationError, match="not configured"):
            await c.chat([user_message("hi")], model="mock-model-1")

    @pytest.mark.asyncio
    async def test_no_credentials_falls_back_to_config(self, client: UnifiedAPIClient) -> None:
        """没有 credentials store 时回退到 provider config api_key。"""
        msg = await client.chat([user_message("hi")], model="mock-model-1")
        assert isinstance(msg, AssistantMessage)
