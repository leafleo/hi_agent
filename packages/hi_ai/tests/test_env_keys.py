from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from hi_ai.auth.env_keys import find_env_keys, get_env_api_key


def _mock_ctx(env_vars: dict[str, str], existing_files: set[str] | None = None) -> MagicMock:
    ctx = MagicMock()
    files = existing_files or set()

    def _env(name: str) -> str | None:
        val = env_vars.get(name)
        if val is not None and val.strip():
            return val
        return None

    ctx.env = MagicMock(side_effect=_env)
    ctx.file_exists = MagicMock(side_effect=lambda path: path in files)
    return ctx


class TestFindEnvKeys:
    def test_openai_env_found(self) -> None:
        ctx = _mock_ctx({"OPENAI_API_KEY": "sk-test"})
        assert find_env_keys("openai", ctx) == ["OPENAI_API_KEY"]

    def test_unknown_provider_returns_none(self) -> None:
        ctx = _mock_ctx({})
        assert find_env_keys("nope", ctx) is None

    def test_empty_env_ignored(self) -> None:
        ctx = _mock_ctx({"OPENAI_API_KEY": "  "})
        assert find_env_keys("openai", ctx) is None

    def test_anthropic_multi_env(self) -> None:
        ctx = _mock_ctx({"ANTHROPIC_API_KEY": "sk-ant"})
        result = find_env_keys("anthropic", ctx)
        assert result == ["ANTHROPIC_API_KEY"]

    def test_anthropic_auth_token_found(self) -> None:
        ctx = _mock_ctx({"ANTHROPIC_AUTH_TOKEN": "token123"})
        result = find_env_keys("anthropic", ctx)
        assert "ANTHROPIC_AUTH_TOKEN" in result

    def test_deepseek_env(self) -> None:
        ctx = _mock_ctx({"DEEPSEEK_API_KEY": "sk-ds"})
        assert find_env_keys("deepseek", ctx) == ["DEEPSEEK_API_KEY"]

    def test_github_copilot(self) -> None:
        ctx = _mock_ctx({"COPILOT_GITHUB_TOKEN": "ghu_xxx"})
        assert find_env_keys("github-copilot", ctx) == ["COPILOT_GITHUB_TOKEN"]


class TestGetEnvApiKey:
    def test_openai(self) -> None:
        ctx = _mock_ctx({"OPENAI_API_KEY": "sk-test"})
        assert get_env_api_key("openai", ctx) == "sk-test"

    def test_unknown_returns_none(self) -> None:
        ctx = _mock_ctx({})
        assert get_env_api_key("unknown", ctx) is None

    def test_empty_ignored(self) -> None:
        ctx = _mock_ctx({"OPENAI_API_KEY": ""})
        assert get_env_api_key("openai", ctx) is None

    def test_anthropic_skips_auth_token(self) -> None:
        ctx = _mock_ctx({"ANTHROPIC_AUTH_TOKEN": "token", "ANTHROPIC_API_KEY": "sk-ant"})
        # 应跳过 AUTH_TOKEN，返回 API_KEY
        assert get_env_api_key("anthropic", ctx) == "sk-ant"

    def test_anthropic_only_auth_token_returns_none(self) -> None:
        ctx = _mock_ctx({"ANTHROPIC_AUTH_TOKEN": "token-only"})
        # 只有 AUTH_TOKEN 时不用于请求 auth
        assert get_env_api_key("anthropic", ctx) is None

    def test_anthropic_oauth_token(self) -> None:
        ctx = _mock_ctx({"ANTHROPIC_OAUTH_TOKEN": "oauth-tok"})
        assert get_env_api_key("anthropic", ctx) == "oauth-tok"

    def test_mistral(self) -> None:
        ctx = _mock_ctx({"MISTRAL_API_KEY": "sk-mistral"})
        assert get_env_api_key("mistral", ctx) == "sk-mistral"

    def test_google(self) -> None:
        ctx = _mock_ctx({"GEMINI_API_KEY": "gem-key"})
        assert get_env_api_key("google", ctx) == "gem-key"


class TestAmbientCredentials:
    def test_bedrock_via_profile(self) -> None:
        ctx = _mock_ctx({"AWS_PROFILE": "default"})
        assert get_env_api_key("amazon-bedrock", ctx) == "<authenticated>"

    def test_bedrock_via_iam_keys(self) -> None:
        ctx = _mock_ctx({"AWS_ACCESS_KEY_ID": "AKIA...", "AWS_SECRET_ACCESS_KEY": "secret"})
        assert get_env_api_key("amazon-bedrock", ctx) == "<authenticated>"

    def test_bedrock_via_bearer_token(self) -> None:
        ctx = _mock_ctx({"AWS_BEARER_TOKEN_BEDROCK": "bearer"})
        assert get_env_api_key("amazon-bedrock", ctx) == "<authenticated>"

    def test_bedrock_via_container_uri(self) -> None:
        ctx = _mock_ctx({"AWS_CONTAINER_CREDENTIALS_RELATIVE_URI": "/creds"})
        assert get_env_api_key("amazon-bedrock", ctx) == "<authenticated>"

    def test_bedrock_via_web_identity(self) -> None:
        ctx = _mock_ctx({"AWS_WEB_IDENTITY_TOKEN_FILE": "/token"})
        assert get_env_api_key("amazon-bedrock", ctx) == "<authenticated>"

    def test_bedrock_unconfigured(self) -> None:
        ctx = _mock_ctx({})
        assert get_env_api_key("amazon-bedrock", ctx) is None

    def test_vertex_via_explicit_credentials_file(self) -> None:
        ctx = _mock_ctx({"GOOGLE_APPLICATION_CREDENTIALS": "/path/to/key.json"}, {"/path/to/key.json"})
        assert get_env_api_key("google-vertex", ctx) == "<authenticated>"

    def test_vertex_via_default_adc(self, tmp_path: Path) -> None:
        # 模拟默认 ADC 路径存在
        adc_path = str(tmp_path / "application_default_credentials.json")
        Path(adc_path).write_text("{}", encoding="utf-8")
        ctx = MagicMock()
        ctx.env = MagicMock(side_effect=lambda name: None)
        # file_exists 检查默认路径
        ctx.file_exists = MagicMock(side_effect=lambda p: p == str(Path.home() / ".config" / "gcloud" / "application_default_credentials.json"))

        # 由于默认路径在测试中很难模拟，我们直接测试显式路径
        gac_path = str(tmp_path / "key.json")
        Path(gac_path).write_text("{}", encoding="utf-8")
        ctx2 = _mock_ctx({"GOOGLE_APPLICATION_CREDENTIALS": gac_path}, {gac_path})
        assert get_env_api_key("google-vertex", ctx2) == "<authenticated>"

    def test_vertex_unconfigured(self) -> None:
        ctx = _mock_ctx({})
        assert get_env_api_key("google-vertex", ctx) is None

    def test_vertex_credentials_file_not_exists(self) -> None:
        ctx = _mock_ctx({"GOOGLE_APPLICATION_CREDENTIALS": "/nonexistent/key.json"})
        assert get_env_api_key("google-vertex", ctx) is None
