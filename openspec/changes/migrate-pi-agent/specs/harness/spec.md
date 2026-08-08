# AgentHarness Spec

## Overview

The AgentHarness is the high-level orchestration layer that ties together:
- Agent loop (for LLM interaction)
- Session persistence (for durability/branching)
- Tool execution (with context)
- Compaction (context window management)
- Skill loading (SKILL.md discovery)

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    AgentHarness                               │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────┐       ┌──────────┐       ┌──────────┐         │
│  │ Session │◀─────▶│  Lane    │◀─────▶│  Agent   │         │
│  │ (dag)   │       │  (state) │       │  Loop    │         │
│  └─────────┘       └──────────┘       └──────────┘         │
│       │                │                    │                │
│       │                ▼                    │                │
│       │          ┌──────────┐               │                │
│       │          │ Reducer  │ (replay log →  │                │
│       │          │ (crash   │  LaneState)    │                │
│       │          │ recovery)│               │                │
│       │          └──────────┘               │                │
│       │                │                    │                │
│       ▼                ▼                    ▼                │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                   │
│  │Compac-   │  │  Tools   │  │ Skills   │                   │
│  │tion      │  │ (exec    │  │ (SKILL.  │                   │
│  │(token    │  │ context) │  │ md)      │                   │
│  │ mgmt)    │  │          │  │          │                   │
│  └──────────┘  └──────────┘  └──────────┘                   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Lane Concurrency Model

```
Lane: A sequential execution context (think: a single agent thread)
  - Each lane has one active operation at a time
  - Lanes share a session DAG but maintain independent leaves
  - Operations: "run" (agent loop), "compaction", "navigation"

┌─────────────────────┬───────────────────┬──────────────────┐
│  idle              │  run (active)     │  suspended       │
│  leaf: entry_id    │  open: op_id      │  deferred: handl │
│  no open ops       │  step: assistant  │  operation paused│
└─────────────────────┴───────────────────┴──────────────────┘
```

## Public API

### Errors

```python
class AgentHarnessError(Exception):
    """Base error for harness operations."""

class LaneBusy(AgentHarnessError):
    lane: str
    operation_id: str
    operation_kind: Literal["run", "compaction", "navigation"]

class MissingIdentities(AgentHarnessError):
    lane: str
    tools: list[str]
    models: list[str]

class NoActiveRun(AgentHarnessError):
    lane: str

class NothingToResume(AgentHarnessError):
    lane: str

class UnknownSkill(AgentHarnessError):
    name: str

class LaneExists(AgentHarnessError):
    lane: str

class Closed(AgentHarnessError):
    """Harness was closed while operation was active."""

class HarnessFault(Exception):
    """Unexpected internal error."""

class HarnessNotImplemented(Exception):
    operation: str
    """The operation is not implemented yet."""
```

### Outcome Types

```python
RunOutcome = Union[
    RunCompleted,   # { kind: "completed", leaf_id, final_entry_id, final_message }
    RunAborted,     # { kind: "aborted", leaf_id, final_entry_id, final_message }
    RunFailed,      # { kind: "failed", leaf_id, error, final_entry_id?, final_message? }
    RunSuspended,   # { kind: "suspended", leaf_id, final_entry_id, deferred }
]

CompactionOutcome = Union[
    CompactionCompleted,  # { kind: "completed", leaf_id, entry: CompactionEntry }
    CompactionDeclined,   # { kind: "declined" | "aborted", leaf_id }
    CompactionFailed,     # { kind: "failed", leaf_id, error }
]
```

### AgentHarness Class

```python
class AgentHarness:
    """High-level orchestration for agent sessions with persistence."""

    def __init__(
        self,
        *,
        env: ExecutionEnv,
        models: Models,  # hi_ai unified client
        sessions: SessionStorage,
        tools: dict[str, AgentHarnessTool],
        skills: list[str] | None = None,  # skill directory paths
        compaction: CompactionSettings | None = None,
        telemetry: TelemetryContext | None = None,
    ) -> None:

    async def run(
        self,
        lane: str,
        prompt: str,
        *,
        model: str,
        tools: list[str] | None = None,
        thinking_level: ThinkingLevel | None = None,
        stream_options: AgentHarnessStreamOptions | None = None,
        signal: asyncio.Event | None = None,  # AbortSignal equivalent
    ) -> tuple[AsyncGenerator[AgentEvent, None], Awaitable[RunOutcome]]:
        """Start an agent run. Returns (event_stream, outcome_coroutine)."""

    async def compact(
        self, lane: str, *, signal: asyncio.Event | None = None
    ) -> CompactionOutcome:

    async def branch(
        self, from_lane: str, name: str, *, signal: asyncio.Event | None = None
    ) -> BranchOutcome:

    async def fetch_entries(
        self, lane: str, entry_ids: list[str], *, signal: asyncio.Event | None = None
    ) -> list[Entry]:

    async def close(self) -> None:
```

## Run Lifecycle

```
run(lane, prompt)
  │
  ├── Check lane not busy → LaneBusy?
  ├── Validate identities → MissingIdentities?
  ├── Provision entries (user message, model change, etc)
  ├── Apply pendingFollowUp/pendingSteer from prior state
  ├── Start run operation in session
  │
  ├── Emit agent_start
  ├── Emit turn_start
  ├── Emit message_start/end (for prompt)
  │
  ├── run_loop():
  │     ├── Resolve effective config (model, thinking, tools) from lane state
  │     ├── transformContext (if configured)
  │     ├── convertToLlm (AgentMessage → Message)
  │     ├── Resolve API key (dynamic per-turn)
  │     ├── stream = streamFn(model, context, options)
  │     │
  │     ├── For each event in stream:
  │     │   ├── Emit message_update (with tool call deltas)
  │     │   └── On "done": assemble final assistant message
  │     │
  │     ├── If stop_reason == "length" or "error" or "aborted":
  │     │   ├── Fail truncated tool calls
  │     │   ├── Emit turn_end
  │     │   ├── Emit agent_end
  │     │   └── Return outcome
  │     │
  │     ├── Extract tool calls from message
  │     ├── If no tool calls:
  │     │   ├── Check shouldStopAfterTurn → if true, return
  │     │   ├── Check getSteeringMessages
  │     │   ├── Check getFollowUpMessages
  │     │   └── If none → emit agent_end, return
  │     │
  │     ├── ExecuteToolCalls():
  │     │   ├── For each batch:
  │     │   │   ├── beforeToolCall (block? → error result)
  │     │   │   ├── Execute allowed tools (parallel or sequential)
  │     │   │   ├── afterToolCall (override result?)
  │     │   │   ├── Emit tool_execution_start/end/update
  │     │   │   └── Emit toolResult messages
  │     │   └── Check early termination (all tools return terminate=True)
  │     │
  │     ├── Emit turn_end
  │     ├── Check shouldStopAfterTurn
  │     ├── Check prepareNextTurn (swap model/thinking/context)
  │     ├── Check getSteeringMessages
  │     ├── Loop back if tool calls exist or messages pending
  │
  ├── Emit agent_end
  └── Return outcome (completed/aborted/failed/suspended)
```

## Key Design Points

1. **Lane isolation**: Each lane runs sequentially; concurrent lanes share the session DAG
2. **Crash recovery**: The reducer replays the JSONL log to reconstruct LaneState
3. **Compaction orchestration**: Triggered by token threshold or overflow, runs as a separate operation
4. **Suspension**: A run can be suspended mid-execution (deferred handle) and resumed later
5. **Steering/follow-up**: Messages can be enqueued during a run and processed at turn boundaries
