"""Tests for ExecutionEnv."""

import pytest
import os
import tempfile

from hi_agent.env import AsyncFileSystem
from hi_agent.result import Result


@pytest.fixture
def env():
    return AsyncFileSystem(cwd=tempfile.gettempdir())


@pytest.fixture
def temp_file(env):
    path = os.path.join(tempfile.gettempdir(), "test_hi_agent.txt")
    yield path
    if os.path.exists(path):
        os.unlink(path)


class TestFileSystem:
    @pytest.mark.asyncio
    async def test_read_text_file(self, env, temp_file):
        content = "hello world"
        await env.write_file(temp_file, content)
        result = await env.read_text_file(temp_file)
        assert result.ok
        assert result.value == content

    @pytest.mark.asyncio
    async def test_read_binary_file(self, env, temp_file):
        content = b"binary data"
        await env.write_file(temp_file, content)
        result = await env.read_binary_file(temp_file)
        assert result.ok
        assert result.value == content

    @pytest.mark.asyncio
    async def test_exists(self, env, temp_file):
        assert not (await env.exists(temp_file)).value
        await env.write_file(temp_file, "test")
        assert (await env.exists(temp_file)).value

    @pytest.mark.asyncio
    async def test_file_info(self, env, temp_file):
        await env.write_file(temp_file, "test content")
        result = await env.file_info(temp_file)
        assert result.ok
        assert result.value.kind == "file"
        assert result.value.size == 12

    @pytest.mark.asyncio
    async def test_read_nonexistent(self, env):
        result = await env.read_text_file("nonexistent.txt")
        assert not result.ok
        assert result.error.code == "not_found"

    @pytest.mark.asyncio
    async def test_list_dir(self, env):
        result = await env.list_dir(env.cwd)
        assert result.ok
        assert isinstance(result.value, list)

    @pytest.mark.asyncio
    async def test_create_remove_dir(self, env):
        test_dir = os.path.join(env.cwd, "test_create_dir")
        await env.create_dir(test_dir)
        assert (await env.exists(test_dir)).value
        await env.remove(test_dir, recursive=True)
        assert not (await env.exists(test_dir)).value

    @pytest.mark.asyncio
    async def test_exec(self, env):
        result = await env.exec("echo hello")
        assert result.ok
        assert "hello" in result.value.stdout
        assert result.value.exit_code == 0


from hi_agent.env_types import ShellExecOptions
