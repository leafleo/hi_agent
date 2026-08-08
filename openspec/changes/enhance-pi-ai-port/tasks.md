## 1. Auth 系统：类型与接口

- [x] 1.1 创建 packages/hi_ai/src/hi_ai/auth/__init__.py 导出公共 API
- [x] 1.2 创建 packages/hi_ai/src/hi_ai/auth/types.py，包含 Credential（ApiKeyCredential, OAuthCredential）、CredentialStore ABC、AuthResult、ModelAuth、AuthContext ABC、AuthCheck、AuthType
- [x] 1.3 创建 packages/hi_ai/src/hi_ai/auth/context.py，包含 DefaultAuthContext（读 os.environ、检查文件存在、~ 展开）
- [x] 1.4 创建 packages/hi_ai/src/hi_ai/auth/credential_store.py，包含 InMemoryCredentialStore（async，per-provider asyncio.Lock 序列化 modify）
- [x] 1.5 创建 packages/hi_ai/tests/test_credential_store.py，包含 InMemoryCredentialStore 的 read/modify/delete/list 并发测试

## 2. Auth 系统：文件存储

- [x] 2.1 创建 packages/hi_ai/src/hi_ai/auth/auth_storage.py，包含 FileAuthStorage（~/.hi/auth.json，filelock 跨进程锁，0600 权限，0700 父目录，async read/modify/delete/list）
- [x] 2.2 实现 FileAuthStorage 的文件修订检测（mtime/inode 缓存，避免重复读取）
- [x] 2.3 实现 FileAuthStorage 的 malformed JSON 容错（保留最后有效内存快照）
- [x] 2.4 创建 packages/hi_ai/tests/test_auth_storage.py，包含文件创建权限、并发写入、缺失文件、malformed JSON 测试

## 3. Auth 系统：环境变量与 ambient 凭证

- [x] 3.1 创建 packages/hi_ai/src/hi_ai/auth/env_keys.py，包含 get_env_api_key(provider) 和 find_env_keys(provider)，覆盖所有已知 provider 的环境变量映射
- [x] 3.2 实现 Anthropic 多环境变量发现（ANTHROPIC_AUTH_TOKEN, ANTHROPIC_OAUTH_TOKEN, ANTHROPIC_API_KEY，跳过 AUTH_TOKEN 用于请求）
- [x] 3.3 实现 AWS Bedrock ambient 检测（AWS_PROFILE, AWS_ACCESS_KEY_ID+SECRET, AWS_BEARER_TOKEN_BEDROCK, AWS_CONTAINER_*, AWS_WEB_IDENTITY_*）
- [x] 3.4 实现 Google Vertex ADC 检测（GOOGLE_APPLICATION_CREDENTIALS 文件存在，默认 ADC 路径，GOOGLE_CLOUD_PROJECT + GOOGLE_CLOUD_LOCATION）
- [x] 3.5 创建 packages/hi_ai/tests/test_env_keys.py，包含各 provider 环境变量发现和 ambient 检测测试

## 4. Auth 系统：命令式 key 解析

- [x] 4.1 创建 packages/hi_ai/src/hi_ai/auth/resolve_config_value.py，包含 resolve_config_value(key, env) -- 检测 "cmd:" 前缀，asyncio.create_subprocess_shell 执行，30s 超时
- [x] 4.2 实现非命令式 key 直接返回
- [x] 4.3 创建 packages/hi_ai/tests/test_resolve_config_value.py，包含命令执行、超时、纯字符串测试

## 5. Auth 系统：解析管道

- [x] 5.1 创建 packages/hi_ai/src/hi_ai/auth/resolve.py，包含 resolve_provider_auth(provider, credentials, auth_context, overrides) -- 优先级链：override > stored > env > ambient
- [x] 5.2 实现存储凭证的命令式 key 解析（调用 resolve_config_value）
- [x] 5.3 实现 OAuth 凭证检测（预留接口：检查过期但暂不实现 refresh，返回 credential 原样）
- [x] 5.4 创建 packages/hi_ai/tests/test_resolve.py，包含优先级链各场景、命令式 key 解析、unconfigured 返回 None 测试

## 6. API 分离：基础架构

- [x] 6.1 创建 packages/hi_ai/src/hi_ai/api/__init__.py 导出公共 API
- [x] 6.2 创建 packages/hi_ai/src/hi_ai/api/base.py，包含 ApiImplementation ABC（stream 方法签名：model, context, options, auth）
- [x] 6.3 修改 packages/hi_ai/src/hi_ai/models.py，ModelConfig 增加 compat 字段（Optional[dict]，默认 None）
- [x] 6.4 创建 packages/hi_ai/src/hi_ai/compat.py，包含 OpenAICompletionsCompat 和 OpenAIResponsesCompat pydantic 模型（thinking_format, supports_store, supports_developer_role, supports_reasoning_effort, supports_usage_in_streaming, max_tokens_field）

## 7. API 分离：提取 OpenAI API 实现

- [x] 7.1 创建 packages/hi_ai/src/hi_ai/api/openai_completions.py，从 providers/openai.py 的 _stream_completions 提取为 OpenAICompletionsApi(ApiImplementation)
- [x] 7.2 创建 packages/hi_ai/src/hi_ai/api/openai_responses.py，从 providers/openai.py 的 _stream_responses 提取为 OpenAIResponsesApi(ApiImplementation)
- [x] 7.3 将消息转换函数（_message_to_openai, _tool_to_openai, _content_to_openai）移至 api/openai_shared.py
- [x] 7.4 实现 compat 配置在 OpenAICompletionsApi 中的应用（thinking_format, supports_developer_role, max_tokens_field 等）
- [x] 7.5 更新 packages/hi_ai/tests/test_openai.py 适配新 API 模块结构

## 8. API 分离：提取 Anthropic API 实现

- [x] 8.1 创建 packages/hi_ai/src/hi_ai/api/anthropic_messages.py，从 providers/anthropic.py 提取为 AnthropicMessagesApi(ApiImplementation)
- [x] 8.2 将消息转换函数（_message_to_anthropic, _tool_to_anthropic, _anthropic_content_block）移至 api/anthropic_shared.py
- [x] 8.3 更新 packages/hi_ai/tests/test_anthropic.py 适配新 API 模块结构

## 9. API 分离：Provider 变薄工厂

- [x] 9.1 修改 packages/hi_ai/src/hi_ai/providers/base.py，BaseProvider 持有 api 引用（ApiImplementation 或 dict），stream() 委托给 api 实例
- [x] 9.2 修改 packages/hi_ai/src/hi_ai/providers/openai.py，OpenAIProvider 变为薄工厂，持有 OpenAIResponsesApi + OpenAICompletionsApi 引用
- [x] 9.3 修改 packages/hi_ai/src/hi_ai/providers/anthropic.py，AnthropicProvider 变为薄工厂，持有 AnthropicMessagesApi 引用
- [x] 9.4 修改 packages/hi_ai/src/hi_ai/providers/google.py, bedrock.py, mistral.py 适配新 BaseProvider 结构（暂保持内联，标记后续提取）
- [x] 9.5 创建 packages/hi_ai/src/hi_ai/providers/factory.py，包含 create_provider(id, base_url, auth, models, api) 工厂函数
- [x] 9.6 更新 packages/hi_ai/tests/test_registry.py 适配新 Provider 结构

## 10. 上下文溢出检测

- [x] 10.1 创建 packages/hi_ai/src/hi_ai/overflow.py，包含 OVERFLOW_PATTERNS 正则列表和 detect_overflow(error_message) -> bool
- [x] 10.2 在各 provider 的错误处理中集成溢出检测（openai.py, anthropic.py, google.py, bedrock.py, mistral.py 的 _handle_error 方法）
- [x] 10.3 创建 packages/hi_ai/tests/test_overflow.py，包含 20+ 种 provider 溢出模式测试和非溢出错误测试

## 11. 集成：UnifiedAPIClient + Auth 管道

- [x] 11.1 修改 packages/hi_ai/src/hi_ai/client.py，UnifiedAPIClient 增加 credentials: CredentialStore 参数和 auth_context: AuthContext 参数
- [x] 11.2 实现 stream_chat 路径的 auth 解析：调用 resolve_provider_auth 获取 api_key + headers，注入到 provider.stream()
- [x] 11.3 实现 chat/complete 路径的 auth 解析（复用 stream_chat 逻辑）
- [x] 11.4 实现 api_key override 优先级（显式参数 > auth 管道）
- [x] 11.5 实现 provider unconfigured 时抛出 ConfigurationError
- [x] 11.6 更新 packages/hi_ai/tests/test_client.py，增加 auth 管道集成测试（mock CredentialStore + AuthContext）

## 12. 验证与打磨

- [x] 12.1 运行 `uv run ruff check packages/hi_ai` — all checks passed
- [x] 12.2 运行 `uv run mypy packages/hi_ai/src` — no issues found in 36 source files
- [x] 12.3 运行 `uv run pytest packages/hi_ai/tests -v` — 264 passed (up from 225, +39 new tests)
- [x] 12.4 验证所有导入：`uv run --package hi_ai python -c "from hi_ai.auth import FileAuthStorage, resolve_provider_auth; from hi_ai.api import OpenAICompletionsApi; print('imports OK')"` — imports OK
- [x] 12.5 端到端测试：创建 FileAuthStorage（temp 文件），写入 credential，通过 resolve_provider_auth 自动解析 auth — ✓ auth.json 解析成功 + 环境变量 fallback 正确
- [x] 12.6 验证 auth.json 格式：Python flat 格式 `{"openai": {"type": "api_key", "key": "sk-..."}}` 正确解析 — ✓
