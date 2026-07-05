# m3llm Memory Filter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an OpenWebUI Filter plugin (`memory_filter`) that extracts durable facts about the user from conversation at the Nth interaction, stores them in OpenWebUI's native per-user memory store via REST API, and relies on native OWUI context injection to surface them to the model.

**Architecture:** A `class Filter` plugin with a no-op `inlet` (native OWUI injection handles surfacing) and an `outlet` that counts user turns, triggers LLM-based extraction at the threshold (default 3rd interaction, counting the prompt suggestion as 1st), deduplicates against existing memories, and POSTs new ones to `/api/v1/memories/`. Uses `aiohttp` for async HTTP. Errors are non-fatal and emit status events via `__event_emitter__`.

**Tech Stack:** Python 3.9+, pydantic (Valves), aiohttp (async HTTP to OWUI + LiteLLM), pytest (tests). OpenWebUI memory REST API (`/api/v1/memories/`). LiteLLM proxy for extraction LLM calls.

**Spec:** `docs/superpowers/specs/2026-07-05-memory-filter-design.md`

---

## File Structure

```
plugins/functions/memory_filter/
├── __init__.py            # re-export Filter
├── memory_filter.py       # Filter class + Valves + prompts + HTTP client + counting + extraction
├── test_unit.py           # unit tests (Valves, counting, prompt building, HTTP mocking, consolidation)
└── test_integration.py    # integration tests (full outlet flow with mocked APIs)
```

**Modified files:**
- `scripts/sync_plugins.py:1604` — add `"memory_filter"` to `M3LLM_REQUIRED_FILTER_IDS`.

**Responsibilities:**
- `memory_filter.py` — single focused file: Valves config, interaction counting, prompt construction, async HTTP calls (OWUI memory API + LiteLLM extraction), consolidation logic, outlet orchestration, error emission.
- `test_unit.py` — isolated unit tests for each pure function and mocked HTTP.
- `test_integration.py` — end-to-end outlet flow with both APIs mocked.

---

## Task 1: Scaffold plugin directory + __init__.py

**Files:**
- Create: `plugins/functions/memory_filter/__init__.py`
- Create: `plugins/functions/memory_filter/memory_filter.py` (skeleton)
- Create: `plugins/functions/memory_filter/test_unit.py` (skeleton)
- Create: `plugins/functions/memory_filter/test_integration.py` (skeleton)

- [ ] **Step 1: Create the directory and `__init__.py`**

```bash
mkdir -p plugins/functions/memory_filter
```

`plugins/functions/memory_filter/__init__.py`:
```python
from .memory_filter import Filter

__all__ = ["Filter"]
```

- [ ] **Step 2: Create skeleton `memory_filter.py` with module docstring + Valves + Filter class**

`plugins/functions/memory_filter/memory_filter.py`:
```python
# -*- coding: utf-8 -*-
"""
title: Memory Filter
description: Extrait et stocke les faits durables sur l'utilisateur (intérêts, langue, localisation, progression) dans la mémoire native OpenWebUI, au N-ième échange.
Version: 1.0.0
"""

from pydantic import BaseModel, Field
from typing import List, Optional
import json
import logging

logger = logging.getLogger("memory_filter")


class Valves(BaseModel):
    enabled: bool = Field(default=True, description="Activer l'extraction de mémoire")
    trigger_threshold: int = Field(
        default=3,
        description="Nombre de tours utilisateur pour déclencher la première extraction (prompt suggestion = 1er)",
    )
    review_interval: int = Field(
        default=5,
        description="Après le premier déclenchement, ré-extraire tous les N tours utilisateur",
    )
    messages_to_consider: int = Field(
        default=4,
        description="Nombre de derniers messages à scanner pour de nouveaux faits",
    )
    openwebui_url: str = Field(
        default="http://localhost:8080",
        description="URL de base OpenWebUI pour l'API mémoire",
    )
    admin_token: str = Field(
        default="",
        description="Token admin pour les écritures de l'API mémoire",
    )
    litellm_api_url: str = Field(
        default="http://litellm:4000",
        description="URL du proxy LiteLLM",
    )
    litellm_api_key: str = Field(
        default="",
        description="Clé API LiteLLM",
    )
    extraction_model: str = Field(
        default="m3llm",
        description="Modèle pour l'extraction de mémoire (défaut: m3llm, le workspace model)",
    )
    max_memories: int = Field(
        default=100,
        description="Nombre maximum de souvenirs stockés par utilisateur",
    )
    priority: int = Field(default=15, description="Priorité du filtre")


class Filter:
    def __init__(self):
        self.valves = self.Valves() if hasattr(self, "Valves") else Valves()
        self.toggle = True

    class Valves(BaseModel):
        enabled: bool = Field(default=True, description="Activer l'extraction de mémoire")
        trigger_threshold: int = Field(default=3, description="Tours utilisateur pour déclencher (prompt suggestion = 1er)")
        review_interval: int = Field(default=5, description="Ré-extraire tous les N tours après le premier déclenchement")
        messages_to_consider: int = Field(default=4, description="Derniers N messages à scanner")
        openwebui_url: str = Field(default="http://localhost:8080", description="URL OpenWebUI")
        admin_token: str = Field(default="", description="Token admin API mémoire")
        litellm_api_url: str = Field(default="http://litellm:4000", description="URL LiteLLM")
        litellm_api_key: str = Field(default="", description="Clé LiteLLM")
        extraction_model: str = Field(default="m3llm", description="Modèle d'extraction (défaut: m3llm)")
        max_memories: int = Field(default=100, description="Max souvenirs par utilisateur")
        priority: int = Field(default=15, description="Priorité du filtre")

    async def inlet(self, body: dict, __user__: Optional[dict] = None,
                    __metadata__: Optional[dict] = None) -> dict:
        return body

    async def stream(self, event: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        return event

    async def outlet(self, body: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None, __event_emitter__=None) -> dict:
        return body
```

- [ ] **Step 3: Create skeleton test files**

`plugins/functions/memory_filter/test_unit.py`:
```python
# -*- coding: utf-8 -*-
"""Tests unitaires pour memory_filter."""
import pytest
```

`plugins/functions/memory_filter/test_integration.py`:
```python
# -*- coding: utf-8 -*-
"""Tests d'intégration pour memory_filter."""
import pytest
```

- [ ] **Step 4: Verify the plugin imports**

Run: `python -c "import sys; sys.path.insert(0, 'plugins/functions/memory_filter'); from memory_filter import Filter; f = Filter(); print('OK', f.toggle, f.valves.trigger_threshold)"`
Expected: `OK True 3`

- [ ] **Step 5: Commit**

```bash
git add plugins/functions/memory_filter/
git commit -m "feat(memory_filter): scaffold plugin directory and skeleton"
```

---

## Task 2: Interaction counting logic (TDD)

**Files:**
- Modify: `plugins/functions/memory_filter/memory_filter.py` (add `_count_user_turns` + `_should_extract`)
- Test: `plugins/functions/memory_filter/test_unit.py`

- [ ] **Step 1: Write failing tests for counting + threshold**

Add to `plugins/functions/memory_filter/test_unit.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py -v`
Expected: FAIL (AttributeError: `_count_user_turns` / `_should_extract` not defined)

- [ ] **Step 3: Implement `_count_user_turns` and `_should_extract`**

Add to `Filter` class in `plugins/functions/memory_filter/memory_filter.py` (before `inlet`):
```python
    def _count_user_turns(self, messages: list) -> int:
        """Count user-role messages in the conversation."""
        return sum(1 for m in messages if isinstance(m, dict) and m.get("role") == "user")

    def _should_extract(self, count: int, threshold: int, interval: int) -> bool:
        """Decide whether to extract at this user-turn count.

        - Extract at exactly the threshold (first trigger).
        - After threshold, extract every `interval` turns.
        """
        if count < threshold:
            return False
        if count == threshold:
            return True
        # count > threshold: extract when (count - threshold) is a multiple of interval
        return (count - threshold) % interval == 0
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py -v`
Expected: PASS (all 9 tests)

- [ ] **Step 5: Commit**

```bash
git add plugins/functions/memory_filter/memory_filter.py plugins/functions/memory_filter/test_unit.py
git commit -m "feat(memory_filter): add interaction counting and threshold logic"
```

---

## Task 3: Prompt construction (TDD)

**Files:**
- Modify: `plugins/functions/memory_filter/memory_filter.py` (add `IDENTIFY_PROMPT`, `CONSOLIDATE_PROMPT`, `_build_identify_messages`, `_build_consolidate_messages`)
- Test: `plugins/functions/memory_filter/test_unit.py`

- [ ] **Step 1: Write failing tests for prompt building**

Append to `plugins/functions/memory_filter/test_unit.py`:
```python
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
```

Add `import json` at top of test file if not present.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py::TestPromptBuilding -v`
Expected: FAIL (methods not defined)

- [ ] **Step 3: Implement prompts and builders**

Add module-level constants near top of `plugins/functions/memory_filter/memory_filter.py` (after imports, before `Valves`):
```python
IDENTIFY_SYSTEM_PROMPT = """You are a memory extraction assistant. Given recent conversation messages, extract ALL durable personal data about the USER that would be useful to remember across future conversations.

Extract durable, long-lived facts such as:
- Identity: name, nickname, how they like to be addressed
- Contact info: email, phone, social handles
- Demographics: age, gender
- Language preferences (spoken languages, preferred response language)
- Location: city, country, region, neighborhood
- Interests and hobbies
- Professional background and career path: current job, past roles, industry, company
- Education: degrees, schools, field of study
- Skills (technical, soft, languages)
- Learning progress: what they are studying, level, courses
- Stated goals and ongoing projects
- Preferences: food, style, tools, workflows
- Any answers the user has shared to personal questions (parcours pro, background, family situation, etc.)

DO NOT extract:
- Ephemeral or task-specific requests ("remember to remind me tomorrow")
- One-time questions that are not about the user
- Assistant summaries or opinions
- Facts about the assistant or third parties (unless directly related to the user)

Translate any non-English fact to English for storage consistency.

Return a JSON array of strings, one fact per item. Each fact should be a single sentence starting with "User". Example: ["User likes chess", "User lives in Tunis", "User works as a data engineer", "User studied at ENIT"]. If no durable facts are present, return an empty array [].

Return ONLY the JSON array, no other text."""

CONSOLIDATE_SYSTEM_PROMPT = """You are a memory consolidation assistant. You receive a list of EXISTING memories and a list of NEW candidate memories about a user.

Your job:
1. Remove duplicates (same fact stated differently → keep the clearest version).
2. Resolve conflicts (if a new fact contradicts an existing one, the new fact wins as it is more recent).
3. Return the final merged list of memories to store.

Return a JSON array of strings. Each fact is a single sentence starting with "User". Return ONLY the JSON array, no other text."""


def _format_messages_for_prompt(messages: list) -> str:
    """Render conversation messages into a readable transcript string."""
    lines = []
    for m in messages:
        role = m.get("role", "unknown")
        content = m.get("content", "")
        if isinstance(content, list):
            # Handle OpenWebUI list-type content
            content = " ".join(
                part.get("text", "") for part in content
                if isinstance(part, dict) and part.get("type") == "text"
            )
        lines.append(f"{role}: {content}")
    return "\n".join(lines)
```

Add methods to `Filter` class:
```python
    def _build_identify_messages(self, messages: list, messages_to_consider: int) -> list:
        """Build the LLM message list for the IDENTIFY extraction call."""
        recent = messages[-messages_to_consider:] if messages else []
        transcript = _format_messages_for_prompt(recent)
        return [
            {"role": "system", "content": IDENTIFY_SYSTEM_PROMPT},
            {"role": "user", "content": f"Conversation transcript:\n\n{transcript}\n\nExtract durable user facts as a JSON array."},
        ]

    def _build_consolidate_messages(self, existing: list, candidates: list) -> list:
        """Build the LLM message list for the CONSOLIDATE dedup call."""
        existing_str = json.dumps(existing, ensure_ascii=False)
        candidates_str = json.dumps(candidates, ensure_ascii=False)
        return [
            {"role": "system", "content": CONSOLIDATE_SYSTEM_PROMPT},
            {"role": "user", "content": f"EXISTING memories:\n{existing_str}\n\nNEW candidate memories:\n{candidates_str}\n\nReturn the merged deduplicated JSON array."},
        ]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py::TestPromptBuilding -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add plugins/functions/memory_filter/memory_filter.py plugins/functions/memory_filter/test_unit.py
git commit -m "feat(memory_filter): add extraction and consolidation prompts"
```

---

## Task 4: Async HTTP client for OWUI memory API + LiteLLM (TDD)

**Files:**
- Modify: `plugins/functions/memory_filter/memory_filter.py` (add `_fetch_memories`, `_post_memory`, `_call_litellm`)
- Test: `plugins/functions/memory_filter/test_unit.py`

- [ ] **Step 1: Write failing tests with mocked aiohttp**

Append to `plugins/functions/memory_filter/test_unit.py`:
```python
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock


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
        with patch("memory_filter.aiohttp.ClientSession.get", return_value=mock_ctx):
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
        with patch("memory_filter.aiohttp.ClientSession.get", return_value=mock_ctx):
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
        with patch("memory_filter.aiohttp.ClientSession.post", return_value=mock_ctx) as mock_post:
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
        with patch("memory_filter.aiohttp.ClientSession.post", return_value=mock_ctx):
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
        with patch("memory_filter.aiohttp.ClientSession.post", return_value=mock_ctx):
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
        with patch("memory_filter.aiohttp.ClientSession.post", return_value=mock_ctx):
            result = await f._call_litellm([{"role": "user", "content": "u"}])
        assert result == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py::TestFetchMemories test_unit.py::TestPostMemory test_unit.py::TestCallLitellm -v`
Expected: FAIL (methods not defined, `aiohttp` not imported)

- [ ] **Step 3: Add `aiohttp` import and implement HTTP methods**

Add to imports at top of `plugins/functions/memory_filter/memory_filter.py`:
```python
import aiohttp
```

Add methods to `Filter` class:
```python
    async def _fetch_memories(self, user_id: str) -> list:
        """Fetch existing memories for the user from OWUI memory API."""
        url = f"{self.valves.openwebui_url}/api/v1/memories/"
        headers = {"Authorization": f"Bearer {self.valves.admin_token}"}
        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get(url, params={"user_id": user_id}) as resp:
                    if resp.status != 200:
                        logger.warning("fetch_memories failed: status=%s", resp.status)
                        return []
                    data = await resp.json()
                    return data if isinstance(data, list) else []
        except Exception as e:
            logger.warning("fetch_memories error: %s", e)
            return []

    async def _post_memory(self, user_id: str, content: str) -> bool:
        """POST a single memory to OWUI memory API."""
        url = f"{self.valves.openwebui_url}/api/v1/memories/"
        headers = {"Authorization": f"Bearer {self.valves.admin_token}", "Content-Type": "application/json"}
        payload = {"content": content, "type": "user"}
        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.post(url, json=payload) as resp:
                    if resp.status not in (200, 201):
                        logger.warning("post_memory failed: status=%s", resp.status)
                        return False
                    return True
        except Exception as e:
            logger.warning("post_memory error: %s", e)
            return False

    async def _call_litellm(self, messages: list) -> list:
        """Call LiteLLM proxy for extraction. Returns parsed JSON list of strings."""
        url = f"{self.valves.litellm_api_url}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.valves.litellm_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.valves.extraction_model,
            "messages": messages,
            "temperature": 0,
        }
        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.post(url, json=payload) as resp:
                    if resp.status != 200:
                        logger.warning("litellm call failed: status=%s", resp.status)
                        return []
                    data = await resp.json()
                    content = data["choices"][0]["message"]["content"]
                    # Parse JSON array from content (strip markdown fences if present)
                    content = content.strip()
                    if content.startswith("```"):
                        content = content.split("```")[1]
                        if content.startswith("json"):
                            content = content[4:]
                        content = content.strip()
                    parsed = json.loads(content)
                    return parsed if isinstance(parsed, list) else []
        except Exception as e:
            logger.warning("litellm call error: %s", e)
            return []
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py::TestFetchMemories test_unit.py::TestPostMemory test_unit.py::TestCallLitellm -v`
Expected: PASS (6 tests)

Note: requires `pytest-asyncio`. If not installed, run `pip install pytest-asyncio` and add `@pytest.mark.asyncio` decorators (already in tests).

- [ ] **Step 5: Commit**

```bash
git add plugins/functions/memory_filter/memory_filter.py plugins/functions/memory_filter/test_unit.py
git commit -m "feat(memory_filter): add async HTTP clients for OWUI memory API and LiteLLM"
```

---

## Task 5: Consolidation logic (TDD)

**Files:**
- Modify: `plugins/functions/memory_filter/memory_filter.py` (add `_consolidate`)
- Test: `plugins/functions/memory_filter/test_unit.py`

- [ ] **Step 1: Write failing test for consolidation**

Append to `plugins/functions/memory_filter/test_unit.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py::TestConsolidate -v`
Expected: FAIL (`_consolidate` not defined)

- [ ] **Step 3: Implement `_consolidate`**

Add method to `Filter` class:
```python
    async def _consolidate(self, existing: list, candidates: list) -> list:
        """Deduplicate candidates against existing memories via LLM consolidation.

        Returns the final list of memories to store (new + merged existing).
        On LLM failure, returns candidates as-is (best effort).
        """
        if not candidates:
            return existing
        if not existing:
            return candidates
        messages = self._build_consolidate_messages(existing, candidates)
        merged = await self._call_litellm(messages)
        if not merged:
            # LLM failed — fall back to candidates only (don't lose new facts)
            return candidates
        return merged
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py::TestConsolidate -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add plugins/functions/memory_filter/memory_filter.py plugins/functions/memory_filter/test_unit.py
git commit -m "feat(memory_filter): add consolidation logic with LLM dedup"
```

---

## Task 6: Outlet orchestration (TDD)

**Files:**
- Modify: `plugins/functions/memory_filter/memory_filter.py` (implement `outlet`)
- Test: `plugins/functions/memory_filter/test_unit.py`

- [ ] **Step 1: Write failing tests for outlet flow**

Append to `plugins/functions/memory_filter/test_unit.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py::TestOutletOrchestration -v`
Expected: FAIL (outlet returns body without calling extraction)

- [ ] **Step 3: Implement `outlet`**

Replace the stub `outlet` method in `Filter` class with:
```python
    async def outlet(self, body: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None, __event_emitter__=None) -> dict:
        """Extract and store durable user memories at the Nth interaction."""
        if not self.valves.enabled:
            return body

        # Get user id
        user_id = None
        if isinstance(__user__, dict):
            user_id = __user__.get("id")
        if not user_id:
            return body

        messages = body.get("messages", [])
        count = self._count_user_turns(messages)

        if not self._should_extract(count, self.valves.trigger_threshold, self.valves.review_interval):
            return body

        try:
            # 1. Fetch existing memories
            existing = await self._fetch_memories(user_id=user_id)
            existing_contents = [m.get("content", "") for m in existing if isinstance(m, dict)]

            # 2. Extract candidates from recent messages
            identify_msgs = self._build_identify_messages(messages, self.valves.messages_to_consider)
            candidates = await self._call_litellm(identify_msgs)

            if not candidates:
                return body

            # 3. Consolidate (dedupe against existing)
            final_memories = await self._consolidate(existing_contents, candidates)

            # 4. Determine which are truly new (not already in existing by content match)
            existing_set = set(existing_contents)
            new_memories = [m for m in final_memories if m not in existing_set]

            # 5. Respect max_memories cap
            slots = max(0, self.valves.max_memories - len(existing_contents))
            new_memories = new_memories[:slots]

            # 6. POST new memories
            for mem in new_memories:
                await self._post_memory(user_id=user_id, content=mem)

            # 7. Emit status (optional, non-fatal)
            if __event_emitter__ and new_memories:
                try:
                    await __event_emitter__({
                        "type": "status",
                        "data": {
                            "description": f"Mémoire: {len(new_memories)} fait(s) retenu(s)",
                            "done": True,
                            "hidden": False,
                        }
                    })
                except Exception:
                    pass

        except Exception as e:
            logger.warning("outlet extraction error: %s", e)
            # Non-fatal: never block the chat response
            if __event_emitter__:
                try:
                    await __event_emitter__({
                        "type": "status",
                        "data": {"description": "Mémoire: extraction échouée", "done": True, "hidden": False}
                    })
                except Exception:
                    pass

        return body
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py::TestOutletOrchestration -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add plugins/functions/memory_filter/memory_filter.py plugins/functions/memory_filter/test_unit.py
git commit -m "feat(memory_filter): implement outlet orchestration with threshold-gated extraction"
```

---

## Task 7: Integration tests

**Files:**
- Modify: `plugins/functions/memory_filter/test_integration.py`

- [ ] **Step 1: Write integration tests for full outlet flow**

`plugins/functions/memory_filter/test_integration.py`:
```python
# -*- coding: utf-8 -*-
"""Tests d'intégration pour memory_filter — outlet flow with mocked APIs."""
import pytest
from unittest.mock import AsyncMock, patch
from memory_filter import Filter


def _msg(role, content):
    return {"role": role, "content": content}


class TestOutletIntegration:
    @pytest.mark.asyncio
    async def test_full_flow_at_threshold_stores_new_memories(self):
        """At threshold=3, outlet fetches existing, extracts candidates, consolidates, posts new."""
        f = Filter()
        f.valves.trigger_threshold = 3
        f.valves.admin_token = "tok"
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
        with patch.object(f, "_fetch_memories", new=AsyncMock(return_value=[{"id": "m1", "content": "User likes chess"}])), \
             patch.object(f, "_call_litellm", new=AsyncMock(side_effect=[
                 ["User likes chess", "User lives in Tunis"],  # identify
                 ["User likes chess", "User lives in Tunis"],  # consolidate
             ])), \
             patch.object(f, "_post_memory", new=AsyncMock(return_value=True)) as mock_post:
            result = await f.outlet(body, __user__={"id": "u1"})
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
        with patch.object(f, "_fetch_memories", new=AsyncMock()) as mock_fetch:
            await f.outlet(body, __user__={"id": "u1"})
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
        with patch.object(f, "_fetch_memories", new=AsyncMock(return_value=[])), \
             patch.object(f, "_call_litellm", new=AsyncMock(return_value=["User likes chess"])), \
             patch.object(f, "_post_memory", new=AsyncMock(return_value=True)) as mock_post:
            await f.outlet(body, __user__={"id": "u1"})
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
        with patch.object(f, "_fetch_memories", new=AsyncMock(side_effect=Exception("API down"))):
            result = await f.outlet(body, __user__={"id": "u1"})
        assert result == body
```

- [ ] **Step 2: Run integration tests**

Run: `cd plugins/functions/memory_filter && python -m pytest test_integration.py -v`
Expected: PASS (4 tests)

- [ ] **Step 3: Commit**

```bash
git add plugins/functions/memory_filter/test_integration.py
git commit -m "test(memory_filter): add integration tests for full outlet flow"
```

---

## Task 8: Register filter in sync_plugins.py

**Files:**
- Modify: `scripts/sync_plugins.py:1604`

- [ ] **Step 1: Add `memory_filter` to `M3LLM_REQUIRED_FILTER_IDS`**

In `scripts/sync_plugins.py`, change:
```python
M3LLM_REQUIRED_FILTER_IDS = [
    "tunisian_holiday_filter",
    "msa_tunisien_filter",
    "error_handler",
]
```
to:
```python
M3LLM_REQUIRED_FILTER_IDS = [
    "tunisian_holiday_filter",
    "msa_tunisien_filter",
    "error_handler",
    "memory_filter",
]
```

- [ ] **Step 2: Verify the change**

Run: `python -c "import ast; src = open('scripts/sync_plugins.py').read(); ast.parse(src); print('syntax OK')"`
Expected: `syntax OK`

- [ ] **Step 3: Commit**

```bash
git add scripts/sync_plugins.py
git commit -m "chore(sync): register memory_filter in M3LLM_REQUIRED_FILTER_IDS"
```

---

## Task 9: Run full test suite + final verification

**Files:**
- None (verification only)

- [ ] **Step 1: Run all memory_filter tests**

Run: `cd plugins/functions/memory_filter && python -m pytest test_unit.py test_integration.py -v`
Expected: All tests PASS

- [ ] **Step 2: Run the broader test suite to confirm no regressions**

Run: `python -m pytest plugins/functions/ -v --timeout=30`
Expected: No new failures from memory_filter changes

- [ ] **Step 3: Verify plugin imports cleanly from project root**

Run: `python -c "import sys; sys.path.insert(0, 'plugins/functions'); from memory_filter import Filter; f = Filter(); print('valves:', f.valves.trigger_threshold, f.valves.review_interval, f.valves.enabled)"`
Expected: `valves: 3 5 True`

- [ ] **Step 4: Final commit (if any test fixes were needed)**

```bash
git add -A
git commit -m "test(memory_filter): final verification pass" || echo "nothing to commit"
```

---

## Self-Review Notes

**Spec coverage:**
- ✅ Filter plugin with `class Filter` + `Valves` — Task 1
- ✅ No-op inlet (native OWUI injection) — Task 1
- ✅ Interaction counting (prompt suggestion = 1st) — Task 2
- ✅ Threshold + interval trigger logic — Task 2
- ✅ IDENTIFY + CONSOLIDATE prompts — Task 3
- ✅ Async HTTP to OWUI memory API (`_fetch_memories`, `_post_memory`) — Task 4
- ✅ Async HTTP to LiteLLM (`_call_litellm`) — Task 4
- ✅ Consolidation/dedup logic — Task 5
- ✅ Outlet orchestration — Task 6
- ✅ Non-fatal error handling + status emission — Task 6
- ✅ Integration tests — Task 7
- ✅ Sync registration — Task 8
- ✅ Final verification — Task 9

**Open question from spec (user token vs admin token):** The plan uses `admin_token` valve (service token) with `user_id` passed to the API. During implementation, if OWUI supports user-token passthrough in filters, the `_fetch_memories`/`_post_memory` methods can be adjusted to use the user's token instead — the method signatures stay the same, only the header changes. This is a low-risk swap.

**Type consistency:** Method names used consistently: `_count_user_turns`, `_should_extract`, `_build_identify_messages`, `_build_consolidate_messages`, `_fetch_memories`, `_post_memory`, `_call_litellm`, `_consolidate`, `outlet`. Valve names: `trigger_threshold`, `review_interval`, `messages_to_consider`, `openwebui_url`, `admin_token`, `litellm_api_url`, `litellm_api_key`, `extraction_model`, `max_memories`, `enabled`, `priority`.