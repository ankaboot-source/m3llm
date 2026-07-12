# -*- coding: utf-8 -*-
"""Tests d'intégration pour memory_filter — outlet flow with mocked APIs."""
import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from memory_filter import Filter


async def _await_pending():
    """Let fire-and-forget background tasks complete."""
    # Yield once so create_task schedules, then loop until no pending tasks
    await asyncio.sleep(0)
    pending = asyncio.all_tasks() - {asyncio.current_task()}
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)


def _msg(role, content):
    return {"role": role, "content": content}


def _mock_user():
    return MagicMock()


class TestOutletIntegration:
    @pytest.mark.asyncio
    async def test_full_flow_at_threshold_stores_new_memories(self):
        """At threshold=3, outlet fetches existing, extracts candidates, consolidates, posts new."""
        f = Filter()
        f.valves.trigger_threshold = 3
        mock_user = _mock_user()
        body = {
            "messages": [
                _msg("user", "prompt suggestion"),
                _msg("assistant", "resp1"),
                _msg("user", "follow up"),
                _msg("assistant", "resp2"),
                _msg("user", "I love chess and live in Tunis"),
                _msg("assistant", "resp3"),
            ]
        }
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", True), \
             patch("memory_filter.memory_filter.Users") as mock_users_cls, \
             patch.object(f, "_fetch_memories", new=AsyncMock(return_value=[{"id": "m1", "content": "User likes chess"}])), \
             patch.object(f, "_call_litellm", new=AsyncMock(side_effect=[
                 ["User likes chess", "User lives in Tunis"],  # identify
                 ["User likes chess", "User lives in Tunis"],  # consolidate
             ])), \
             patch.object(f, "_post_memory", new=AsyncMock(return_value=True)) as mock_post:
            mock_users_cls.get_user_by_id.return_value = mock_user
            result = await f.outlet(body, __user__={"id": "u1"})
            await _await_pending()
        assert result == body
        # "User likes chess" already exists → only "User lives in Tunis" should be posted
        posted_contents = [call.kwargs.get("content") for call in mock_post.call_args_list]
        assert "User lives in Tunis" in posted_contents
        assert "User likes chess" not in posted_contents

    @pytest.mark.asyncio
    async def test_full_flow_above_threshold_not_on_interval_no_extraction(self):
        """At count=4, threshold=3, interval=5 → no extraction."""
        f = Filter()
        f.valves.trigger_threshold = 3
        f.valves.review_interval = 5
        body = {
            "messages": [
                _msg("user", "m1"), _msg("assistant", "a1"),
                _msg("user", "m2"), _msg("assistant", "a2"),
                _msg("user", "m3"), _msg("assistant", "a3"),
                _msg("user", "m4"), _msg("assistant", "a4"),
            ]
        }
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", True), \
             patch("memory_filter.memory_filter.Users") as mock_users_cls, \
             patch.object(f, "_fetch_memories", new=AsyncMock()) as mock_fetch:
            mock_users_cls.get_user_by_id.return_value = _mock_user()
            await f.outlet(body, __user__={"id": "u1"})
            await _await_pending()
        mock_fetch.assert_not_called()

    @pytest.mark.asyncio
    async def test_full_flow_at_interval_re_extraction(self):
        """At count=8, threshold=3, interval=5 → (8-3)%5==0 → extract."""
        f = Filter()
        f.valves.trigger_threshold = 3
        f.valves.review_interval = 5
        body = {"messages": []}
        for i in range(8):
            body["messages"].append(_msg("user", f"m{i}"))
            body["messages"].append(_msg("assistant", f"a{i}"))
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", True), \
             patch("memory_filter.memory_filter.Users") as mock_users_cls, \
             patch.object(f, "_fetch_memories", new=AsyncMock(return_value=[])), \
             patch.object(f, "_call_litellm", new=AsyncMock(return_value=["User likes chess"])), \
             patch.object(f, "_post_memory", new=AsyncMock(return_value=True)) as mock_post:
            mock_users_cls.get_user_by_id.return_value = _mock_user()
            await f.outlet(body, __user__={"id": "u1"})
            await _await_pending()
        assert mock_post.call_count == 1

    @pytest.mark.asyncio
    async def test_outlet_handles_api_failure_gracefully(self):
        """If OWUI API fails, outlet still returns body (non-fatal)."""
        f = Filter()
        f.valves.trigger_threshold = 3
        body = {
            "messages": [
                _msg("user", "m1"), _msg("assistant", "a1"),
                _msg("user", "m2"), _msg("assistant", "a2"),
                _msg("user", "m3"), _msg("assistant", "a3"),
            ]
        }
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", True), \
             patch("memory_filter.memory_filter.Users") as mock_users_cls, \
             patch.object(f, "_fetch_memories", new=AsyncMock(side_effect=Exception("API down"))):
            mock_users_cls.get_user_by_id.return_value = _mock_user()
            result = await f.outlet(body, __user__={"id": "u1"})
            await _await_pending()
        assert result == body
