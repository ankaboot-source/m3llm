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
import os

from curl_cffi import AsyncSession

logger = logging.getLogger("memory_filter")


def _resolve_litellm_key(valve_key: str) -> str:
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

# In-process OpenWebUI imports — the filter runs inside OWUI, so we can
# call the memory routers directly without HTTP or admin tokens.
try:
    from open_webui.models.users import Users
    from open_webui.routers.memories import (
        add_memory,
        AddMemoryForm,
        get_memories,
    )
    OWUI_MEMORY_AVAILABLE = True
except ImportError:
    # Fallback for local dev / tests where open_webui is not importable
    OWUI_MEMORY_AVAILABLE = False
    Users = None
    add_memory = None
    AddMemoryForm = None
    get_memories = None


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
    litellm_api_url: str = Field(
        default="http://litellm:4000",
        description="URL du proxy LiteLLM",
    )
    litellm_api_key: str = Field(
        default="",
        description="Clé API LiteLLM. Si vide, le filtre lit OPENAI_API_KEY puis LITELLM_MASTER_KEY des variables d'environnement du container open-webui.",
    )
    extraction_model: str = Field(
        default="m3llm",
        description="Modèle pour l'extraction (défaut: m3llm). L'appel HTTP passe par LiteLLM qui route vers un upstream distinct — pas de récursion avec le filtre.",
    )
    litellm_timeout: int = Field(
        default=30,
        description="Timeout en secondes pour l'appel LLM d'extraction",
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
        litellm_api_url: str = Field(default="http://litellm:4000", description="URL LiteLLM")
        litellm_api_key: str = Field(default="", description="Clé LiteLLM (si vide: lit OPENAI_API_KEY/LITELLM_MASTER_KEY env)")
        extraction_model: str = Field(default="m3llm", description="Modèle d'extraction (défaut: m3llm)")
        litellm_timeout: int = Field(default=30, description="Timeout LLM en secondes")
        max_memories: int = Field(default=100, description="Max souvenirs par utilisateur")
        priority: int = Field(default=15, description="Priorité du filtre")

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

    async def _fetch_memories(self, user) -> list:
        """Fetch existing memories for the user via in-process OWUI router."""
        if not OWUI_MEMORY_AVAILABLE:
            logger.warning("open_webui memory routers not available — cannot fetch memories")
            return []
        try:
            memories = await get_memories(user=user)
            # memories is a list of Memory objects with .content attribute
            result = []
            for m in memories:
                if hasattr(m, "content"):
                    result.append({"id": getattr(m, "id", None), "content": m.content})
                elif isinstance(m, dict):
                    result.append(m)
            return result
        except Exception as e:
            logger.warning("fetch_memories error: %s", e)
            return []

    async def _post_memory(self, user, content: str) -> bool:
        """Store a single memory via in-process OWUI router."""
        if not OWUI_MEMORY_AVAILABLE:
            logger.warning("open_webui memory routers not available — cannot store memory")
            return False
        try:
            await add_memory(form_data=AddMemoryForm(content=content), user=user)
            return True
        except Exception as e:
            logger.warning("post_memory error: %s", e)
            return False

    async def _call_litellm(self, messages: list) -> list:
        """Call LiteLLM proxy for extraction. Returns parsed JSON list of strings.

        Uses curl_cffi AsyncSession (Chrome impersonation) per project HTTP policy.
        The API key is resolved from the valve or env vars (OPENAI_API_KEY / LITELLM_MASTER_KEY).
        """
        api_key = _resolve_litellm_key(self.valves.litellm_api_key)
        if not api_key:
            logger.warning("memory_filter: skipping litellm call — no API key resolved")
            return []

        url = f"{self.valves.litellm_api_url}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.valves.extraction_model,
            "messages": messages,
            "temperature": 0,
        }
        timeout = float(self.valves.litellm_timeout)
        try:
            async with AsyncSession(impersonate="chrome120", timeout=timeout) as session:
                resp = await session.post(url, json=payload, headers=headers)
                if resp.status_code != 200:
                    body_snippet = resp.text[:300] if resp.text else ""
                    logger.warning(
                        "memory_filter: litellm call failed status=%s model=%s body=%s",
                        resp.status_code, self.valves.extraction_model, body_snippet,
                    )
                    return []
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                # Parse JSON array from content (strip markdown fences if present)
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
            logger.warning("memory_filter: litellm call error: %s", e)
            return []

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

    async def inlet(self, body: dict, __user__: Optional[dict] = None,
                    __metadata__: Optional[dict] = None) -> dict:
        return body

    async def stream(self, event: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        return event

    async def outlet(self, body: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None, __event_emitter__=None) -> dict:
        """Extract and store durable user memories at the Nth interaction."""
        if not self.valves.enabled:
            return body

        # Get user object via in-process OWUI
        user = None
        if isinstance(__user__, dict) and __user__.get("id"):
            if OWUI_MEMORY_AVAILABLE:
                try:
                    user = Users.get_user_by_id(__user__["id"])
                except Exception as e:
                    logger.warning("get_user_by_id failed: %s", e)
        if not user:
            return body

        messages = body.get("messages", [])
        count = self._count_user_turns(messages)

        if not self._should_extract(count, self.valves.trigger_threshold, self.valves.review_interval):
            return body

        try:
            # 1. Fetch existing memories
            existing = await self._fetch_memories(user=user)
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

            # 6. Store new memories via in-process router
            for mem in new_memories:
                await self._post_memory(user=user, content=mem)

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
