## Context

The pi-ai package (22K lines TypeScript) is the LLM interface layer of the pi project. It provides a unified async client for 30+ LLM providers with streaming, tool calling, token tracking, and cost estimation. We are porting it to Python as the hi_ai package, which will serve as the foundation for hi_agent, hi_tui, and hi_coding_agent.

Key TypeScript components to port:
- Core types (types.ts: 821 lines) - Message, Tool, Usage, Event, Context, Model, Cost, Provider, etc.
- Models runtime (models.ts: 944 lines) - Provider interface, Models collection, createProvider factory
- API implementations (api/*.ts: ~150K lines total) - OpenAI, Anthropic, Google, Bedrock, Mistral, etc.
- Providers (providers/*.ts: 80+ files) - Provider factories with model catalogs
- Auth system (auth/*.ts) - API key, OAuth, credential store
- Utilities (utils/*.ts) - Event stream, JSON parsing, retry, abort handling

## Goals / Non-Goals

**Goals:**
- Port pi-ai to Python as hi_ai package with full feature parity for 5 core providers
- Use pydantic v2 for all data models (replacing typebox)
- Use official Python SDKs (openai, anthropic, google-genai, boto3, mistralai)
- Implement async streaming with Python AsyncGenerator and httpx-sse
- Provide unified client API compatible with Python async ecosystem
- Maintain provider extensibility via registry pattern
- Enable token tracking and cost calculation per request

**Non-Goals:**
- Port all 30+ providers (only 5 core: OpenAI, Anthropic, Google, Bedrock, Mistral)
- Port image generation APIs (openrouter-images)
- Port OAuth flows (defer to later, support API keys first)
- Port pi-messages internal protocol
- Port deferred response handling
- Port telemetry integration (OpenTelemetry)

## Decisions

### 1. Type System: pydantic v2 over typebox
**Rationale**: pydantic v2 is the Python standard for runtime validation, serialization, and type safety. It provides discriminated unions, model validators, and excellent performance via pydantic-core.
**Alternatives**: 
- dataclasses + manual validation: too verbose, no runtime guarantees
- attrs + cattrs: less ecosystem support
- msgspec: faster but less flexible for complex unions

### 2. Async Cancellation: asyncio.CancelScope (via anyio) over AbortSignal
**Rationale**: Python has no native AbortSignal. anyio provides structured cancellation with CancelScope that works across async libraries.
**Alternatives**:
- asyncio.TaskGroup + timeout(): Python 3.11+, less flexible for fine-grained cancellation
- Custom CancellationToken: reinvents wheel, anyio is well-tested

### 3. Event Streams: AsyncGenerator[Event, None, AssistantMessage]
**Rationale**: Python 3.11+ supports generator return values via `return_value` on StopIteration. This maps naturally to TypeScript's AssistantMessageEventStream with result() method.
**Alternatives**:
- Custom EventStream class with queue: more boilerplate, less idiomatic
- asyncio.Queue + consumer task: over-engineered for this use case

### 4. HTTP Client: httpx + httpx-sse
**Rationale**: httpx is the standard async HTTP client for Python with full async support, connection pooling, and proxy support. httpx-sse adds SSE parsing.
**Alternatives**:
- aiohttp + aiohttp-sse: more complex API, less actively maintained
- requests + threading: not async-native

### 5. Provider Factory: Registry Pattern with BaseProvider ABC
**Rationale**: Maps to TypeScript's createProvider factory. ABC ensures interface compliance. Registry enables dynamic registration and lazy loading.
**Alternatives**:
- Simple dict mapping: no validation, no lifecycle hooks
- Plugin entry points: overkill for internal providers

### 6. Model Catalog: JSON files loaded at runtime
**Rationale**: TypeScript uses generated .models.ts files. Python can load JSON/YAML at startup, enabling updates without code changes.
**Alternatives**:
- Python modules: requires rebuild for model updates
- Database: overkill for static catalog

### 7. JSON Repair: json-repair library
**Rationale**: Direct port of TypeScript's partial-json usage. json-repair is the Python equivalent for fixing malformed JSON from LLMs.
**Alternatives**: 
- Custom parser: error-prone
- demjson3: unmaintained

### 8. Token Counting: tiktoken for OpenAI, approximations for others
**Rationale**: tiktoken is OpenAI's official tokenizer. Other providers use different tokenizers; approximations acceptable for cost estimation.
**Alternatives**:
- Transformers tokenizers: heavy dependency
- Character-based approximation: too inaccurate

## Risks / Trade-offs

| Risk | Mitigation |
|------|------------|
| pydantic v2 discriminated unions differ from typebox | Use `Field(discriminator="type")` and `model_config = ConfigDict(use_enum_values=True)` |
| anyio adds dependency | anyio is lightweight (~50KB), already a httpx dependency |
| Python 3.11+ required for generator return_value | Project requires Python 3.12+ per foundation |
| Token counting approximations may be inaccurate | Document limitations; use provider-reported usage when available |
| Streaming API differences across providers | Normalize to internal Event types in each provider adapter |
| Missing OAuth support | Phase 1 supports API keys; OAuth can be added incrementally |
| Model catalog maintenance | Provide scripts to fetch/update from provider APIs |

## Migration Plan

### Phase 1: Core Data Models (Week 1)
1. Create pydantic models for all types in types.ts
2. Implement discriminated unions for Message, Content, Event
3. Add Usage, Cost, Model, ProviderConfig models
4. Write unit tests for serialization/deserialization

### Phase 2: Provider Abstraction (Week 1-2)
1. Create BaseProvider ABC with stream/stream_simple methods
2. Implement ProviderRegistry with register/get/list
3. Create ProviderConfig and ModelConfig dataclasses
4. Add create_provider factory function

### Phase 3: Core Providers (Week 2-3)
1. OpenAI Provider (Responses + Completions APIs)
2. Anthropic Provider (Messages API, API key auth)
3. Google Provider (Generative AI + Vertex)
4. AWS Bedrock Provider (Converse Stream)
5. Mistral Provider (Conversations API)

### Phase 4: Unified Client (Week 3)
1. UnifiedAPIClient with model resolution
2. chat/stream_chat/complete/stream_complete methods
3. Request routing to appropriate provider
4. Error handling and retry logic

### Phase 5: Streaming & Utilities (Week 3-4)
1. SSE parser with httpx-sse
2. Event normalization (provider events → internal events)
3. TokenTracker with tiktoken integration
4. CostCalculator using ModelCost
5. JSON repair wrapper
6. Exception hierarchy

## Open Questions

1. **Shared types location**: Should core data models live in hi_ai/models.py or a separate hi_protocol package? Current design puts them in hi_ai since it's the first consumer.

2. **Cancellation token propagation**: Should CancellationToken be passed explicitly through all layers or use anyio's current_cancel_scope()? Explicit is clearer but verbose.

3. **Provider lazy loading**: Import all providers at startup or lazy-load on first use? Startup import simpler; lazy loading for 30+ providers later.

4. **Error mapping**: How granular should provider-specific error mapping be? Start with common errors (rate limit, auth, context window), add provider-specific later.

5. **Model catalog format**: JSON vs YAML? JSON for simplicity, YAML for readability. Use JSON.