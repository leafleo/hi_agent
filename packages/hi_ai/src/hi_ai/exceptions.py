from __future__ import annotations

from typing import Any


class HiAIError(Exception):
    def __init__(
        self,
        message: str,
        *,
        provider: str | None = None,
        status_code: int | None = None,
        request_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message
        self.provider = provider
        self.status_code = status_code
        self.request_id = request_id
        self.details = details or {}
        super().__init__(message)

    def __str__(self) -> str:
        parts = [self.message]
        if self.provider:
            parts.append(f"(provider={self.provider})")
        if self.status_code is not None:
            parts.append(f"[status={self.status_code}]")
        return " ".join(parts)


class ProviderError(HiAIError):
    pass


class AuthenticationError(ProviderError):
    pass


class RateLimitError(ProviderError):
    def __init__(
        self,
        message: str,
        *,
        retry_after: float | None = None,
        **kwargs: Any,
    ) -> None:
        self.retry_after = retry_after
        super().__init__(message, **kwargs)


class ContextWindowExceededError(ProviderError):
    def __init__(
        self,
        message: str,
        *,
        context_window: int | None = None,
        requested_tokens: int | None = None,
        **kwargs: Any,
    ) -> None:
        self.context_window = context_window
        self.requested_tokens = requested_tokens
        super().__init__(message, **kwargs)


class InvalidRequestError(ProviderError):
    pass


class ModelNotFoundError(ProviderError):
    pass


class PermissionDeniedError(ProviderError):
    pass


class ServerError(ProviderError):
    pass


class ServiceUnavailableError(ProviderError):
    pass


class StreamError(HiAIError):
    pass


class JSONRepairError(HiAIError):
    pass


class APITimeoutError(ProviderError):
    pass


class ConfigurationError(HiAIError):
    pass


class CancelledError(HiAIError):
    pass


def map_http_error(
    status_code: int,
    message: str,
    *,
    provider: str | None = None,
    retry_after: float | None = None,
    context_window: int | None = None,
    requested_tokens: int | None = None,
    **kwargs: Any,
) -> ProviderError:
    if status_code == 401 or status_code == 403:
        return AuthenticationError(
            message,
            provider=provider,
            status_code=status_code,
            **kwargs,
        )
    if status_code == 404:
        return ModelNotFoundError(
            message,
            provider=provider,
            status_code=status_code,
            **kwargs,
        )
    if status_code == 408:
        return APITimeoutError(
            message,
            provider=provider,
            status_code=status_code,
            **kwargs,
        )
    if status_code == 429:
        return RateLimitError(
            message,
            retry_after=retry_after,
            provider=provider,
            status_code=status_code,
            **kwargs,
        )
    if status_code == 400:
        if context_window is not None or "context_length" in message.lower():
            return ContextWindowExceededError(
                message,
                context_window=context_window,
                requested_tokens=requested_tokens,
                provider=provider,
                status_code=status_code,
                **kwargs,
            )
        return InvalidRequestError(
            message,
            provider=provider,
            status_code=status_code,
            **kwargs,
        )
    if 500 <= status_code < 600:
        if status_code == 503:
            return ServiceUnavailableError(
                message,
                provider=provider,
                status_code=status_code,
                **kwargs,
            )
        return ServerError(
            message,
            provider=provider,
            status_code=status_code,
            **kwargs,
        )
    return ProviderError(
        message,
        provider=provider,
        status_code=status_code,
        **kwargs,
    )
