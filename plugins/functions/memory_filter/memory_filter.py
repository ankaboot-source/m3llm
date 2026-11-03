# -*- coding: utf-8 -*-
"""
title: Memory Filter
description: Extrait et stocke les faits durables sur l'utilisateur (intérêts, langue, localisation, progression) dans la mémoire native OpenWebUI, au N-ième échange.
Version: 1.0.0
"""

# ruff: noqa: UP009, UP045, BLE001, SIM102
# ^ Inherited from VERBATIM-moved legacy code: frontmatter coding line,
#   OWUI Optional[...] dunder signatures, best-effort blind-except guards,
#   and a legacy nested-if shape. Task 3 moves code UNCHANGED by design
#   (issue #244 P1.2 / AC-3).

import asyncio
import logging
import os as _os
import sys as _sys
from typing import Optional

from curl_cffi import AsyncSession
from pydantic import BaseModel, Field

# The kernel lives beside this shell. OpenWebUI loads this file standalone
# (spec_from_file_location), pytest imports it as a package module — make
# the kernel import work in every loading style.
_KERNEL_DIR = _os.path.dirname(_os.path.abspath(__file__))
if _KERNEL_DIR not in _sys.path:
    _sys.path.insert(0, _KERNEL_DIR)

from memory_filter_kernel import (
    CONSOLIDATE_SYSTEM_PROMPT,
    IDENTIFY_SYSTEM_PROMPT,
    MemoryStorePort,
    build_consolidate_messages,
    build_identify_messages,
    call_litellm,
    consolidate,
    count_user_turns,
    extract_and_store,
    format_messages_for_prompt,
    parse_json_list,
    resolve_litellm_key,
    should_extract,
)

logger = logging.getLogger("memory_filter")

# Underscore aliases — moved names re-exported under their legacy private
# names so internal call sites and existing tests keep working.
_resolve_litellm_key = resolve_litellm_key
_format_messages_for_prompt = format_messages_for_prompt

# Public API preserved 1:1 from the pre-extraction plugin (issue #244
# Task 3): every moved name stays importable from this shell.
__all__ = [
    "CONSOLIDATE_SYSTEM_PROMPT",
    "IDENTIFY_SYSTEM_PROMPT",
    "Filter",
    "MemoryStorePort",
    "OWUIMemoryStore",
    "Valves",
    "build_consolidate_messages",
    "build_identify_messages",
    "call_litellm",
    "consolidate",
    "count_user_turns",
    "extract_and_store",
    "format_messages_for_prompt",
    "parse_json_list",
    "resolve_litellm_key",
    "should_extract",
]

# In-process OpenWebUI imports — the filter runs inside OWUI, so we can
# call the memory routers directly without HTTP or admin tokens.
try:
    from open_webui.models.memories import Memories
    from open_webui.models.users import Users
    OWUI_MEMORY_AVAILABLE = True
except ImportError:
    # Fallback for local dev / tests where open_webui is not importable
    OWUI_MEMORY_AVAILABLE = False
    Users = None
    Memories = None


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
        return count_user_turns(messages)

    def _should_extract(self, count: int, threshold: int, interval: int) -> bool:
        """Decide whether to extract at this user-turn count.

        - Extract at exactly the threshold (first trigger).
        - After threshold, extract every `interval` turns.
        """
        return should_extract(count, threshold, interval)

    def _build_identify_messages(self, messages: list, messages_to_consider: int) -> list:
        """Build the LLM message list for the IDENTIFY extraction call."""
        return build_identify_messages(messages, messages_to_consider)

    def _build_consolidate_messages(self, existing: list, candidates: list) -> list:
        """Build the LLM message list for the CONSOLIDATE dedup call."""
        return build_consolidate_messages(existing, candidates)

    async def _fetch_memories(self, user) -> list:
        """Fetch existing memories for the user via in-process OWUI model."""
        if not OWUI_MEMORY_AVAILABLE:
            logger.warning("open_webui memory model not available — cannot fetch memories")
            return []
        try:
            memories = await Memories.get_memories_by_user_id(user_id=user.id)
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
        """Store a single memory via in-process OWUI model."""
        if not OWUI_MEMORY_AVAILABLE:
            logger.warning("open_webui memory model not available — cannot store memory")
            return False
        try:
            result = await Memories.insert_new_memory(user_id=user.id, content=content)
            return result is not None
        except Exception as e:
            logger.warning("post_memory error: %s", e)
            return False

    async def _call_litellm(self, messages: list) -> list:
        """Call LiteLLM proxy for extraction. Returns parsed JSON list of strings.

        Thin shell over the kernel's ``call_litellm`` (raw HTTP via
        curl_cffi) + ``parse_json_list``. The API key is resolved from the
        valve or env vars (OPENAI_API_KEY / LITELLM_MASTER_KEY).
        ``AsyncSession`` is read from THIS module's namespace at call time
        so the historical monkeypatch seam
        (``memory_filter.memory_filter.AsyncSession``) keeps working.
        """
        api_key = _resolve_litellm_key(self.valves.litellm_api_key)
        if not api_key:
            logger.warning("memory_filter: skipping litellm call — no API key resolved")
            return []

        content = await call_litellm(
            self.valves.litellm_api_url,
            api_key,
            self.valves.extraction_model,
            messages,
            self.valves.litellm_timeout,
            session_factory=AsyncSession,
        )
        return parse_json_list(content)

    async def _consolidate(self, existing: list, candidates: list) -> list:
        """Deduplicate candidates against existing memories via LLM consolidation.

        Returns the final list of memories to store (new + merged existing).
        On LLM failure, returns candidates as-is (best effort).
        """
        return await consolidate(existing, candidates, llm_call=self._call_litellm)

    async def inlet(self, body: dict, __user__: Optional[dict] = None,
                    __metadata__: Optional[dict] = None) -> dict:
        return body

    async def stream(self, event: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        return event

    async def _extract_and_store(self, body: dict, user) -> None:
        """Background extraction task — runs fire-and-forget, never blocks the outlet.

        Extracted from outlet() so the outlet can schedule it via
        asyncio.create_task() and return body immediately. The portable
        loop lives in the kernel (``extract_and_store``); the OWUI ORM
        touchpoints stay in this shell — ``OWUIMemoryStore`` routes the
        ``MemoryStorePort`` calls through ``_fetch_memories`` /
        ``_post_memory`` below.
        """
        await extract_and_store(
            body.get("messages", []),
            getattr(user, "id", None),
            self.valves,
            OWUIMemoryStore(self, user),
            llm_call=self._call_litellm,
        )

    async def outlet(self, body: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None, __event_emitter__=None) -> dict:
        """Extract and store durable user memories at the Nth interaction.

        Fire-and-forget: schedules the extraction as a background task and
        returns body immediately. This guarantees zero UX impact even in
        non-streaming mode — the extraction runs concurrently after the
        response is sent.
        """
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

        # Fire-and-forget: schedule extraction in background, return immediately
        asyncio.create_task(self._extract_and_store(body, user))

        return body


class OWUIMemoryStore:
    """``MemoryStorePort`` implementation over the in-process OWUI ORM.

    Routes through the Filter's ``_fetch_memories`` / ``_post_memory`` so
    every ``open_webui.models.*`` touchpoint remains in this shell and the
    kernel stays host-agnostic.
    """

    def __init__(self, filter_ref: "Filter", user):
        self._filter = filter_ref
        self._user = user

    @property
    def user_id(self):
        return getattr(self._user, "id", None)

    async def list_memories(self, user_id=None) -> list:
        return await self._filter._fetch_memories(user=self._user)

    async def add_memory(self, user_id=None, content: str = "", mtype: str = "") -> None:
        await self._filter._post_memory(user=self._user, content=content)

    def get_user_settings(self, user_id=None) -> Optional[dict]:
        return None
