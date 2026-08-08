# hi-agent

hi 的核心 Agent 运行时 —— 负责多轮对话循环、工具调度、执行环境、上下文压缩与会话管理。

## 模块结构

| 模块 | 说明 |
|------|------|
| `agent_loop.py` | Agent 主循环：接收消息，决定调用工具或生成最终回复 |
| `agent.py` | Agent 入口/状态生命周期 |
| `env_types.py` | 抽象接口：`ExecutionEnv`、`FileSystem`、`ShellExecOptions` |
| `env.py` | `AsyncFileSystem` — 基于 aiofiles + asyncio subprocess 的具体实现 |
| `tools/` | 内置工具：`read`、`write`、`edit`、`edit_diff`、`bash`、`image`、`file_mutation_queue`、`tool_context` |
| `messages.py` | 消息创建（`create_custom_message` 等）与 `convert_to_llm`（过滤/映射为 LLM 格式） |
| `result.py` | `Result[T, E]` 类型与 `ok()`/`err()` 辅助函数 |
| `compaction/` | 上下文窗口管理：token 估算、何时压缩、调用 LLM 生成摘要 |
| `harness/` | `AgentHarness`：测试/临时模式下运行 Agent（含结果类型、遥测） |
| `session/` | 会话模型：`Session`、`MemorySession`、JSONL 存储、搜索、状态、压缩 reducer |
| `skills.py` | 加载并格式化 skill 定义（SKILL.md），注入系统提示 |
| `types.py` | `AgentContext`、`AgentLoopConfig`、pydantic 状态模型 |
| `utils/` | `shell_output`（截断）、`truncate` 等工具 |
| `proxy.py` / `stream_fn.py` | 流式函数与代理辅助 |

## 内置工具（tools/）

| 工具 | 说明 |
|------|------|
| `read` | 异步读取文件内容 |
| `write` | 写入/覆盖文件 |
| `edit` | 按旧文本替换编辑 |
| `edit_diff` | 基于文本差异生成补丁编辑 |
| `bash` | 通过 asyncio subprocess 执行 shell 命令 |
| `image` | 读取/处理图片内容 |
| `file_mutation_queue` | 文件变更队列（合并同文件多次写入） |

## 执行环境（ExecutionEnv）

`ExecutionEnv` 定义统一的环境抽象：文件读写、目录操作、命令执行。默认实现 `AsyncFileSystem`：

```python
import asyncio
from hi_agent.env import AsyncFileSystem

async def demo():
    fs = AsyncFileSystem(cwd=".")
    res = await fs.read_text_file("README.md")
    if res.ok:
        print(res.value)

    proc = await fs.exec("echo hello")
    print(proc.value.stdout)  # "hello"
```

所有返回均使用 `Result[T, E]`，错误通过 `.error` 携带 `code` 与 `message`。

## 压缩管线（Compaction Pipeline）

当会话接近上下文窗口上限时：

1. **`should_compact()`** — 判断 `context_tokens > context_window - reserve_tokens`
2. **`estimate_context_tokens()`** — 遍历消息，定位最后一条 assistant usage，估算剩余 token
3. **`prepare_compaction()`** — 确定切分点：拆分为 `messages_to_summarize` + `retained_tail`，收集文件操作
4. **`compact()`** — 调用 LLM 摘要提示，处理 split-turn 前缀，格式化文件操作记录

## 会话存储（session/）

- `MemorySession` — 内存会话，进程内可用
- `jsonl_storage.py` — JSONL 文件持久化
- `reducer.py` — 会话压缩
- `search.py` — 历史搜索
- `state.py` — 会话状态模型

## 测试

```bash
uv run --package hi_agent pytest packages/hi_agent/tests/ -v
uv run --package hi_agent pytest packages/hi_agent/tests/test_compaction.py
uv run --package hi_agent python -c "from hi_agent import agent_loop, AgentState; print('imports OK')"
```