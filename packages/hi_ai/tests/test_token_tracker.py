from __future__ import annotations

from hi_ai.models import Usage, user_message
from hi_ai.token_tracker import (
    TokenTracker,
    count_messages_tokens,
    count_text_tokens,
)


class TestCountTextTokens:
    def test_empty_text(self) -> None:
        assert count_text_tokens("", "gpt-4o") == 0

    def test_openai_tiktoken(self) -> None:
        n = count_text_tokens("Hello, world!", "gpt-4o")
        assert n > 0
        assert n < 20

    def test_approximation_for_non_openai(self) -> None:
        n = count_text_tokens("Hello, world!", "claude-3-sonnet")
        assert n > 0
        assert n == max(1, len("Hello, world!") // 4)

    def test_consistent_tiktoken(self) -> None:
        a = count_text_tokens("hello world", "gpt-4o")
        b = count_text_tokens("hello world", "gpt-4o")
        assert a == b


class TestCountMessagesTokens:
    def test_empty_list(self) -> None:
        assert count_messages_tokens([], "gpt-4o") == 0

    def test_user_message(self) -> None:
        msgs = [user_message("Hello world")]
        n = count_messages_tokens(msgs, "gpt-4o")
        assert n > 0

    def test_proportional_to_length(self) -> None:
        short = [user_message("hi")]
        long = [user_message("hello " * 100)]
        n_short = count_messages_tokens(short, "gpt-4o")
        n_long = count_messages_tokens(long, "gpt-4o")
        assert n_long > n_short


class TestTokenTracker:
    def test_initial_state(self) -> None:
        t = TokenTracker()
        assert t.total_tokens == 0
        assert t.input_tokens == 0
        assert t.output_tokens == 0

    def test_add_input(self) -> None:
        t = TokenTracker(model="gpt-4o")
        n = t.add_input("Hello world")
        assert n > 0
        assert t.input_tokens == n

    def test_add_output(self) -> None:
        t = TokenTracker(model="gpt-4o")
        n = t.add_output("Response text")
        assert n > 0
        assert t.output_tokens == n

    def test_add_usage(self) -> None:
        t = TokenTracker()
        t.add_usage(Usage(input_tokens=100, output_tokens=50, reasoning_tokens=10))
        t.add_usage(Usage(input_tokens=20, output_tokens=5))
        assert t.input_tokens == 120
        assert t.output_tokens == 55
        assert t.reasoning_tokens == 10
        assert t.total_tokens == 185

    def test_to_usage(self) -> None:
        t = TokenTracker()
        t.add_usage(Usage(input_tokens=10, output_tokens=5))
        u = t.to_usage()
        assert u.input_tokens == 10
        assert u.output_tokens == 5

    def test_reset(self) -> None:
        t = TokenTracker()
        t.add_input("hello")
        t.reset()
        assert t.total_tokens == 0

    def test_count_messages(self) -> None:
        t = TokenTracker(model="gpt-4o")
        n = t.count_tokens([user_message("Hello")])
        assert n > 0

    def test_uses_custom_model(self) -> None:
        t = TokenTracker(model="claude-3-opus")
        n = t.count_text("hello world")
        assert n == max(1, len("hello world") // 4)
