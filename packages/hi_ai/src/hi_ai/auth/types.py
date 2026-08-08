from __future__ import annotations

from enum import Enum
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict


class AuthType(str, Enum):
    API_KEY = "api_key"
    OAUTH = "oauth"


class ModelAuth(BaseModel):
    """请求级 auth 信息，从 auth 解析管道产出。"""

    model_config = ConfigDict(use_enum_values=True)

    api_key: str | None = None
    headers: dict[str, str | None] | None = None
    base_url: str | None = None


class ApiKeyCredential(BaseModel):
    """存储的 api-key 凭证，key 可以是 "cmd:..." 命令式。"""

    model_config = ConfigDict(use_enum_values=True)

    type: AuthType = AuthType.API_KEY
    key: str | None = None
    env: dict[str, str] | None = None


class OAuthCredential(BaseModel):
    """存储的 OAuth 凭证，预留接口。"""

    model_config = ConfigDict(use_enum_values=True)

    type: AuthType = AuthType.OAUTH
    access: str = ""
    refresh: str = ""
    expires: float = 0.0


Credential = ApiKeyCredential | OAuthCredential


class CredentialInfo(BaseModel):
    """非密钥凭证元数据。"""

    model_config = ConfigDict(use_enum_values=True)

    provider_id: str
    type: AuthType


class AuthResult(BaseModel):
    """auth 解析结果。"""

    model_config = ConfigDict(use_enum_values=True)

    auth: ModelAuth
    env: dict[str, str] | None = None
    source: str | None = None


class AuthCheck(BaseModel):
    """provider 是否已配置 auth 的检查结果。"""

    model_config = ConfigDict(use_enum_values=True)

    source: str | None = None
    type: AuthType = AuthType.API_KEY


class AuthContext(Protocol):
    """环境访问接口，可注入用于测试。"""

    def env(self, name: str) -> str | None: ...
    def file_exists(self, path: str) -> bool: ...


class CredentialStore(Protocol):
    """凭证存储接口，async。"""

    async def read(self, provider_id: str) -> Credential | None: ...
    async def list(self) -> list[CredentialInfo]: ...
    async def modify(
        self,
        provider_id: str,
        fn: Any,
    ) -> Credential | None: ...
    async def delete(self, provider_id: str) -> None: ...
