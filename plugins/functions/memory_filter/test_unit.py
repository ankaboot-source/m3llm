# -*- coding: utf-8 -*-
"""Tests unitaires pour memory_filter."""
import pytest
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
