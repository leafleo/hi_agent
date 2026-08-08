# hi 项目架构分析报告 (`agent.md`)

## 1. 项目概述
**hi** 是一个用 Python 编写的终端 AI 编程助手，是 `earendil-works/pi` 的完整移植版。它提供统一的 LLM 接口、代理运行时、终端 UI 以及编码工具集，支持 30 多种 LLM 提供商。

- **语言**：Python 3.12+
- **包管理**：`uv` / `pip`
- **项目结构**：Monorepo，包含四个核心工作区（workspace）包。

---

## 2. 整体架构图

```mermaid
flowchart TB
    subgraph User_Interaction["用户交互层"]
        CLI["CLI 入口 (hi_coding_agent)"]
        TUI["TUI 渲染 (hi_tui)"]
    end

    subgraph Core["核心运行时 (hi_agent)"]
        AgentLoop["Agent 循环引擎"]
        ToolManager["工具管理器"]
        StateManager["状态管理（对话历史、上下文）"]
    end

    subgraph LLM["LLM 统一接口 (hi_ai)"]
        UnifiedAPI["统一 API 客户端"]
        ProviderAdapters["提供商适配器（OpenAI, Anthropic, Google...）"]
        Streaming["流式响应处理"]
        TokenCost["令牌与成本追踪"]
    end

    subgraph Tools["内置工具集"]
        FileOps["文件操作（read/edit/write）"]
        BashExec["命令执行（bash）"]
        GrepSearch["内容搜索（grep）"]
    end

    CLI --> TUI
    CLI --> AgentLoop
    TUI --> AgentLoop
    AgentLoop --> UnifiedAPI
    AgentLoop --> ToolManager
    ToolManager --> Tools
    AgentLoop --> StateManager
    UnifiedAPI --> ProviderAdapters
    ProviderAdapters --> Streaming
    ProviderAdapters --> TokenCost
```

---

## 3. 架构分层与模块职责

### 3.1 用户交互层 (`hi_coding_agent` + `hi_tui`)
- **`hi_coding_agent`**：主 CLI 应用，解析命令行参数（使用 `click`），初始化配置，启动交互式会话。它注册并暴露文件系统工具和 Bash 工具给代理核心。
- **`hi_tui`**：提供丰富的终端界面组件，包括：
  - Markdown 渲染（`markdown-it-py`）
  - 富文本输出（`rich`）
  - 键盘/鼠标事件处理（`blessed`）
  - 图片显示（`term-image`）
  - 模糊补全与提示（`rapidfuzz`）

### 3.2 核心运行时层 (`hi_agent`)
负责代理逻辑的核心调度：
- **Agent 循环（Agent Loop）**：管理多轮对话，决定何时调用工具、何时结束。
- **工具管理器**：注册、验证、执行工具调用，并处理工具执行前后的钩子。
- **状态管理**：维护消息历史、系统提示、上下文窗口、会话元数据（使用 `pydantic` 模型定义结构）。

### 3.3 LLM 统一接口层 (`hi_ai`)
为所有 LLM 提供商提供一致的异步调用接口：
- **统一 API 客户端**：封装 `httpx` 异步请求，支持 SSE 流式响应。
- **提供商适配器**：集成各官方 SDK（`openai`, `anthropic`, `google-genai`, `boto3`, `mistralai` 等）。
- **JSON 修复**：使用 `json-repair` 处理模型输出的残缺 JSON（常用于工具调用参数）。
- **遥测**：记录令牌使用和成本（可集成 OpenTelemetry，但当前未显式提及）。

### 3.4 内置工具集
具体实现在 `hi_coding_agent` 中，通过代理核心的工具管理器调用：
- **文件操作**：异步读写（`aiofiles`）、编辑（基于 `diff-match-patch` 生成补丁）。
- **命令执行**：使用 `subprocess`（通过 `asyncio.create_subprocess_shell`）执行 Bash，并实时输出。
- **内容搜索**：利用 `grep` 或基于 `pathspec`/`wcmatch` 进行路径匹配。

---

## 4. 各层引用的关键 Python 库

| 分层 | 库名 | 用途 |
| :--- | :--- | :--- |
| **交互层** | `click` | CLI 命令解析与参数管理 |
| | `blessed` | 终端键盘/鼠标输入与屏幕绘制 |
| | `markdown-it-py` | Markdown 解析与渲染 |
| | `rich` | 富文本、颜色、布局输出 |
| | `wcwidth` | 精确计算字符显示宽度 |
| | `rapidfuzz` | 模糊字符串匹配，用于自动补全 |
| | `term-image` | 在终端中显示图片 |
| | `pygments` | 代码语法高亮 |
| **核心运行时** | `pydantic` | 数据模型定义与验证（状态、配置、消息） |
| | `aiofiles` | 异步文件 I/O |
| | `ruamel.yaml` | YAML 文件读写（配置、扩展） |
| | `jsonlines` | JSON Lines 格式日志/历史存储 |
| | `pathspec` | 基于 `.gitignore` 模式的文件路径过滤 |
| | `filelock` | 文件锁，防止并发冲突 |
| | `wcmatch` | 增强的 glob 路径匹配（用于文件搜索） |
| | `python-frontmatter` | 解析文件前置元数据（用于文档解析） |
| **LLM 接口** | `httpx` | 异步 HTTP 客户端（支持 SSE） |
| | `httpx-sse` | HTTPX SSE 支持 |
| | `openai` | OpenAI 官方异步 SDK |
| | `anthropic` | Anthropic (Claude) 官方异步 SDK |
| | `google-genai` | Google Gemini 官方 SDK |
| | `boto3` | AWS SDK (Bedrock) |
| | `mistralai` | Mistral AI 官方 SDK |
| | `websockets` | WebSocket 客户端（可能用于某些流式场景） |
| | `json-repair` | 修复损坏的 JSON |
| | `jsonschema` | JSON Schema 验证 |
| **通用/工具** | `psutil` | 系统与进程信息（用于监控或资源限制） |
| | `diff-match-patch` | 文本差异计算与补丁生成 |
| | `python-frontmatter` | Frontmatter 解析 |

---

## 5. 使用的核心技术

- **异步编程**：全面使用 `asyncio` + `async/await`，结合 `httpx`、`aiofiles` 等异步库实现高并发 I/O。
- **数据模型**：使用 `pydantic` (v2) 进行严格的数据校验和序列化，替代 TypeScript 的 `interface`。
- **流式响应**：通过 `httpx-sse` 或各 SDK 原生流式接口实现 LLM 流式输出，并实时推送到 TUI。
- **工具调用（Tool Calling）**：遵循 OpenAI 函数调用范式，通过统一适配层将各提供商的工具格式转换为内部标准。
- **终端渲染**：结合 `blessed`（底层）和 `rich`（高层）实现响应式、全彩色的 TUI。
- **配置管理**：使用 `ruamel.yaml` 读写用户配置（位于 `~/.hi/`），支持用户自定义模型、提供商、系统提示等。
- **扩展机制**：通过解析 `~/.hi/extensions/` 下的 YAML 文件（未来可支持 Python 脚本），允许用户添加自定义工具或工作流。
- **模块化设计**：每个核心功能独立为 Python 包，通过 workspace 依赖聚合，便于测试和维护。

---

## 6. 总结

hi 项目通过清晰的层级划分，将 **LLM 接入**、**代理逻辑**、**用户界面** 和 **工具执行** 解耦，利用 Python 异步生态和丰富的第三方库，成功复刻了 TypeScript 版本的核心能力。其架构具有以下优点：

- **高扩展性**：新增 LLM 提供商只需添加适配器；新增工具只需实现特定接口。
- **跨平台**：基于 Python，天然支持 Windows/macOS/Linux。
- **开发友好**：使用类型注解和 `pydantic`，具备良好的 IDE 支持和可维护性。

该架构是构建终端型 AI 助手应用的优秀范例。