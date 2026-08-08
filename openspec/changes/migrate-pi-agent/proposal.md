# migrate-pi-agent

> 将 `pi/packages/agent`（代理运行时/"大脑") 从 TypeScript 迁移到 Python `hi_agent` 包

## Why

hi 项目的 `hi_agent` 包目前只是一个存根（`__init__.py` 只有一行注释）。

而 `pi/packages/agent` 作为 pi 项目的**代理运行时**"大脑"，负责了：
- 多轮对话循环（agent loop）
- 工具调用调度与执行
- 会话持久化（session tree with branching/resume）
- 上下文窗口管理（compaction/summarization）
- 技能加载（SKILL.md discovery & system prompt injection）
- 遥测与消息转换

这些组件是 hi 项目代理生态的核心。没有它们，`hi_coding_agent` 只能是一个静态的 CLI 工具，无法驱动 LLM 进行多轮推理。

## What Changes

- **Phase 1: Core Types & Agent Loop** — 移植 `types.ts`、`agent-loop.ts`、`agent.ts`、`stream-fn.ts`、`proxy.ts` 到 Python
- **Phase 2: Harness Core** — 移植 `agent-harness.ts`、`skills.ts`、`messages.ts`、`types.ts`、`result.ts`、`telemetry.ts`
- **Phase 3: Session Persistence** — 移植 `session/` 子系统（state, session, memory, jsonl, tree）
- **Phase 4: Compaction** — 移植 `compaction/compaction.ts` 上下文窗口管理
- **Phase 5: Harness Tools** — 移植 `tools/` 下的 8 个工具文件

## Capabilities

### New Capabilities
- `agent-loop`: 多轮对话循环引擎 — stream assistant response → execute tool calls → check stop conditions → repeat
- `agent-types`: AgentState, AgentContext, AgentEvent, AgentTool, AgentLoopConfig 的 pydantic 类型
- `agent-harness`: 带会话管理、compaction 编排、skill 加载的高层 AgentHarness 类
- `agent-session`: 基于 JSONL 的 durable session 持久化，支持 branching/suspend/resume
- `agent-compaction`: 上下文窗口估算、token 计算、LLM-driven summarization & pruning
- `agent-skills`: SKILL.md 文件发现、frontmatter 解析、system prompt XML 格式化
- `agent-tools`: bash, read, write, edit, edit-diff, image 等 6 个 harness tool 实现

### Modified Capabilities
- `hi_agent` package: 从空存根到完整实现
- `hi_coding_agent` (implicit): 将使用 hi_agent 提供的 agent loop 来驱动多轮对话

### Breaking Changes
None (new package, no existing API consumers)

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    hi_agent (target)                    │
├─────────────────────────────────────────────────────────┤
│  agent.py          ← agent.ts        (Agent class)      │
│  agent_loop.py     ← agent-loop.ts   (core loop)        │
│  types.py          ← types.ts        (AgentState etc)   │
│  stream_fn.py      ← stream-fn.ts    (default stream)   │
│  proxy.py          ← proxy.ts        (event forwarding) │
│                                                         │
│  harness/          ← harness/          (orchestration)   │
│  ├── harness.py    ← agent-harness.ts                   │
│  ├── skills.py     ← skills.ts + system-prompt.ts       │
│  ├── messages.py   ← messages.ts                        │
│  ├── result.py     ← result.ts                          │
│  ├── telemetry.py  ← telemetry.ts                       │
│  ├── types.py      ← types.ts (ExecutionEnv, etc)       │
│  ├── compaction.py ← compaction.ts                      │
│  ├── session.py    ← session/*.ts                       │
│  └── tools/        ← tools/*.ts                         │
└─────────────────────────────────────────────────────────┘

Depends on: hi_ai (already migrated), hi_tui
```

## Key Design Decisions

1. **async generators over EventStream**: JS `EventStream` class → Python `AsyncGenerator[AgentEvent, ...]`
2. **ExecutionEnv abstraction**: The harness tools need a filesystem+shell abstraction that doesn't exist yet
3. **Session persistence**: Use `jsonlines` lib (already a dependency) for JSONL storage
4. **Tool compatibility**: Reuse `hi_ai`'s types (AssistantMessage, Tool, Event) where possible
