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

    async def inlet(self, body: dict, __user__: Optional[dict] = None,
                    __metadata__: Optional[dict] = None) -> dict:
        return body

    async def stream(self, event: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None) -> dict:
        return event

    async def outlet(self, body: dict, __user__: Optional[dict] = None,
                     __metadata__: Optional[dict] = None, __event_emitter__=None) -> dict:
        return body
