# -*- coding: utf-8 -*-
"""Kernel tests for memory_filter (issue #244 P1.2 / AC-3).

Scheduling matrix, prompt builders, key resolution, JSON list parsing,
call_litellm with a fake session factory (no network), extract_and_store
against an in-memory MemoryStorePort fake, and shell delegation/compat.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest

import memory_filter_kernel as k


def _msg(role, content):
    return {"role": role, "content": content}


def _valves(**over):
    base = dict(
        messages_to_consider=4,
        max_memories=100,
        litellm_api_url="http://litellm:4000",
        litellm_api_key="key",
        extraction_model="m3llm",
        litellm_timeout=30,
    )
    base.update(over)
    return type("Valves", (), base)()


# --- counting / scheduling --------------------------------------------------

COUNT_CASES = [
    ([], 0),
    ([_msg("user", "a")], 1),
    ([_msg("user", "a"), _msg("assistant", "b"), _msg("user", "c")], 2),
    ([_msg("system", "s"), _msg("user", "a")], 1),
    (["not-a-dict", _msg("user", "a")], 1),
]


@pytest.mark.parametrize("messages,expected", COUNT_CASES)
def test_count_user_turns_table(messages, expected):
    assert k.count_user_turns(messages) == expected


SHOULD_EXTRACT_MATRIX = [
    # threshold=3, interval=5 → extract at 3, 8, 13
    (0, False), (1, False), (2, False), (3, True), (4, False),
    (5, False), (6, False), (7, False), (8, True), (9, False),
    (12, False), (13, True),
]


@pytest.mark.parametrize("count,expected", SHOULD_EXTRACT_MATRIX)
def test_should_extract_matrix(count, expected):
    assert k.should_extract(count=count, threshold=3, interval=5) is expected


# --- prompt builders --------------------------------------------------------

def test_build_identify_messages_shape():
    msgs = [_msg("user", f"msg{i}") for i in range(10)]
    built = k.build_identify_messages(msgs, messages_to_consider=3)
    assert len(built) == 2
    assert built[0]["role"] == "system"
    assert built[0]["content"] == k.IDENTIFY_SYSTEM_PROMPT
    assert built[1]["role"] == "user"
    assert "Conversation transcript:" in built[1]["content"]
    # only the last 3 messages appear
    assert "msg9" in built[1]["content"]
    assert "msg7" in built[1]["content"]
    assert "msg0" not in built[1]["content"]


def test_build_identify_messages_empty():
    built = k.build_identify_messages([], messages_to_consider=4)
    assert built[0]["content"] == k.IDENTIFY_SYSTEM_PROMPT
    assert built[1]["content"].startswith("Conversation transcript:")


def test_build_identify_messages_list_content_flattened():
    msgs = [{"role": "user", "content": [{"type": "text", "text": "hello"}, {"type": "image_url"}]}]
    built = k.build_identify_messages(msgs, messages_to_consider=4)
    assert "user: hello" in built[1]["content"]


def test_build_consolidate_messages_shape():
    existing = ["User likes chess"]
    candidates = ["User speaks Arabic"]
    built = k.build_consolidate_messages(existing, candidates)
    assert built[0]["role"] == "system"
    assert built[0]["content"] == k.CONSOLIDATE_SYSTEM_PROMPT
    assert "User likes chess" in built[1]["content"]
    assert "User speaks Arabic" in built[1]["content"]


def test_identify_prompt_is_the_full_extraction_prompt():
    assert "memory extraction assistant" in k.IDENTIFY_SYSTEM_PROMPT
    assert "LEARNING PROGRESS" in k.IDENTIFY_SYSTEM_PROMPT
    assert "Return ONLY the JSON array" in k.IDENTIFY_SYSTEM_PROMPT


# --- key resolution ---------------------------------------------------------

def test_resolve_litellm_key_valve_wins(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "env-key")
    assert k.resolve_litellm_key(" valve-key ") == "valve-key"


def test_resolve_litellm_key_env_fallback_order(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("LITELLM_MASTER_KEY", "master")
    assert k.resolve_litellm_key("") == "master"
    monkeypatch.setenv("OPENAI_API_KEY", "openai")
    assert k.resolve_litellm_key("") == "openai"


def test_resolve_litellm_key_none_found(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LITELLM_MASTER_KEY", raising=False)
    assert k.resolve_litellm_key("  ") == ""


# --- JSON list parsing -------------------------------------------------------

PARSE_CASES = [
    ('["User likes chess", "User lives in Tunis"]', ["User likes chess", "User lives in Tunis"]),
    ('```json\n["a"]\n```', ["a"]),
    ('```\n["a"]\n```', ["a"]),
    ("[]", []),
    ('{"not": "a list"}', []),
    ("garbage", []),
    ("", []),
]


@pytest.mark.parametrize("content,expected", PARSE_CASES)
def test_parse_json_list_table(content, expected):
    assert k.parse_json_list(content) == expected


# --- call_litellm with fake session factory (no network) ---------------------

class _FakeResp:
    def __init__(self, status_code=200, content=None, text=""):
        self.status_code = status_code
        self._content = content
        self.text = text

    def json(self):
        if self._content is None:
            raise ValueError("not json")
        return {"choices": [{"message": {"content": self._content}}]}


class _FakeSession:
    """Async-context-manager fake mimicking curl_cffi.AsyncSession."""

    def __init__(self, resp=None, exc=None):
        self._resp = resp
        self._exc = exc
        self.post_calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return None

    async def post(self, url, json=None, headers=None):
        self.post_calls.append({"url": url, "json": json, "headers": headers})
        if self._exc:
            raise self._exc
        return self._resp


def _factory_for(session):
    captured = {}

    def factory(**kwargs):
        captured.update(kwargs)
        return session

    factory.captured = captured
    return factory


@pytest.mark.asyncio
async def test_call_litellm_success_returns_raw_content():
    session = _FakeSession(resp=_FakeResp(200, content='["User likes chess"]'))
    factory = _factory_for(session)
    out = await k.call_litellm(
        "http://litellm:4000", "the-key", "m3llm",
        [{"role": "user", "content": "u"}], 30,
        session_factory=factory,
    )
    assert out == '["User likes chess"]'
    call = session.post_calls[0]
    assert call["url"] == "http://litellm:4000/v1/chat/completions"
    assert call["headers"]["Authorization"] == "Bearer the-key"
    assert call["headers"]["Content-Type"] == "application/json"
    assert call["json"] == {
        "model": "m3llm",
        "messages": [{"role": "user", "content": "u"}],
        "temperature": 0,
    }
    assert factory.captured == {"impersonate": "chrome120", "timeout": 30.0}


@pytest.mark.asyncio
async def test_call_litellm_non_200_returns_empty():
    session = _FakeSession(resp=_FakeResp(401, text="Unauthorized"))
    out = await k.call_litellm("u", "k", "m", [], 5, session_factory=_factory_for(session))
    assert out == ""


@pytest.mark.asyncio
async def test_call_litellm_exception_returns_empty():
    session = _FakeSession(exc=RuntimeError("boom"))
    out = await k.call_litellm("u", "k", "m", [], 5, session_factory=_factory_for(session))
    assert out == ""


# --- MemoryStorePort + extract_and_store -------------------------------------

class FakeStore:
    def __init__(self, existing=None):
        self.existing = list(existing or [])
        self.added = []
        self.list_calls = []

    async def list_memories(self, user_id):
        self.list_calls.append(user_id)
        return [{"id": f"m{i}", "content": c} for i, c in enumerate(self.existing)]

    async def add_memory(self, user_id, content, mtype=""):
        self.added.append((user_id, content, mtype))

    def get_user_settings(self, user_id):
        return None


def test_fake_store_satisfies_protocol():
    assert isinstance(FakeStore(), k.MemoryStorePort)


def _fake_llm_sequence(monkeypatch, responses):
    """Monkeypatch kernel call_litellm to return queued raw-content strings."""
    calls = []

    async def fake(api_url, api_key, model, messages, timeout, **kw):
        calls.append(messages)
        return responses[len(calls) - 1]

    monkeypatch.setattr(k, "call_litellm", fake)
    return calls


@pytest.mark.asyncio
async def test_extract_and_store_default_llm_path(monkeypatch):
    store = FakeStore(existing=["User likes chess"])
    calls = _fake_llm_sequence(monkeypatch, [
        '["User likes chess", "User lives in Tunis"]',   # identify
        '["User likes chess", "User lives in Tunis"]',   # consolidate
    ])
    msgs = [_msg("user", "I love chess"), _msg("assistant", "great"), _msg("user", "I live in Tunis")]
    await k.extract_and_store(msgs, "u1", _valves(), store)
    assert store.list_calls == ["u1"]
    assert len(calls) == 2
    assert [c for (_, c, _) in store.added] == ["User lives in Tunis"]
    assert all(uid == "u1" for (uid, _, _) in store.added)


@pytest.mark.asyncio
async def test_extract_and_store_no_candidates_stops(monkeypatch):
    store = FakeStore(existing=["User likes chess"])
    calls = _fake_llm_sequence(monkeypatch, ["[]"])
    await k.extract_and_store([_msg("user", "hi")], "u1", _valves(), store)
    assert len(calls) == 1  # identify only, no consolidate
    assert store.added == []


@pytest.mark.asyncio
async def test_extract_and_store_consolidate_failure_keeps_candidates(monkeypatch):
    store = FakeStore(existing=["User likes chess"])
    _fake_llm_sequence(monkeypatch, [
        '["User lives in Tunis"]',  # identify
        "not-json",                 # consolidate fails → candidates kept
    ])
    await k.extract_and_store([_msg("user", "x")], "u1", _valves(), store)
    assert [c for (_, c, _) in store.added] == ["User lives in Tunis"]


@pytest.mark.asyncio
async def test_extract_and_store_respects_max_memories(monkeypatch):
    store = FakeStore(existing=["User likes chess"])
    _fake_llm_sequence(monkeypatch, [
        '["User lives in Tunis", "User works at ENIT"]',
        '["User lives in Tunis", "User works at ENIT"]',
    ])
    await k.extract_and_store([_msg("user", "x")], "u1", _valves(max_memories=2), store)
    # 1 existing + slots(=1) → only the first new memory is stored
    assert [c for (_, c, _) in store.added] == ["User lives in Tunis"]


@pytest.mark.asyncio
async def test_extract_and_store_injected_llm_call(monkeypatch):
    store = FakeStore()
    seen = []

    async def llm(messages):
        seen.append(messages)
        return ["User speaks Arabic"]

    await k.extract_and_store([_msg("user", "x")], "u1", _valves(), store, llm_call=llm)
    assert len(seen) == 1  # no existing → no consolidate call
    assert [c for (_, c, _) in store.added] == ["User speaks Arabic"]


@pytest.mark.asyncio
async def test_extract_and_store_swallow_errors(monkeypatch):
    class BoomStore(FakeStore):
        async def list_memories(self, user_id):
            raise RuntimeError("db down")

    store = BoomStore()
    _fake_llm_sequence(monkeypatch, ['["x"]'])
    # must not raise (fire-and-forget safety)
    await k.extract_and_store([_msg("user", "x")], "u1", _valves(), store)
    assert store.added == []


# --- shell delegation / compat ------------------------------------------------

def test_shell_reexports_and_aliases():
    import memory_filter.memory_filter as shell

    assert shell.IDENTIFY_SYSTEM_PROMPT is k.IDENTIFY_SYSTEM_PROMPT
    assert shell.CONSOLIDATE_SYSTEM_PROMPT is k.CONSOLIDATE_SYSTEM_PROMPT
    assert shell._resolve_litellm_key is k.resolve_litellm_key
    assert shell._format_messages_for_prompt is k.format_messages_for_prompt
    assert shell.MemoryStorePort is k.MemoryStorePort
    assert shell.count_user_turns is k.count_user_turns
    assert shell.should_extract is k.should_extract
    assert shell.build_identify_messages is k.build_identify_messages
    assert shell.build_consolidate_messages is k.build_consolidate_messages
    assert shell.call_litellm is k.call_litellm
    assert shell.extract_and_store is k.extract_and_store
    # OWUI ORM names stay in the shell (patch targets for existing tests)
    assert hasattr(shell, "OWUI_MEMORY_AVAILABLE")
    assert hasattr(shell, "Users")
    assert hasattr(shell, "Memories")
    assert hasattr(shell, "AsyncSession")


def test_shell_filter_methods_delegate():
    from memory_filter import Filter

    f = Filter()
    assert f._count_user_turns([_msg("user", "a"), _msg("assistant", "b")]) == 1
    assert f._should_extract(count=3, threshold=3, interval=5) is True
    built = f._build_identify_messages([_msg("user", "hello")], messages_to_consider=4)
    assert built[0]["content"] == k.IDENTIFY_SYSTEM_PROMPT
    assert "hello" in built[1]["content"]
    cons = f._build_consolidate_messages(["a"], ["b"])
    assert cons[0]["content"] == k.CONSOLIDATE_SYSTEM_PROMPT


def test_shell_store_adapter_satisfies_protocol():
    import memory_filter.memory_filter as shell
    from memory_filter import Filter

    store = shell.OWUIMemoryStore(Filter(), type("U", (), {"id": "u1"})())
    assert isinstance(store, k.MemoryStorePort)
