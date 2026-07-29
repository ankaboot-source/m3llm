# -*- coding: utf-8 -*-
"""
title: Vision Router
description: Route les requêtes contenant des images vers le groupe m3llm-vision
Version: 1.0.0
"""

from pydantic import BaseModel, Field
from typing import Optional


class Filter:
    class Valves(BaseModel):
        enabled: bool = Field(
            default=True,
            description="Activer le routage des requêtes avec image vers m3llm-vision",
        )
        vision_model: str = Field(
            default="m3llm-vision",
            description="Nom du groupe de modèles vision-capable à utiliser",
        )

    def __init__(self):
        self.valves = self.Valves()
        self.toggle = True

    async def inlet(
        self,
        body: dict,
        __user__: Optional[dict] = None,
        __metadata__: Optional[dict] = None,
    ) -> dict:
        if not self.valves.enabled:
            return body

        # Idempotency: don't rewrite if already targeting the vision model.
        if body.get("model") == self.valves.vision_model:
            return body

        # Only rewrite when the request actually carries an image.
        if not _has_image_content(body.get("messages", [])):
            return body

        body["model"] = self.valves.vision_model
        return body


def _has_image_content(messages: list) -> bool:
    """Return True if any message in *messages* contains an ``image_url``
    content part.

    OpenWebUI sends image uploads as multipart content:
    ``content: [{"type": "text", ...}, {"type": "image_url", "image_url": {"url": "data:..."}}]``
    Text-only messages send ``content`` as a plain string. We check every
    message (not just the latest user turn) so that images in conversation
    history are also detected.
    """
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    return True
    return False
