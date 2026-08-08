## MODIFIED Requirements

### Requirement: Unified API client for model-agnostic calls
The system SHALL provide a unified client that routes requests to appropriate providers, resolving auth credentials before dispatching to the provider's API implementation.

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

#### Scenario: Client resolves auth before streaming
- **WHEN** calling client.stream_chat(messages, model="gpt-4o") with a CredentialStore configured
- **THEN** client calls resolve_provider_auth to obtain api_key and headers before delegating to provider.stream()

#### Scenario: Client uses explicit api_key override
- **WHEN** calling client.chat(messages, model="gpt-4o", api_key="sk-override")
- **THEN** override takes precedence over stored credentials and env vars

#### Scenario: Client raises when provider unconfigured
- **WHEN** calling client.chat(messages, model="gpt-4o") with no stored credential, no env var, and no ambient credentials
- **THEN** raises ConfigurationError indicating provider is not configured

#### Scenario: Client accepts CredentialStore on init
- **WHEN** creating UnifiedAPIClient with credentials=FileAuthStorage("~/.hi/auth.json")
- **THEN** all subsequent stream/chat calls use this store for auth resolution

### Requirement: Chat and streaming methods
The system SHALL provide synchronous and streaming chat methods that resolve auth before dispatching.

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
