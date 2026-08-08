# hi-agent: Core agent runtime

from __future__ import annotations

from typing import Any

from hi_agent.agent import AgentState, DEFAULT_MODEL, DEFAULT_THINKING_LEVEL
from hi_agent.types import (
    AgentContext,
    AgentEventSink,
    AgentLoopConfig,
    AgentLoopTurnUpdate,
    AgentMessage,
    BeforeToolCallContext,
    BeforeToolCallResult,
    PrepareNextTurnContext,
    QueueMode,
    ShouldStopAfterTurnContext,
    StreamFn,
    ThinkingLevel,
    ToolExecutionMode,
)
from hi_agent.agent_loop import (
    agent_loop,
    agent_loop_continue,
    default_convert_to_llm,
    _run_agent_loop,
    _run_agent_loop_continue,
)
from hi_agent.stream_fn import (
    get_default_stream_fn,
    get_default_client,
    set_default_client,
)
from hi_agent.proxy import EventProxy, proxy_events

__version__ = "0.1.0"

_LAZY_EXPORTS = {
    "AgentHarness": ("hi_agent.harness.harness", "AgentHarness"),
    "Session": ("hi_agent.session.session", "Session"),
    "MemorySession": ("hi_agent.session.memory", "MemorySession"),
    "SessionStorage": ("hi_agent.session.jsonl_storage", "SessionStorage"),
    "ExecutionEnv": ("hi_agent.env_types", "ExecutionEnv"),
    "AsyncFileSystem": ("hi_agent.env", "AsyncFileSystem"),
    "Skill": ("hi_agent.skills", "Skill"),
    "create_bash_tool": ("hi_agent.tools.bash", "create_bash_tool"),
    "create_read_tool": ("hi_agent.tools.read", "create_read_tool"),
    "create_write_tool": ("hi_agent.tools.write", "create_write_tool"),
    "create_edit_tool": ("hi_agent.tools.edit", "create_edit_tool"),
    "create_edit_diff_tool": ("hi_agent.tools.edit_diff", "create_edit_diff_tool"),
    "load_skills": ("hi_agent.skills", "load_skills"),
    "format_skills_for_system_prompt": ("hi_agent.skills", "format_skills_for_system_prompt"),
}

__all__ = [
    # Types
    "AgentContext",
    "AgentEventSink",
    "AgentLoopConfig",
    "AgentLoopTurnUpdate",
    "AgentMessage",
    "BeforeToolCallContext",
    "BeforeToolCallResult",
    "PrepareNextTurnContext",
    "QueueMode",
    "ShouldStopAfterTurnContext",
    "StreamFn",
    "ThinkingLevel",
    "ToolExecutionMode",
    # Agent
    "AgentState",
    "DEFAULT_MODEL",
    "DEFAULT_THINKING_LEVEL",
    # Agent Loop
    "agent_loop",
    "agent_loop_continue",
    "default_convert_to_llm",
    "run_agent_loop",
    "run_agent_loop_continue",
    # Stream
    "get_default_stream_fn",
    "get_default_client",
    "set_default_client",
    # Proxy
    "EventProxy",
    "proxy_events",
    # Lazy
    "AgentHarness",
    "Session",
    "MemorySession",
    "SessionStorage",
    "ExecutionEnv",
    "AsyncFileSystem",
    "Skill",
    "create_bash_tool",
    "create_read_tool",
    "create_write_tool",
    "create_edit_tool",
    "create_edit_diff_tool",
    "load_skills",
    "format_skills_for_system_prompt",
]


def __getattr__(name: str) -> Any:
    if name in _LAZY_EXPORTS:
        from importlib import import_module
        module_name, attr = _LAZY_EXPORTS[name]
        module = import_module(module_name)
        value = getattr(module, attr)
        globals()[name] = value
        return value
    raise AttributeError(f"module 'hi_agent' has no attribute {name!r}")
