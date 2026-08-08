from __future__ import annotations

from hi_ai.auth.context import default_auth_context
from hi_ai.auth.env_keys import get_env_api_key
from hi_ai.auth.resolve_config_value import resolve_config_value
from hi_ai.auth.types import (
    ApiKeyCredential,
    AuthContext,
    AuthResult,
    AuthType,
    Credential,
    CredentialStore,
    ModelAuth,
    OAuthCredential,
)

_AMBIENT_AUTH_MARKER = "<authenticated>"


class AuthResolutionOverrides:
    """auth 解析覆盖参数。"""

    def __init__(
        self,
        api_key: str | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        self.api_key = api_key
        self.env = env


class ProviderAuthInfo:
    """provider 的 auth 配置信息（简化版，用于 resolve）。"""

    def __init__(
        self,
        provider_id: str,
        *,
        auth_type: AuthType = AuthType.API_KEY,
    ) -> None:
        self.id = provider_id
        self.auth_type = auth_type


async def resolve_provider_auth(
    provider: ProviderAuthInfo | str,
    credentials: CredentialStore | None,
    auth_context: AuthContext | None = None,
    overrides: AuthResolutionOverrides | None = None,
) -> AuthResult | None:
    """解析 provider auth，优先级：override > stored > env > ambient。

    - provider: ProviderAuthInfo 或 provider id 字符串
    - credentials: CredentialStore（可为 None，跳过 stored）
    - auth_context: AuthContext（默认 DefaultAuthContext）
    - overrides: 覆盖参数（api_key, env）
    """
    ctx = auth_context or default_auth_context()
    provider_id = provider.id if isinstance(provider, ProviderAuthInfo) else provider

    # 1. 显式 override 优先
    if overrides and overrides.api_key is not None:
        return AuthResult(
            auth=ModelAuth(api_key=overrides.api_key, headers=None),
            env=overrides.env,
            source="override",
        )

    # 2. 存储的 credential
    if credentials is not None:
        stored = await credentials.read(provider_id)
        if stored is not None:
            result = await _resolve_stored_credential(stored, ctx, overrides)
            if result is not None:
                return result

    # 3. 环境变量 + ambient
    env_key = get_env_api_key(provider_id, ctx)
    if env_key is not None:
        if env_key == _AMBIENT_AUTH_MARKER:
            # ambient 凭证（AWS profile, ADC）
            return AuthResult(
                auth=ModelAuth(api_key=None),
                source="ambient",
            )
        return AuthResult(
            auth=ModelAuth(api_key=env_key),
            source="env",
        )

    return None


async def _resolve_stored_credential(
    stored: Credential,
    ctx: AuthContext,
    overrides: AuthResolutionOverrides | None,
) -> AuthResult | None:
    """解析存储的凭证。"""
    if isinstance(stored, ApiKeyCredential):
        # 命令式 key 解析
        resolved_key = await resolve_config_value(stored.key, stored.env)
        if resolved_key:
            return AuthResult(
                auth=ModelAuth(api_key=resolved_key),
                env=stored.env,
                source="stored credential",
            )
        # key 为 None 但 env 存在
        if stored.env:
            return AuthResult(
                auth=ModelAuth(api_key=None),
                env=stored.env,
                source="stored credential",
            )
        return AuthResult(
            auth=ModelAuth(api_key=None),
            source="stored credential",
        )

    if isinstance(stored, OAuthCredential):
        # OAuth: 预留接口，暂不实现 refresh
        # 检查是否过期
        import time

        if stored.expires and time.time() >= stored.expires:
            # 过期了，暂不刷新，返回 None 让 fallback 到 env
            return None
        return AuthResult(
            auth=ModelAuth(api_key=stored.access),
            source="OAuth",
        )

    return None
