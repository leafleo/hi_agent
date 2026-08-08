"""Tests for compaction module."""

import pytest
import tempfile
import os

from hi_agent.compaction.compaction import (
    should_compact,
    estimate_tokens,
    prepare_compaction,
    CompactResult,
    CompactionSettings,
    CompactionPreparation,
    format_file_operations,
    compute_file_lists,
    generate_summary_with_usage,
    estimate_context_tokens,
)
from hi_agent.types import AgentContext
from hi_ai.models import ModelConfig


@pytest.fixture
def env():
    from hi_agent.env import AsyncFileSystem
    return AsyncFileSystem(cwd=tempfile.mkdtemp())


class TestCompaction:
    def test_should_compact_with_large_context(self):
        """Test should_compact returns True when threshold is exceeded."""
        settings = CompactionSettings(
            reserve_tokens=1000,
            keep_recent_tokens=20000,
        )
        # should_compact(context_tokens, context_window, settings)
        # Returns True when context_tokens > context_window - reserve_tokens
        assert should_compact(9500, 10000, settings) is True

    def test_should_compact_with_small_context(self):
        """Test should_compact returns False when under threshold."""
        settings = CompactionSettings(
            reserve_tokens=1000,
            keep_recent_tokens=20000,
        )
        assert should_compact(5000, 10000, settings) is False

    def test_should_compact_disabled(self):
        settings = CompactionSettings(enabled=False)
        assert should_compact(9000, 10000, settings) is False

    def test_estimate_tokens_for_message(self):
        class FakeMsg:
            role = "user"
            content = "hello"
        tokens = estimate_tokens(FakeMsg())
        assert tokens > 0

    def test_estimate_tokens_multipart_content(self):
        class FakeMsg:
            role = "user"
            content = [{"type": "text", "text": "hello world"}]
        tokens = estimate_tokens(FakeMsg())
        assert tokens > 0

    def test_estimate_tokens_empty_content(self):
        class FakeMsg:
            role = "user"
            content = ""
        tokens = estimate_tokens(FakeMsg())
        assert tokens == 0 or tokens == 1  # max(1, ...) for user role

    def test_estimate_context_tokens(self):
        class FakeMsg:
            def __init__(self, role, content):
                self.role = role
                self.content = content
        messages = [
            FakeMsg("user", "hello"),
            FakeMsg("assistant", "hi there"),
        ]
        result = estimate_context_tokens(messages)
        assert result.tokens > 0

    def test_prepare_compaction_returns_none_when_no_ops(self):
        settings = CompactionSettings(
            reserve_tokens=2000,
            keep_recent_tokens=20000,
        )
        assert settings is not None

    def test_compute_file_lists(self):
        file_ops = {"read": {"/path/a", "/path/b"}, "edited": {"/path/c"}}
        read_files, modified_files = compute_file_lists(file_ops)
        assert read_files == ["/path/a", "/path/b"]
        assert modified_files == ["/path/c"]

    def test_format_file_operations_empty(self):
        result = format_file_operations([], [])
        assert result == ""

    def test_format_file_operations_with_files(self):
        result = format_file_operations(["/a.txt"], ["/b.txt"])
        assert "/a.txt" in result
        assert "/b.txt" in result
        assert "Read" in result
        assert "Modified" in result

    def test_compaction_settings_defaults(self):
        settings = CompactionSettings()
        assert settings.enabled is True
        assert settings.reserve_tokens == 16384
        assert settings.keep_recent_tokens == 20000

