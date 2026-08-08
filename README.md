# hi

终端 AI 编程助手 —— [pi](https://github.com/earendil-works/pi) 的 Python 移植版。

提供统一的 LLM 接口、代理运行时、终端 UI 与编码工具集，支持 30+ LLM 提供商。

## 包结构（Packages）

| 包名 | 说明 |
|------|------|
| `hi-ai` | 统一 LLM API 客户端（30+ 提供商，流式响应、成本追踪） |
| `hi-agent` | 核心 Agent 运行时（循环、工具、状态、压缩） |
| `hi-tui` | 终端 UI 组件（rich + blessed） |
| `hi-coding-agent` | CLI 入口与内置工具 |

## 快速开始

```bash
uv sync                          # 安装全部依赖
uv run --package hi_coding_agent hi chat  # 启动 CLI
```

## 目录结构

```
hi/
├── pyproject.toml          # Workspace 根配置
├── packages/
│   ├── hi_ai/              # LLM 接口层
│   ├── hi_agent/           # 核心运行时
│   ├── hi_tui/             # 终端 UI
│   └── hi_coding_agent/    # CLI 与工具
└── tests/                  # E2E 测试
```

## 架构概览

各包职责划分：

- **hi-ai**：统一异步 LLM 客户端，通过适配器接入 OpenAI、Anthropic、Google、Bedrock、Mistral 等提供商；提供 SSE 流式解析、token 计数、成本计算与认证解析。
- **hi-agent**：Agent 循环（多轮对话、工具调度）、AsyncFileSystem 执行环境、内置工具（read/write/edit/bash）、上下文压缩、会话存储与 skill 注入。
- **hi-tui**：终端渲染组件。
- **hi-coding-agent**：CLI 参数解析与会话启动。

### 端到端数据流

1. **CLI**（hi-coding-agent）解析参数并初始化配置；
2. **hi-agent** 构造 `AgentContext`（系统提示 + 消息历史）并进入 Agent 循环；
3. Agent 循环通过 `convert_to_llm` 将消息转为 LLM 格式，经 hi-ai 调用模型，流式返回 UI；
4. 响应中的工具调用由工具管理器调度执行 `read`/`write`/`edit`/`bash`，结果写回消息历史；
5. 上下文窗口接近上限时，**压缩管线**对旧历史生成摘要并保留近期尾部；
6. **hi-tui** 渲染流式输出、代码块、图片与交互。

```mermaid
flowchart TB
    CLI --> AgentLoop
    AgentLoop --> ToolManager
    AgentLoop --> Context["Context / History"]
    AgentLoop --> HiAi["UnifiedAPIClient (hi-ai)"]
    HiAi --> Providers["Provider adapters"]
    ToolManager --> Tools["read / write / edit / bash"]
    Context --> Compaction["压缩管线"]
```

## 运行测试

```bash
# hi_agent 全部测试
uv run --package hi_agent pytest packages/hi_agent/tests/ -v

# 运行单个测试模块
uv run --package hi_agent pytest packages/hi_agent/tests/test_agent_loop.py

# 验证导入
uv run --package hi_agent python -c "from hi_agent import agent_loop, AgentState; print('imports OK')"
```

> 更多细节参见各子包 README：`packages/hi_ai/README.md`、`packages/hi_agent/README.md`。