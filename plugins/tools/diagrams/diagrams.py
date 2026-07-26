"""
title: Diagrams
author: M3LLM Team
description: Mermaid diagram generator. Draw flowcharts, sequence diagrams, class diagrams, state diagrams, architecture schematics, ER diagrams, Gantt charts, and any Mermaid-supported diagram inline in chat. Use this whenever the user asks to draw/draw/generate/visualize a diagram, schema, schematic, flowchart (diagramme de flux, schéma, organigramme, diagramme de séquence, diagramme de classes, diagramme d'état, architecture), or any visual representation of structure, flow, or relationships. The model writes the Mermaid source; this tool renders it.
requirements: 
version: 1.0.0
"""

from __future__ import annotations

import json
from typing import Union

from pydantic import BaseModel, Field

# OpenWebUI HTMLResponse for rich embeds (Mermaid).
# Imported defensively so unit tests can import the module without fastapi.
try:
    from fastapi.responses import HTMLResponse
except Exception:  # pragma: no cover - fastapi absent in test contexts
    HTMLResponse = None  # type: ignore


class Tools:
    """Mermaid diagram renderer for the m3llm chat.

    Supports all Mermaid diagram types: flowchart/graph, sequenceDiagram,
    classDiagram, stateDiagram-v2, erDiagram, gantt, journey, C4, pie,
    gitGraph, mindmap, timeline, etc.

    Two render modes:
      - text (default): fenced ```mermaid block, rendered natively by OpenWebUI.
      - embed: HTML page with Mermaid CDN, returned as a sandboxed iframe.
    """

    def __init__(self):
        self.valves = self.Valves()

    class Valves(BaseModel):
        allow_external_cdn: bool = Field(
            default=True,
            description="Allow loading the Mermaid CDN script for embedded schematics. If false, schematics fall back to a markdown code block that OpenWebUI renders natively.",
        )
        default_mode: str = Field(
            default="text",
            description="Default render mode: 'text' (fenced ```mermaid block, rendered inline by OpenWebUI) or 'embed' (HTML page with Mermaid CDN, sandboxed iframe). 'text' is preferred — it renders natively and is interactive.",
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _err(msg: str) -> str:
        """Format an error as a JSON string (error_handler filter translates it)."""
        return json.dumps({"error": msg}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Tool: generate_schematic
    # ------------------------------------------------------------------

    async def generate_schematic(
        self,
        mermaid_code: str,
        title: str = "Schematic",
        mode: str = "",
    ) -> Union[str, HTMLResponse]:
        """Render a Mermaid diagram (sequence, flowchart, class, state, etc.).

        OpenWebUI renders fenced ```mermaid blocks natively, so the text mode
        just returns the code in a markdown block for the chat to display.
        Embed mode wraps the code in an HTML page with the Mermaid CDN script
        and returns an HTMLResponse (rendered as a sandboxed iframe).

        Args:
            mermaid_code: Mermaid diagram source, e.g. "sequenceDiagram\\n  A->>B: request".
            title: Diagram title (shown as a caption).
            mode: "embed" (HTML+CDN), "text" (markdown code block), or "auto"
                  (resolved via valves.default_mode). Empty => use default_mode.
                  "auto" is kept for backward compat: it now means
                  "use valves.default_mode" (text by default).

        Returns:
            HTMLResponse (embed) or str (text/markdown).
        """
        if not mermaid_code or not mermaid_code.strip():
            return self._err("generate_schematic: mermaid_code is required.")
        if not mode:
            mode = self.valves.default_mode
        mode = (mode or "auto").lower()
        if mode not in ("embed", "text", "auto"):
            mode = "auto"
        # Resolve "auto" to the configured default mode.
        if mode == "auto":
            mode = self.valves.default_mode
        use_embed = mode == "embed" and self.valves.allow_external_cdn

        if not use_embed or HTMLResponse is None:
            # Text fallback: fenced markdown block (OpenWebUI renders it natively).
            return f"**{title}**\n\n```mermaid\n{mermaid_code.strip()}\n```\n"

        # Embed: HTML page with Mermaid CDN + the diagram source.
        # Escape backticks/</script> in the code to avoid breaking the page.
        safe = mermaid_code.replace("</", "<\\/")
        html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  body {{ margin:0; padding:16px; background:#fff; font-family:system-ui,sans-serif; color:#222; }}
  .caption {{ font-size:13px; color:#666; margin-bottom:8px; }}
  .mermaid {{ background:#fff; }}
</style></head>
<body>
  <div class="caption">{title}</div>
  <div class="mermaid">{safe}</div>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <script>
    mermaid.initialize({{ startOnLoad: true, theme: 'neutral', securityLevel: 'strict' }});
  </script>
</body></html>"""
        return HTMLResponse(
            content=html,
            headers={"Content-Disposition": "inline"},
        )
