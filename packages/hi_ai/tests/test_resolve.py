from __future__ import annotations

import time
from unittest.mock import MagicMock

import pytest
from hi_ai.auth.credential_store import InMemoryCredentialStore
from hi_ai.auth.resolve import (
    AuthResolutionOverrides,
    ProviderAuthInfo,
    resolve_provider_auth,
)
from hi_ai.auth.types import ApiKeyCredential, OAuthCredential


def _mock_ctx(env_vars: dict[str, str], existing_files: set[str] | None = None) -> MagicMock:
    ctx = MagicMock()
    files = existing_files or set()

    def _env(name: str) -> str | None:
        val = env_vars.get(name)
        if val is not None and val.strip():
            return val
        return None

    ctx.env = MagicMock(side_effect=_env)
    ctx.file_exists = MagicMock(side_effect=lambda path: path in files)
    return ctx


class TestResolveProviderAuth:
    @pytest.mark.asyncio
    async def test_override_takes_precedence(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify("openai", lambda _: ApiKeyCredential(key="sk-stored"))
        ctx = _mock_ctx({"OPENAI_API_KEY": "sk-env"})

        result = await resolve_provider_auth(
            "openai",
            store,
            ctx,
            overrides=AuthResolutionOverrides(api_key="sk-override"),
        )
        assert result is not None
        assert result.auth.api_key == "sk-override"
        assert result.source == "override"

    @pytest.mark.asyncio
    async def test_stored_credential_wins_over_env(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify("openai", lambda _: ApiKeyCredential(key="sk-stored"))
        ctx = _mock_ctx({"OPENAI_API_KEY": "sk-env"})

        result = await resolve_provider_auth("openai", store, ctx)
        assert result is not None
        assert result.auth.api_key == "sk-stored"
        assert result.source == "stored credential"

    @pytest.mark.asyncio
    async def test_env_fallback_when_no_stored(self) -> None:
        store = InMemoryCredentialStore()
        ctx = _mock_ctx({"OPENAI_API_KEY": "sk-env"})

        result = await resolve_provider_auth("openai", store, ctx)
        assert result is not None
        assert result.auth.api_key == "sk-env"
        assert result.source == "env"

    @pytest.mark.asyncio
    async def test_returns_none_when_unconfigured(self) -> None:
        store = InMemoryCredentialStore()
        ctx = _mock_ctx({})

        result = await resolve_provider_auth("openai", store, ctx)
        assert result is None

    @pytest.mark.asyncio
    async def test_command_style_stored_key_resolved(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify(
            "anthropic",
            lambda _: ApiKeyCredential(key="cmd:echo sk-from-cmd"),
        )
        ctx = _mock_ctx({})

        result = await resolve_provider_auth("anthropic", store, ctx)
        assert result is not None
        assert result.auth.api_key == "sk-from-cmd"
        assert result.source == "stored credential"

    @pytest.mark.asyncio
    async def test_ambient_bedrock(self) -> None:
        store = InMemoryCredentialStore()
        ctx = _mock_ctx({"AWS_PROFILE": "default"})

        result = await resolve_provider_auth("amazon-bedrock", store, ctx)
        assert result is not None
        assert result.source == "ambient"
        assert result.auth.api_key is None

    @pytest.mark.asyncio
    async def test_ambient_vertex(self) -> None:
        store = InMemoryCredentialStore()
        ctx = _mock_ctx(
            {"GOOGLE_APPLICATION_CREDENTIALS": "/key.json"},
            {"/key.json"},
        )

        result = await resolve_provider_auth("google-vertex", store, ctx)
        assert result is not None
        assert result.source == "ambient"

    @pytest.mark.asyncio
    async def test_oauth_valid_credential(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify(
            "anthropic",
            lambda _: OAuthCredential(
                access="oauth-access",
                refresh="oauth-refresh",
                expires=time.time() + 3600,
            ),
        )
        ctx = _mock_ctx({})

        result = await resolve_provider_auth("anthropic", store, ctx)
        assert result is not None
        assert result.auth.api_key == "oauth-access"
        assert result.source == "OAuth"

    @pytest.mark.asyncio
    async def test_oauth_expired_falls_back_to_env(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify(
            "anthropic",
            lambda _: OAuthCredential(
                access="expired",
                refresh="refresh",
                expires=time.time() - 100,
            ),
        )
        ctx = _mock_ctx({"ANTHROPIC_API_KEY": "sk-env-fallback"})

        result = await resolve_provider_auth("anthropic", store, ctx)
        assert result is not None
        assert result.auth.api_key == "sk-env-fallback"
        assert result.source == "env"

    @pytest.mark.asyncio
    async def test_no_credentials_store(self) -> None:
        ctx = _mock_ctx({"OPENAI_API_KEY": "sk-env"})

        result = await resolve_provider_auth("openai", None, ctx)
        assert result is not None
        assert result.auth.api_key == "sk-env"

    @pytest.mark.asyncio
    async def test_provider_auth_info_object(self) -> None:
        store = InMemoryCredentialStore()
        ctx = _mock_ctx({"OPENAI_API_KEY": "sk-env"})
        provider = ProviderAuthInfo("openai")

        result = await resolve_provider_auth(provider, store, ctx)
        assert result is not None
        assert result.auth.api_key == "sk-env"

    @pytest.mark.asyncio
    async def test_stored_with_env(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify(
            "cloudflare-ai-gateway",
            lambda _: ApiKeyCredential(key="sk-cf", env={"CF_ACCOUNT_ID": "abc"}),
        )
        ctx = _mock_ctx({})

        result = await resolve_provider_auth("cloudflare-ai-gateway", store, ctx)
        assert result is not None
        assert result.auth.api_key == "sk-cf"
        assert result.env == {"CF_ACCOUNT_ID": "abc"}

    @pytest.mark.asyncio
    async def test_stored_none_key_with_env(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify(
            "cloudflare-ai-gateway",
            lambda _: ApiKeyCredential(key=None, env={"CF_ACCOUNT_ID": "abc"}),
        )
        ctx = _mock_ctx({})

        result = await resolve_provider_auth("cloudflare-ai-gateway", store, ctx)
        assert result is not None
        assert result.auth.api_key is None
        assert result.env == {"CF_ACCOUNT_ID": "abc"}
