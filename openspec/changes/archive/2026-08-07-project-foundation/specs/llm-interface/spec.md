## ADDED Requirements

### Requirement: Unified LLM API client
The system SHALL provide a unified async client for calling 30+ LLM providers through a consistent interface.

#### Scenario: Client initialization with provider config
- **WHEN** creating UnifiedAPIClient with ModelConfig(provider="openai", model="gpt-4o")
- **THEN** client routes requests to OpenAIProvider

#### Scenario: Client initialization with anthropic provider
- **WHEN** creating UnifiedAPIClient with ModelConfig(provider="anthropic", model="claude-3-5-sonnet")
- **THEN** client routes requests to AnthropicProvider

#### Scenario: Client initialization with google provider
- **WHEN** creating UnifiedAPIClient with ModelConfig(provider="google", model="gemini-1.5-pro")
- **THEN** client routes requests to GoogleProvider

#### Scenario: Client initialization with bedrock provider
- **WHEN** creating UnifiedAPIClient with ModelConfig(provider="bedrock", model="anthropic.claude-3-5-sonnet")
- **THEN** client routes requests to BedrockProvider

#### Scenario: Client initialization with mistral provider
- **WHEN** creating UnifiedAPIClient with ModelConfig(provider="mistral", model="mistral-large")
- **THEN** client routes requests to MistralProvider

### Requirement: Streaming response support
The system SHALL support Server-Sent Events (SSE) streaming for all providers that offer it.

#### Scenario: Streaming chunks delivered incrementally
- **WHEN** calling client.stream_chat(messages)
- **THEN** async iterator yields MessageDelta chunks as they arrive

#### Scenario: Stream handles provider-specific formats
- **WHEN** streaming from OpenAI vs Anthropic
- **THEN** both normalized to internal MessageDelta format

### Requirement: Tool calling / function calling support
The system SHALL normalize tool calling across providers to a unified schema.

#### Scenario: Tool calls parsed from OpenAI response
- **WHEN** OpenAI returns tool_calls in response
- **THEN** parsed to internal ToolCall model with name, arguments, id

#### Scenario: Tool calls parsed from Anthropic response
- **WHEN** Anthropic returns tool_use blocks
- **THEN** parsed to internal ToolCall model with name, arguments, id

### Requirement: Token usage and cost tracking
The system SHALL track input/output tokens and estimated cost per request.

#### Scenario: Usage returned with response
- **WHEN** calling client.chat(messages)
- **THEN** response includes Usage(input_tokens, output_tokens, total_tokens, estimated_cost)

#### Scenario: Streaming usage accumulated
- **WHEN** streaming completes
- **THEN** final usage includes aggregated tokens from all chunks

### Requirement: JSON repair for malformed tool arguments
The system SHALL automatically repair malformed JSON in tool call arguments.

#### Scenario: Malformed JSON repaired
- **WHEN** provider returns truncated/invalid JSON in tool arguments
- **THEN** json-repair produces valid parsed arguments

### Requirement: Provider registry and factory
The system SHALL provide a registry to register and resolve providers by name.

#### Scenario: Custom provider registration
- **WHEN** calling ProviderRegistry.register("custom", CustomProvider)
- **THEN** UnifiedAPIClient can use provider="custom"

### Requirement: Standardized exception hierarchy
The system SHALL provide a unified exception hierarchy for all provider errors.

#### Scenario: Rate limit error mapped
- **WHEN** provider returns 429
- **THEN** raises RateLimitError with retry_after

#### Scenario: Auth error mapped
- **WHEN** provider returns 401
- **THEN** raises AuthenticationError

#### Scenario: Context window exceeded mapped
- **WHEN** provider returns context length error
- **THEN** raises ContextWindowExceededError