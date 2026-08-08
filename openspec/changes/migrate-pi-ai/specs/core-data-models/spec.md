## ADDED Requirements

### Requirement: Core pydantic data models for LLM protocol
The system SHALL provide pydantic v2 models for all core LLM protocol types ported from pi-ai TypeScript types.

#### Scenario: Message types serialize correctly
- **WHEN** serializing a UserMessage with text content
- **THEN** JSON output matches expected schema with role="user", content array

#### Scenario: AssistantMessage with tool calls serializes
- **WHEN** serializing AssistantMessage with ToolCall content
- **THEN** JSON includes tool calls with id, name, arguments

#### Scenario: ToolResultMessage serializes
- **WHEN** serializing ToolResultMessage with text and image content
- **THEN** JSON includes tool_call_id, tool_name, content array, is_error

### Requirement: Usage and cost tracking models
The system SHALL provide models for token usage and cost calculation.

#### Scenario: Usage tracks all token types
- **WHEN** creating Usage with input, output, cache_read, cache_write, reasoning tokens
- **THEN** total_tokens equals sum of all components

#### Scenario: Cost breakdown calculates correctly
- **WHEN** calculating cost from Usage and ModelCost
- **THEN** returns input, output, cache_read, cache_write, total costs

#### Scenario: Tiered pricing applies
- **WHEN** input tokens exceed tier threshold
- **THEN** higher tier rates apply to full request

### Requirement: Model and Provider configuration models
The system SHALL provide models for model and provider configuration.

#### Scenario: Model config includes all required fields
- **WHEN** creating ModelConfig with id, name, provider, api, base_url, cost, context_window
- **THEN** validation passes, all fields accessible

#### Scenario: Provider config includes auth and models
- **WHEN** creating ProviderConfig with id, name, auth, base_url, models list
- **THEN** validation passes, supports API key and OAuth auth types

### Requirement: Event stream types for async streaming
The system SHALL provide discriminated union types for streaming events.

#### Scenario: Text delta events have correct structure
- **WHEN** creating TextDeltaEvent with content_index and delta
- **THEN** type="text_delta", fields present, discriminator works

#### Scenario: Tool call events have correct structure
- **WHEN** creating ToolCallStartEvent/ToolCallDeltaEvent/ToolCallEndEvent
- **THEN** type discriminator works, tool_call included in end event

#### Scenario: Done and error events terminate stream
- **WHEN** creating DoneEvent or ErrorEvent
- **THEN** includes final AssistantMessage, stop_reason or error_message

### Requirement: Context and Tool models for agent integration
The system SHALL provide Context and Tool models for agent runtime integration.

#### Scenario: Context holds system prompt and messages
- **WHEN** creating Context with system_prompt and messages list
- **THEN** validation passes, messages accept UserMessage/AssistantMessage/ToolResultMessage

#### Scenario: Tool uses pydantic model for parameters
- **WHEN** creating Tool with name, description, parameters (pydantic BaseModel)
- **THEN** parameters schema accessible via model_json_schema()