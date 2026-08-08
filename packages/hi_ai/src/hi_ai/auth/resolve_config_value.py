from __future__ import annotations

import asyncio
import os

_CMD_PREFIX = "cmd:"
_CMD_TIMEOUT = 30.0


async def resolve_config_value(
    key: str | None,
    env: dict[str, str] | None = None,
) -> str | None:
    """解析配置值，支持 "cmd:..." 命令式 key。

    - "cmd:op read key" -> 执行命令，返回 stdout
    - "sk-plain-key" -> 直接返回
    - None -> None
    """
    if key is None:
        return None

    if not key.startswith(_CMD_PREFIX):
        return key

    command = key[len(_CMD_PREFIX):]

    # 注入 env 到子进程
    proc_env = dict(os.environ)
    if env:
        proc_env.update(env)

    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=proc_env,
        )
        stdout, _stderr = await asyncio.wait_for(proc.communicate(), timeout=_CMD_TIMEOUT)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Command exited with code {proc.returncode}: {command}"
            )
        result = stdout.decode("utf-8", errors="replace").strip()
        return result if result else None
    except TimeoutError as e:
        raise RuntimeError(f"Command timed out after {_CMD_TIMEOUT}s: {command}") from e
