"""AgentHarness — high-level orchestration for agent sessions.

This is the main entry point that ties together:
- Agent loop (for LLM interaction)
- Session persistence (for durability/branching)
- Tool execution (with context)
- Compaction (context window management)
- Skill loading (SKILL.md)

This is a minimal implementation — full crash recovery via reducer is in
session.reducer.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from hi_agent.result import Result, ok, err, get_or_throw
from hi_agent.harness.result import (
    RunOutcome, RunCompleted, RunAborted, RunFailed, RunSuspended,
    CompactionOutcome, CompactionCompleted, CompactionDeclined,
    CompactionAborted, CompactionFailed, OperationError,
)
from hi_agent.harness.telemetry import TelemetryContext, NOOP_TELEMETRY_CONTEXT
from hi_agent.harness.types import AgentHarnessTool
from hi_agent.env_types import ExecutionEnv
from hi_agent.types import AgentContext, AgentLoopConfig
from hi_agent.agent_loop import agent_loop, default_convert_to_llm

logger = logging.getLogger("hi_agent.harness")


class AgentHarnessError(Exception):
    """Base error for harness operations."""

class LaneBusy(AgentHarnessError):
    def __init__(self, lane: str, operation_id: str, operation_kind: str, message: str) -> None:
        super().__init__(message)
        self.lane = lane
        self.operation_id = operation_id
        self.operation_kind = operation_kind

class MissingIdentities(AgentHarnessError):
    def __init__(self, lane: str, tools: list[str], models: list[str], message: str) -> None:
        super().__init__(message)
        self.lane = lane
        self.tools = tools
        self.models = models

class NoActiveRun(AgentHarnessError):
    def __init__(self, lane: str) -> None:
        super().__init__(f"No active run in lane: {lane}")
        self.lane = lane

class NothingToResume(AgentHarnessError):
    def __init__(self, lane: str) -> None:
        super().__init__(f"Nothing to resume in lane: {lane}")
        self.lane = lane

class UnknownSkill(AgentHarnessError):
    def __init__(self, name: str, message: str) -> None:
        super().__init__(message)
        self.name = name

class LaneExists(AgentHarnessError):
    def __init__(self, lane: str) -> None:
        super().__init__(f"Lane already exists: {lane}")
        self.lane = lane

class InvalidLane(AgentHarnessError):
    def __init__(self, lane: str, reason: str) -> None:
        super().__init__(f"Invalid lane {lane}: {reason}")
        self.lane = lane

class NothingToCompact(AgentHarnessError):
    def __init__(self, lane: str) -> None:
        super().__init__(f"Nothing to compact in lane: {lane}")
        self.lane = lane

class Closed(AgentHarnessError):
    def __init__(self, message: str) -> None:
        super().__init__(message)


class HarnessFault(Exception):
    """Unexpected internal error in the harness."""
    def __init__(self, message: str, cause: Optional[Exception] = None) -> None:
        super().__init__(message)
        self.cause = cause


class HarnessClosed(Exception):
    def __init__(self) -> None:
        super().__init__("AgentHarness was closed while the operation was active")


class HarnessNotImplemented(Exception):
    def __init__(self, operation: str) -> None:
        super().__init__(f"AgentHarness.{operation} is not implemented yet")
        self.operation = operation


class AgentHarness:
    """High-level orchestration for agent sessions with persistence.

    This implementation provides the core API surface. Full crash recovery
    (reducer-based state reconstruction) requires the session persistence layer.
    When sessions are not configured, it operates in "ephemeral" mode.
    """

    def __init__(
        self,
        *,
        env: ExecutionEnv,
        models: Any,  # hi_ai.UnifiedAPIClient
        sessions: Any = None,  # SessionStorage (optional for ephemeral mode)
        tools: dict[str, AgentHarnessTool] | None = None,
        skills: list[str] | None = None,
        compaction: dict[str, Any] | None = None,
        telemetry: Optional[TelemetryContext] = None,
    ) -> None:
        self._env = env
        self._models = models
        self._sessions = sessions
        self._tools = tools or {}
        self._skills = skills or []
        self._compaction = compaction or {"enabled": True, "reserve_tokens": 16384, "keep_recent_tokens": 20000}
        self._telemetry = telemetry or NOOP_TELEMETRY_CONTEXT
        self._closed = False
        self._active_lanes: dict[str, str] = {}  # lane -> operation_id

    async def close(self) -> None:
        self._closed = True
        if self._sessions:
            await self._sessions.cleanup()
        await self._env.cleanup()

    @property
    def is_closed(self) -> bool:
        return self._closed

    async def run(
        self,
        lane: str,
        prompt: str,
        *,
        model: str,
        tools: list[str] | None = None,
        thinking_level: Optional[str] = None,
        stream_options: dict[str, Any] | None = None,
        signal: Any = None,
    ) -> RunOutcome:
        """Run an agent loop in the given lane.

        Returns the run outcome (completed/aborted/failed/suspended).
        """
        if self._closed:
            raise Closed("AgentHarness was closed")

        if lane in self._active_lanes:
            raise LaneBusy(lane, self._active_lanes[lane], "run",
                          f"Lane {lane} is already running")

        # Validate tools exist
        if tools:
            missing = [t for t in tools if t not in self._tools]
            if missing:
                available = list(self._tools.keys())
                raise MissingIdentities(lane, missing, [model],
                                       f"Unknown tools: {missing}. Available: {available}")

        self._active_lanes[lane] = f"run-{model}"

        try:
            outcome = await self._run_internal(
                lane, prompt, model, tools, thinking_level, stream_options, signal
            )
            return outcome
        except NotImplementedError as e:
            return RunFailed(leaf_id=lane, error=OperationError(
                code="not_implemented", message=str(e)
            ))
        except Exception as e:
            logger.exception(f"Run failed in lane {lane}")
            return RunFailed(leaf_id=lane, error=OperationError(
                code="unknown", message=str(e)
            ))
        finally:
            self._active_lanes.pop(lane, None)

    async def _run_internal(
        self, lane: str, prompt: str, model: str,
        tools: list[str] | None, thinking_level: Optional[str],
        stream_options: dict[str, Any] | None, signal: Any,
    ) -> RunOutcome:
        """Internal run implementation — can be overridden for full impl."""
        if self._sessions is None:
            return await self._run_ephemeral(prompt, model, tools, thinking_level, signal, stream_options)

        raise HarnessNotImplemented("run-with-persistence")

    async def _run_ephemeral(
        self, prompt: str, model: str, tools: list[str] | None,
        thinking_level: Optional[str], signal: Any,
        stream_options: dict[str, Any] | None = None,
    ) -> RunOutcome:
        """Run without session persistence (ephemeral mode)."""
        from hi_ai.models import Context, ModelConfig
        from hi_agent.skills import load_skills, format_skills_for_system_prompt
        from hi_agent.messages import convert_to_llm

        # Resolve model
        model_config = await self._resolve_model(model)

        # Build tool set
        tool_objs = []
        if tools:
            for tname in tools:
                if tname in self._tools:
                    tool_objs.append(self._tools[tname])

        # Load skills
        loaded_skills: list = []
        if self._skills:
            for skill_dir in self._skills:
                skills_result = await load_skills(self._env, skill_dir)
                loaded_skills.extend(skills_result[0])

        system_prompt = format_skills_for_system_prompt(loaded_skills) if loaded_skills else ""

        context = AgentContext(
            system_prompt=system_prompt,
            messages=[],
            tools=tool_objs,
            env=self._env,
        )

        config = AgentLoopConfig(
            model=model_config,
            convert_to_llm=default_convert_to_llm,
            signal=signal,
            reasoning=thinking_level,
            api_key=stream_options.get("apiKey") if stream_options else None,
            headers=stream_options.get("headers") if stream_options else None,
        )

        # Build prompt message
        from hi_ai.models import UserMessage
        prompt_msg = UserMessage(role="user", content=prompt)
        context.messages.append(prompt_msg)

        # Run the agent loop
        gen, outcome_coro = await agent_loop(
            [prompt_msg], context, config, signal,
            self._get_stream_fn(model_config),
        )

        final_message = None
        async for event in gen:
            if event.get("type") == "agent_end":
                final_message = event.get("messages", [None])[-1] if event.get("messages") else None

        outcome = RunCompleted(
            leaf_id="root",
            final_message=final_message,
        )
        return outcome

    async def _resolve_model(self, model: str) -> ModelConfig:
        """Resolve model name to ModelConfig."""
        from hi_ai.models import ModelConfig
        if self._models and hasattr(self._models, 'list_models'):
            models = self._models.list_models()
            for m in models:
                if m.get("id") == model:
                    return ModelConfig(**m)
        # Fallback
        return ModelConfig(
            id=model,
            name=model,
            provider=model.split("-")[0] if "-" in model else model,
            api="custom",
        )

    def _build_system_prompt(self, skills: list) -> str:
        """Build system prompt with skill injection."""
        from hi_agent.skills import format_skills_for_system_prompt
        skill_text = format_skills_for_system_prompt(skills) if skills else ""
        return skill_text if skill_text else ""

    def _get_stream_fn(self, model_config: ModelConfig) -> Any:
        """Get the stream function for the given model."""
        from hi_agent.stream_fn import get_default_stream_fn
        return get_default_stream_fn()

    async def compact(self, lane: str, *, signal: Any = None) -> CompactionOutcome:
        """Trigger compaction for a lane."""
        if self._sessions is None:
            return CompactionDeclined(leaf_id=lane)
        raise HarnessNotImplemented("compact-with-persistence")

    async def branch(self, from_lane: str, name: str, *, signal: Any = None) -> Any:
        """Branch from a lane."""
        if self._sessions is None:
            return None
        raise HarnessNotImplemented("branch-with-persistence")
