"""Pure kernel for the Memory Filter (issue #244 P1.2 / AC-3).

Extraction prompts, turn-count scheduling, LLM message shaping, the
curl_cffi-based LiteLLM call and the portable extract-and-store loop over
an injectable ``MemoryStorePort``. Zero OWUI imports, zero OWUI dunder
params — the OWUI ORM models (Users / Memories) stay in the
memory_filter.py shell, which implements ``MemoryStorePort`` over them.
"""

# ruff: noqa: UP045, BLE001, FURB188
# ^ Inherited from VERBATIM-moved legacy code / legacy-mirrored seams:
#   Optional[...] annotations, best-effort blind-except guards that must
#   never raise, and the slice-based prefix-strip idiom. Moved UNCHANGED
#   by design (issue #244 Task 3).

import json
import logging
import os
from typing import Optional, Protocol, runtime_checkable

try:
    from curl_cffi import AsyncSession as _DefaultAsyncSession
except ImportError:  # pragma: no cover - curl_cffi missing in bare envs
    _DefaultAsyncSession = None

logger = logging.getLogger("memory_filter")


def resolve_litellm_key(valve_key: str) -> str:
    """Resolve the LiteLLM API key.

    Priority:
    1. Explicit valve value (admin-configured).
    2. OPENAI_API_KEY env var (set on the open-webui container in prod).
    3. LITELLM_MASTER_KEY env var (fallback).

    Returns "" if none found — the caller logs a diagnostic.
    """
    if valve_key and valve_key.strip():
        return valve_key.strip()
    for env_name in ("OPENAI_API_KEY", "LITELLM_MASTER_KEY"):
        v = os.environ.get(env_name)
        if v and v.strip():
            logger.info("memory_filter: litellm key resolved from env %s", env_name)
            return v.strip()
    logger.warning("memory_filter: no litellm key found (valve empty, OPENAI_API_KEY/LITELLM_MASTER_KEY unset)")
    return ""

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
- Stated goals and ongoing projects
- Preferences: food, style, tools, workflows
- Any answers the user has shared to personal questions (parcours pro, background, family situation, etc.)

LEARNING PROGRESS (critical — for the pedagogue / Al-Tadaruj method):
Extract structured learning state whenever the user is studying, revising, or being taught:
- Subject being learned (e.g. "mathematics", "arabic grammar", "Python programming")
- Level / chapter / unit currently being studied (e.g. "4ème année primaire", "Bac math", "chapter 3: fractions")
- Concepts mastered (the user demonstrated competence — from flashcard results, correct answers, successful exercises)
- Concepts still struggling with (flashcards marked mastered:false, wrong answers, confusion)
- Last session position (what was the last topic / activity — e.g. "last session: flashcards on photosynthesis, 4/5 mastered")
- Learning objective (exam prep, skill acquisition, curiosity, professional)
- Preferred learning language if different from general language preference

Format learning facts as single sentences starting with "User", e.g.:
- "User is learning mathematics at 4ème année primaire level"
- "User mastered fractions addition but struggles with mixed numbers"
- "User last studied photosynthesis flashcards on 2026-07-07, mastered 4/5 cards"
- "User is preparing for Bac math exam"
- "User learning objective: professional Python programming"

DO NOT extract:
- Ephemeral or task-specific requests ("remember to remind me tomorrow")
- One-time questions that are not about the user
- Assistant summaries or opinions
- Facts about the assistant or third parties (unless directly related to the user)
- Transient emotional states ("user is frustrated right now")

Translate any non-English fact to English for storage consistency.

Return a JSON array of strings, one fact per item. Each fact should be a single sentence starting with "User". Example: ["User likes chess", "User lives in Tunis", "User works as a data engineer", "User studied at ENIT", "User is learning Python programming at intermediate level", "User mastered loops but struggles with recursion"]. If no durable facts are present, return an empty array [].

Return ONLY the JSON array, no other text."""

CONSOLIDATE_SYSTEM_PROMPT = """You are a memory consolidation assistant. You receive a list of EXISTING memories and a list of NEW candidate memories about a user.

Your job:
1. Remove duplicates (same fact stated differently → keep the clearest version).
2. Resolve conflicts (if a new fact contradicts an existing one, the new fact wins as it is more recent).
3. Return the final merged list of memories to store.

Return a JSON array of strings. Each fact is a single sentence starting with "User". Return ONLY the JSON array, no other text."""


def format_messages_for_prompt(messages: list) -> str:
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


def count_user_turns(messages: list) -> int:
    """Count user-role messages in the conversation."""
    return sum(1 for m in messages if isinstance(m, dict) and m.get("role") == "user")


def should_extract(count: int, threshold: int, interval: int) -> bool:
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


def build_identify_messages(messages: list, messages_to_consider: int) -> list:
    """Build the LLM message list for the IDENTIFY extraction call."""
    recent = messages[-messages_to_consider:] if messages else []
    transcript = format_messages_for_prompt(recent)
    return [
        {"role": "system", "content": IDENTIFY_SYSTEM_PROMPT},
        {"role": "user", "content": f"Conversation transcript:\n\n{transcript}\n\nExtract durable user facts as a JSON array."},
    ]


def build_consolidate_messages(existing: list, candidates: list) -> list:
    """Build the LLM message list for the CONSOLIDATE dedup call."""
    existing_str = json.dumps(existing, ensure_ascii=False)
    candidates_str = json.dumps(candidates, ensure_ascii=False)
    return [
        {"role": "system", "content": CONSOLIDATE_SYSTEM_PROMPT},
        {"role": "user", "content": f"EXISTING memories:\n{existing_str}\n\nNEW candidate memories:\n{candidates_str}\n\nReturn the merged deduplicated JSON array."},
    ]


async def call_litellm(api_url: str, api_key: str, model: str, messages: list,
                       timeout, *, session_factory=None) -> str:
    """Call the LiteLLM proxy for extraction; return the RAW assistant
    content string ("" on any failure — best effort, never raises).

    Uses curl_cffi AsyncSession (Chrome impersonation) per project HTTP
    policy. ``session_factory`` is injectable so unit tests never touch
    the network and the OWUI shell can pass its own module-level
    ``AsyncSession`` (preserving the historical monkeypatch seam).
    JSON-array parsing lives in ``parse_json_list``.
    """
    factory = session_factory if session_factory is not None else _DefaultAsyncSession
    if factory is None:
        logger.warning("memory_filter: curl_cffi not available — skipping litellm call")
        return ""

    url = f"{api_url}/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0,
    }
    timeout = float(timeout)
    try:
        async with factory(impersonate="chrome120", timeout=timeout) as session:
            resp = await session.post(url, json=payload, headers=headers)
            if resp.status_code != 200:
                body_snippet = resp.text[:300] if resp.text else ""
                logger.warning(
                    "memory_filter: litellm call failed status=%s model=%s body=%s",
                    resp.status_code, model, body_snippet,
                )
                return ""
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return content
    except Exception as e:
        logger.warning("memory_filter: litellm call error: %s", e)
        return ""


def parse_json_list(content: str) -> list:
    """Parse the JSON array of memory strings returned by the LLM.

    Strips markdown fences when present; returns [] on empty / invalid /
    non-list payloads (best effort, never raises). Moved verbatim from the
    parsing tail of the legacy ``Filter._call_litellm``.
    """
    if not content:
        return []
    try:
        content = content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
            content = content.strip()
        parsed = json.loads(content)
        if isinstance(parsed, list):
            logger.info("memory_filter: extracted %d candidate memories", len(parsed))
            return parsed
        logger.warning("memory_filter: litellm returned non-list JSON: %s", type(parsed).__name__)
        return []
    except Exception as e:
        logger.warning("memory_filter: litellm response parse error: %s", e)
        return []


@runtime_checkable
class MemoryStorePort(Protocol):
    """Host memory-store seam.

    The OWUI shell implements this over the in-process ORM; the LibreChat
    adapter will implement it over User Memory. Kernels never import host
    models — the host injects the store.
    """

    async def list_memories(self, user_id: str) -> list:
        """Return existing memories as ``[{"id": ..., "content": ...}, ...]``."""
        ...

    async def add_memory(self, user_id: str, content: str, mtype: str = "") -> None:
        """Store a single memory for the user."""
        ...

    def get_user_settings(self, user_id: str) -> Optional[dict]:
        """Return host-side user settings, or None when unavailable."""
        ...


async def consolidate(existing: list, candidates: list, *, llm_call) -> list:
    """Deduplicate candidates against existing memories via LLM consolidation.

    ``llm_call`` is an async callable ``(messages: list) -> list[str]``.
    Returns the final list of memories to store (new + merged existing).
    On LLM failure, returns candidates as-is (best effort).
    """
    if not candidates:
        return existing
    if not existing:
        return candidates
    messages = build_consolidate_messages(existing, candidates)
    merged = await llm_call(messages)
    if not merged:
        # LLM failed — fall back to candidates only (don't lose new facts)
        return candidates
    return merged


async def extract_and_store(messages: list, user_id, valves, store: MemoryStorePort,
                            *, llm_call=None) -> None:
    """Background extraction loop — fire-and-forget safe: never raises.

    Portable version of the legacy ``Filter._extract_and_store``. The host
    injects a ``MemoryStorePort`` and optionally an ``llm_call`` async
    callable (messages -> list[str]); when ``llm_call`` is None the kernel
    resolves the LiteLLM key and calls ``call_litellm`` +
    ``parse_json_list`` itself using the valve config.
    """
    try:
        # 1. Fetch existing memories
        existing = await store.list_memories(user_id)
        existing_contents = [m.get("content", "") for m in existing if isinstance(m, dict)]

        if llm_call is None:
            async def llm_call(msgs):
                api_key = resolve_litellm_key(valves.litellm_api_key)
                if not api_key:
                    logger.warning("memory_filter: skipping litellm call — no API key resolved")
                    return []
                content = await call_litellm(
                    valves.litellm_api_url, api_key, valves.extraction_model,
                    msgs, valves.litellm_timeout,
                )
                return parse_json_list(content)

        # 2. Extract candidates from recent messages
        identify_msgs = build_identify_messages(messages, valves.messages_to_consider)
        candidates = await llm_call(identify_msgs)

        if not candidates:
            return

        # 3. Consolidate (dedupe against existing)
        final_memories = await consolidate(existing_contents, candidates, llm_call=llm_call)

        # 4. Determine which are truly new (not already in existing by content match)
        existing_set = set(existing_contents)
        new_memories = [m for m in final_memories if m not in existing_set]

        # 5. Respect max_memories cap
        slots = max(0, valves.max_memories - len(existing_contents))
        new_memories = new_memories[:slots]

        # 6. Store new memories via the host store port
        for mem in new_memories:
            await store.add_memory(user_id, mem)

        logger.info("memory_filter: background extraction stored %d memories", len(new_memories))

    except Exception as e:
        logger.warning("memory_filter: background extraction error: %s", e)
