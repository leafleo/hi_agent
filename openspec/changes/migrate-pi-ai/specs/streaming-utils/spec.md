## ADDED Requirements

### Requirement: SSE streaming parser
The system SHALL parse Server-Sent Events from provider responses.

#### Scenario: Parse SSE data lines
- **WHEN** feeding SSE stream with "data: {...}\n\n"
- **THEN** yields parsed JSON objects

#### Scenario: Handle done signal
- **WHEN** SSE stream includes "data: [DONE]\n\n"
- **THEN** parser terminates gracefully

#### Scenario: Skip comments and empty lines
- **WHEN** SSE stream includes ": comment\n\n" or empty lines
- **THEN** parser ignores them

### Requirement: Event normalization across providers
The system SHALL normalize provider-specific events to internal event types.

#### Scenario: Normalize OpenAI chunk to TextDeltaEvent
- **WHEN** OpenAI returns chunk with choices[0].delta.content
- **THEN** yields TextDeltaEvent with delta text

#### Scenario: Normalize Anthropic chunk to ToolCallEvent
- **WHEN** Anthropic returns delta with type="tool_use"
- **THEN** yields ToolCallStartEvent/ToolCallDeltaEvent/ToolCallEndEvent

#### Scenario: Normalize usage from final chunk
- **WHEN** provider returns usage in final chunk
- **THEN** yields DoneEvent with Usage populated

### Requirement: Token tracking with tiktoken
The system SHALL track token usage using tiktoken for OpenAI models.

#### Scenario: Count tokens for messages
- **WHEN** calling TokenTracker.count_tokens(messages, model="gpt-4o")
- **THEN** returns token count using cl100k_base encoding

#### Scenario: Accumulate streaming tokens
- **WHEN** streaming with TokenTracker
- **THEN** accumulates input/output tokens per chunk

#### Scenario: Approximate tokens for non-OpenAI models
- **WHEN** counting tokens for Anthropic/Google models
- **THEN** uses character-based approximation (4 chars ≈ 1 token)

### Requirement: Cost calculation
The system SHALL calculate cost from usage and model pricing.

#### Scenario: Calculate cost from usage
- **WHEN** calling CostCalculator.calculate(model, usage)
- **THEN** returns CostBreakdown with input/output/cache costs

#### Scenario: Apply tiered pricing
- **WHEN** usage exceeds tier threshold
- **THEN** applies tier rates to full request

### Requirement: JSON repair for malformed tool arguments
The system SHALL repair malformed JSON from LLM tool calls.

#### Scenario: Repair truncated JSON
- **WHEN** json_repair.repair_json('{"name": "test", "args": {"a": 1')
- **THEN** returns valid JSON with closed braces

#### Scenario: Repair missing quotes
- **WHEN** json_repair.repair_json("{name: test}")
- **THEN** returns {"name": "test"}

### Requirement: Exception hierarchy
The system SHALL provide unified exceptions for all provider errors.

#### Scenario: RateLimitError raised on 429
- **WHEN** provider returns 429 status
- **THEN** raises RateLimitError with retry_after seconds

#### Scenario: AuthenticationError raised on 401
- **WHEN** provider returns 401 status
- **THEN** raises AuthenticationError

#### Scenario: ContextWindowExceededError raised on context length error
- **WHEN** provider returns context length exceeded error
- **THEN** raises ContextWindowExceededError with model limit info