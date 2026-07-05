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
import aiohttp

logger = logging.getLogger("memory_filter")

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
        litellm_api_url: str = Field(default="http://litellm:4000", description="URL LiteLLM")
        litellm_api_key: str = Field(default="", description="Clé LiteLLM")
        extraction_model: str = Field(default="m3llm", description="Modèle d'extraction (défaut: m3llm)")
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
