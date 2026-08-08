# hi-ai

hi 的 LLM 统一接口层 —— 一个异步客户端，通过适配器接入 30+ 提供商。

## 模块结构

| 模块 | 说明 |
|------|------|
| `client.py` | `UnifiedAPIClient` — 提供商解析 + 模型路由 |
| `api/base.py` | `ApiImplementation` — 各提供商 HTTP 协议的抽象适配接口 |
| `api/` | 具体实现：`openai_completions`、`openai_responses`、`anthropic_messages` |
| `providers/` | 提供商 SDK 适配器（`openai`、`anthropic`、`google`、`bedrock`、`mistral`）+ 模型 JSON 注册表 |
| `providers/registry.py` | 提供商类与实例的注册管理 |
| `providers/factory.py` | 根据配置动态创建提供商 |
| `auth/` | 凭证管理：`FileAuthStorage`、`resolve_provider_auth`（从 `~/.hi/auth.json` 或环境变量自动解析凭证） |
| `streaming.py` | `SSEParser` + `StreamAssembler` — SSE 流消费与事件组装 |
| `token_tracker.py` | `TokenTracker` — 每次请求的 token 计数与成本归属 |
| `cost_calculator.py` | 分提供商计价查询 |
| `models.py` | 核心数据模型：`ModelConfig`、`Message`、`Usage`、`StopReason`、流式事件、`ProviderResponse` |
| `json_repair.py` | 修复模型输出中的损坏 JSON（用于工具调用参数） |
| `config.py` | 模型注册表配置加载 |
| `exceptions.py` | 提供商/API 错误层级 |
| `overflow.py` | 输出长度溢出处理 |
| `compat.py` / `_utils.py` | 兼容层与工具函数 |

## 快速使用

```python
import asyncio
from hi_ai.client import UnifiedAPIClient

async def demo():
    client = UnifiedAPIClient()

    # 流式对话
    async for event in client.stream_chat(
        messages=[{"role": "user", "content": "hello"}],
        model="gpt-4o",
        provider="openai",
    ):
        if event.type == "text_delta":
            print(event.text, end="")

    # 非流式对话，返回完整回复
    reply = await client.chat(
        messages=[{"role": "user", "content": "hi"}],
        model="gpt-4o",
        provider="openai",
    )
```

凭证默认从 `~/.hi/auth.json` 或环境变量自动解析（见下方「认证」）。也可在构造时传入：

```python
from hi_ai.auth import FileAuthStorage
client = UnifiedAPIClient(credentials=FileAuthStorage())
```

## 数据模型（models.py）

| 类型 | 说明 |
|------|------|
| `ModelConfig` | 模型配置（id、name、provider、max_tokens、定价） |
| `Usage` | token 用量（input/output/cache，含成本） |
| `StopReason` | 停止原因（stop / tool_call / error / aborted） |
| `ProviderResponse` | 提供商统一响应 |
| `StreamChunk` | 流式块 |
| `Tool` / `ToolCall` | 工具与工具调用定义 |
| `TextContent` / `ThinkingContent` / `ImageContent` | 消息内容块 |
| `UserMessage` / `AssistantMessage` / `ToolResultMessage` | 消息角色类型 |

## 认证（auth/）

`resolve_provider_auth(provider)` 按以下顺序解析凭证：

1. `~/.hi/auth.json`（`FileAuthStorage`，flat 格式 `{"openai": {"type": "api_key", "key": "sk-..."}}`）
2. 环境变量（`openai` → `OPENAI_API_KEY`、`anthropic` → `ANTHROPIC_API_KEY` 等）

## 流式响应（streaming.py）

- `SSEParser` — 解析 SSE 事件流
- `StreamAssembler` — 将 `data:` 块组装为 `StreamChunk` / `Event` 序列

## 测试

```bash
uv run --package hi_ai pytest packages/hi_ai/tests -v
uv run --package hi_ai python -c "from hi_ai.auth import FileAuthStorage, resolve_provider_auth; from hi_ai.api import OpenAICompletionsApi; print('imports OK')"
```