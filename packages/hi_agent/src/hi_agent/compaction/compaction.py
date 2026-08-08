"""Context window compaction — port of harness/compaction/compaction.ts."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from hi_ai.models import ModelConfig, Usage, AssistantMessage

from hi_agent.result import Result, ok, err, get_or_throw
from hi_agent.messages import convert_to_llm
from hi_agent.exceptions import CompactionError, CompactionErrorCode

DEFAULT_COMPACTION_SETTINGS = {
    "enabled": True,
    "reserve_tokens": 16384,
    "keep_recent_tokens": 20000,
}


@dataclass
class CompactionDetails:
    """File-operation details stored on compaction entries."""
    read_files: list[str] = field(default_factory=list)
    modified_files: list[str] = field(default_factory=list)


@dataclass
class CompactionSettings:
    """Compaction thresholds and retention settings."""
    enabled: bool = True
    reserve_tokens: int = 16384
    keep_recent_tokens: int = 20000


@dataclass
class ContextUsageEstimate:
    """Estimated context token usage."""
    tokens: int
    usage_tokens: int
    trailing_tokens: int
    last_usage_index: Optional[int]


@dataclass
class CompactionPreparation:
    """Prepared inputs for a compaction run."""
    messages_to_summarize: list
    turn_prefix_messages: list
    retained_tail: list
    is_split_turn: bool
    tokens_before: int
    previous_summary: Optional[str]
    file_ops: Any
    settings: CompactionSettings


@dataclass
class CompactResult:
    """Result of compaction."""
    summary: str
    tokens_before: int
    usage: Optional[Usage]
    retained_tail: list
    details: Optional[dict] = None


SUMMARIZATION_SYSTEM_PROMPT = """You are a context summarization assistant. Your task is to read a conversation between a user and an AI assistant, then produce a structured summary following the exact format specified.

Do NOT continue the conversation. Do NOT respond to any questions in the conversation. ONLY output the structured summary."""

SUMMARIZATION_PROMPT = """The messages above are a conversation to summarize. Create a structured context checkpoint summary that another LLM will use to continue the work.

Use this EXACT format:

## Goal
[What is the user trying to accomplish? Can be multiple items if the session covers different tasks.]

## Constraints & Preferences
- [Any constraints, preferences, or requirements mentioned by user]
- [Or "(none)" if none were mentioned]

## Progress
### Done
- [x] [Completed tasks/changes]

### In Progress
- [ ] [Current work]

### Blocked
- [Issues preventing progress, if any]

## Key Decisions
- **[Decision]**: [Brief rationale]

## Next Steps
1. [Ordered list of what should happen next]

## Critical Context
- [Any data, examples, or references needed to continue]
- [Or "(none)" if not applicable]

Keep each section concise. Preserve exact file paths, function names, and error messages."""


def calculate_context_tokens(usage: Usage) -> int:
    """Calculate total context tokens from provider usage."""
    if hasattr(usage, 'total_tokens') and usage.total_tokens:
        return usage.total_tokens
    result = getattr(usage, 'input', 0) + getattr(usage, 'output', 0)
    if hasattr(usage, 'cache_read'):
        result += usage.cache_read
    if hasattr(usage, 'cache_write'):
        result += usage.cache_write
    return result


def estimate_text_and_image_content_chars(content: str | list) -> int:
    """Estimate character count for text/image content."""
    if isinstance(content, str):
        return len(content)
    chars = 0
    for block in content:
        if isinstance(block, dict):
            if block.get("type") == "text" and block.get("text"):
                chars += len(block["text"])
            elif block.get("type") == "image":
                chars += 4800  # Estimated image chars
    return chars


def estimate_tokens(message: Any) -> int:
    """Estimate token count for one message using char heuristic."""
    chars = 0
    role = getattr(message, 'role', '')

    if role == "user":
        content = getattr(message, 'content', '')
        chars = estimate_text_and_image_content_chars(content)
        return max(1, chars // 4)

    elif role == "assistant":
        content = getattr(message, 'content', [])
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        chars += len(block.get("text", ""))
                    elif block.get("type") == "thinking":
                        chars += len(block.get("thinking", ""))
                    elif block.get("type") == "toolCall":
                        chars += len(block.get("name", ""))
                        args = block.get("arguments", {})
                        if isinstance(args, str):
                            chars += len(args)
                        else:
                            import json
                            chars += len(json.dumps(args))
                elif hasattr(block, 'text'):
                    chars += len(block.text)
        return max(1, chars // 4)

    elif role in ("custom", "toolResult"):
        content = getattr(message, 'content', '')
        chars = estimate_text_and_image_content_chars(content) if isinstance(content, (str, list)) else 0
        if isinstance(content, str):
            chars = len(content)
        return max(1, chars // 4)

    elif role == "bashExecution":
        chars = len(getattr(message, 'command', '')) + len(getattr(message, 'output', ''))
        return max(1, chars // 4)

    elif role in ("branchSummary", "compactionSummary"):
        chars = len(getattr(message, 'summary', ''))
        return max(1, chars // 4)

    return 0


def get_assistant_usage(message: Any) -> Optional[Usage]:
    """Extract usage from an assistant message."""
    if getattr(message, 'role', '') == "assistant":
        usage = getattr(message, 'usage', None)
        if usage and calculate_context_tokens(usage) > 0:
            stop_reason = getattr(message, 'stop_reason', None)
            if stop_reason not in ("aborted", "error"):
                return usage
    return None


def get_last_assistant_usage(entries: list) -> Optional[Usage]:
    """Return usage from last valid assistant message."""
    for i in range(len(entries) - 1, -1, -1):
        entry = entries[i]
        if hasattr(entry, 'type') and entry.type == "message":
            usage = get_assistant_usage(entry.message)
            if usage:
                return usage
    return None


def estimate_context_tokens(messages: list) -> ContextUsageEstimate:
    """Estimate context tokens for messages."""
    usage_info = None
    for i in range(len(messages) - 1, -1, -1):
        usage = get_assistant_usage(messages[i])
        if usage:
            usage_info = (usage, i)
            break

    if not usage_info:
        estimated = sum(estimate_tokens(m) for m in messages)
        return ContextUsageEstimate(
            tokens=estimated,
            usage_tokens=0,
            trailing_tokens=estimated,
            last_usage_index=None,
        )

    usage, index = usage_info
    usage_tokens = calculate_context_tokens(usage)
    trailing_tokens = sum(estimate_tokens(messages[i]) for i in range(index + 1, len(messages)))

    return ContextUsageEstimate(
        tokens=usage_tokens + trailing_tokens,
        usage_tokens=usage_tokens,
        trailing_tokens=trailing_tokens,
        last_usage_index=index,
    )


def should_compact(
    context_tokens: int, context_window: int, settings: CompactionSettings,
) -> bool:
    """Check if compaction should be triggered."""
    if not settings.enabled:
        return False
    return context_tokens > context_window - settings.reserve_tokens


def find_valid_cut_points(
    entries: list, start_index: int, end_index: int,
) -> list[int]:
    """Find valid cut points for compaction."""
    cut_points: list[int] = []
    for i in range(start_index, end_index):
        entry = entries[i]
        entry_type = getattr(entry, 'type', '')

        if entry_type == "message":
            role = getattr(entry.message, 'role', '')
            if role in ("bashExecution", "custom", "branchSummary",
                        "compactionSummary", "user", "assistant"):
                cut_points.append(i)
        elif entry_type == "branch_summary":
            cut_points.append(i)

    return cut_points


def find_turn_start_index(entries: list, entry_index: int, start_index: int) -> int:
    """Find the user-visible message that starts the turn containing an entry."""
    for i in range(entry_index, start_index - 1, -1):
        entry = entries[i]
        if entry.type == "branch_summary":
            return i
        if entry.type == "message":
            role = entry.message.role
            if role in ("user", "bashExecution"):
                return i
    return -1


@dataclass
class CutPointResult:
    """Cut point selected for compaction."""
    first_kept_entry_index: int
    turn_start_index: int  # -1 if not split
    is_split_turn: bool


def find_cut_point(
    entries: list, start_index: int, end_index: int, keep_recent_tokens: int,
) -> CutPointResult:
    """Find compaction cut point that keeps requested recent token budget."""
    cut_points = find_valid_cut_points(entries, start_index, end_index)

    if not cut_points:
        return CutPointResult(
            first_kept_entry_index=start_index,
            turn_start_index=-1,
            is_split_turn=False,
        )

    accumulated_tokens = 0
    cut_index = cut_points[0]

    for i in range(end_index - 1, start_index - 1, -1):
        entry = entries[i]
        if entry.type != "message":
            continue
        msg_tokens = estimate_tokens(entry.message)
        accumulated_tokens += msg_tokens

        if accumulated_tokens >= keep_recent_tokens:
            for c in cut_points:
                if c >= i:
                    cut_index = c
                    break
            break

    while cut_index > start_index:
        prev_entry = entries[cut_index - 1]
        if prev_entry.type == "compaction":
            break
        if prev_entry.type == "message":
            break
        cut_index -= 1

    cut_entry = entries[cut_index]
    is_user_message = (
        cut_entry.type == "message" and cut_entry.message.role == "user"
    )
    turn_start_index = -1 if is_user_message else find_turn_start_index(
        entries, cut_index, start_index
    )

    return CutPointResult(
        first_kept_entry_index=cut_index,
        turn_start_index=turn_start_index,
        is_split_turn=not is_user_message and turn_start_index != -1,
    )


def serialize_conversation(messages: list) -> str:
    """Serialize conversation messages to text for LLM summarization."""
    parts = []
    for i, msg in enumerate(messages):
        role = getattr(msg, 'role', 'unknown')
        content = getattr(msg, 'content', '')

        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            text = ""
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        text += block.get("text", "")
                    elif block.get("type") == "toolCall":
                        text += f"\n\nTool call: {block.get('name', '')}({block.get('arguments', '')})\n"
                elif hasattr(block, 'text'):
                    text += block.text
        else:
            text = str(content)

        prefix = f"[{role.upper()}]" if role != "toolResult" else f"[TOOL RESULT: {getattr(msg, 'tool_name', '?')}]"
        if getattr(msg, 'is_error', False):
            prefix = "[TOOL ERROR]"
        parts.append(f"{prefix}\n{text}")

    return "\n\n".join(parts)


async def generate_summary(
    current_messages: list,
    models: Any,
    model: Model,
    reserve_tokens: int,
    signal: Optional[Any] = None,
    custom_instructions: Optional[str] = None,
    previous_summary: Optional[str] = None,
    thinking_level: Optional[str] = None,
) -> Result[str, CompactionError]:
    """Generate or update a conversation summary for compaction."""
    result = await generate_summary_with_usage(
        current_messages, models, model, reserve_tokens,
        signal, custom_instructions, previous_summary, thinking_level
    )
    if result.ok and result.value:
        return ok(result.value.text)
    return err(result.error) if result.error else ok("")


async def generate_summary_with_usage(
    current_messages: list,
    models: Any,
    model: Model,
    reserve_tokens: int,
    signal: Optional[Any] = None,
    custom_instructions: Optional[str] = None,
    previous_summary: Optional[str] = None,
    thinking_level: Optional[str] = None,
) -> Result[dict, CompactionError]:
    """Generate summary and return usage info."""
    max_tokens = min(
        int(0.8 * reserve_tokens),
        model.max_tokens if model.max_tokens and model.max_tokens > 0 else 2**31 - 1,
    )

    base_prompt = previous_summary and UPDATE_SUMMARIZATION_PROMPT or SUMMARIZATION_PROMPT
    if custom_instructions:
        base_prompt = f"{base_prompt}\n\nAdditional focus: {custom_instructions}"

    llm_messages = convertToLlm(current_messages)
    conversation_text = serialize_conversation(llm_messages)
    prompt_text = f"<conversation>\n{conversation_text}\n</conversation>\n\n"

    if previous_summary:
        prompt_text += f"<previous-summary>\n{previous_summary}\n</previous-summary>\n\n"

    prompt_text += base_prompt

    summarization_messages = [{
        "role": "user",
        "content": [{"type": "text", "text": prompt_text}],
        "timestamp": __import__("time").time(),
    }]

    opts = {"max_tokens": max_tokens, "signal": signal} if signal else {"max_tokens": max_tokens}
    if thinking_level and thinking_level != "off" and getattr(model, 'reasoning', False):
        opts["reasoning"] = thinking_level

    # Use hi_ai client for completion
    response = await models.complete(
        summarization_messages,
        model=model.id,
        provider=model.provider,
        **opts,
    )

    from hi_ai.models import StopReason
    if response.stop_reason == "aborted":
        from hi_agent.exceptions import CompactionError, CompactionErrorCode
        return err(CompactionError("aborted", response.error_message or "Summarization aborted"))
    if response.stop_reason == "error":
        from hi_agent.exceptions import CompactionError, CompactionErrorCode
        return err(CompactionError(
            "summarization_failed",
            f"Summarization failed: {response.error_message or 'Unknown error'}",
        ))

    text_content = ""
    for block in response.content:
        if isinstance(block, dict):
            if block.get("type") == "text":
                text_content += block.get("text", "")
        elif hasattr(block, 'text'):
            text_content += block.text

    return ok({"text": text_content, "usage": response.usage})


UPDATE_SUMMARIZATION_PROMPT = """The messages above are NEW conversation messages to incorporate into the existing summary provided in <previous-summary> tags.

Update the existing structured summary with new information. RULES:
- PRESERVE all existing information from the previous summary
- ADD new progress, decisions, and context from the new messages
- UPDATE the Progress section: move items from "In Progress" to "Done" when completed
- UPDATE "Next Steps" based on what was accomplished
- PRESERVE exact file paths, function names, and error messages
- If something is no longer relevant, you may remove it

Use this EXACT format:

## Goal
[Preserve existing goals, add new ones if the task expanded]

## Constraints & Preferences
- [Preserve existing, add new ones]

## Progress
### Done
- [x] [Include previously done items AND newly completed items]

### In Progress
- [ ] [Update based on progress]

### Blocked
- [Current blockers - remove if resolved]

## Key Decisions
- **[Decision]**: [Brief rationale]

## Next Steps
1. [Update based on current state]

## Critical Context
- [Preserve important context, add new if needed]

Keep each section concise. Preserve exact file paths, function names, and error messages."""


async def prepare_compaction(
    path_entries: list, settings: CompactionSettings,
) -> Result[Optional[CompactionPreparation], Exception]:
    """Prepare session entries for compaction."""
    if not path_entries:
        return ok(None)

    if path_entries[-1].type == "compaction":
        return ok(None)

    prev_compaction_index = -1
    for i in range(len(path_entries) - 1, -1, -1):
        if path_entries[i].type == "compaction":
            prev_compaction_index = i
            break

    previous_summary: Optional[str] = None
    compactable_entries = path_entries

    if prev_compaction_index >= 0:
        prev_compaction = path_entries[prev_compaction_index]
        previous_summary = prev_compaction.summary

        virtual_retained = []
        for idx, msg in enumerate(prev_compaction.retained_tail):
            virtual_retained.append({
                "type": "message",
                "id": f"{prev_compaction.id}:retained:{idx}",
                "message": msg,
            })
        compactable_entries = virtual_retained + list(path_entries[prev_compaction_index + 1:])

    boundary_end = len(compactable_entries)
    tokens_before = estimate_context_tokens(
        _build_messages_from_entries(path_entries)
    ).tokens

    cut_point = find_cut_point(compactable_entries, 0, boundary_end, settings.keep_recent_tokens)
    history_end = cut_point.turn_start_index if cut_point.is_split_turn else cut_point.first_kept_entry_index

    messages_to_summarize = []
    for i in range(history_end):
        msg = _get_message_from_entry_for_compaction(compactable_entries[i])
        if msg:
            messages_to_summarize.append(msg)

    turn_prefix_messages = []
    if cut_point.is_split_turn:
        for i in range(cut_point.turn_start_index, cut_point.first_kept_entry_index):
            msg = _get_message_from_entry_for_compaction(compactable_entries[i])
            if msg:
                turn_prefix_messages.append(msg)

    retained_tail = []
    for i in range(cut_point.first_kept_entry_index, boundary_end):
        msg = _get_message_from_entry_for_compaction(compactable_entries[i])
        if msg:
            retained_tail.append(msg)

    return ok(CompactionPreparation(
        messages_to_summarize=messages_to_summarize,
        turn_prefix_messages=turn_prefix_messages,
        retained_tail=retained_tail,
        is_split_turn=cut_point.is_split_turn,
        tokens_before=tokens_before,
        previous_summary=previous_summary,
        file_ops=_extract_file_operations(messages_to_summarize, path_entries, prev_compaction_index),
        settings=settings,
    ))


def _build_messages_from_entries(entries: list) -> list:
    """Extract messages from path entries."""
    messages = []
    for entry in entries:
        if entry.type == "message":
            messages.append(entry.message)
        elif entry.type == "compaction":
            from hi_agent.messages import create_compaction_summary_message
            messages.append(create_compaction_summary_message(
                entry.summary, entry.tokens_before, entry.timestamp
            ))
        elif entry.type == "branch_summary":
            from hi_agent.messages import create_branch_summary_message
            messages.append(create_branch_summary_message(
                entry.summary, entry.from_id, entry.timestamp
            ))
    return messages


def _get_message_from_entry_for_compaction(entry: Any) -> Any:
    """Get message from entry, excluding compaction summaries."""
    if entry.type == "compaction":
        return None
    return _get_message_from_entry(entry)


def _get_message_from_entry(entry: Any) -> Any:
    """Get message from entry."""
    if entry.type == "message":
        return entry.message
    if entry.type == "branch_summary":
        from hi_agent.messages import create_branch_summary_message
        return create_branch_summary_message(entry.summary, entry.from_id, entry.timestamp)
    if entry.type == "compaction":
        from hi_agent.messages import create_compaction_summary_message
        return create_compaction_summary_message(entry.summary, entry.tokens_before, entry.timestamp)
    return None


def _extract_file_operations(messages: list, entries: list, prev_compaction_index: int) -> Any:
    """Extract file operations from messages (read/modified files)."""
    file_ops = {"read": set(), "edited": set()}

    if prev_compaction_index >= 0:
        prev = entries[prev_compaction_index]
        if hasattr(prev, 'details') and prev.details:
            if isinstance(prev.details, dict):
                if "readFiles" in prev.details:
                    file_ops["read"].update(prev.details["readFiles"])
                if "modifiedFiles" in prev.details:
                    file_ops["edited"].update(prev.details["modifiedFiles"])

    _extract_file_ops_from_messages(messages, file_ops)
    return file_ops


def _extract_file_ops_from_messages(messages: list, file_ops: dict) -> None:
    """Extract file read/modified operations from messages."""
    import re
    read_pattern = re.compile(r'"read"\s*"path"\s*:\s*"([^"]+)"')
    write_pattern = re.compile(r'"write"\s*"path"\s*:\s*"([^"]+)"')
    edit_pattern = re.compile(r'"edit"\s*[.\s\S]*?"path"\s*:\s*"([^"]+)"')

    for msg in messages:
        content = getattr(msg, 'content', '')
        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            text = ""
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    text += block.get("text", "")
        else:
            text = str(content)

        for m in read_pattern.finditer(text):
            file_ops["read"].add(m.group(1))
        for m in write_pattern.finditer(text):
            file_ops["edited"].add(m.group(1))
        for m in edit_pattern.finditer(text):
            file_ops["edited"].add(m.group(1))


def compute_file_lists(file_ops: dict) -> tuple[list[str], list[str]]:
    """Compute sorted file lists from file operations."""
    read_files = sorted(file_ops.get("read", set()))
    modified_files = sorted(file_ops.get("edited", set()))
    return read_files, modified_files


def format_file_operations(read_files: list[str], modified_files: list[str]) -> str:
    """Format file operations for summary."""
    if not read_files and not modified_files:
        return ""
    parts = ["\n\n## Files Touched"]
    if read_files:
        parts.append("\n### Read")
        for f in read_files:
            parts.append(f"\n- `{f}`")
    if modified_files:
        parts.append("\n### Modified")
        for f in modified_files:
            parts.append(f"`{f}`")
    return "".join(parts)


async def _generate_turn_prefix_summary(
    messages: list,
    models: Any,
    model: ModelConfig,
    reserve_tokens: int,
    signal: Optional[Any] = None,
    thinking_level: Optional[str] = None,
) -> "Result[dict, CompactionError]":
    """Generate a summary for the prefix of a split turn."""
    from hi_agent.result import Result, ok, err
    from hi_agent.exceptions import CompactionError
    from hi_agent.messages import convert_to_llm

    max_tokens = min(
        int(0.5 * reserve_tokens),
        model.max_tokens if model.max_tokens and model.max_tokens > 0 else 2**31 - 1,
    )

    llm_messages = convert_to_llm(messages)
    conversation_text = serialize_conversation(llm_messages)
    prompt_text = (
        f"<conversation>\n{conversation_text}\n</conversation>\n\n"
        f"{TURN_PREFIX_SUMMARIZATION_PROMPT}"
    )

    summarization_messages = [{
        "role": "user",
        "content": [{"type": "text", "text": prompt_text}],
        "timestamp": __import__("time").time(),
    }]

    opts: dict = {"max_tokens": max_tokens, "signal": signal} if signal else {"max_tokens": max_tokens}
    if thinking_level and thinking_level != "off":
        opts["reasoning"] = thinking_level

    response = await models.complete(
        summarization_messages,
        model=model.id,
        provider=model.provider,
        **opts,
    )

    from hi_ai.models import StopReason
    if response.stop_reason == "aborted":
        return err(CompactionError("aborted", response.error_message or "Turn prefix summarization aborted"))
    if response.stop_reason == "error":
        return err(CompactionError(
            "summarization_failed",
            f"Turn prefix summarization failed: {response.error_message or 'Unknown error'}",
        ))

    text_content = ""
    for block in response.content:
        if isinstance(block, dict):
            if block.get("type") == "text":
                text_content += block.get("text", "")
        elif hasattr(block, 'text'):
            text_content += block.text

    usage_dict = response.usage.model_dump() if response.usage else {}

    return ok({"text": text_content, "usage": usage_dict})


async def compact(
    preparation: CompactionPreparation,
    models: Any,
    model: ModelConfig,
    *,
    custom_instructions: Optional[str] = None,
    signal: Optional[Any] = None,
    thinking_level: Optional[str] = None,
    retry: Optional[dict] = None,
    callbacks: Optional[Any] = None,
) -> "Result[CompactResult, CompactionError]":
    """Generate compaction summary data from prepared session history.

    Main entry point for compaction — given prepared messages, calls the LLM
    to generate a summary and returns structured result.
    """
    from hi_agent.result import Result, ok, err
    from hi_agent.exceptions import CompactionError

    result = await generate_summary_with_usage(
        preparation.messages_to_summarize,
        models,
        model,
        preparation.settings.reserve_tokens,
        signal,
        custom_instructions,
        preparation.previous_summary,
        thinking_level,
    )

    if not result.ok:
        return err(result.error)

    text = result.value["text"]
    usage = result.value.get("usage")

    # Handle split-turn prefix summarization
    if preparation.is_split_turn and preparation.turn_prefix_messages:
        prefix_result = await _generate_turn_prefix_summary(
            preparation.turn_prefix_messages,
            models,
            model,
            preparation.settings.reserve_tokens,
            signal,
            thinking_level,
        )
        if not prefix_result.ok:
            return err(prefix_result.error)

        combined_text = text + "\n\n---\n\n**Turn Context (split turn):**\n\n" + prefix_result.value["text"]
        if usage:
            from hi_ai.models import Usage
            combined_usage = Usage(
                input=usage.input + prefix_result.value.get("usage", {}).get("input", 0),
                output=usage.output + prefix_result.value.get("usage", {}).get("output", 0),
                cache_read=usage.cache_read + prefix_result.value.get("usage", {}).get("cache_read", 0),
                cache_write=usage.cache_write + prefix_result.value.get("usage", {}).get("cache_write", 0),
                total_tokens=usage.total_tokens + prefix_result.value.get("usage", {}).get("total_tokens", 0),
                cost=usage.cost,
            )
            read_files, modified_files = compute_file_lists(preparation.file_ops)
            summary = combined_text + format_file_operations(read_files, modified_files)
            return ok(CompactResult(
                summary=summary,
                tokens_before=preparation.tokens_before,
                usage=combined_usage,
                retained_tail=preparation.retained_tail,
                details={"readFiles": read_files, "modifiedFiles": modified_files},
            ))

    read_files, modified_files = compute_file_lists(preparation.file_ops)
    summary = text + format_file_operations(read_files, modified_files)

    return ok(CompactResult(
        summary=summary,
        tokens_before=preparation.tokens_before,
        usage=usage,
        retained_tail=preparation.retained_tail,
        details={"readFiles": read_files, "modifiedFiles": modified_files},
    ))


TURN_PREFIX_SUMMARIZATION_PROMPT = """This is the PREFIX of a turn that was too large to keep. The SUFFIX (recent work) is retained.

Summarize the prefix to provide context for the retained suffix:

## Original Request
[What did the user ask for in this turn?]

## Early Progress
- [Key decisions and work done in the prefix]

## Context for Suffix
- [Information needed to understand the retained recent work]

Be concise. Focus on what's needed to understand the kept suffix."""
