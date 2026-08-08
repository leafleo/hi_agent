from __future__ import annotations

import base64
from typing import Any

from hi_ai.models import (
    ImageContent,
    TextContent,
    ThinkingContent,
    Tool,
)


def anthropic_content_block(block: Any) -> dict[str, Any] | None:
    """将内部 content block 转换为 Anthropic API 格式。"""
    if isinstance(block, TextContent):
        return {"type": "text", "text": block.text}
    if isinstance(block, ThinkingContent):
        return None
    if isinstance(block, ImageContent):
        src = block.source
        if src.type == "url" or src.url and src.url.startswith("http"):
            return {
                "type": "image",
                "source": {
                    "type": "url",
                    "url": src.url,
                },
            }
        if src.type == "base64" and src.data:
            return {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": src.media_type or "image/png",
                    "data": src.data,
                },
            }
        if src.url and not src.url.startswith("http"):
            try:
                with open(src.url, "rb") as f:
                    data = base64.b64encode(f.read()).decode("ascii")
                return {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": src.media_type or "image/png",
                        "data": data,
                    },
                }
            except OSError:
                return None
    return None


def content_to_anthropic(content: Any) -> str | list[dict[str, Any]]:
    """将内部 content 转换为 Anthropic API 格式。"""
    if isinstance(content, str):
        return content
    blocks: list[dict[str, Any]] = []
    for item in content:
        block = anthropic_content_block(item)
        if block:
            blocks.append(block)
    return blocks if blocks else ""


def message_to_anthropic(message: Any) -> dict[str, Any] | None:
    """将内部 message 转换为 Anthropic API 格式。"""
    if hasattr(message, "role"):
        role = str(message.role)
        content = getattr(message, "content", "")
    elif isinstance(message, dict):
        role = message.get("role", "user")
        content = message.get("content", "")
    else:
        return None

    if role == "tool":
        tool_call_id = getattr(
            message,
            "tool_call_id",
            message.get("tool_call_id") if isinstance(message, dict) else "",
        )
        is_error = getattr(
            message,
            "is_error",
            message.get("is_error", False) if isinstance(message, dict) else False,
        )
        result_content = content_to_anthropic(content)
        if isinstance(result_content, str):
            result_content = [{"type": "tool_result", "tool_use_id": tool_call_id, "content": result_content, "is_error": is_error}]
        else:
            result_content = [{"type": "tool_result", "tool_use_id": tool_call_id, "content": result_content, "is_error": is_error}]
        return {"role": "user", "content": result_content}

    if role == "assistant":
        blocks: list[dict[str, Any]] = []
        if hasattr(message, "content"):
            converted = content_to_anthropic(message.content)
            if isinstance(converted, str):
                if converted:
                    blocks.append({"type": "text", "text": converted})
            else:
                blocks.extend(converted)
        if hasattr(message, "tool_calls") and message.tool_calls:
            for tc in message.tool_calls:
                blocks.append({
                    "type": "tool_use",
                    "id": tc.id,
                    "name": tc.name,
                    "input": tc.arguments,
                })
        return {"role": "assistant", "content": blocks}

    return {"role": "user", "content": content_to_anthropic(content)}


def tool_to_anthropic(tool: Tool) -> dict[str, Any]:
    """将 tool 转换为 Anthropic API 格式。"""
    return {
        "name": tool.name,
        "description": tool.description,
        "input_schema": tool.parameters,
    }
