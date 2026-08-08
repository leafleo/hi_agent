from __future__ import annotations

import pytest
from hi_ai.auth.resolve_config_value import resolve_config_value


class TestResolveConfigValue:
    @pytest.mark.asyncio
    async def test_none_returns_none(self) -> None:
        assert await resolve_config_value(None) is None

    @pytest.mark.asyncio
    async def test_plain_string(self) -> None:
        assert await resolve_config_value("sk-abc123") == "sk-abc123"

    @pytest.mark.asyncio
    async def test_empty_string(self) -> None:
        assert await resolve_config_value("") == ""

    @pytest.mark.asyncio
    async def test_command_execution(self) -> None:
        result = await resolve_config_value("cmd:echo sk-from-cmd")
        assert result == "sk-from-cmd"

    @pytest.mark.asyncio
    async def test_command_with_newline_stripped(self) -> None:
        result = await resolve_config_value("cmd:printf 'sk-with-newline\\n'")
        assert result == "sk-with-newline"

    @pytest.mark.asyncio
    async def test_command_failure_raises(self) -> None:
        with pytest.raises(RuntimeError, match="exited with code"):
            await resolve_config_value("cmd:exit 1")

    @pytest.mark.asyncio
    async def test_command_timeout(self) -> None:
        with pytest.raises(RuntimeError, match="timed out"):
            await resolve_config_value("cmd:sleep 60")

    @pytest.mark.asyncio
    async def test_command_empty_output(self) -> None:
        result = await resolve_config_value("cmd:printf ''")
        assert result is None

    @pytest.mark.asyncio
    async def test_env_passed_to_command(self) -> None:
        result = await resolve_config_value(
            "cmd:echo $TEST_VAR",
            env={"TEST_VAR": "sk-from-env"},
        )
        assert result == "sk-from-env"
