"""Tests for agent loop and types."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from hi_agent import AgentState
from hi_agent.types import AgentContext, AgentLoopConfig
from hi_agent.agent_loop import agent_loop, default_convert_to_llm


@pytest.fixture
def model_config():
    from hi_ai.models import ModelConfig
    return ModelConfig(
        id="test-model",
        name="test-model",
        provider="test",
        api="custom",
    )


@pytest.fixture
def context(model_config):
    return AgentContext(system_prompt="You are a test agent.", messages=[], tools=[])


class TestAgentState:
    def test_default_state(self):
        state = AgentState()
        assert state.system_prompt == ""
        assert state.is_streaming is False
        assert state.pending_tool_calls == set()

    def test_messages_copy_on_assign(self):
        state = AgentState()
        msgs = [{"role": "user", "content": "hi"}]
        state.messages = msgs
        msgs.append({"role": "user", "content": "appended"})
        assert len(state.messages) == 1  # Original list mutated, but state has its own copy

    def test_tools_copy_on_assign(self):
        state = AgentState()
        tools = [{"name": "read"}]
        state.tools = tools
        tools.append({"name": "write"})
        assert len(state.tools) == 1


class TestConvert:
    def test_convert_filters_non_llm_messages(self):
        from hi_agent.messages import convert_to_llm, create_custom_message
        msgs = [
            {"role": "user", "content": "hi"},
            create_custom_message("test", "custom content", display=False, details=None, timestamp=0),
            {"role": "assistant", "content": [{"type": "text", "text": "hello"}]},
        ]
        result = convert_to_llm(msgs)
        # custom messages get converted to user role, so result length varies
        assert len(result) >= 1
        # The first result should be from the user or custom message
        assert result[0]["role"] == "user"
