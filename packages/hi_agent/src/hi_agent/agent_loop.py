"""Agent loop — the core brain that drives LLM conversation with tool use."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Any

from hi_ai.models import (
    AssistantMessage,
    Message,
    ModelConfig,
    ToolCall,
    ToolResultMessage,
)
from hi_ai.streaming import StreamAssembler

from hi_agent.types import (
    AgentContext,
    AgentLoopConfig,
    AgentMessage,
    BeforeToolCallContext,
    PrepareNextTurnContext,
    ShouldStopAfterTurnContext,
    StreamFn,
)


def default_convert_to_llm(messages: list[AgentMessage]) -> list[Message]:
    """Filter messages to only those visible to the LLM."""
    return [
        m for m in messages
        if m.role in ("user", "assistant", "tool", "toolResult")
    ]


async def _acoerce_convert_to_llm(
    converter: Any,
    messages: list[AgentMessage],
) -> list[Message]:
    """Call convert_to_llm whether it is sync or async."""
    result = converter(messages)
    if hasattr(result, "__await__"):
        result = await result
    return result


async def agent_loop(
    prompts: list[AgentMessage],
    context: AgentContext,
    config: AgentLoopConfig,
    signal: Any | None,
    stream_fn: StreamFn,
) -> tuple[AsyncGenerator[dict, None], Any]:
    """Start an agent loop with new prompt messages.

    Returns an async generator yielding AgentEvents.
    The final agent_end event carries the accumulated messages.
    """
    gen = _run_agent_loop(prompts, context, config, signal, stream_fn)
    return gen, _drain_to_list(gen)


async def _drain_to_list(gen):
    """Consume generator, return final messages."""
    messages = []
    async for event in gen:
        if event.get("type") == "agent_end":
            messages = event.get("messages", [])
    return messages


async def agent_loop_continue(
    context: AgentContext,
    config: AgentLoopConfig,
    signal: Any | None,
    stream_fn: StreamFn,
) -> tuple[AsyncGenerator[dict, None], Any]:
    """Continue an agent loop from current context without adding new message."""
    if not context.messages:
        raise ValueError("Cannot continue: no messages in context")
    if context.messages[-1].role == "assistant":
        raise ValueError("Cannot continue from message role: assistant")

    gen = _run_agent_loop_continue(context, config, signal, stream_fn)
    return gen, _drain_to_list(gen)


async def _run_agent_loop(
    prompts: list[AgentMessage],
    context: AgentContext,
    config: AgentLoopConfig,
    signal: Any | None,
    stream_fn: StreamFn,
) -> AsyncGenerator[dict, None]:
    new_messages: list[AgentMessage] = list(prompts)
    current_context = AgentContext(
        system_prompt=context.system_prompt,
        messages=list(context.messages) + list(prompts),
        tools=context.tools,
        env=context.env,
    )

    yield {"type": "agent_start"}
    yield {"type": "turn_start"}
    for prompt in prompts:
        yield {"type": "message_start", "message": prompt}
        yield {"type": "message_end", "message": prompt}

    async for event in _run_loop(
        current_context, new_messages, config, signal, stream_fn
    ):
        yield event


async def _run_agent_loop_continue(
    context: AgentContext,
    config: AgentLoopConfig,
    signal: Any | None,
    stream_fn: StreamFn,
) -> AsyncGenerator[dict, None]:
    new_messages: list[AgentMessage] = []
    current_context = context

    yield {"type": "agent_start"}
    yield {"type": "turn_start"}

    async for event in _run_loop(current_context, new_messages, config, signal, stream_fn):
        yield event


async def _run_loop(
    initial_context: AgentContext,
    new_messages: list[AgentMessage],
    initial_config: AgentLoopConfig,
    signal: Any | None,
    stream_fn: StreamFn,
) -> AsyncGenerator[dict, None]:
    current_context = initial_context
    config = initial_config
    first_turn = True
    turn_count = 0
    max_turns = getattr(initial_config, 'max_turns', None) or 10

    pending_messages: list[AgentMessage] = []
    if config.get_steering_messages:
        pending_messages = await config.get_steering_messages()

    while True:
        has_more_tool_calls = True

        while has_more_tool_calls or pending_messages:
            turn_count += 1
            if max_turns and turn_count > max_turns:
                yield {
                    "type": "agent_end",
                    "messages": new_messages,
                    "reason": "max_turns_exceeded",
                }
                return

            if not first_turn:
                yield {"type": "turn_start"}
            else:
                first_turn = False

            # Inject pending messages (steering)
            if pending_messages:
                for message in pending_messages:
                    yield {"type": "message_start", "message": message}
                    yield {"type": "message_end", "message": message}
                    current_context.messages.append(message)
                    new_messages.append(message)
                pending_messages = []

            # Stream assistant response
            message = await _stream_assistant_response(
                current_context, config, signal, stream_fn
            )
            # Yield the streaming events
            yield {"type": "message_start", "message": message}

            new_messages.append(message)
            current_context.messages.append(message)
            yield {"type": "message_end", "message": message}

            if message.stop_reason in ("error", "aborted"):
                yield {
                    "type": "turn_end",
                    "message": message,
                    "toolResults": [],
                }
                yield {"type": "agent_end", "messages": new_messages}
                return

            # Check for tool calls
            tool_calls: list[ToolCall] = [
                c for c in message.content if isinstance(c, dict)
                and c.get("type") == "toolCall"
            ]
            if not tool_calls and hasattr(message, 'tool_calls'):
                tool_calls = list(message.tool_calls)

            tool_results: list[ToolResultMessage] = []
            has_more_tool_calls = False

            if tool_calls:
                if message.stop_reason == "length":
                    executed = await _fail_truncated_tool_calls(tool_calls)
                    tool_results.extend(executed)
                else:
                    executed = await _execute_tool_calls(
                        current_context, message, config, signal
                    )
                    tool_results.extend(e.result for e in executed.results)
                    has_more_tool_calls = not executed.terminate
                    # Yield tool execution events
                    for te in executed.events:
                        yield te

                for result in tool_results:
                    current_context.messages.append(result)
                    new_messages.append(result)

            yield {
                "type": "turn_end",
                "message": message,
                "toolResults": tool_results,
            }

            # prepareNextTurn hook
            if config.prepare_next_turn:
                next_update = await config.prepare_next_turn(
                    PrepareNextTurnContext(
                        message=message,
                        tool_results=tool_results,
                        context=current_context,
                        new_messages=new_messages,
                    )
                )
                if next_update:
                    if next_update.context:
                        current_context = next_update.context
                    if next_update.model:
                        config = _replace_config_model(config, next_update.model, next_update.thinking_level)

            # shouldStopAfterTurn
            if config.should_stop_after_turn:
                should_stop = await config.should_stop_after_turn(
                    ShouldStopAfterTurnContext(
                        message=message,
                        tool_results=tool_results,
                        context=current_context,
                        new_messages=new_messages,
                    )
                )
                if should_stop:
                    yield {"type": "agent_end", "messages": new_messages}
                    return

            # Steering messages for next turn
            if config.get_steering_messages:
                pending_messages = await config.get_steering_messages()

        # Outer loop: check follow-up messages
        if config.get_follow_up_messages:
            follow_ups = await config.get_follow_up_messages()
            if follow_ups:
                pending_messages = follow_ups
                continue

        break

    yield {"type": "agent_end", "messages": new_messages}


def _replace_config_model(
    config: AgentLoopConfig, model: ModelConfig, thinking_level: str | None
) -> AgentLoopConfig:
    """Create a new config with updated model/thinking."""
    new_config = AgentLoopConfig(
        model=model,
        convert_to_llm=config.convert_to_llm,
        transform_context=config.transform_context,
        get_api_key=config.get_api_key,
        should_stop_after_turn=config.should_stop_after_turn,
        prepare_next_turn=config.prepare_next_turn,
        get_steering_messages=config.get_steering_messages,
        get_follow_up_messages=config.get_follow_up_messages,
        tool_execution=config.tool_execution,
        before_tool_call=config.before_tool_call,
        after_tool_call=config.after_tool_call,
        transport=config.transport,
        timeout_ms=config.timeout_ms,
        max_retries=config.max_retries,
        max_retry_delay_ms=config.max_retry_delay_ms,
        headers=config.headers,
        metadata=config.metadata,
        cache_retention=config.cache_retention,
        api_key=config.api_key,
        signal=config.signal,
        reasoning=thinking_level if thinking_level is not None else config.reasoning,
        max_turns=config.max_turns,
    )
    return new_config


async def _stream_assistant_response(
    context: AgentContext,
    config: AgentLoopConfig,
    signal: Any | None,
    stream_fn: StreamFn,
) -> AssistantMessage:
    """Stream an assistant response from the LLM."""
    messages = context.messages
    if config.transform_context:
        messages = await config.transform_context(messages, signal)

    llm_messages = await _acoerce_convert_to_llm(config.convert_to_llm, messages)

    llm_context = AgentContext(
        system_prompt=context.system_prompt,
        messages=llm_messages,
        tools=context.tools,
    )

    # Resolve API key (dynamic per-turn for expiring tokens)
    resolved_api_key: str | None = None
    if config.get_api_key:
        resolved_api_key = await config.get_api_key(config.model.provider)
    if not resolved_api_key:
        resolved_api_key = config.api_key

    options: dict[str, Any] = {
        "transport": config.transport,
        "timeoutMs": config.timeout_ms,
        "maxRetries": config.max_retries,
        "maxRetryDelayMs": config.max_retry_delay_ms,
        "headers": config.headers,
        "metadata": config.metadata,
        "cacheRetention": config.cache_retention,
        "apiKey": resolved_api_key,
        "reasoning": config.reasoning,
        "signal": signal,
    }

    response = stream_fn(config.model, llm_context, options)

    assembler = StreamAssembler()
    async for event in response:
        # The caller will yield these events
        assembler.handle_event(event)

    message = assembler.assemble()
    return message


@dataclass
class ToolBatchResult:
    """Result of executing a batch of tool calls."""
    results: list[Any]  # list of ToolExecutionResult
    terminate: bool
    events: list[dict]  # AgentEvents to emit


@dataclass
class ToolExecutionResult:
    """Result of executing a single tool call."""
    tool_call_id: str
    result: ToolResultMessage


async def _fail_truncated_tool_calls(
    tool_calls: list[ToolCall],
) -> list[ToolResultMessage]:
    """Fail all tool calls when message was truncated (stop_reason == length)."""
    results = []
    for tc in tool_calls:
        results.append(ToolResultMessage(
            role="tool",
            tool_call_id=tc.id,
            tool_name=tc.name or "",
            content="Tool call failed: truncated arguments (stop_reason=length)",
            is_error=True,
        ))
    return results


async def _execute_tool_calls(
    context: AgentContext,
    message: AssistantMessage,
    config: AgentLoopConfig,
    signal: Any | None,
) -> ToolBatchResult:
    """Execute tool calls from an assistant message."""
    tool_calls: list[ToolCall] = list(message.tool_calls) if message.tool_calls else []

    # Validate and resolve tools
    tools_by_name: dict[str, Any] = {}
    if context.tools:
        for t in context.tools:
            if hasattr(t, 'name') and t.name:
                tools_by_name[t.name] = t

    # Separate valid tool calls
    valid_calls: list[tuple[int, ToolCall, Any]] = []
    results: list[ToolExecutionResult] = []
    events: list[dict] = []

    for i, tc in enumerate(tool_calls):
        tool_name = getattr(tc, 'name', '') or (tc.get('name', '') if isinstance(tc, dict) else '')
        tool = tools_by_name.get(tool_name)
        if not tool:
            events.append({
                "type": "tool_execution_end",
                "toolCallId": tc.id,
                "toolName": tool_name,
                "result": {
                    "content": [{"type": "text", "text": f"Tool '{tool_name}' not found"}],
                    "details": None,
                },
                "isError": True,
            })
            results.append(ToolExecutionResult(
                tool_call_id=tc.id,
                result=ToolResultMessage(
                    role="tool",
                    tool_call_id=tc.id,
                    tool_name=tool_name,
                    content=f"Tool '{tool_name}' not found",
                    is_error=True,
                ),
            ))
            continue

        valid_calls.append((i, tc, tool))

    # beforeToolCall hooks
    prepared_calls: list[tuple[int, ToolCall, Any, dict]] = []
    for idx, tc, tool in valid_calls:
        args = getattr(tc, 'arguments', tc.get('arguments', {}) if isinstance(tc, dict) else {})

        if config.before_tool_call:
            before_result = await config.before_tool_call(
                BeforeToolCallContext(
                    assistant_message=message,
                    tool_call=tc,
                    args=args,
                    context=context,
                ),
                signal,
            )
            if before_result and before_result.block:
                reason = before_result.reason or "Tool call blocked"
                events.append({
                    "type": "tool_execution_end",
                    "toolCallId": tc.id,
                    "toolName": tool.name,
                    "result": {
                        "content": [{"type": "text", "text": reason}],
                        "details": None,
                    },
                    "isError": True,
                })
                results.append(ToolExecutionResult(
                    tool_call_id=tc.id,
                    result=ToolResultMessage(
                        role="tool",
                        tool_call_id=tc.id,
                        tool_name=tool.name,
                        content=reason,
                        is_error=True,
                    ),
                ))
                if before_result.terminate:
                    return ToolBatchResult(results=results, terminate=True, events=events)
                continue

        prepared_calls.append((idx, tc, tool, args))

    # Execute tools
    if config.tool_execution == "sequential":
        for idx, tc, tool, args in prepared_calls:
            tool_result = await _execute_single_tool(
                tool, tc.id, args, signal, context, config, events
            )
            results.append(tool_result)
    else:
        # Parallel execution (after prep)
        import asyncio
        tasks = [
            _execute_single_tool(tool, tc.id, args, signal, context, config, events)
            for _, tc, tool, args in prepared_calls
        ]
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        for i, result in enumerate(batch_results):
            if isinstance(result, Exception):
                # Handle exception
                _, tc, tool, _ = prepared_calls[i]
                results.append(ToolExecutionResult(
                    tool_call_id=tc.id,
                    result=ToolResultMessage(
                        role="tool",
                        tool_call_id=tc.id,
                        tool_name=tool.name,
                        content=str(result),
                        is_error=True,
                    ),
                ))
            else:
                results.append(result)

    return ToolBatchResult(results=results, terminate=False, events=events)


async def _execute_single_tool(
    tool: Any,
    tool_call_id: str,
    args: dict,
    signal: Any | None,
    context: AgentContext,
    config: AgentLoopConfig,
    events: list[dict],
) -> ToolExecutionResult:
    """Execute a single tool call."""
    events.append({
        "type": "tool_execution_start",
        "toolCallId": tool_call_id,
        "toolName": tool.name,
        "args": args,
    })

    try:
        # Validate arguments via jsonschema if available
        tool_context = context
        env = getattr(context, "env", None)
        if env is not None:
            from hi_agent.tools.tool_context import ExecutionToolContext
            tool_context = ExecutionToolContext(env)
        result = await tool.execute(tool_call_id, args, signal, None, tool_context)

        # afterToolCall hook
        if config.after_tool_call:
            after_result = await config.after_tool_call(
                type("AfterTCtx", (), {
                    "assistant_message": None,
                    "tool_call": None,
                    "args": args,
                    "result": result,
                    "is_error": False,
                    "context": context,
                })(),
                signal,
            )
            if after_result:
                if after_result.get("content") and isinstance(result, dict):
                    result["content"] = after_result["content"]
                if "isError" in after_result and after_result["isError"] is not None:
                    is_error = after_result["isError"]
                else:
                    is_error = False
            else:
                is_error = False
        else:
            is_error = False

        events.append({
            "type": "tool_execution_end",
            "toolCallId": tool_call_id,
            "toolName": tool.name,
            "result": result,
            "isError": is_error,
        })

        content = result.get("content") if isinstance(result, dict) else getattr(result, "content", [])
        return ToolExecutionResult(
            tool_call_id=tool_call_id,
            result=ToolResultMessage(
                role="tool",
                tool_call_id=tool_call_id,
                tool_name=tool.name,
                content=content,
                is_error=is_error,
            ),
        )
    except Exception as e:
        events.append({
            "type": "tool_execution_end",
            "toolCallId": tool_call_id,
            "toolName": tool.name,
            "result": {
                "content": [{"type": "text", "text": str(e)}],
                "details": None,
            },
            "isError": True,
        })
        return ToolExecutionResult(
            tool_call_id=tool_call_id,
            result=ToolResultMessage(
                role="tool",
                tool_call_id=tool_call_id,
                tool_name=tool.name,
                content=str(e),
                is_error=True,
            ),
        )
