## ADDED Requirements

### Requirement: Mistral Conversations API provider
The system SHALL provide a Mistral provider implementing the Conversations API.

#### Scenario: Stream chat with Mistral
- **WHEN** calling provider.stream(messages, model="mistral-large-latest")
- **THEN** returns AsyncGenerator using mistralai SDK

#### Scenario: Handle tool calls
- **WHEN** model returns tool_calls
- **THEN** parsed to internal ToolCall format

#### Scenario: API key authentication
- **WHEN** provider configured with api_key
- **THEN** requests include Authorization: Bearer header

### Requirement: Mistral model catalog
The system SHALL provide a model catalog for Mistral models.

#### Scenario: Catalog includes Mistral models
- **WHEN** loading Mistral model catalog
- **THEN** includes mistral-large, mistral-medium, mistral-small, open-mistral-7b, open-mixtral-8x7b