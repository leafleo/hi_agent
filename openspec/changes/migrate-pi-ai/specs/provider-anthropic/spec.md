## ADDED Requirements

### Requirement: Anthropic Messages API provider
The system SHALL provide an Anthropic provider implementing the Messages API.

#### Scenario: Stream chat with Messages API
- **WHEN** calling provider.stream(messages, model="claude-3-5-sonnet-20241022")
- **THEN** returns AsyncGenerator yielding normalized events

#### Scenario: Handle tool use in Messages API
- **WHEN** model returns tool_use blocks
- **THEN** parsed to internal ToolCall format, yielded as ToolCallEvents

#### Scenario: Support thinking parameter
- **WHEN** request includes thinking with type and budget
- **THEN** passed to API as thinking configuration

#### Scenario: Support cache control headers
- **WHEN** messages include cache_control
- **THEN** passed to API for prompt caching

#### Scenario: API key authentication
- **WHEN** provider configured with api_key
- **THEN** requests include x-api-key header

### Requirement: Anthropic model catalog
The system SHALL provide a model catalog for Anthropic models.

#### Scenario: Catalog includes current models
- **WHEN** loading Anthropic model catalog
- **THEN** includes claude-3-5-sonnet, claude-3-5-haiku, claude-3-opus, claude-3-sonnet

#### Scenario: Models support reasoning
- **WHEN** inspecting model config
- **THEN** reasoning=true for supported models, thinking_level_map configured