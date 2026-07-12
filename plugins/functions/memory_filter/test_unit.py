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
        mock_user = MagicMock(id="u1")
        mock_mem = MagicMock()
        mock_mem.content = "User likes chess"
        mock_mem.id = "m1"
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", True), \
             patch("memory_filter.memory_filter.Memories") as mock_memories_cls:
            mock_memories_cls.get_memories_by_user_id = AsyncMock(return_value=[mock_mem])
            result = await f._fetch_memories(user=mock_user)
        assert result == [{"id": "m1", "content": "User likes chess"}]

    @pytest.mark.asyncio
    async def test_fetch_memories_failure_returns_empty(self):
        f = Filter()
        mock_user = MagicMock(id="u1")
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", True), \
             patch("memory_filter.memory_filter.Memories") as mock_memories_cls:
            mock_memories_cls.get_memories_by_user_id = AsyncMock(side_effect=Exception("db down"))
            result = await f._fetch_memories(user=mock_user)
        assert result == []

    @pytest.mark.asyncio
    async def test_fetch_memories_unavailable_returns_empty(self):
        f = Filter()
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", False):
            result = await f._fetch_memories(user=MagicMock())
        assert result == []


class TestPostMemory:
    @pytest.mark.asyncio
    async def test_post_memory_success(self):
        f = Filter()
        mock_user = MagicMock(id="u1")
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", True), \
             patch("memory_filter.memory_filter.Memories") as mock_memories_cls:
            mock_memories_cls.insert_new_memory = AsyncMock(return_value=MagicMock())
            ok = await f._post_memory(user=mock_user, content="User likes chess")
        assert ok is True
        mock_memories_cls.insert_new_memory.assert_called_once_with(user_id="u1", content="User likes chess")

    @pytest.mark.asyncio
    async def test_post_memory_failure_returns_false(self):
        f = Filter()
        mock_user = MagicMock(id="u1")
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", True), \
             patch("memory_filter.memory_filter.Memories") as mock_memories_cls:
            mock_memories_cls.insert_new_memory = AsyncMock(side_effect=Exception("db error"))
            ok = await f._post_memory(user=mock_user, content="x")
        assert ok is False

    @pytest.mark.asyncio
    async def test_post_memory_unavailable_returns_false(self):
        f = Filter()
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", False):
            ok = await f._post_memory(user=MagicMock(), content="x")
        assert ok is False


class TestCallLitellm:
    @pytest.mark.asyncio
    async def test_call_litellm_returns_parsed_json(self):
        f = Filter()
        f.valves.litellm_api_url = "http://litellm:4000"
        f.valves.litellm_api_key = "key"
        f.valves.extraction_model = "m3llm"
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json = MagicMock(return_value={
            "choices": [{"message": {"content": '["User likes chess", "User lives in Tunis"]'}}]
        })
        mock_resp.text = ""
        with patch("memory_filter.memory_filter.AsyncSession") as mock_session_cls:
            mock_session = AsyncMock()
            mock_session.post = AsyncMock(return_value=mock_resp)
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session_cls.return_value = mock_session
            result = await f._call_litellm([{"role": "system", "content": "sys"}, {"role": "user", "content": "u"}])
        assert result == ["User likes chess", "User lives in Tunis"]

    @pytest.mark.asyncio
    async def test_call_litellm_invalid_json_returns_empty(self):
        f = Filter()
        f.valves.litellm_api_url = "http://litellm:4000"
        f.valves.litellm_api_key = "key"
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json = MagicMock(side_effect=ValueError("not json"))
        mock_resp.text = "not json"
        with patch("memory_filter.memory_filter.AsyncSession") as mock_session_cls:
            mock_session = AsyncMock()
            mock_session.post = AsyncMock(return_value=mock_resp)
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session_cls.return_value = mock_session
            result = await f._call_litellm([{"role": "user", "content": "u"}])
        assert result == []

    @pytest.mark.asyncio
    async def test_call_litellm_no_key_returns_empty(self):
        f = Filter()
        f.valves.litellm_api_key = ""
        with patch.dict("os.environ", {}, clear=True):
            result = await f._call_litellm([{"role": "user", "content": "u"}])
        assert result == []

    @pytest.mark.asyncio
    async def test_call_litellm_resolves_key_from_env_openai(self):
        f = Filter()
        f.valves.litellm_api_key = ""
        f.valves.litellm_api_url = "http://litellm:4000"
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json = MagicMock(return_value={
            "choices": [{"message": {"content": "[]"}}]
        })
        mock_resp.text = ""
        with patch.dict("os.environ", {"OPENAI_API_KEY": "env-key"}, clear=False):
            with patch("memory_filter.memory_filter.AsyncSession") as mock_session_cls:
                mock_session = AsyncMock()
                mock_session.post = AsyncMock(return_value=mock_resp)
                mock_session.__aenter__ = AsyncMock(return_value=mock_session)
                mock_session.__aexit__ = AsyncMock(return_value=None)
                mock_session_cls.return_value = mock_session
                result = await f._call_litellm([{"role": "user", "content": "u"}])
        assert result == []
        # Verify the Authorization header used the env key
        call_kwargs = mock_session.post.call_args
        assert call_kwargs.kwargs["headers"]["Authorization"] == "Bearer env-key"

    @pytest.mark.asyncio
    async def test_call_litellm_resolves_key_from_env_litellm_master(self):
        f = Filter()
        f.valves.litellm_api_key = ""
        f.valves.litellm_api_url = "http://litellm:4000"
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json = MagicMock(return_value={
            "choices": [{"message": {"content": "[]"}}]
        })
        mock_resp.text = ""
        # OPENAI_API_KEY absent, LITELLM_MASTER_KEY present
        env = {"LITELLM_MASTER_KEY": "master-key"}
        with patch.dict("os.environ", env, clear=True):
            with patch("memory_filter.memory_filter.AsyncSession") as mock_session_cls:
                mock_session = AsyncMock()
                mock_session.post = AsyncMock(return_value=mock_resp)
                mock_session.__aenter__ = AsyncMock(return_value=mock_session)
                mock_session.__aexit__ = AsyncMock(return_value=None)
                mock_session_cls.return_value = mock_session
                result = await f._call_litellm([{"role": "user", "content": "u"}])
        assert result == []
        call_kwargs = mock_session.post.call_args
        assert call_kwargs.kwargs["headers"]["Authorization"] == "Bearer master-key"

    @pytest.mark.asyncio
    async def test_call_litellm_non_200_returns_empty(self):
        f = Filter()
        f.valves.litellm_api_key = "key"
        f.valves.litellm_api_url = "http://litellm:4000"
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_resp.text = "Unauthorized"
        with patch("memory_filter.memory_filter.AsyncSession") as mock_session_cls:
            mock_session = AsyncMock()
            mock_session.post = AsyncMock(return_value=mock_resp)
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_session_cls.return_value = mock_session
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
        mock_user = MagicMock(id="u1")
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
        with patch("memory_filter.memory_filter.OWUI_MEMORY_AVAILABLE", True), \
             patch("memory_filter.memory_filter.Users") as mock_users_cls, \
             patch.object(f, "_fetch_memories", new=AsyncMock(return_value=[])) as mock_fetch, \
             patch.object(f, "_call_litellm", new=AsyncMock(return_value=["User likes chess", "User lives in Tunis"])) as mock_llm, \
             patch.object(f, "_post_memory", new=AsyncMock(return_value=True)) as mock_post:
            mock_users_cls.get_user_by_id.return_value = mock_user
            result = await f.outlet(body, __user__={"id": "u1"})
            # Let fire-and-forget background task complete
            await asyncio.sleep(0)
            pending = asyncio.all_tasks() - {asyncio.current_task()}
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
        assert result == body
        mock_fetch.assert_called_once_with(user=mock_user)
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
