## Why

The pi-ai package is the LLM interface layer of the pi project, providing a unified async client for 30+ LLM providers. We need to port it to Python as the hi_ai package to serve as the foundation for the hi agent ecosystem. This is the first package to migrate since all other packages depend on it.

## What Changes

- **Phase 1: Core Data Models** — Port shared protocol types (Message, Tool, Usage, Event, Context, Model, Cost, TokenUsage) from TypeScript typebox to Python pydantic v2
- **Phase 2: Provider Abstraction & Registry** — Port BaseProvider, ProviderRegistry, createProvider factory, and provider configuration system
- **Phase 3: Core Provider Implementations** — Port 5 core providers: OpenAI (Responses + Completions), Anthropic (Messages + OAuth), Google (Generative AI + Vertex), AWS Bedrock, Mistral
- **Phase 4: Unified Client** — Port UnifiedAPIClient with chat/stream_chat/complete/stream_complete methods, model resolution, and request routing
- **Phase 5: Streaming & Utilities** — Port SSE streaming parser, event normalization, token tracking, cost calculation, JSON repair, and exception hierarchy

**Breaking Changes**: None (new package)

## Capabilities

### New Capabilities
- `core-data-models`: Shared pydantic v2 data models for Message, Tool, Usage, Event, Context, Model, Cost, TokenUsage
- `provider-registry`: Provider abstraction, factory, and registry for dynamic provider registration
- `provider-openai`: OpenAI Responses API and Completions API provider with full feature parity
- `provider-anthropic`: Anthropic Messages API provider with OAuth and API key support
- `provider-google`: Google Generative AI and Vertex AI provider
- `provider-bedrock`: AWS Bedrock Converse Stream provider
- `provider-mistral`: Mistral Conversations API provider
- `unified-client`: UnifiedAPIClient for model-agnostic LLM calls with streaming support
- `streaming-utils`: SSE parsing, event normalization, token tracking, cost calculation, JSON repair

### Modified Capabilities
- None (new package)

## Impact

- Creates hi_ai package under packages/hi_ai with uv workspace
- Establishes pydantic v2 as type system (replacing typebox)
- Replaces TypeScript AbortSignal with asyncio/anyio cancellation
- Replaces TypeScript async iterables with Python AsyncGenerator
- Ports 5 core providers from official TypeScript SDKs to official Python SDKs
- Provides foundation for hi_agent, hi_tui, hi_coding_agent packages