from __future__ import annotations

import asyncio
import stat
from pathlib import Path

import pytest
from hi_ai.auth.auth_storage import FileAuthStorage
from hi_ai.auth.types import ApiKeyCredential, AuthType, OAuthCredential


@pytest.fixture
def temp_auth_path(tmp_path: Path) -> str:
    return str(tmp_path / "auth.json")


class TestFileAuthStorage:
    @pytest.mark.asyncio
    async def test_read_returns_none_when_file_missing(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)
        assert await store.read("openai") is None

    @pytest.mark.asyncio
    async def test_modify_creates_file_with_0600(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)
        await store.modify("openai", lambda _: ApiKeyCredential(key="sk-test"))
        assert Path(temp_auth_path).exists()
        mode = stat.S_IMODE(Path(temp_auth_path).stat().st_mode)
        assert mode == 0o600

    @pytest.mark.asyncio
    async def test_modify_creates_parent_dir_0700(self, tmp_path: Path) -> None:
        auth_path = str(tmp_path / "subdir" / "deeper" / "auth.json")
        store = FileAuthStorage(auth_path)
        await store.modify("openai", lambda _: ApiKeyCredential(key="sk-test"))
        parent = Path(auth_path).parent
        mode = stat.S_IMODE(parent.stat().st_mode)
        assert mode == 0o700

    @pytest.mark.asyncio
    async def test_read_after_write(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)
        await store.modify("openai", lambda _: ApiKeyCredential(key="sk-abc"))
        cred = await store.read("openai")
        assert cred is not None
        assert cred.type == AuthType.API_KEY
        assert cred.key == "sk-abc"

    @pytest.mark.asyncio
    async def test_oauth_read_after_write(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)
        await store.modify(
            "anthropic",
            lambda _: OAuthCredential(access="a", refresh="r", expires=9999999999.0),
        )
        cred = await store.read("anthropic")
        assert cred is not None
        assert cred.type == AuthType.OAUTH
        assert cred.access == "a"

    @pytest.mark.asyncio
    async def test_delete_removes_credential(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)
        await store.modify("openai", lambda _: ApiKeyCredential(key="sk-del"))
        await store.delete("openai")
        assert await store.read("openai") is None

    @pytest.mark.asyncio
    async def test_list_returns_metadata(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)
        await store.modify("openai", lambda _: ApiKeyCredential(key="sk-1"))
        await store.modify(
            "anthropic",
            lambda _: OAuthCredential(access="a", refresh="r", expires=9999999999.0),
        )
        infos = await store.list()
        ids = {info.provider_id for info in infos}
        assert ids == {"openai", "anthropic"}

    @pytest.mark.asyncio
    async def test_malformed_json_preserves_snapshot(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)
        await store.modify("openai", lambda _: ApiKeyCredential(key="sk-good"))
        # 写入损坏的 JSON
        Path(temp_auth_path).write_text("{corrupted", encoding="utf-8")
        # store 应保留内存快照
        cred = await store.read("openai")
        assert cred is not None
        assert cred.key == "sk-good"

    @pytest.mark.asyncio
    async def test_concurrent_writes_serialized(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)

        async def slow_modify(current: ApiKeyCredential | None) -> ApiKeyCredential:
            await asyncio.sleep(0.05)
            cur_key = current.key if current else "None"
            return ApiKeyCredential(key=f"sk-{cur_key}-appended")

        await asyncio.gather(
            store.modify("openai", slow_modify),
            store.modify("openai", slow_modify),
        )
        cred = await store.read("openai")
        assert cred is not None
        assert cred.key == "sk-sk-None-appended-appended"

    @pytest.mark.asyncio
    async def test_different_providers_independent(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)
        await store.modify("openai", lambda _: ApiKeyCredential(key="sk-o"))
        await store.modify("anthropic", lambda _: ApiKeyCredential(key="sk-a"))
        assert (await store.read("openai")).key == "sk-o"
        assert (await store.read("anthropic")).key == "sk-a"

    @pytest.mark.asyncio
    async def test_new_instance_reads_existing_file(self, temp_auth_path: str) -> None:
        store1 = FileAuthStorage(temp_auth_path)
        await store1.modify("openai", lambda _: ApiKeyCredential(key="sk-persist"))
        # 新实例应能读取已有文件
        store2 = FileAuthStorage(temp_auth_path)
        cred = await store2.read("openai")
        assert cred is not None
        assert cred.key == "sk-persist"

    @pytest.mark.asyncio
    async def test_empty_file_returns_empty(self, temp_auth_path: str) -> None:
        Path(temp_auth_path).parent.mkdir(parents=True, exist_ok=True)
        Path(temp_auth_path).write_text("", encoding="utf-8")
        store = FileAuthStorage(temp_auth_path)
        assert await store.read("openai") is None
        assert await store.list() == []

    @pytest.mark.asyncio
    async def test_command_style_key_preserved(self, temp_auth_path: str) -> None:
        store = FileAuthStorage(temp_auth_path)
        await store.modify(
            "anthropic",
            lambda _: ApiKeyCredential(key="cmd:op read anthropic-key"),
        )
        cred = await store.read("openai" + "x")  # 读取别的
        assert cred is None
        cred = await store.read("anthropic")
        assert cred is not None
        assert cred.key == "cmd:op read anthropic-key"
