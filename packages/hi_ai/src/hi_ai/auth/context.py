from __future__ import annotations

import os
from pathlib import Path

from hi_ai.auth.types import AuthContext


class DefaultAuthContext:
    """默认 auth 上下文：读 os.environ、检查文件存在、~ 展开。"""

    def env(self, name: str) -> str | None:
        value = os.environ.get(name)
        if value is not None and value.strip():
            return value
        return None

    def file_exists(self, path: str) -> bool:
        resolved = path
        if resolved.startswith("~"):
            resolved = str(Path.home() / resolved[1:].lstrip("/"))
        return Path(resolved).exists()


def default_auth_context() -> AuthContext:
    return DefaultAuthContext()
