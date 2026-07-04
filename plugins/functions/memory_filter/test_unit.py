# -*- coding: utf-8 -*-
"""Tests unitaires pour memory_filter."""
import pytest
import json
from memory_filter import Filter


def _msg(role, content):
    return {"role": role, "content": content}


class TestInteractionCounting:
    def test_count_zero_messages(self):
        f = Filter()
        assert f._count_user_turns([]) == 0

    def test_count_one_user_message(self):
        f = Filter()
        msgs = [_msg("user", "hello")]
        assert f._count_user_turns(msgs) == 1

    def test_count_ignores_assistant_messages(self):
        f = Filter()
        msgs = [_msg("user", "hi"), _msg("assistant", "hello"), _msg("user", "how are you")]
        assert f._count_user_turns(msgs) == 2

    def test_count_ignores_system_messages(self):
        f = Filter()
        msgs = [_msg("system", "you are..."), _msg("user", "hi")]
        assert f._count_user_turns(msgs) == 1


class TestShouldExtract:
    def test_below_threshold_no_extract(self):
        f = Filter()
        assert f._should_extract(count=2, threshold=3, interval=5) is False

    def test_at_threshold_extract(self):
        f = Filter()
        assert f._should_extract(count=3, threshold=3, interval=5) is True

    def test_above_threshold_not_on_interval_no_extract(self):
        f = Filter()
        assert f._should_extract(count=4, threshold=3, interval=5) is False

    def test_above_threshold_on_interval_extract(self):
        f = Filter()
        assert f._should_extract(count=8, threshold=3, interval=5) is True

    def test_count_zero_no_extract(self):
        f = Filter()
        assert f._should_extract(count=0, threshold=3, interval=5) is False


class TestPromptBuilding:
    def test_identify_prompt_includes_recent_messages(self):
        f = Filter()
        msgs = [_msg("user", "I love chess"), _msg("assistant", "Great!"), _msg("user", "I live in Tunis")]
        built = f._build_identify_messages(msgs, messages_to_consider=4)
        # built is a list of {"role": ..., "content": ...} for the LLM call
        content = json.dumps([m["content"] for m in built])
        assert "chess" in content or "I love chess" in content
        assert "Tunis" in content or "I live in Tunis" in content

    def test_identify_prompt_truncates_to_messages_to_consider(self):
        f = Filter()
        msgs = [_msg("user", f"msg{i}") for i in range(10)]
        built = f._build_identify_messages(msgs, messages_to_consider=3)
        # System prompt + the last 3 messages
        user_contents = [m["content"] for m in built if m["role"] == "user"]
        assert len(user_contents) <= 3

    def test_consolidate_prompt_includes_existing_and_candidates(self):
        f = Filter()
        existing = ["User likes chess", "User lives in Tunis"]
        candidates = ["User enjoys playing chess", "User speaks Arabic"]
        built = f._build_consolidate_messages(existing, candidates)
        content = json.dumps([m["content"] for m in built])
        assert "User likes chess" in content
        assert "User enjoys playing chess" in content
        assert "User speaks Arabic" in content
