# migrate-pi-agent — Design

## Context Mapping: JS → Python

### Core Loop

```
JS: runAgentLoop(prompts, context, config, signal, streamFn)
     → EventStream<AgentEvent, AgentMessage[]>     (callback-based emit)

Python: agent_loop(prompts, context, config, signal, stream_fn)
     → AsyncGenerator[AgentEvent, AgentMessage]    (yield-based, native async)
```

JS uses push-based event streaming via `EventStream.push()` + completion via `stream.end()`.
Python async generators are pull-based but naturally support `async for`. The completion
value (final `AgentMessage[]`) becomes either the return value or a final `agent_end` event
carrying `messages`.

### State Management

JS `agent.ts` uses a mutable `AgentState` object with getters/setters for `tools` and `messages`
(copy-on-assign), plus `isStreaming`, `streamingMessage`, `pendingToolCalls`, `errorMessage`.

Python equivalent: a pydantic model or dataclass with mutable fields. The copy-on-assign
behavior can use `__setattr__` override or property setters that copy the array.

### Event Model

JS `AgentEvent` is a discriminated union (agent_start, turn_start, message_start,
message_update, message_end, turn_end, agent_end, tool_execution_start/update/end).

Python: pydantic discriminated union using `type` Literal field (matching hi_ai's existing
pattern with `Event`).

### ExecutionEnv Abstraction

JS harness tools take an `ExecutionEnv` (extends FileSystem + Shell) — backend-independent
abstraction for filesystem + process execution. Python needs equivalent:

```python
class FileSystem(Protocol):
    cwd: str
    async def read_text_file(self, path: str) -> Result[str, FileError]
    async def write_file(self, path: str, content: str | bytes) -> Result[None, FileError]
    async def list_dir(self, path: str) -> Result[list[FileInfo], FileError]
    ...

class Shell(Protocol):
    async def exec(self, command: str, **opts) -> Result[ShellOutput, ExecutionError]

class ExecutionEnv(FileSystem, Shell): pass
```

The existing `hi_coding_agent` tools don't use this abstraction — they call `aiofiles`/`subprocess`
directly. Question: Should harness tools wrap existing hi_coding_agent implementations, or
reimplement behind ExecutionEnv?

### Session Persistence

JS session is a tree of "entries" (messages, compactions, branch summaries, etc.) persisted
as JSONL with:
- UUID v7 sequencing
- Parent/child entry relationships
- Lane records (concurrent operations)
- Compaction entries with retained tail
- Suspend/resume via deferred handles

Python: `jsonlines` library (already dep) + filelock for concurrency. The session types
(Entry, LogItem, SessionTree, SessionStats) map to pydantic models.

### Compaction

Uses `hi_ai.models.complete_simple` internally to summarize conversation history. Depends on:
- `hi_ai.Models` (the unified client) — already available
- Token estimation via character heuristics (chars/4)
- Provider usage from `AssistantMessage.usage`

This creates a dependency: `hi_agent.compaction` → `hi_ai` (for LLM calls).

### Tool Architecture

JS harness tools (`AgentHarnessTool`) extend `AgentTool` with:
- `execute(toolCallId, params, signal, onUpdate, context)` — takes resolved context
- Context source: either static `TContext` or zero-arg provider `() => TContext | Promise<TContext>`

This is a richer version of `hi_ai.Tool` with context injection per turn.

### Telemetry

The telemetry module (615 lines) handles:
- Session-scoped event logging (agent_start, turn_start, ..., agent_end)
- Provider call metrics (latency, token counts, cost)
- Structured logging with context propagation

Python logging + structlog or just stdlib logging with contextvars.

## Key Decisions

### Decision 1: Async Generator vs EventStream

**Choose**: Async generators. The Python ecosystem idiomatically uses `async for` for
streaming. Pushing to an `EventStream` doesn't translate to Python cleanly. Instead,
`agent_loop` returns an async generator that yields events and raises/returns on completion.

This aligns with how `hi_ai`'s `UnifiedAPIClient.stream_chat` already works (returns
`AsyncGenerator[Event, None]`).

### Decision 2: ExecutionEnv as Protocol

**Choose**: Define `ExecutionEnv` as a Protocol (structural typing) rather than concrete class.
The concrete implementation (async filesystem + shell) will live in `hi_agent/env.py`.
This allows hi_coding_agent to provide its own implementation if needed, and tests
can use a mock.

### Decision 3: AgentState mutability

**Choose**: Use a regular class (not pydantic) for `AgentState` since it has frequent
mutations (appending messages, updating pendingToolCalls). pydantic's immutability/copy
semantics would make this awkward. `AgentContext` and `AgentMessage` etc. remain pydantic
models for serialization/validation.

### Decision 4: Dependency direction

```
hi_ai  (LLM interface)
   ↑
hi_agent  (loop, harness, session, compaction, tools)
   ↑
hi_coding_agent  (CLI + concrete tool implementations)
```

`hi_agent` depends on `hi_ai` for streaming/events/models.
`hi_cording_agent` depends on `hi_agent` for the loop, and may provide its own
ExecutionEnv implementation and concrete tools.

### Decision 5: Session ID format

JS uses UUID v7 (sortable) via `@earendil-works/pi-ai`. Python has `uuid7` package
or can use `ulid-py`. Decision: use `uuid7` library (small, pure Python, drop-in).

## Risks & Open Questions

1. **reducer.ts (667 lines)**: This is NOT a general state management pattern like Redux.
   It's a **crash recovery / state reconstruction** system. Given a persisted log of
   `LaneRecord[]` (operation started, step attempts, tool finished, queue enqueued,
   etc.), it replays records to reconstruct `LaneState` — tracking open operations,
   pending tool batches, deferred handles, and terminal failure states.

   This is the durability layer that makes the harness crash-safe. If a run is
   interrupted mid-tool-call, the reducer can recover the exact state and decide
   whether to resume, retry, or abort.

   **Migration approach**: Port as `hi_agent/session/reducer.py`. It's self-contained
   (only depends on session types) and doesn't need async — pure synchronous replay.

   ```
   JS: RecordLogSlice + records → LaneReductionResult (laneState, config, terminalFailure)
   Python: same — synchronous function taking list[LaneRecord] → LaneState
   ```

2. **AgentHarness complexity**: 508 lines with lane concurrency, suspend/resume,
   deferred handles — this is complex. May need incremental implementation.

3. **Tool argument validation**: JS uses `validateToolArguments` from pi-ai. Python
   equivalent: `jsonschema` (already a dependency of hi_ai).

4. **JSONL format compatibility**: The Python session should ideally be compatible
   with the JS format for cross-tool interoperability.

5. **Branch summarization**: The compaction system can summarize "branches" that
   the agent returns from. This requires understanding the session tree structure.

6. **Tool context resolution**: Harness tools take `ExecutionToolContext` (with `env:
   ExecutionEnv`). The concrete env needs async filesystem + shell. The existing
   `hi_coding_agent` has no such abstraction — this is a new capability.

7. **Telemetry (615 lines)**: Handles session-scoped event logging, provider call
   metrics, structured logging. Can use Python's stdlib `logging` with contextvars
   for context propagation, or `structlog` if available.
