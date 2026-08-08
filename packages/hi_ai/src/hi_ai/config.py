from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from hi_ai.models import ApiType, AuthType, ProviderType


class ProviderSettings(BaseModel):
    """Runtime connection settings used to instantiate a provider."""

    model_config = ConfigDict(use_enum_values=True, extra="allow")

    id: str | None = None
    api_key: str | None = None
    base_url: str | None = None
    auth_type: AuthType = AuthType.API_KEY
    provider_type: ProviderType = ProviderType.CUSTOM
    api_type: ApiType = ApiType.CUSTOM
    timeout: float = 60.0
    max_retries: int = 2
    default_headers: dict[str, str] = Field(default_factory=dict)
    region: str | None = None
    project: str | None = None
    organization: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


ProviderConfig = ProviderSettings


class ModelSettings(BaseModel):
    """Per-request model selection and overrides."""

    model_config = ConfigDict(use_enum_values=True, extra="allow")

    model: str
    provider: str | None = None
    base_url: str | None = None
    api_key: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    top_p: float | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


ModelConfig = ModelSettings
