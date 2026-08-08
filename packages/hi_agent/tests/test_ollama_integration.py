"""针对本地 Ollama 模型的集成测试。

这些测试依赖本机已启动的 Ollama 服务及其已配置的模型（默认
``qwen2.5:3b``）。当 Ollama 不可达或模型别名缺失时，测试会被自动跳过。
所有请求都通过绑定到本地 Ollama 服务的 OpenAI 兼容适配器发起。
"""

import asyncio

import pytest


@pytest.fixture(autouse=True)
def _require_ollama(ollama_skip_missing):
    """前置检查：Ollama 不可用时自动跳过整个测试模块。

    依赖 conftest 中的 ``ollama_skip_missing`` fixture：返回 True 表示
    Ollama 当前不可用，此时直接 pytest.skip。autouse=True 确保模块内
    每个测试在执行前都会先经过这个检查。
    """
    if ollama_skip_missing:
        pytest.skip("Ollama unreachable or model missing")


def _run_agent_loop(prompt, context, ollama_model_config, ollama_stream_fn, max_turns=6):
    """运行一轮完整对话，返回收集到的事件列表。

    - prompt: 用户输入的消息文本
    - context: AgentContext（包含系统提示、工具与 env）
    - ollama_model_config: 绑定的模型配置
    - ollama_stream_fn: conftest 提供的、连接到本地 Ollama 的流式函数
    - max_turns: 最大回合数，防止小模型无限循环调用工具

    agent_loop 是异步生成器，这里用 asyncio.run 包装以同步执行并收集全部事件。
    """
    from hi_agent.agent_loop import AgentLoopConfig, agent_loop, default_convert_to_llm
    from hi_ai.models import UserMessage

    cfg = AgentLoopConfig(
        model=ollama_model_config,
        convert_to_llm=default_convert_to_llm,
        api_key="ollama",
        tool_execution="sequential",
        max_turns=max_turns,
    )
    msg = UserMessage(role="user", content=prompt)

    async def _run():
        gen, drain_fut = await agent_loop([msg], context, cfg, None, ollama_stream_fn)
        events = [ev async for ev in gen]
        await drain_fut
        return events

    return asyncio.run(_run())


def _final_messages(events):
    """从事件流中取出 agent_end 事件所携带的最终消息列表。"""
    for ev in events:
        if ev.get("type") == "agent_end":
            return ev.get("messages", [])
    return []


def _assistant_text(messages):
    """拼接所有 assistant 消息中的纯文本内容，用于验证模型的回复。"""
    parts = []
    for m in messages:
        if getattr(m, "role", None) != "assistant":
            continue
        for c in (m.content if isinstance(m.content, list) else [m.content]):
            if isinstance(c, dict) and c.get("type") == "text":
                parts.append(c.get("text", ""))
            elif hasattr(c, "text"):
                parts.append(c.text)
    return "".join(parts)


class TestOllamaBasic:
    """常规问答：不涉及工具，直接验证模型能否正常回答与结束。"""

    @pytest.fixture
    def context(self, agent_env):
        from hi_agent.types import AgentContext

        return AgentContext(
            system_prompt="你是一个乐于助人的助手，请用简洁的方式作答。",
            env=agent_env,
            messages=[],
            tools=[],
        )

    def test_qa_answer(self, context, ollama_model_config, ollama_stream_fn):
        """简单算术问答：模型只回复数字，验证答案中应包含 “4”。"""
        events = _run_agent_loop(
            "2+2 等于多少？只回复数字即可。",
            context,
            ollama_model_config,
            ollama_stream_fn,
        )
        text = _assistant_text(_final_messages(events))
        assert "4" in text

    def test_agent_start_and_end_events(self, context, ollama_model_config, ollama_stream_fn):
        """验证生命周期事件：一轮对话必须依次发出 agent_start 与 agent_end。"""
        events = _run_agent_loop(
            "说声你好。",
            context,
            ollama_model_config,
            ollama_stream_fn,
        )
        types = [ev.get("type") for ev in events]
        assert "agent_start" in types
        assert "agent_end" in types


class TestOllamaStreaming:
    """流式响应：绕过 agent 循环，直连底层流去验证增量事件的产生。"""

    def test_raw_stream_emits_deltas(self, ollama_model, ollama_openai_url):
        """验证 OpenAI 兼容流式事件：必须出现 text_delta 与 done。"""
        from hi_ai.api.openai_completions import OpenAICompletionsApi
        from hi_ai.models import RequestOptions

        async def _collect():
            api = OpenAICompletionsApi()
            types = []
            async for e in api.stream(
                [{"role": "user", "content": "从 1 数到 3，用空格分隔。"}],
                model=ollama_model,
                base_url=ollama_openai_url,
                api_key="ollama",
                options=RequestOptions(max_tokens=128, temperature=0.0),
            ):
                types.append(e.type)
            return types

        types = asyncio.run(_collect())
        assert "text_delta" in types
        assert "done" in types


class TestOllamaTools:
    """工具调用：验证内建 bash 工具的执行结果能正确回灌给模型。"""

    @pytest.fixture
    def tool_context(self, agent_env):
        from hi_agent.tools import create_bash_tool
        from hi_agent.types import AgentContext

        return AgentContext(
            system_prompt=(
                "你是一名编程助手。当需要获取 shell 输出时，请通过 bash 工具执行：\n"
                "参数需要包含非空的 command；只执行一次命令，并基于输出作答。"
            ),
            env=agent_env,
            messages=[],
            tools=[create_bash_tool()],
        )

    def test_bash_tool_result_flows_back(self, tool_context, ollama_model_config, ollama_stream_fn):
        """bash 工具端到端链路：
        1. 事件流中至少出现一次 tool_execution_end；
        2. 最终 assistant 回复必须引用 bash 的真实输出。
        """
        events = _run_agent_loop(
            "用 bash 工具执行命令 `echo hello-from-ollama`，只执行一次，然后汇报输出。",
            tool_context,
            ollama_model_config,
            ollama_stream_fn,
            max_turns=6,
        )
        tool_ends = [ev for ev in events if ev.get("type") == "tool_execution_end"]
        assert tool_ends, "expected at least one tool_execution_end event"

        text = _assistant_text(_final_messages(events))
        assert "hello-from-ollama" in text