## MODIFIED Requirements

### Requirement: Provider abstract base class
The system SHALL provide an abstract base class defining the provider interface. Providers delegate streaming to an ApiImplementation instance rather than implementing streaming logic inline.

#### Scenario: BaseProvider requires stream implementation
- **WHEN** implementing a provider subclass
- **THEN** provider must hold an api reference (ApiImplementation or dict) and delegate stream() to it

#### Scenario: BaseProvider requires model listing
- **WHEN** implementing a provider subclass
- **THEN** must implement get_models() returning list of ModelConfig

#### Scenario: BaseProvider exposes metadata
- **WHEN** accessing provider.id, provider.name, provider.base_url
- **THEN** returns configured values

#### Scenario: Provider delegates stream to ApiImplementation
- **WHEN** calling provider.stream(model, context, options)
- **THEN** provider dispatches to api.stream(model, context, options, auth) where auth is resolved by the caller

### Requirement: Provider registry for dynamic registration
The system SHALL provide a registry for managing provider instances.

#### Scenario: Register provider class
- **WHEN** calling ProviderRegistry.register("openai", OpenAIProvider)
- **THEN** provider class stored, instantiable via registry

#### Scenario: Get provider instance
- **WHEN** calling ProviderRegistry.get("openai", config)
- **THEN** returns instantiated provider with config applied

#### Scenario: List registered providers
- **WHEN** calling ProviderRegistry.list()
- **THEN** returns list of registered provider IDs

#### Scenario: Create provider from config
- **WHEN** calling ProviderRegistry.create(provider_id, config)
- **THEN** instantiates provider with merged default and provided config

### Requirement: Provider factory function
The system SHALL provide a factory function for creating providers from configuration parts.

#### Scenario: Create provider with minimal config
- **WHEN** calling create_provider(id="openai", base_url="...", auth=..., models=[...], api=OpenAIResponsesApi())
- **THEN** returns configured Provider instance

#### Scenario: Merge default and user config
- **WHEN** creating provider with partial config
- **THEN** defaults merged with user values, user values take precedence
