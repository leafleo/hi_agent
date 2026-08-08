## ADDED Requirements

### Requirement: OpenAI Responses API provider
The system SHALL provide an OpenAI provider implementing the Responses API.

#### Scenario: Stream chat with Responses API
- **WHEN** calling provider.stream(messages, model="gpt-4o")
- **THEN** returns AsyncGenerator yielding normalized events

#### Scenario: Handle tool calls in Responses API
- **WHEN** model returns tool_calls in response
- **THEN** parsed to internal ToolCall format, yielded as ToolCallEvents

#### Scenario: Support reasoning effort parameter
- **WHEN** request includes reasoning_effort
- **THEN** passed to API as reasoning.effort

#### Scenario: Stream handles usage in final chunk
- **WHEN** stream completes
- **THEN** final event includes Usage with input/output tokens

### Requirement: OpenAI Completions API provider
The system SHALL provide an OpenAI provider implementing the Completions API.

#### Scenario: Stream chat with Completions API
- **WHEN** calling provider.stream(messages, model="gpt-3.5-turbo")
- **THEN** returns AsyncGenerator using chat completions endpoint

#### Scenario: Auto-detect API compatibility
- **WHEN** base_url points to OpenAI-compatible endpoint
- **THEN** compat settings auto-detected (store, developer role, reasoning_effort)

#### Scenario: Handle stream_options for usage
- **WHEN** streaming with include_usage=true
- **THEN** final chunk includes usage, parsed to internal Usage

### Requirement: OpenAI model catalog
The system SHALL provide a model catalog for OpenAI models.

#### Scenario: Catalog includes current models
- **WHEN** loading OpenAI model catalog
- **THEN** includes gpt-4o, gpt-4o-mini, gpt-4-turbo, gpt-3.5-turbo variants

#### Scenario: Models have cost and context window
- **WHEN** inspecting model config
- **THEN** includes input/output cost per million tokens, context_window, max_tokens