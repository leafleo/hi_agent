## 1. 包搭建与核心数据模型

- [x] 1.1 创建 packages/hi_ai/pyproject.toml，包含依赖（pydantic, httpx, httpx-sse, openai, anthropic, google-genai, boto3, mistralai, tiktoken, json-repair, jsonschema, websockets）
- [x] 1.2 创建 packages/hi_ai/src/hi_ai/__init__.py 导出公共 API
- [x] 1.3 创建 packages/hi_ai/src/hi_ai/models.py，包含所有 pydantic 模型（Message, Content, ToolCall, Usage, Cost, ModelConfig, ProviderConfig, Event, Context, Tool）
- [x] 1.4 创建 packages/hi_ai/src/hi_ai/exceptions.py，包含异常层级（RateLimitError, AuthenticationError, ContextWindowExceededError 等）
- [x] 1.5 创建 packages/hi_ai/tests/test_models.py，包含序列化/反序列化测试
- [x] 1.6 验证：`uv run --package hi_ai python -c "from hi_ai.models import *; print('models OK')"`

## 2. Provider 抽象与注册表

- [x] 2.1 创建 packages/hi_ai/src/hi_ai/providers/base.py，包含 BaseProvider ABC（stream, stream_simple, get_models）
- [x] 2.2 创建 packages/hi_ai/src/hi_ai/providers/registry.py，包含 ProviderRegistry（register, get, list, create）
- [x] 2.3 创建 packages/hi_ai/src/hi_ai/providers/__init__.py 导出 base, registry
- [x] 2.4 创建 packages/hi_ai/src/hi_ai/config.py，包含 ProviderConfig, ModelConfig 数据类
- [x] 2.5 创建 packages/hi_ai/tests/test_registry.py，包含注册表测试
- [x] 2.6 验证：`uv run --package hi_ai python -c "from hi_ai.providers import ProviderRegistry; print('registry OK')"`

## 3. 核心 Provider 实现

### 3.1 OpenAI Provider
- [x] 3.1.1 创建 packages/hi_ai/src/hi_ai/providers/openai.py，包含 OpenAIProvider（Responses + Completions API）
- [x] 3.1.2 创建 packages/hi_ai/src/hi_ai/providers/openai_models.json 模型目录
- [x] 3.1.3 实现 Responses API 的 stream()，支持工具调用处理
- [x] 3.1.4 实现 Completions API 的 stream()，支持兼容性检测
- [x] 3.1.5 创建 packages/hi_ai/tests/test_openai.py，包含模拟测试

### 3.2 Anthropic Provider
- [x] 3.2.1 创建 packages/hi_ai/src/hi_ai/providers/anthropic.py，包含 AnthropicProvider（Messages API）
- [x] 3.2.2 创建 packages/hi_ai/src/hi_ai/providers/anthropic_models.json 模型目录
- [x] 3.2.3 实现 stream()，支持工具使用、思考、缓存控制
- [x] 3.2.4 实现 API Key 认证
- [x] 3.2.5 创建 packages/hi_ai/tests/test_anthropic.py，包含模拟测试

### 3.3 Google Provider
- [x] 3.3.1 创建 packages/hi_ai/src/hi_ai/providers/google.py，包含 GoogleProvider（Generative AI + Vertex）
- [x] 3.3.2 创建 packages/hi_ai/src/hi_ai/providers/google_models.json 模型目录
- [x] 3.3.3 实现 stream()，使用 google-genai SDK
- [x] 3.3.4 实现 Vertex 的 ADC 认证
- [x] 3.3.5 创建 packages/hi_ai/tests/test_google.py，包含模拟测试

### 3.4 AWS Bedrock Provider
- [x] 3.4.1 创建 packages/hi_ai/src/hi_ai/providers/bedrock.py，包含 BedrockProvider（Converse Stream）
- [x] 3.4.2 创建 packages/hi_ai/src/hi_ai/providers/bedrock_models.json 模型目录
- [x] 3.4.3 实现 stream()，使用 boto3 bedrock-runtime
- [x] 3.4.4 实现 AWS 凭证链支持
- [x] 3.4.5 创建 packages/hi_ai/tests/test_bedrock.py，包含模拟测试

### 3.5 Mistral Provider
- [x] 3.5.1 创建 packages/hi_ai/src/hi_ai/providers/mistral.py，包含 MistralProvider（Conversations API）
- [x] 3.5.2 创建 packages/hi_ai/src/hi_ai/providers/mistral_models.json 模型目录
- [x] 3.5.3 实现 stream()，使用 mistralai SDK
- [x] 3.5.4 实现 API Key 认证
- [x] 3.5.5 创建 packages/hi_ai/tests/test_mistral.py，包含模拟测试

## 4. 统一客户端

- [x] 4.1 创建 packages/hi_ai/src/hi_ai/client.py，包含 UnifiedAPIClient
- [x] 4.2 实现模型解析（模型名称 → Provider）
- [x] 4.3 实现 chat() 返回 AssistantMessage
- [x] 4.4 实现 stream_chat() 返回 AsyncGenerator[Event]
- [x] 4.5 实现 complete() 消费流式响应
- [x] 4.6 实现请求选项（temperature, max_tokens, headers, timeout, retries）
- [x] 4.7 创建 packages/hi_ai/tests/test_client.py，包含集成测试

## 5. 流式处理与工具

- [x] 5.1 创建 packages/hi_ai/src/hi_ai/streaming.py，包含 SSE 解析器和事件归一化
- [x] 5.2 实现所有 5 个 Provider 的事件映射（Provider 事件 → 内部 Event）
- [x] 5.3 创建 packages/hi_ai/src/hi_ai/token_tracker.py，包含 TokenTracker（tiktoken + 近似计算）
- [x] 5.4 创建 packages/hi_ai/src/hi_ai/cost_calculator.py，包含 CostCalculator
- [x] 5.5 创建 packages/hi_ai/src/hi_ai/json_repair.py，封装 json-repair 库
- [x] 5.6 创建 packages/hi_ai/tests/test_streaming.py，包含事件归一化测试
- [x] 5.7 创建 packages/hi_ai/tests/test_token_tracker.py，包含 Token 计数测试
- [x] 5.8 创建 packages/hi_ai/tests/test_cost.py，包含成本计算测试

## 6. 验证与打磨

- [x] 6.1 运行 `uv run ruff check packages/hi_ai`
- [x] 6.2 运行 `uv run mypy packages/hi_ai/src`
- [x] 6.3 运行 `uv run pytest packages/hi_ai/tests -v`
- [x] 6.4 验证所有导入：`uv run --package hi_ai python -c "import hi_ai; from hi_ai.client import UnifiedAPIClient; from hi_ai.providers import ProviderRegistry; print('All imports OK')"`
- [x] 6.5 使用模拟 Provider 进行端到端测试：创建客户端，调用 chat/stream_chat