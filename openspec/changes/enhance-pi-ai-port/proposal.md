## Why

migrate-pi-ai 完成了 pi-ai 的基础迁移（5 provider + 统一客户端 + 流式处理），但对比 pi/ai 源码发现三个关键运行时基础设施缺失：(1) auth 系统——hi_agent 无法从 `~/.hi/auth.json` 读取凭证、无法发现环境变量、无法处理 ambient 凭证（AWS profile / ADC）；(2) API 实现嵌入 Provider 类——27 个 OpenAI 兼容 provider 在 pi/ai 中共用一个 `openai-completions` API 实现，hi_ai 每加一个都要复制 471 行代码；(3) EventStream 缺少 push-based 语义——经分析暂不需要，AsyncGenerator + DoneEvent 足够。本变更补齐 auth 管道和 API 分离，为 hi_agent 运行时和 provider 生态扩展打基础。

## What Changes

- **新增 auth 系统**：CredentialStore ABC + InMemoryCredentialStore + FileAuthStorage（`~/.hi/auth.json`，filelock 并发，0600 权限）+ 环境变量发现（env-api-keys）+ ambient 凭证检测（AWS profile, Google ADC）+ auth 解析管道（resolve_provider_auth，支持存储凭证优先、env fallback、OAuth 刷新预留）
- **新增命令式 API key 解析**：支持 `"key": "cmd:op read anthropic-key"` 格式，通过 subprocess 执行命令获取 key（与 pi auth.json 格式一致）
- **重构 API 实现为独立模块**：从 provider 类中提取 `openai_completions`、`openai_responses`、`anthropic_messages` 三个 API 实现为独立模块，Provider 变为持有 api 引用的薄工厂
- **新增 provider compat 配置**：ModelConfig 增加 compat 字段（thinkingFormat, supportsStore, supportsDeveloperRole 等），支持不同 OpenAI 兼容 provider 的行为差异
- **UnifiedAPIClient 集成 auth 管道**：stream/chat 路径经过 auth 解析，自动注入 api_key 和 headers
- **新增上下文溢出检测**：从 pi/ai 的 overflow.ts 移植，识别 20+ 种 provider 的 context window 溢出错误模式

**Breaking Changes**: Provider 类的 `stream()` 签名变化（auth 参数由内部 config 改为管道注入）；ModelConfig 增加 compat 字段（向后兼容，默认 None）

## Capabilities

### New Capabilities
- `auth-system`: 凭证存储（CredentialStore）、auth 解析管道、环境变量发现、ambient 凭证检测、命令式 key 解析
- `api-separation`: API 实现独立模块（ApiImplementation ABC）、Provider 薄工厂模式、compat 配置
- `context-overflow`: 上下文窗口溢出错误检测与 ContextWindowExceededError 映射

### Modified Capabilities
- `unified-client`: stream/chat 路径集成 auth 解析管道，自动注入凭证
- `provider-registry`: Provider 工厂模式变更，Provider 持有 api 引用而非内联实现

## Impact

- 新增 `packages/hi_ai/src/hi_ai/auth/` 目录（types, credential_store, auth_storage, env_keys, resolve, context）
- 新增 `packages/hi_ai/src/hi_ai/api/` 目录（base, openai_completions, openai_responses, anthropic_messages）
- 重构 `packages/hi_ai/src/hi_ai/providers/*.py`——提取 API 实现后变为薄工厂
- 修改 `packages/hi_ai/src/hi_ai/client.py`——stream 路径增加 auth 解析
- 修改 `packages/hi_ai/src/hi_ai/models.py`——ModelConfig 增加 compat 字段
- 新增 `packages/hi_ai/src/hi_ai/overflow.py`——溢出检测
- 新增依赖：`filelock`（已在 hi 项目依赖中）
- auth.json 格式与 pi 完全一致，用户从 pi 迁移到 hi 时凭证可直接复用
