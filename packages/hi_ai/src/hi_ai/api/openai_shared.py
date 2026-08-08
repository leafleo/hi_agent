from __future__ import annotations

import json
from typing import Any

from hi_ai.models import (
    ImageContent,
    TextContent,
    ThinkingContent,
    Tool,
)


def content_to_openai(content: Any) -> Any:
    """将内部 content 转换为 OpenAI API 格式。"""
    if isinstance(content, str):
        return content
    parts: list[dict[str, Any]] = []
    for item in content:
        if isinstance(item, TextContent):
            parts.append({"type": "input_text", "text": item.text})
        elif isinstance(item, ThinkingContent):
            continue
        elif isinstance(item, ImageContent):
            url = item.source.url or item.source.data
            if url:
                parts.append(
                    {
                        "type": "input_image",
                        "image_url": url,
                    }
                )
    return parts


def message_to_openai(message: Any) -> dict[str, Any] | None:
    """将内部 message 转换为 OpenAI API 格式。"""
    if hasattr(message, "role"):
        role = str(message.role)
        content = getattr(message, "content", "")
    elif isinstance(message, dict):
        role = message.get("role", "user")
        content = message.get("content", "")
    else:
        return None

    if role == "assistant":
        msg: dict[str, Any] = {"role": "assistant"}
        text_parts = []
        tool_calls = []
        if hasattr(message, "content"):
            for c in (message.content if isinstance(message.content, list) else [message.content]):
                if isinstance(c, TextContent):
                    text_parts.append(c.text)
                elif isinstance(c, dict) and c.get("type") == "text":
                    text_parts.append(c["text"])
        if hasattr(message, "tool_calls") and message.tool_calls:
            for tc in message.tool_calls:
                tool_calls.append(
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments),
                        },
                    }
                )
        if text_parts:
            msg["content"] = "".join(text_parts)
        if tool_calls:
            msg["tool_calls"] = tool_calls
        if not text_parts and not tool_calls:
            msg["content"] = ""
        return msg
    if role == "tool":
        tool_call_id = getattr(
            message,
            "tool_call_id",
            message.get("tool_call_id", "") if isinstance(message, dict) else "",
        )
        if isinstance(content, str):
            tool_content: Any = content
        else:
            converted = content_to_openai(content)
            if isinstance(converted, list):
                tool_content = "".join(
                    part.get("text", "") if isinstance(part, dict) else str(part)
                    for part in converted
                )
            else:
                tool_content = converted
        return {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": tool_content,
        }
    return {"role": role, "content": content_to_openai(content)}


def tool_to_openai_responses(tool: Tool) -> dict[str, Any]:
    """将 tool 转换为 OpenAI Responses API 格式。"""
    return {
        "type": "function",
        "name": tool.name,
        "description": tool.description,
        "parameters": tool.parameters,
    }


def tool_to_openai_completions(tool: Tool) -> dict[str, Any]:
    """将 tool 转换为 OpenAI Completions API 格式。"""
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }
