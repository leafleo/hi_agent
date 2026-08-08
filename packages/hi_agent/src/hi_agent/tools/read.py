"""Read file tool."""

from __future__ import annotations

from typing import Any, Optional

from hi_agent.tools.tool_context import ExecutionToolContext
from hi_agent.utils.truncate import DEFAULT_MAX_BYTES, DEFAULT_MAX_LINES, truncate_head, format_size, TruncationResult
from hi_agent.tools.image import detect_supported_image_mime_type, encode_base64
from hi_agent.tools.path_utils import resolve_read_tool_path
from hi_agent.harness.types import AgentHarnessTool, AgentToolResult

read_schema = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "Path to the file to read (relative or absolute)"},
        "offset": {"type": "integer", "description": "Line number to start reading from (1-indexed)"},
        "limit": {"type": "integer", "description": "Maximum number of lines to read"},
    },
    "required": ["path"],
}


class ReadToolDetails:
    truncation: Optional[TruncationResult] = None


class ReadToolOptions:
    auto_resize_images: bool = True
    image_processor: Optional[callable] = None


def create_read_tool(
    options: Optional[ReadToolOptions] = None,
) -> AgentHarnessTool:
    """Creates a file reading tool."""

    opt = options or ReadToolOptions()

    async def execute(
        tool_call_id: str,
        params: dict,
        signal: Any,
        on_update: Optional[callable],
        context: ExecutionToolContext,
    ) -> AgentToolResult:
        path = params.get("path", "")
        offset = params.get("offset")
        limit = params.get("limit")

        env = context.env
        absolute_path = await resolve_read_tool_path(env, path, signal)

        byte_result = await env.read_binary_file(absolute_path, signal)
        if not byte_result.ok:
            raise byte_result.error
        bytes_data = byte_result.value

        # Check for image
        mime_type = detect_supported_image_mime_type(bytes_data)
        if mime_type:
            if opt.image_processor:
                processed = await opt.image_processor(
                    bytes_data, mime_type,
                    {"autoResizeImages": opt.auto_resize_images},
                )
                if not processed["ok"]:
                    return AgentToolResult(
                        content=[{"type": "text", "text": f"Read image file [{mime_type}]\n{processed['message']}"}],
                        details=None,
                    )
                hints = processed.get("hints", [])
                hint_text = "\n" + "\n".join(hints) if hints else ""
                content = [
                    {"type": "text", "text": f"Read image file [{processed['mimeType']}]{hint_text}"},
                    {"type": "image", "data": processed["data"], "mimeType": processed["mimeType"]},
                ]
            else:
                if mime_type == "image/bmp":
                    content = [{
                        "type": "text",
                        "text": "Read image file [image/bmp]\n[Image omitted: configure an imageProcessor to convert BMP images.]",
                    }]
                else:
                    content = [
                        {"type": "text", "text": f"Read image file [{mime_type}]"},
                        {"type": "image", "data": encode_base64(bytes_data), "mimeType": mime_type},
                    ]
            return AgentToolResult(content=content, details=None)

        # Text file
        text = bytes_data.decode("utf-8")
        all_lines = text.split("\n")
        total_lines = len(all_lines)
        start_line = offset - 1 if offset else 0
        start_line_display = start_line + 1

        if start_line >= total_lines:
            raise ValueError(f"Offset {offset} is beyond end of file ({total_lines} lines total)")

        if limit is not None:
            end_line = min(start_line + limit, total_lines)
            selected = all_lines[start_line:end_line]
            user_limited_lines = end_line - start_line
        else:
            selected = all_lines[start_line:]
            user_limited_lines = None

        truncation = truncate_head("\n".join(selected))
        output_text: str
        details: ReadToolDetails

        if truncation.first_line_exceeds_limit:
            first_line_size = format_size(len(all_lines[start_line].encode("utf-8")))
            output_text = f"[Line {start_line_display} is {first_line_size}, exceeds {format_size(DEFAULT_MAX_BYTES)} limit. Use bash: sed -n '{start_line_display}p' {path} | head -c {DEFAULT_MAX_BYTES}]"
            details = ReadToolDetails(truncation=truncation)
        elif truncation.truncated:
            end_line_display = start_line_display + truncation.output_lines - 1
            remaining = total_lines - (start_line + truncation.output_lines) if user_limited_lines is None else total_lines - (start_line + user_limited_lines)
            next_offset = (start_line + truncation.output_lines) + 1
            if truncation.truncated_by == "lines":
                output_text = truncation.content
                output_text += f"\n\n[Showing lines {start_line_display}-{end_line_display} of {total_lines}. Use offset={next_offset} to continue.]"
            else:
                output_text = truncation.content
                output_text += f"\n\n[Showing lines {start_line_display}-{end_line_display} of {total_lines} ({format_size(DEFAULT_MAX_BYTES)} limit). Use offset={next_offset} to continue.]"
            details = ReadToolDetails(truncation=truncation)
        elif user_limited_lines is not None and (start_line + user_limited_lines) < total_lines:
            remaining = total_lines - (start_line + user_limited_lines)
            next_offset = start_line + user_limited_lines + 1
            output_text = truncation.content
            output_text += f"\n\n[{remaining} more lines in file. Use offset={next_offset} to continue.]"
            details = ReadToolDetails(truncation=truncation)
        else:
            output_text = truncation.content
            details = ReadToolDetails(truncation=truncation)

        return AgentToolResult(
            content=[{"type": "text", "text": output_text}],
            details=details,
        )

    return AgentHarnessTool(
        name="read",
        label="read",
        description=f"Read file contents. Supports text files and images. Text output truncated to {DEFAULT_MAX_LINES} lines or {format_size(DEFAULT_MAX_BYTES)}. Use offset/limit for large files.",
        parameters=read_schema,
        execute=execute,
    )
