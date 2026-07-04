# -*- coding: utf-8 -*-
"""Tests unitaires pour memory_filter."""
import pytest
import json
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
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


class TestFetchMemories:
    @pytest.mark.asyncio
    async def test_fetch_memories_returns_list(self):
        f = Filter()
        f.valves.openwebui_url = "http://owui:8080"
        f.valves.admin_token = "tok123"
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.json = AsyncMock(return_value=[{"id": "m1", "content": "User likes chess"}])
        mock_ctx = AsyncMock()
        mock_ctx.__aenter__.return_value = mock_resp
        mock_ctx.__aexit__.return_value = None
        with patch("memory_filter.memory_filter.aiohttp.ClientSession.get", return_value=mock_ctx):
            result = await f._fetch_memories(user_id="u1")
        assert result == [{"id": "m1", "content": "User likes chess"}]

    @pytest.mark.asyncio
    async def test_fetch_memories_failure_returns_empty(self):
        f = Filter()
        f.valves.openwebui_url = "http://owui:8080"
        f.valves.admin_token = "tok"
        mock_resp = MagicMock()
        mock_resp.status = 500
        mock_ctx = AsyncMock()
        mock_ctx.__aenter__.return_value = mock_resp
        mock_ctx.__aexit__.return_value = None
        with patch("memory_filter.memory_filter.aiohttp.ClientSession.get", return_value=mock_ctx):
            result = await f._fetch_memories(user_id="u1")
        assert result == []


class TestPostMemory:
    @pytest.mark.asyncio
    async def test_post_memory_success(self):
        f = Filter()
        f.valves.openwebui_url = "http://owui:8080"
        f.valves.admin_token = "tok"
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_ctx = AsyncMock()
        mock_ctx.__aenter__.return_value = mock_resp
        mock_ctx.__aexit__.return_value = None
        with patch("memory_filter.memory_filter.aiohttp.ClientSession.post", return_value=mock_ctx) as mock_post:
            ok = await f._post_memory(user_id="u1", content="User likes chess")
        assert ok is True

    @pytest.mark.asyncio
    async def test_post_memory_failure_returns_false(self):
        f = Filter()
        f.valves.openwebui_url = "http://owui:8080"
        f.valves.admin_token = "tok"
        mock_resp = MagicMock()
        mock_resp.status = 500
        mock_ctx = AsyncMock()
        mock_ctx.__aenter__.return_value = mock_resp
        mock_ctx.__aexit__.return_value = None
        with patch("memory_filter.memory_filter.aiohttp.ClientSession.post", return_value=mock_ctx):
            ok = await f._post_memory(user_id="u1", content="x")
        assert ok is False


class TestCallLitellm:
    @pytest.mark.asyncio
    async def test_call_litellm_returns_parsed_json(self):
        f = Filter()
        f.valves.litellm_api_url = "http://litellm:4000"
        f.valves.litellm_api_key = "key"
        f.valves.extraction_model = "m3llm"
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.json = AsyncMock(return_value={
            "choices": [{"message": {"content": '["User likes chess", "User lives in Tunis"]'}}]
        })
        mock_ctx = AsyncMock()
        mock_ctx.__aenter__.return_value = mock_resp
        mock_ctx.__aexit__.return_value = None
        with patch("memory_filter.memory_filter.aiohttp.ClientSession.post", return_value=mock_ctx):
            result = await f._call_litellm([{"role": "system", "content": "sys"}, {"role": "user", "content": "u"}])
        assert result == ["User likes chess", "User lives in Tunis"]

    @pytest.mark.asyncio
    async def test_call_litellm_invalid_json_returns_empty(self):
        f = Filter()
        f.valves.litellm_api_url = "http://litellm:4000"
        f.valves.litellm_api_key = "key"
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.json = AsyncMock(return_value={
            "choices": [{"message": {"content": "not json"}}]
        })
        mock_ctx = AsyncMock()
        mock_ctx.__aenter__.return_value = mock_resp
        mock_ctx.__aexit__.return_value = None
        with patch("memory_filter.memory_filter.aiohttp.ClientSession.post", return_value=mock_ctx):
            result = await f._call_litellm([{"role": "user", "content": "u"}])
        assert result == []


class TestConsolidate:
    @pytest.mark.asyncio
    async def test_consolidate_dedupes_and_returns_final_list(self):
        f = Filter()
        existing = ["User likes chess", "User lives in Tunis"]
        candidates = ["User enjoys playing chess", "User speaks Arabic"]
        # Mock the litellm call to return a merged list
        with patch.object(f, "_call_litellm", new=AsyncMock(return_value=["User likes chess", "User lives in Tunis", "User speaks Arabic"])):
            result = await f._consolidate(existing, candidates)
        assert "User likes chess" in result
        assert "User speaks Arabic" in result
        assert "User enjoys playing chess" not in result  # deduped

    @pytest.mark.asyncio
    async def test_consolidate_empty_candidates_returns_existing(self):
        f = Filter()
        existing = ["User likes chess"]
        candidates = []
        result = await f._consolidate(existing, candidates)
        assert result == existing

    @pytest.mark.asyncio
    async def test_consolidate_litellm_failure_returns_candidates(self):
        f = Filter()
        existing = ["User likes chess"]
        candidates = ["User speaks Arabic"]
        with patch.object(f, "_call_litellm", new=AsyncMock(return_value=[])):
            result = await f._consolidate(existing, candidates)
        # On failure, return candidates as-is (best effort)
        assert result == candidates


class TestOutletOrchestration:
    @pytest.mark.asyncio
    async def test_outlet_below_threshold_no_extraction(self):
        f = Filter()
        f.valves.trigger_threshold = 3
        body = {"messages": [_msg("user", "hi"), _msg("assistant", "hello")]}
        with patch.object(f, "_fetch_memories", new=AsyncMock()) as mock_fetch:
            result = await f.outlet(body, __user__={"id": "u1"})
        assert result == body
        mock_fetch.assert_not_called()

    @pytest.mark.asyncio
    async def test_outlet_at_threshold_triggers_extraction(self):
        f = Filter()
        f.valves.trigger_threshold = 3
        f.valves.admin_token = "tok"
        body = {
            "messages": [
                _msg("user", "prompt suggestion"),
                _msg("assistant", "resp1"),
                _msg("user", "follow up 1"),
                _msg("assistant", "resp2"),
                _msg("user", "I love chess and live in Tunis"),
                _msg("assistant", "resp3"),
            ]
        }
        with patch.object(f, "_fetch_memories", new=AsyncMock(return_value=[])) as mock_fetch, \
             patch.object(f, "_call_litellm", new=AsyncMock(return_value=["User likes chess", "User lives in Tunis"])) as mock_llm, \
             patch.object(f, "_post_memory", new=AsyncMock(return_value=True)) as mock_post:
            result = await f.outlet(body, __user__={"id": "u1"})
        assert result == body
        mock_fetch.assert_called_once_with(user_id="u1")
        mock_llm.assert_called_once()
        assert mock_post.call_count == 2

    @pytest.mark.asyncio
    async def test_outlet_disabled_no_extraction(self):
        f = Filter()
        f.valves.enabled = False
        body = {"messages": [_msg("user", "x")] * 10}
        with patch.object(f, "_fetch_memories", new=AsyncMock()) as mock_fetch:
            await f.outlet(body, __user__={"id": "u1"})
        mock_fetch.assert_not_called()

    @pytest.mark.asyncio
    async def test_outlet_no_user_id_no_extraction(self):
        f = Filter()
        body = {"messages": [_msg("user", "x")] * 10}
        with patch.object(f, "_fetch_memories", new=AsyncMock()) as mock_fetch:
            await f.outlet(body, __user__=None)
        mock_fetch.assert_not_called()
