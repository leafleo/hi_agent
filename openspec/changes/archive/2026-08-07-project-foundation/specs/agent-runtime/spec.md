## ADDED Requirements

### Requirement: Agent loop execution
The system SHALL execute a multi-turn agent loop that coordinates LLM calls, tool execution, and state management.

#### Scenario: Loop runs until completion
- **WHEN** AgentLoop.run(conversation) called
- **THEN** loop iterates: LLM → tool calls → tool execution → LLM → ... until stop condition

#### Scenario: Loop respects max turns limit
- **WHEN** max_turns=10 configured
- **THEN** loop terminates after 10 iterations with MaxTurnsExceeded

#### Scenario: Loop handles early termination
- **WHEN** LLM returns stop signal (no tool calls, final response)
- **THEN** loop returns final conversation state

### Requirement: Tool manager registration and execution
The system SHALL provide a tool manager for registering, validating, and executing tools.

#### Scenario: Tool registration
- **WHEN** ToolManager.register(FileReadTool())
- **THEN** tool available for LLM to call by name

#### Scenario: Tool validation before execution
- **WHEN** LLM calls tool with arguments
- **THEN** arguments validated against tool's JSON schema before execution

#### Scenario: Tool execution with timeout
- **WHEN** tool execution exceeds configured timeout
- **THEN** execution cancelled and ToolTimeoutError raised

#### Scenario: Pre/post execution hooks
- **WHEN** hooks registered for tool
- **THEN** pre_hook runs before, post_hook runs after execution

### Requirement: State management for conversation history
The system SHALL manage conversation state including messages, context window, and metadata.

#### Scenario: Messages appended in order
- **WHEN** user message added, then assistant response, then tool result
- **THEN** state.messages reflects correct chronological order

#### Scenario: Context window truncation
- **WHEN** conversation exceeds max_tokens
- **THEN** oldest messages truncated preserving system prompt and recent context

#### Scenario: Session persistence
- **WHEN** StateManager.save(session_id) called
- **THEN** conversation serialized to JSONL for resume

### Requirement: Event system for observability
The system SHALL emit structured events for all significant operations.

#### Scenario: Turn started event
- **WHEN** agent loop begins new turn
- **THEN** Event(type="turn_started", turn_number=N) emitted

#### Scenario: Tool called event
- **WHEN** tool execution begins
- **THEN** Event(type="tool_called", tool_name, arguments) emitted

#### Scenario: Tool completed event
- **WHEN** tool execution finishes
- **THEN** Event(type="tool_completed", tool_name, result, duration_ms) emitted

#### Scenario: LLM streaming events
- **WHEN** streaming response received
- **THEN** Event(type="llm_delta", content) emitted per chunk

### Requirement: Context window management
The system SHALL intelligently manage context window to fit within model limits.

#### Scenario: Token counting for messages
- **WHEN** estimating tokens for conversation
- **THEN** uses model-appropriate tokenizer (tiktoken for OpenAI, approx for others)

#### Scenario: Smart truncation preserves tools
- **WHEN** truncating conversation
- **THEN** preserves system prompt, recent messages, and pending tool results

### Requirement: Hook system for extensibility
The system SHALL support pre/post hooks for turns and tool executions.

#### Scenario: Pre-turn hook can modify messages
- **WHEN** pre_turn_hook registered
- **THEN** hook receives conversation, can return modified messages

#### Scenario: Post-turn hook receives response
- **WHEN** post_turn_hook registered
- **THEN** hook receives assistant response before next iteration