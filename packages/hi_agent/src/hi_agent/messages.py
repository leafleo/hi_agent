"""Custom agent message types — port of harness/messages.ts.

These messages extend the hi_ai Message union (user/assistant/toolResult)
to support bash execution, custom app messages, branch summaries, and
compaction summaries.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Union

from hi_ai.models import Message, TextContent, ImageContent

COMPACTION_SUMMARY_PREFIX = """The conversation history before this point was compacted into the following summary:

<summary>
"""

COMPACTION_SUMMARY_SUFFIX = """
</summary>"""

BRANCH_SUMMARY_PREFIX = """The following is a summary of a branch that this conversation came back from:

<summary>
"""

BRANCH_SUMMARY_SUFFIX = "</summary>"


@dataclass
class BashExecutionMessage:
    """Message representing a bash command execution."""
    role: str = "bashExecution"
    command: str = ""
    output: str = ""
    exit_code: int | None = None
    cancelled: bool = False
    truncated: bool = False
    full_output_path: str | None = None
    timestamp: float = 0.0
    exclude_from_context: bool = False


@dataclass
class CustomMessage:
    """Extensible custom message type for apps."""
    role: str = "custom"
    custom_type: str = ""
    content: Union[str, list[Union[TextContent, ImageContent]]] = ""
    display: bool = False
    details: Any = None
    timestamp: float = 0.0


@dataclass
class BranchSummaryMessage:
    """Message summarizing a branch that was returned from."""
    role: str = "branchSummary"
    summary: str = ""
    from_id: str = ""
    timestamp: float = 0.0


@dataclass
class CompactionSummaryMessage:
    """Message summarizing compacted conversation history."""
    role: str = "compactionSummary"
    summary: str = ""
    tokens_before: int = 0
    timestamp: float = 0.0


def bash_execution_to_text(msg: BashExecutionMessage) -> str:
    """Convert a BashExecutionMessage to text for LLM context."""
    text = f"Ran `{msg.command}`\n"
    if msg.output:
        text += f"```\n{msg.output}\n```"
    else:
        text += "(no output)"

    if msg.cancelled:
        text += "\n\n(command cancelled)"
    elif msg.exit_code is not None and msg.exit_code != 0:
        text += f"\n\nCommand exited with code {msg.exit_code}"

    if msg.truncated and msg.full_output_path:
        text += f"\n\n[Output truncated. Full output: {msg.full_output_path}]"

    return text


def create_branch_summary_message(
    summary: str, from_id: str, timestamp: str | float,
) -> BranchSummaryMessage:
    """Create a BranchSummaryMessage."""
    return BranchSummaryMessage(
        summary=summary,
        from_id=from_id,
        timestamp=float(timestamp) if isinstance(timestamp, (int, float)) else datetime.fromisoformat(timestamp).timestamp(),
    )


def create_compaction_summary_message(
    summary: str, tokens_before: int, timestamp: str | float,
) -> CompactionSummaryMessage:
    """Create a CompactionSummaryMessage."""
    return CompactionSummaryMessage(
        summary=summary,
        tokens_before=tokens_before,
        timestamp=float(timestamp) if isinstance(timestamp, (int, float)) else datetime.fromisoformat(timestamp).timestamp(),
    )


def create_custom_message(
    custom_type: str,
    content: str | list[Union[TextContent, ImageContent]],
    display: bool,
    details: Any,
    timestamp: str | float,
) -> CustomMessage:
    """Create a CustomMessage."""
    return CustomMessage(
        custom_type=custom_type,
        content=content,
        display=display,
        details=details,
        timestamp=float(timestamp) if isinstance(timestamp, (int, float)) else datetime.fromisoformat(timestamp).timestamp(),
    )


def convert_to_llm(messages: list[Any]) -> list[Message]:
    """Convert AgentMessages to LLM-compatible Messages.

    Filters out non-LLM messages (custom with display=False, etc.)
    and handles role mapping for custom message types.
    """
    result: list[Message] = []
    for m in messages:
        if not hasattr(m, 'role'):
            continue

        role = m.role
        if role in ("user", "assistant", "toolResult"):
            result.append(m)  # Already an LLM message
        elif role == "bashExecution":
            if getattr(m, 'exclude_from_context', False):
                continue
            result.append({
                "role": "user",
                "content": [{"type": "text", "text": bash_execution_to_text(m)}],
                "timestamp": m.timestamp,
            })
        elif role == "custom":
            content = m.content if isinstance(m.content, str) else m.content
            if isinstance(content, str):
                content = [{"type": "text", "text": content}]
            result.append({
                "role": "user",
                "content": content,
                "timestamp": m.timestamp,
            })
        elif role == "branchSummary":
            result.append({
                "role": "user",
                "content": [{
                    "type": "text",
                    "text": BRANCH_SUMMARY_PREFIX + m.summary + BRANCH_SUMMARY_SUFFIX,
                }],
                "timestamp": m.timestamp,
            })
        elif role == "compactionSummary":
            result.append({
                "role": "user",
                "content": [{
                    "type": "text",
                    "text": COMPACTION_SUMMARY_PREFIX + m.summary + COMPACTION_SUMMARY_SUFFIX,
                }],
                "timestamp": m.timestamp,
            })
        # Other roles filtered out
    return result
