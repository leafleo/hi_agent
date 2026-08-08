# migrate-pi-agent — Tasks

## 1. 包搭建与核心类型

- [ ] 1.1 更新 `packages/hi_agent/pyproject.toml`，添加依赖: hi_ai, pydantic, aiofiles, filelock, jsonlines, ruamel.yaml, pathspec, wcmatch, diff-match-patch, uuid7
- [ ] 1.2 创建 `packages/hi_agent/src/hi_agent/__init__.py`，导出公共 API
- [ ] 1.3 创建 `packages/hi_agent/src/hi_agent/types.py` — AgentMessage, AgentTool, AgentState, AgentContext, AgentLoopConfig, AgentEvent, ToolExecutionMode, ThinkingLevel
- [ ] 1.4 创建 `packages/hi_agent/src/hi_agent/agent_loop.py` — agent_loop(), run_agent_loop(), execute_tool_calls()
- [ ] 1.5 创建 `packages/hi_agent/src/hi_agent/stream_fn.py` — default stream function (delegates to hi_ai client)
- [ ] 1.6 创建 `packages/hi_agent/src/hi_agent/agent.py` — Agent 类 (state management, event emission)
- [ ] 1.7 创建 `packages/hi_agent/src/hi_agent/proxy.py` — 事件代理/转发工具
- [ ] 1.8 创建 `packages/hi_agent/tests/test_agent_loop.py` — 代理循环测试
- [ ] 1.9 验证: `python -c "from hi_agent import agent_loop, Agent; print('OK')"`

## 2. ExecutionEnv 抽象

- [ ] 2.1 创建 `packages/hi_agent/src/hi_agent/env_types.py` — FileSystem, Shell, ExecutionEnv protocol, FileInfo, FileError, ExecutionError
- [ ] 2.2 创建 `packages/hi_agent/src/hi_agent/env.py` — AsyncFileSystem concrete implementation (aiofiles + asyncio.subprocess)
- [ ] 2.3 创建 `packages/hi_agent/src/hi_agent/result.py` — Result<T, E> 类型 (ok/err/get_or_throw)
- [ ] 2.4 创建 `packages/hi_agent/src/hi_agent/utils/truncate.py` — 文本截断逻辑 (chars/bytes/lines)
- [ ] 2.5 创建 `packages/hi_agent/src/hi_agent/utils/shell_output.py` — shell 输出格式化
- [ ] 2.6 创建 `packages/hi_agent/tests/test_env.py` — ExecutionEnv tests

## 3. Harness 核心

- [ ] 3.1 创建 `packages/hi_agent/src/hi_agent/harness/__init__.py`
- [ ] 3.2 创建 `packages/hi_agent/src/hi_agent/harness_types.py` — AgentHarnessTool, AgentHarnessToolContextSource, AgentHarnessStreamOptions, errors
- [ ] 3.3 创建 `packages/hi_agent/src/hi_agent/harness/harness.py` — AgentHarness 类 (run, compact, branch, close)
- [ ] 3.4 创建 `packages/hi_agent/src/hi_agent/harness/result.py` — RunOutcome, CompactionOutcome, NavigationOutcome
- [ ] 3.5 创建 `packages/hi_agent/src/hi_agent/harness/telemetry.py` — TelemetryContext, spans, schemas
- [ ] 3.6 创建 `packages/hi_agent/tests/test_harness.py` — AgentHarness tests
- [ ] 3.7 验证: `python -c "from hi_agent.harness import AgentHarness; print('OK')"`

## 4. Skills 系统

- [ ] 4.1 创建 `packages/hi_agent/src/hi_agent/skills.py` — Skill 类型, load_skills(), format_skills_for_system_prompt(), format_skill_invocation()
- [ ] 4.2 创建 `packages/hi_agent/src/hi_agent/harness/prompt_templates.py` — PromptTemplate, createPromptTemplate
- [ ] 4.3 创建 `packages/hi_agent/src/hi_agent/harness/system_prompt.py` — system prompt helpers
- [ ] 4.4 创建 `packages/hi_agent/tests/test_skills.py` — load/parse/format tests
- [ ] 4.5 验证: `python -c "from hi_agent.skills import load_skills; print('OK')"`

## 5. Messages 系统

- [ ] 5.1 创建 `packages/hi_agent/src/hi_agent/messages.py` — BashExecutionMessage, CustomMessage, BranchSummaryMessage, CompactionSummaryMessage
- [ ] 5.2 实现 convertToLlm(), bashExecutionToText(), createBranchSummaryMessage(), createCompactionSummaryMessage(), createCustomMessage()
- [ ] 5.3 更新 types.py 的 AgentMessage 联合类型以包含 custom messages
- [ ] 5.4 创建 `packages/hi_agent/tests/test_messages.py` — conversion tests
- [ ] 5.5 验证: `python -c "from hi_agent.messages import convertToLlm; print('OK')"`

## 6. Session 持久化

- [ ] 6.1 创建 `packages/hi_agent/src/hi_agent/session/__init__.py`
- [ ] 6.2 创建 `packages/hi_agent/src/hi_agent/session/types.py` — Entry, LaneRecord, SessionTree, SessionStats, ProvisionedEntry, etc.
- [ ] 6.3 创建 `packages/hi_agent/src/hi_agent/session/state.py` — SessionState, state snapshotting
- [ ] 6.4 创建 `packages/hi_agent/src/hi_agent/session/session.py` — Session 类
- [ ] 6.5 创建 `packages/hi_agent/src/hi_agent/session/memory.py` — MemorySession (non-durable)
- [ ] 6.6 创建 `packages/hi_agent/src/hi_agent/session/search.py` — search_entries()
- [ ] 6.7 创建 `packages/hi_agent/src/hi_agent/session/reducer.py` — state reconstruction (port from reducer.ts)
- [ ] 6.8 创建 `packages/hi_agent/tests/test_session.py` — Session tests
- [ ] 6.9 验证: `python -c "from hi_agent.session import Session; print('OK')"`

## 7. JSONL 持久化

- [ ] 7.1 创建 `packages/hi_agent/src/hi_agent/session/jsonl_storage.py` — JSONL 文件存储
- [ ] 7.2 实现 append/read_all/read_since with filelock
- [ ] 7.3 实现 malformed JSON recovery + mtime-based reload
- [ ] 7.4 创建 `packages/hi_agent/tests/test_session_jsonl.py` — storage tests
- [ ] 7.5 验证: `python -c "from hi_agent.session.jsonl_storage import SessionStorage; print('OK')"`

## 8. Compaction 系统

- [ ] 8.1 创建 `packages/hi_agent/src/hi_agent/compaction/__init__.py`
- [ ] 8.2 创建 `packages/hi_agent/src/hi_agent/compaction/compaction.py` — estimate_tokens, should_compact, prepare_compaction, compact
- [ ] 8.3 创建 `packages/hi_agent/src/hi_agent/compaction/branch_summarization.py` — generateBranchSummary, prepareBranchEntries
- [ ] 8.4 创建 `packages/hi_agent/src/hi_agent/compaction/utils.py` — FileOperations, serializeConversation, computeFileLists
- [ ] 8.5 创建 `packages/hi_agent/tests/test_compaction.py` — compaction tests
- [ ] 8.6 验证: `python -c "from hi_agent.compaction import compact, should_compact; print('OK')"`

## 9. Harness Tools

- [ ] 9.1 创建 `packages/hi_agent/src/hi_agent/tools/__init__.py`
- [ ] 9.2 创建 `packages/hi_agent/src/hi_agent/tools/bash.py` — create_bash_tool()
- [ ] 9.3 创建 `packages/hi_agent/src/hi_agent/tools/read.py` — create_read_tool()
- [ ] 9.4 创建 `packages/hi_agent/src/hi_agent/tools/write.py` — create_write_tool()
- [ ] 9.5 创建 `packages/hi_agent/src/hi_agent/tools/edit.py` — create_edit_tool()
- [ ] 9.6 创建 `packages/hi_agent/src/hi_agent/tools/edit_diff.py` — create_edit_diff_tool()
- [ ] 9.7 创建 `packages/hi_agent/src/hi_agent/tools/image.py` — 图片处理工具
- [ ] 9.8 创建 `packages/hi_agent/src/hi_agent/tools/file_mutation_queue.py` — FileMutationQueue
- [ ] 9.9 创建 `packages/hi_agent/src/hi_agent/tools/path_utils.py` — 路径解析
- [ ] 9.10 创建 `packages/hi_agent/tests/test_tools.py` — tool tests
- [ ] 9.11 验证: `python -c "from hi_agent.tools import create_bash_tool; print('OK')"`

## 10. 验证与打磨

- [ ] 10.1 运行 `uv run ruff check packages/hi_agent`
- [ ] 10.2 运行 `uv run mypy packages/hi_agent/src`
- [ ] 10.3 运行 `uv run pytest packages/hi_agent/tests -v`
- [ ] 10.4 验证所有导入: `python -c "from hi_agent import Agent, agent_loop, AgentHarness; print('all imports OK')"`
- [ ] 10.5 集成测试: 创建 AgentHarness with mock env + tools, 运行简单多轮对话
- [ ] 10.6 验证 UUID v7 序列化与 JSONL 格式
