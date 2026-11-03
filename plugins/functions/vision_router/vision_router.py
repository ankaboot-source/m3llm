# -*- coding: utf-8 -*-
"""
title: Vision Router
description: Route les requêtes contenant des images vers le groupe m3llm-vision
Version: 1.0.0
"""

# ruff: noqa: UP009, UP045
# ^ Inherited from VERBATIM-moved legacy code: frontmatter coding line and
#   OWUI Optional[...] dunder signatures. Task 3 moves code UNCHANGED by
#   design (issue #244 P1.2 / AC-3).

import os as _os
import sys as _sys
from typing import Optional

from pydantic import BaseModel, Field

# The kernel lives beside this shell. OpenWebUI loads this file standalone
# (spec_from_file_location), pytest imports it as a package module, and the
# gardener tool imports it via the repo-root namespace path — make the
# kernel import work in all three loading styles.
_KERNEL_DIR = _os.path.dirname(_os.path.abspath(__file__))
if _KERNEL_DIR not in _sys.path:
    _sys.path.insert(0, _KERNEL_DIR)

from vision_router_kernel import (
    has_image_content,
    maybe_rewrite_model,
)

# Backwards-compatible underscore alias (moved name re-export).
_has_image_content = has_image_content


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
        maybe_rewrite_model(
            body,
            enabled=self.valves.enabled,
            vision_model=self.valves.vision_model,
        )
        return body
