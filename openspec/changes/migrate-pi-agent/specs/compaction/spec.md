# Harness & Compaction Spec

## AgentHarness

The harness is the orchestration layer that ties together:
- Agent loop (for LLM interaction)
- Session persistence (for durability/branching)
- Tool execution (with context)
- Compaction (context window management)
- Skill loading (SKILL.md discovery)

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

┌─────────────────────────────────────────────────────────────┐
│  Lane States                                                 │
├─────────────────────┬───────────────────┬──────────────────┤
│  idle              │  run (active)     │  suspended       │
│  leaf: entry_id    │  open: op_id      │  deferred: handl │
│  no open ops       │  step: assistant  │  operation paused│
└─────────────────────┴───────────────────┴──────────────────┘
```

## Public API

```python
class AgentHarnessError(Exception): ...
class LaneBusy(AgentHarnessError): ...
class MissingIdentities(AgentHarnessError): ...
    lane: str
    tools: list[str]
    models: list[str]
class NoActiveRun(AgentHarnessError): ...
class NothingToResume(AgentHarnessError): ...
class UnknownSkill(AgentHarnessError): ...
class LaneExists(AgentHarnessError): ...
class Closed(AgentHarnessError): ...

class AgentHarness:
    """High-level orchestration for agent sessions with persistence."""

    def __init__(
        self,
        *,
        env: ExecutionEnv,
        models: Models,
        sessions: SessionStorage,  # or SessionFactory
        tools: dict[str, AgentHarnessTool],
        skills: list[Skill] | None = None,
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
        signal: AbortSignal | None = None,
    ) -> AsyncGenerator[AgentEvent, RunOutcome]: ...

    async def compact(
        self, lane: str, *, signal: AbortSignal | None = None
    ) -> CompactionOutcome: ...

    async def branch(
        self, from_lane: str, name: str, *, signal: AbortSignal | None = None
    ) -> BranchOutcome: ...

    async def close(self) -> None: ...
```

## Compaction

```python
class CompactionSettings:
    enabled: bool = True
    reserve_tokens: int = 16384
    keep_recent_tokens: int = 20000

class CompactResult:
    summary: str
    tokens_before: int
    usage: Optional[Usage]
    retained_tail: list[AgentMessage]
    details: Optional[CompactionDetails]

def estimate_context_tokens(messages: list[AgentMessage]) -> ContextUsageEstimate:
    """Estimate context tokens using provider usage when available,
    falling back to char-count heuristic (chars / 4)."""

def should_compact(
    context_tokens: int, context_window: int, settings: CompactionSettings
) -> bool:
    if not settings.enabled:
        return False
    return context_tokens > context_window - settings.reserve_tokens

async def prepare_compaction(
    path_entries: list[Entry], settings: CompactionSettings
) -> Optional[CompactionPreparation]:
    """Find valid cut point, split messages to summarize vs retain."""

async def compact(
    preparation: CompactionPreparation,
    models: Models,
    model: Model,
    *,
    custom_instructions: str | None = None,
    signal: AbortSignal | None = None,
    ...
) -> Result[CompactResult, CompactionError]:
    """Generate summary via LLM call, retain recent messages."""
```

### Token Estimation Heuristics

```
User message:     chars / 4
Assistant message: chars / 4 (includes thinking, tool_calls)
Custom message:   chars / 4
Bash execution:   (command + output) / 4
Summary message:  summary.length / 4

If assistant has .usage: use usage.totalTokens + trailing estimate
```

### Summarization Prompts

The compaction module includes two prompt templates:
1. **Summary**: "Summarize this conversation into structured sections" (Goal, Constraints, Progress, etc.)
2. **Update**: "Update existing summary with new messages"
3. **Turn prefix**: "Summarize the prefix of a split turn for context"

These are LLM prompt strings, not Python code — store as constants.
