from __future__ import annotations

from hi_ai.auth.types import AuthContext

# 已知 provider 的环境变量映射
_PROVIDER_ENV_MAP: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "azure-openai-responses": "AZURE_OPENAI_API_KEY",
    "google": "GEMINI_API_KEY",
    "google-vertex": "GOOGLE_CLOUD_API_KEY",
    "nvidia": "NVIDIA_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "groq": "GROQ_API_KEY",
    "cerebras": "CEREBRAS_API_KEY",
    "xai": "XAI_API_KEY",
    "radius": "RADIUS_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "vercel-ai-gateway": "AI_GATEWAY_API_KEY",
    "zai": "ZAI_API_KEY",
    "zai-coding-cn": "ZAI_CODING_CN_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "minimax": "MINIMAX_API_KEY",
    "minimax-cn": "MINIMAX_CN_API_KEY",
    "moonshotai": "MOONSHOT_API_KEY",
    "moonshotai-cn": "MOONSHOT_API_KEY",
    "huggingface": "HF_TOKEN",
    "fireworks": "FIREWORKS_API_KEY",
    "together": "TOGETHER_API_KEY",
    "baseten": "BASETEN_API_KEY",
    "opencode": "OPENCODE_API_KEY",
    "opencode-go": "OPENCODE_API_KEY",
    "kimi-coding": "KIMI_API_KEY",
    "cloudflare-workers-ai": "CLOUDFLARE_API_KEY",
    "cloudflare-ai-gateway": "CLOUDFLARE_API_KEY",
    "xiaomi": "XIAOMI_API_KEY",
    "xiaomi-token-plan-cn": "XIAOMI_TOKEN_PLAN_CN_API_KEY",
    "xiaomi-token-plan-ams": "XIAOMI_TOKEN_PLAN_AMS_API_KEY",
    "xiaomi-token-plan-sgp": "XIAOMI_TOKEN_PLAN_SGP_API_KEY",
    "ant-ling": "ANT_LING_API_KEY",
    "qwen-token-plan": "QWEN_TOKEN_PLAN_API_KEY",
    "qwen-token-plan-cn": "QWEN_TOKEN_PLAN_CN_API_KEY",
    "qwen-token-plan-individual": "QWEN_TOKEN_PLAN_API_KEY",
    "amazon-bedrock": "AWS_BEDROCK_API_KEY",
}

# Anthropic 的多环境变量（有序）
_ANTHROPIC_ENV_VARS = [
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_OAUTH_TOKEN",
    "ANTHROPIC_API_KEY",
]

# GitHub Copilot
_GITHUB_COPILOT_ENV_VARS = ["COPILOT_GITHUB_TOKEN"]

_AMBIENT_AUTH_MARKER = "<authenticated>"


def _get_env_value(name: str, ctx: AuthContext | None = None) -> str | None:
    """从 AuthContext 或 os.environ 读取环境变量。"""
    if ctx is not None:
        return ctx.env(name)
    # fallback 到 os.environ
    from hi_ai.auth.context import DefaultAuthContext

    return DefaultAuthContext().env(name)


def _get_api_key_env_vars(provider: str) -> list[str] | None:
    """返回 provider 对应的环境变量名列表。"""
    if provider == "github-copilot":
        return _GITHUB_COPILOT_ENV_VARS
    if provider == "anthropic":
        return _ANTHROPIC_ENV_VARS
    env_var = _PROVIDER_ENV_MAP.get(provider)
    return [env_var] if env_var else None


def find_env_keys(provider: str, ctx: AuthContext | None = None) -> list[str] | None:
    """发现已设置的环境变量名。"""
    env_vars = _get_api_key_env_vars(provider)
    if not env_vars:
        return None
    found = [v for v in env_vars if _get_env_value(v, ctx)]
    return found if found else None


def get_env_api_key(provider: str, ctx: AuthContext | None = None) -> str | None:
    """获取 provider 的 API key（从环境变量或 ambient 凭证）。"""
    env_keys = find_env_keys(provider, ctx)

    if env_keys:
        if provider == "anthropic":
            # Anthropic 跳过 AUTH_TOKEN 用于请求 auth
            request_keys = [k for k in env_keys if k != "ANTHROPIC_AUTH_TOKEN"]
            if request_keys:
                return _get_env_value(request_keys[0], ctx)
        else:
            return _get_env_value(env_keys[0], ctx)

    # Ambient 凭证检测
    if provider == "google-vertex":
        return _check_vertex_adc(ctx)

    if provider == "amazon-bedrock":
        return _check_aws_credentials(ctx)

    return None


def _check_vertex_adc(ctx: AuthContext | None = None) -> str | None:
    """Google Vertex ADC 凭证检测。"""
    # 显式 GOOGLE_APPLICATION_CREDENTIALS
    gac = _get_env_value("GOOGLE_APPLICATION_CREDENTIALS", ctx)
    if gac:
        if ctx and ctx.file_exists(gac):
            return _AMBIENT_AUTH_MARKER
        if not ctx:
            from hi_ai.auth.context import DefaultAuthContext

            if DefaultAuthContext().file_exists(gac):
                return _AMBIENT_AUTH_MARKER

    # 默认 ADC 路径
    from pathlib import Path

    default_path = str(Path.home() / ".config" / "gcloud" / "application_default_credentials.json")
    if ctx and ctx.file_exists(default_path):
        return _AMBIENT_AUTH_MARKER
    if not ctx:
        from hi_ai.auth.context import DefaultAuthContext

        if DefaultAuthContext().file_exists(default_path):
            return _AMBIENT_AUTH_MARKER

    return None


def _check_aws_credentials(ctx: AuthContext | None = None) -> str | None:
    """AWS Bedrock ambient 凭证检测。"""
    if _get_env_value("AWS_PROFILE", ctx):
        return _AMBIENT_AUTH_MARKER

    if _get_env_value("AWS_ACCESS_KEY_ID", ctx) and _get_env_value("AWS_SECRET_ACCESS_KEY", ctx):
        return _AMBIENT_AUTH_MARKER

    if _get_env_value("AWS_BEARER_TOKEN_BEDROCK", ctx):
        return _AMBIENT_AUTH_MARKER

    if _get_env_value("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI", ctx):
        return _AMBIENT_AUTH_MARKER

    if _get_env_value("AWS_CONTAINER_CREDENTIALS_FULL_URI", ctx):
        return _AMBIENT_AUTH_MARKER

    if _get_env_value("AWS_WEB_IDENTITY_TOKEN_FILE", ctx):
        return _AMBIENT_AUTH_MARKER

    return None
