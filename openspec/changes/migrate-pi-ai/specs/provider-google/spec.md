## ADDED Requirements

### Requirement: Google Generative AI provider
The system SHALL provide a Google provider for Generative AI API.

#### Scenario: Stream chat with Generative AI
- **WHEN** calling provider.stream(messages, model="gemini-1.5-pro")
- **THEN** returns AsyncGenerator using google-genai SDK

#### Scenario: Handle function calling
- **WHEN** model returns function_call
- **THEN** parsed to internal ToolCall format

#### Scenario: Support system instruction
- **WHEN** context includes system_prompt
- **THEN** passed as system_instruction to API

### Requirement: Google Vertex AI provider
The system SHALL provide a Google Vertex AI provider.

#### Scenario: Stream chat with Vertex AI
- **WHEN** calling provider.stream(messages, model="gemini-1.5-pro-001")
- **THEN** returns AsyncGenerator using Vertex AI endpoint

#### Scenario: Use ADC for authentication
- **WHEN** no explicit api_key provided
- **THEN** uses Application Default Credentials

### Requirement: Google model catalog
The system SHALL provide a model catalog for Google models.

#### Scenario: Catalog includes Gemini models
- **WHEN** loading Google model catalog
- **THEN** includes gemini-1.5-pro, gemini-1.5-flash, gemini-1.0-pro variants