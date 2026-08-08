## ADDED Requirements

### Requirement: Unified API client for model-agnostic calls
The system SHALL provide a unified client that routes requests to appropriate providers.

#### Scenario: Client resolves model to provider
- **WHEN** calling client.chat(model="gpt-4o", messages)
- **THEN** routes to OpenAI provider based on model prefix/config

#### Scenario: Client resolves model by alias
- **WHEN** calling client.chat(model="claude-3-5-sonnet", messages)
- **THEN** routes to Anthropic provider

#### Scenario: Client supports explicit provider override
- **WHEN** calling client.chat(model="gpt-4o", messages, provider="openai")
- **THEN** uses specified provider regardless of model name

#### Scenario: Client loads model catalogs on init
- **WHEN** UnifiedAPIClient initialized
- **THEN** loads all registered provider model catalogs

### Requirement: Chat and streaming methods
The system SHALL provide synchronous and streaming chat methods.

#### Scenario: Chat returns complete message
- **WHEN** calling client.chat(messages, model)
- **THEN** returns AssistantMessage with content, usage, stop_reason

#### Scenario: Stream chat yields events
- **WHEN** calling client.stream_chat(messages, model)
- **THEN** returns AsyncGenerator yielding normalized events

#### Scenario: Complete returns final message from stream
- **WHEN** calling client.complete(messages, model)
- **THEN** consumes stream, returns final AssistantMessage

### Requirement: Request options and configuration
The system SHALL support request-level options.

#### Scenario: Temperature and max_tokens passed through
- **WHEN** calling chat with temperature=0.7, max_tokens=1000
- **THEN** passed to provider stream options

#### Scenario: Custom headers merged
- **WHEN** calling chat with custom headers
- **THEN** merged with provider defaults, request headers take precedence

#### Scenario: Timeout and retries configurable
- **WHEN** client configured with timeout=30, max_retries=2
- **THEN** applied to all provider requests