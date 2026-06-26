"""
title: Flashcards
author: Badreddine
description: Stateless flashcard tool for the pédagogue (Al-Tadaruj). Builds a self-contained interactive 3D flip-card HTML session and returns it as an HTMLResponse iframe app. One call, full deck, zero LLM calls after launch.
requirements: fastapi
version: 1.0.0
"""

import json
from typing import Optional, Callable

from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field


class Tools:
    """Flashcard tool exposed to the pédagogue. Stateless: no DB, no persistence."""

    def __init__(self):
        self.valves = self.Valves()

    class Valves(BaseModel):
        priority: int = Field(default=0, description="Tool priority.")
        cards_per_session: int = Field(
            default=10,
            description="Max cards shown in one session. Excess cards are dropped.",
        )
        show_hints: bool = Field(
            default=True,
            description="Enable the hint button when a card has a hint.",
        )

    def start_flashcard_session(
        self,
        deck: list,
        title: str = "",
        __event_emitter__: Optional[Callable] = None,
    ) -> HTMLResponse:
        """Build a self-contained interactive flashcard session and return it as an HTML iframe app.

        Args:
            deck: List of cards. Each card: {"id": str, "front": str, "back": str, "hint": str?}.
                  The LLM constructs this from the concept being validated.
            title: Optional session title shown in the header.

        Returns:
            HTMLResponse: full HTML document (inline CSS+JS) embedded as an iframe by OpenWebUI.
        """
        session_deck = list(deck[: self.valves.cards_per_session])
        # json.dumps doesn't escape < > & by default with ensure_ascii=False.
        # Escape < to \\u003c to neutralize XSS in the embedded JSON (prevents
        # </script> from breaking out of the script tag).
        deck_json = json.dumps(session_deck, ensure_ascii=False).replace("<", "\\u003c")
        title_escaped = json.dumps(title, ensure_ascii=False).replace("<", "\\u003c")
        html = self._render_html(deck_json, title_escaped)
        return HTMLResponse(content=html, headers={"Content-Disposition": "inline"})

    def _render_html(self, deck_json: str, title_json: str) -> str:
        return (
            '<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">'
            '</head><body><script id="deck" type="application/json">'
            f'{deck_json}</script>'
            f'<script>const TITLE={title_json};</script>'
            '<p>placeholder</p></body></html>'
        )
