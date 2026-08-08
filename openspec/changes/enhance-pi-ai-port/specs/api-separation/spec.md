## ADDED Requirements

### Requirement: API implementation interface
The system SHALL provide an abstract base class for API stream implementations that is independent of any specific provider.

#### Scenario: ApiImplementation defines stream contract
- **WHEN** implementing a new API module
- **THEN** must subclass ApiImplementation and implement `stream(model, context, options, auth)` returning AsyncGenerator[Event, None]

#### Scenario: API implementation uses model.base_url
- **WHEN** streaming with a model whose provider has a custom base_url
- **THEN** API implementation connects to model.base_url, not a hardcoded provider URL

#### Scenario: API implementation uses auth.api_key
- **WHEN** auth resolution provides an api_key
- **THEN** API implementation uses it for authentication, not a provider-level config field

### Requirement: Provider as thin factory
The system SHALL separate provider configuration from API implementation, with providers holding a reference to an ApiImplementation instance.

#### Scenario: Provider holds API reference
- **WHEN** creating a provider via create_provider()
- **THEN** provider stores an api reference (ApiImplementation or dict of ApiImplementation keyed by api type)

#### Scenario: Provider delegates stream to API implementation
- **WHEN** calling provider.stream(model, context, options)
- **THEN** provider delegates to the ApiImplementation associated with model.api

#### Scenario: Single-API provider
- **WHEN** provider has one API implementation
- **THEN** all models use that implementation regardless of model.api value

#### Scenario: Multi-API provider
- **WHEN** provider has a dict of API implementations keyed by api type
- **THEN** model.api determines which implementation handles the request

### Requirement: Provider factory function
The system SHALL provide a create_provider() factory that builds a Provider from configuration parts.

#### Scenario: Create provider with minimal config
- **WHEN** calling create_provider(id="openai", base_url="...", auth=..., models=[...], api=OpenAIResponsesApi())
- **THEN** returns a Provider instance with all fields set

#### Scenario: Create provider with multi-API
- **WHEN** calling create_provider with api={"openai-completions": OpenAICompletionsApi(), "openai-responses": OpenAIResponsesApi()}
- **THEN** returns a Provider that dispatches based on model.api

#### Scenario: Provider name defaults to id
- **WHEN** creating provider without explicit name
- **THEN** provider.name equals provider.id

### Requirement: Model compat configuration
The system SHALL support per-model compatibility settings for OpenAI-compatible APIs.

#### Scenario: ModelConfig includes compat field
- **WHEN** creating a ModelConfig for an OpenAI-compatible model
- **THEN** compat field accepts an OpenAICompletionsCompat or OpenAIResponsesCompat dict

#### Scenario: thinkingFormat controls reasoning parameter format
- **WHEN** model.compat.thinking_format is "deepseek"
- **THEN** API implementation sends thinking as `thinking: {type: ...}` format, not `reasoning_effort`

#### Scenario: supports_developer_role controls system message role
- **WHEN** model.compat.supports_developer_role is False
- **THEN** API implementation uses role="system" instead of role="developer"

#### Scenario: max_tokens_field controls field name
- **WHEN** model.compat.max_tokens_field is "max_completion_tokens"
- **THEN** API implementation sends max_completion_tokens instead of max_tokens

#### Scenario: Compat defaults to None
- **WHEN** creating a ModelConfig without compat
- **THEN** compat is None, API implementation uses auto-detection defaults
