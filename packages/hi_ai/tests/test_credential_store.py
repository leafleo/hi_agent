from __future__ import annotations

import asyncio

import pytest
from hi_ai.auth.credential_store import InMemoryCredentialStore
from hi_ai.auth.types import ApiKeyCredential, AuthType, OAuthCredential


def _cred(key: str | None = None):
    """返回同步 fn，modify 支持同步和异步返回值。"""
    return lambda _: ApiKeyCredential(key=key or "default")


class TestInMemoryCredentialStore:
    @pytest.mark.asyncio
    async def test_read_returns_none_when_empty(self) -> None:
        store = InMemoryCredentialStore()
        assert await store.read("openai") is None

    @pytest.mark.asyncio
    async def test_modify_sets_credential(self) -> None:
        store = InMemoryCredentialStore()
        result = await store.modify("openai", _cred("sk-test"))
        assert result is not None
        assert result.key == "sk-test"
        read_back = await store.read("openai")
        assert read_back is not None
        assert read_back.key == "sk-test"

    @pytest.mark.asyncio
    async def test_modify_sees_current(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify("openai", _cred("sk-1"))
        result = await store.modify(
            "openai",
            lambda c: ApiKeyCredential(key=c.key + "-2") if c else None,
        )
        assert result is not None
        assert result.key == "sk-1-2"

    @pytest.mark.asyncio
    async def test_modify_returns_current_when_fn_returns_none(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify("openai", _cred("sk-x"))
        result = await store.modify("openai", lambda _: None)
        assert result is not None
        assert result.key == "sk-x"

    @pytest.mark.asyncio
    async def test_delete_removes_credential(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify("openai", _cred("sk-del"))
        await store.delete("openai")
        assert await store.read("openai") is None

    @pytest.mark.asyncio
    async def test_delete_nonexistent_is_noop(self) -> None:
        store = InMemoryCredentialStore()
        await store.delete("nope")

    @pytest.mark.asyncio
    async def test_list_returns_metadata(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify("openai", _cred("sk-1"))
        await store.modify(
            "anthropic",
            lambda _: OAuthCredential(access="a", refresh="r", expires=9999999999.0),
        )
        infos = await store.list()
        ids = {info.provider_id for info in infos}
        assert ids == {"openai", "anthropic"}
        types = {info.provider_id: info.type for info in infos}
        assert types["openai"] == AuthType.API_KEY
        assert types["anthropic"] == AuthType.OAUTH

    @pytest.mark.asyncio
    async def test_list_empty(self) -> None:
        store = InMemoryCredentialStore()
        assert await store.list() == []

    @pytest.mark.asyncio
    async def test_concurrent_modify_is_serialized(self) -> None:
        """两个并发 modify 看到序列化的结果。"""
        store = InMemoryCredentialStore()
        call_order: list[str] = []

        async def slow_modify(current: ApiKeyCredential | None) -> ApiKeyCredential:
            cur_key = current.key if current else "None"
            call_order.append(f"start:{cur_key}")
            await asyncio.sleep(0.05)
            call_order.append(f"end:{cur_key}")
            return ApiKeyCredential(key=f"sk-{cur_key}-appended")

        await asyncio.gather(
            store.modify("openai", slow_modify),
            store.modify("openai", slow_modify),
        )

        result = await store.read("openai")
        assert result is not None
        assert result.key == "sk-sk-None-appended-appended"

    @pytest.mark.asyncio
    async def test_different_providers_are_independent(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify("openai", _cred("sk-o"))
        await store.modify("anthropic", _cred("sk-a"))
        assert (await store.read("openai")).key == "sk-o"
        assert (await store.read("anthropic")).key == "sk-a"
        await store.delete("openai")
        assert await store.read("openai") is None
        assert (await store.read("anthropic")).key == "sk-a"

    @pytest.mark.asyncio
    async def test_oauth_credential_stored(self) -> None:
        store = InMemoryCredentialStore()
        await store.modify(
            "anthropic",
            lambda _: OAuthCredential(access="acc", refresh="ref", expires=1234567890.0),
        )
        result = await store.read("anthropic")
        assert result is not None
        assert result.type == AuthType.OAUTH
        assert result.access == "acc"
