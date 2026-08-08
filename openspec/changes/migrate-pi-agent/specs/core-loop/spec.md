# Agent Loop Spec

## Core Types (`hi_agent/types.py`)

```python
class AgentMessage(pydantic BaseModel):
    """Union of LLM messages + custom messages.

    Extends Message from hi_ai with custom message types for the agent.
    Uses pydantic discriminated union on `role` field.
    """
    role: Literal["user", "assistant", "toolResult", "bashExecution", "custom",
                   "branchSummary", "compactionSummary"]
    # Fields vary by role — use Union with discriminator

class AgentTool(Tool):
    """Tool definition with execute method."""
    label: str
    prepare_arguments: Optional[Callable[[unknown], dict]]  # arg prep before schema validation
    execute: Callable[[str, dict, Optional[AbortSignal], Optional[Callable], Any],
                      Awaitable[AgentToolResult]]
    execution_mode: Optional[Literal["sequential", "parallel"]]

class AgentState:
    """Mutable agent state (NOT pydantic — frequent mutations)."""
    system_prompt: str
    model: Model
    thinking_level: ThinkingLevel
    tools: list[AgentTool]  # copy-on-assign
    messages: list[AgentMessage]  # copy-on-assign
    is_streaming: bool
    streaming_message: Optional[AgentMessage]
    pending_tool_calls: Set[str]
    error_message: Optional[str]

class AgentContext:
    """Snapshot of context passed to LLM."""
    system_prompt: str
    messages: list[AgentMessage]
    tools: Optional[list[AgentTool]]

class AgentLoopConfig(SimpleStreamOptions):
    """Configuration for agent loop run."""
    model: Model
    convert_to_llm: Callable[[list[AgentMessage]], Awaitable[list[Message]]]
    transform_context: Optional[Callable[[list[AgentMessage], AbortSignal], Awaitable[list[AgentMessage]]]]
    get_api_key: Optional[Callable[[str], Awaitable[Optional[str]]]]
    should_stop_after_turn: Optional[Callable[[ShouldStopAfterTurnContext], Awaitable[bool]]]
    prepare_next_turn: Optional[Callable[[PrepareNextTurnContext], Awaitable[Optional[AgentLoopTurnUpdate]]]]
    get_steering_messages: Optional[Callable[[], Awaitable[list[AgentMessage]]]]
    get_follow_up_messages: Optional[Callable[[], Awaitable[list[AgentMessage]]]]
    tool_execution: ToolExecutionMode = "parallel"
    before_tool_call: Optional[Callable[[BeforeToolCallContext, Optional[AbortSignal]], Awaitable[Optional[BeforeToolCallResult]]]]
    after_tool_call: Optional[Callable[[AfterToolCallContext, Optional[AbortSignal]], Awaitable[Optional[AfterToolCallResult]]]]

class AgentEvent(BaseModel):
    """Discriminated union on `type` field."""
    type: Literal["agent_start", "agent_end", "turn_start", "turn_end",
                   "message_start", "message_update", "message_end",
                   "tool_execution_start", "tool_execution_update", "tool_execution_end"]
    # Additional fields per type...

class ToolExecutionMode = Literal["sequential", "parallel"]
ThinkingLevel = Literal["off", "minimal", "low", "medium", "high", "xhigh", "max"]
```

## Agent Loop (`hi_agent/agent_loop.py`)

### Public API

```python
async def agent_loop(
    prompts: list[AgentMessage],
    context: AgentContext,
    config: AgentLoopConfig,
    signal: Optional[AbortSignal],
    stream_fn: StreamFn,
) -> AsyncGenerator[AgentEvent, None]

async def agent_loop_continue(
    context: AgentContext,
    config: AgentLoopConfig,
    signal: Optional[AbortSignal],
    stream_fn: StreamFn,
) -> AsyncGenerator[AgentEvent, None]

async def run_agent_loop(
    prompts: list[AgentMessage],
    context: AgentContext,
    config: AgentLoopConfig,
    emit: AgentEventSink,
    signal: Optional[AbortSignal],
    stream_fn: StreamFn,
) -> list[AgentMessage]
```

### Loop Logic Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    run_agent_loop                            │
├─────────────────────────────────────────────────────────────┤
│  1. Emit agent_start, turn_start                            │
│  2. Emit message_start/end for each prompt                  │
│  3. Call run_loop(context, newMessages, config, ...)        │
│     └─ returns final messages list                         │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                    run_loop (inner)                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  pending = getSteeringMessages()                             │
│  WHILE True:                                                 │
│    ├─ WHILE hasMoreToolCalls OR pending:                     │
│    │   ├─ Emit turn_start (if not first)                    │
│    │   ├─ Inject pending messages                          │
│    │   ├─ Stream assistant response  ──┐                   │
│    │   ├─ Convert to tool calls          │                   │
│    │   ├─ Execute tool calls             │                   │
│    │   ├─ Emit turn_end                  │                   │
│    │   ├─ Check shouldStopAfterTurn      │                   │
│    │   ├─ Check prepareNextTurn          │                   │
│    │   └─ pending = getSteeringMessages() │                   │
│    │                                     │                   │
│    │  followUp = getFollowUpMessages()   │                   │
│    │  IF followUp:                       │                   │
│    │    pending = followUp              │                   │
│    │    continue                         │                   │
│    │  break                              │                   │
│    └─────────────────────────────────────┘                   │
│                                                              │
│  Emit agent_end                                               │
└─────────────────────────────────────────────────────────────┘
```

### Tool Execution

```
execute_tool_calls(context, message, config, signal, emit):
  1. Filter toolCalls from assistant message content
  2. If stopReason == "length":
     → fail all tool calls (truncated arguments)
  3. If "parallel" mode:
     → Prepare all (beforeToolCall)
     → Execute allowed ones concurrently
     → Emit tool_execution_end in completion order
     → Emit tool result messages in assistant source order
  4. If "sequential" mode:
     → For each tool call:
       → Prepare (beforeToolCall)
       → Execute
       → Emit tool_execution_end
       → Emit tool result message
```

### Stop Conditions

1. **stopReason == "error" or "aborted"**: emit turn_end + agent_end, return
2. **shouldStopAfterTurn returns True**: emit agent_end, return
3. **No more tool calls AND no steering/follow-up messages**: exit inner loop, check follow-ups
4. **AbortSignal triggered**: propagate, emit error event

### Stream Function Contract

```python
StreamFn = Callable[
    [Model, AgentContext, Optional[SimpleStreamOptions]],
    AsyncGenerator[Event, None]
]
# Must NOT throw for request/model/runtime failures.
# Failures encoded via ErrorEvent + stop_reason="error" in final DoneEvent.
```
