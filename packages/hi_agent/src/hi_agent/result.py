"""Result type pattern — matches JS Result<TValue, TError>."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

TValue = TypeVar("TValue")
TError = TypeVar("TError")


@dataclass
class Result(Generic[TValue, TError]):
    """Result of a fallible operation. Expected failures returned as ok=false."""
    ok: bool
    value: TValue | None = None
    error: TError | None = None

    @classmethod
    def ok(cls, value: TValue) -> "Result[TValue, TError]":
        return cls(ok=True, value=value)

    @classmethod
    def err(cls, error: TError) -> "Result[TValue, TError]":
        return cls(ok=False, error=error)

    def is_ok(self) -> bool:
        return self.ok

    def is_err(self) -> bool:
        return not self.ok

    def unwrap(self) -> TValue:
        if not self.ok or self.value is None:
            raise self.error if self.error else RuntimeError("Result is Err")
        return self.value

    def unwrap_or(self, default: TValue) -> TValue:
        if self.ok and self.value is not None:
            return self.value
        return default


def ok(value: TValue) -> Result[TValue, TError]:
    """Create a successful Result."""
    return Result.ok(value)


def err(error: TError) -> Result[TValue, TError]:
    """Create a failed Result."""
    return Result.err(error)


def get_or_throw(result: Result[TValue, TError]) -> TValue:
    """Return the success value or throw the failure error."""
    if not result.ok or result.value is None:
        raise result.error if result.error else RuntimeError("Result is Err")
    return result.value


def get_or_undefined(result: Result[TValue, TError]) -> TValue | None:
    """Return the success value or None. Only for object values."""
    if result.ok and result.value is not None:
        return result.value
    return None


def to_error(error: Any) -> Exception:
    """Normalize unknown thrown values into Exception instances."""
    if isinstance(error, Exception):
        return error
    if isinstance(error, str):
        return Exception(error)
    try:
        import json
        return Exception(json.dumps(error))
    except Exception:
        return Exception(str(error))
