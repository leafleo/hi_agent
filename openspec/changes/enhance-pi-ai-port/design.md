## Context

migrate-pi-ai 完成了 pi-ai 的基础迁移：5 个核心 provider（OpenAI、Anthropic、Google、Bedrock、Mistral）、统一客户端、流式处理、token 追踪和成本计算。但对比 pi/ai 源码（162 个 TS 文件、~22K 行）与 hi_ai（18 个 Py 文件、~3.5K 行），发现三个关键运行时基础设施缺失：

1. **Auth 系统完全缺失**（pi/ai: 16 文件 3,510 行 vs hi_ai: 0）--hi_agent 无法从 `~/.hi/auth.json` 读取凭证，无法发现 `OPENAI_API_KEY` 等环境变量，无法处理 ambient 凭证（AWS profile、Google ADC）。当前调用方必须手动传 `api_key`。
2. **API 实现嵌入 Provider 类**--pi/ai 中 27 个 OpenAI 兼容 provider 共用一个 `openai-completions.ts`（1,575 行），hi_ai 每加一个 provider 都要复制 `openai.py`（471 行）。
3. **EventStream 缺少 push-based 模型**--pi/ai 用 `EventStream` 类支持 `push()`/`result()` 并发，hi_ai 用纯 AsyncGenerator。经分析：agent-loop 可从 DoneEvent 获取最终消息，不需要 `.result()`；auth 解析可直接放在 stream() 内部，不需要 lazyStream。暂不实现。

当前 hi_ai 架构：Provider 类内联 API 实现 + auth（api_key 直传），UnifiedAPIClient 做模型前缀路由。

## Goals / Non-Goals

**Goals:**
- 实现 auth 管道：CredentialStore + FileAuthStorage + 环境变量发现 + ambient 检测 + auth 解析
- auth.json 格式与 pi 完全一致，用户凭证可直接复用
- API 实现与 Provider 分离：提取 3 个 API 模块，Provider 变薄工厂
- ModelConfig 增加 compat 配置，支持 OpenAI 兼容 provider 的行为差异
- UnifiedAPIClient stream/chat 路径集成 auth 解析
- 移植上下文溢出检测（overflow.ts 的 20+ 种错误模式）

**Non-Goals:**
- 不实现 OAuth 完整流程（login/refresh/toAuth）--预留接口，后续变更补充
- 不实现 push-based EventStream--AsyncGenerator + DoneEvent 足够
- 不移植 pi-messages 内部协议、deferred response、image generation
- 不移植 telemetry（OpenTelemetry）集成
- 不新增 provider--本变更只重构架构，provider 扩展留给后续变更
- 不移植 compat.ts 兼容层和 legacy API aliases

## Decisions

### 1. Auth 存储：auth.json 文件而非 keyring
**Rationale**: pi 用 `~/.pi/auth.json`（JSON + filelock + 0600 权限）。hi 应保持一致：(1) 用户从 pi 迁移时凭证格式不变；(2) filelock 已是 hi 项目依赖；(3) 终端用户习惯编辑 JSON 文件；(4) keyring 跨平台行为不一致（macOS Keychain vs Linux Secret Service），且无法文件可移植。
**Alternatives**:
- keyring 库：安全性高但跨平台不一致，无法手动编辑，过度设计
- 混合 keyring + json fallback：复杂度高，初期不值得

### 2. CredentialStore 为 async 接口
**Rationale**: 文件 I/O（auth.json 读写）和 OAuth refresh（网络调用）都是阻塞操作。Python 的 `aiofiles` + `filelock`（通过 `asyncio.to_thread`）可实现非阻塞。pi/ai 的 CredentialStore 也是 async（返回 Promise）。
**Alternatives**:
- sync 接口 + asyncio.to_thread 包装：额外间接层，且 OAuth refresh 无法自然融入

### 3. 命令式 API key 解析：subprocess 执行
**Rationale**: pi 支持 `"key": "cmd:op read anthropic-key"` 格式，通过 `resolveConfigValue` 执行命令获取 key。Python 用 `asyncio.create_subprocess_shell` 实现。这允许用户用密码管理器（1Password CLI、pass 等）存储 API key。
**Alternatives**:
- 不支持命令式 key：功能倒退，pi 用户无法迁移

### 4. API 实现与 Provider 分离：ApiImplementation ABC + 薄工厂
**Rationale**: pi/ai 的架构是 `api/*.ts`（独立流式实现）+ `providers/*.ts`（15 行薄工厂）。分离后，27 个 OpenAI 兼容 provider 共用一个 `openai_completions` API 实现。hi_ai 当前把 API 实现嵌入 Provider 类，加第一个兼容 provider（如 DeepSeek）就要复制 471 行。分离后 Provider 只需声明 id/base_url/auth/models/api 引用。
**Alternatives**:
- 保持内联，每个 provider 复制：维护噩梦，compat 差异用 if/else 污染
- 继承 OpenAIProvider：基类耦合 API 实现，多 API provider（如 xAI 同时支持 completions + responses）难以处理

### 5. Provider 工厂模式：create_provider() 函数
**Rationale**: pi/ai 用 `createProvider()` 工厂函数构建 Provider 实例，传入 id/name/baseUrl/auth/models/api。hi_ai 保持一致：`create_provider(id, base_url, auth, models, api)` 返回 Provider 实例。ProviderRegistry.register 仍接受 Provider 实例或工厂结果。
**Alternatives**:
- 用注册装饰器 `@register("openai")`：隐式注册，测试时难以隔离

### 6. compat 配置挂在 ModelConfig 上
**Rationale**: pi/ai 的 compat 配置（thinkingFormat, supportsStore, supportsDeveloperRole 等 20+ 字段）是 per-model 的，因为同一 provider 的不同模型可能有不同 compat。挂在 ModelConfig 上与 pi 一致。
**Alternatives**:
- 挂在 ProviderConfig 上：粒度太粗，同 provider 不同模型可能不同

### 7. Auth 解析嵌入 stream() 路径，不用 lazyStream
**Rationale**: pi/ai 用 `lazyStream` 模式（先返回空 EventStream，后台 async auth 解析再填充）。hi_ai 直接在 stream() 内 `await resolve_auth()` --消费者会等待 auth 解析完成。功能等价，只是第一个事件延迟略长。省去 push-based EventStream 的复杂度。
**Alternatives**:
- 实现 push-based EventStream + lazyStream：~60 行额外代码，当前无 proven 需求

### 8. 上下文溢出检测：正则模式匹配
**Rationale**: pi/ai 的 `overflow.ts` 用 20+ 个正则模式识别不同 provider 的 context window 溢出错误。直接移植到 Python（正则语法兼容），映射到已有的 `ContextWindowExceededError`。
**Alternatives**:
- 用 provider SDK 的错误类型：各 SDK 错误类型不一致，无法统一处理

## Risks / Trade-offs

| 风险 | 缓解 |
|------|------|
| FileAuthStorage 的 filelock 跨进程并发 | filelock 库已处理；modify() 用 asyncio.Lock 做进程内并发 + filelock 做跨进程 |
| 命令式 key 执行任意命令的安全风险 | 仅从 auth.json 读取（用户信任的本地文件）；命令执行有超时（30s） |
| API 分离重构引入回归 | 现有 152 个测试覆盖流式行为；重构后重跑全部测试 |
| compat 配置字段过多（20+） | 初期只实现 5-6 个核心字段（thinkingFormat, supportsStore, supportsDeveloperRole），其余按需添加 |
| auth 解析在 stream() 内阻塞第一个事件 | 延迟通常 <50ms（文件读取）；OAuth refresh 场景预留但暂不实现 |
| auth.json 格式与 pi 的兼容性 | 严格按 pi 的 JSON schema 实现；添加 schema 验证 |

## Migration Plan

### Phase 1: Auth 系统（独立，不破坏现有功能）
1. 创建 `auth/` 模块：types, credential_store, auth_storage, env_keys, resolve, context
2. 实现 InMemoryCredentialStore + FileAuthStorage
3. 实现环境变量发现和 ambient 凭证检测
4. 实现 resolve_provider_auth 解析管道
5. 编写 auth 模块测试

### Phase 2: API 分离（重构，需更新现有 provider）
1. 创建 `api/` 模块：base（ApiImplementation ABC）
2. 从 openai.py 提取 `OpenAICompletionsApi` 和 `OpenAIResponsesApi`
3. 从 anthropic.py 提取 `AnthropicMessagesApi`
4. Provider 类变为薄工厂，持有 api 引用
5. 更新 provider 测试
6. 重跑全部测试确保无回归

### Phase 3: 集成（auth 管道嵌入 stream 路径）
1. UnifiedAPIClient 增加 CredentialStore 参数
2. stream/chat 路径调用 resolve_provider_auth
3. ModelConfig 增加 compat 字段
4. 移植 overflow.py
5. 端到端测试

### 回滚策略
- Phase 1 和 Phase 2 独立，Phase 1 失败不影响现有功能
- Phase 2 重构如有回归，git revert 即可（测试覆盖充分）
- Phase 3 集成后，如 auth 管道有问题，可降级为直传 api_key（保留 fallback 路径）

## Open Questions

1. **auth.json 路径**：`~/.hi/auth.json` 还是 `~/.hi/credentials.json`？pi 用 `auth.json`，建议保持一致。
2. **环境变量优先级**：存储的 credential 优先于环境变量（与 pi 一致），还是环境变量优先？建议与 pi 一致：存储优先。
3. **Google ADC 检测**：是否在 Phase 1 就实现 ADC 文件存在检测？建议实现（pi 有，且逻辑简单）。
4. **compat 字段范围**：初期实现哪些？建议：thinkingFormat, supportsStore, supportsDeveloperRole, supportsReasoningEffort, supportsUsageInStreaming, maxTokensField。
