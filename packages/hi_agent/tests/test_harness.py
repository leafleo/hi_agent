"""Tests for harness."""

import pytest

from hi_agent.harness.harness import AgentHarness
from hi_agent.harness.result import RunOutcome, RunCompleted


@pytest.fixture
def harness():
    from hi_agent.env import AsyncFileSystem
    from unittest.mock import MagicMock

    env = AsyncFileSystem()
    models = MagicMock()
    return AgentHarness(env=env, models=models)


class TestAgentHarness:
    @pytest.fixture(autouse=True)
    async def _setup_and_teardown(self):
        yield

    @pytest.mark.asyncio
    async def test_harness_creation(self):
        from hi_agent.env import AsyncFileSystem
        from unittest.mock import MagicMock
        env = AsyncFileSystem()
        models = MagicMock()
        h = AgentHarness(env=env, models=models)
        assert h.is_closed is False

    @pytest.mark.asyncio
    async def test_harness_closed_after_close(self):
        from hi_agent.env import AsyncFileSystem
        from unittest.mock import MagicMock
        env = AsyncFileSystem()
        models = MagicMock()
        h = AgentHarness(env=env, models=models)
        await h.close()
        assert h.is_closed is True

    @pytest.mark.asyncio
    async def test_run_requires_models(self):
        from hi_agent.env import AsyncFileSystem
        from unittest.mock import MagicMock
        env = AsyncFileSystem()
        models = MagicMock()
        h = AgentHarness(env=env, models=models)
        outcome = await h.run("test", "hello", model="gpt-4")
        assert isinstance(outcome, RunOutcome)


from hi_agent.env_types import ShellExecOptions
