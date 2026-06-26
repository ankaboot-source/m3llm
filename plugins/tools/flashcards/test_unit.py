"""Unit tests for flashcards plugin."""

import pytest
from fastapi.responses import HTMLResponse


class TestToolsValves:
    def test_default_cards_per_session(self):
        from flashcards import Tools
        tools = Tools()
        assert tools.valves.cards_per_session == 10

    def test_default_show_hints(self):
        from flashcards import Tools
        tools = Tools()
        assert tools.valves.show_hints is True

    def test_default_priority(self):
        from flashcards import Tools
        tools = Tools()
        assert tools.valves.priority == 0


class TestStartFlashcardSession:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()
        self.deck = [
            {"id": "c1", "front": "Qu'est-ce qu'une fourchette ?", "back": "Attaque de deux pièces.", "hint": "Cavalier."},
            {"id": "c2", "front": "Qu'est-ce que le clouage ?", "back": "Pièce immobilisée.", "hint": "Fou."},
        ]

    def test_returns_htmlresponse(self):
        result = self.tools.start_flashcard_session(self.deck)
        assert isinstance(result, HTMLResponse)

    def test_status_code_200(self):
        result = self.tools.start_flashcard_session(self.deck)
        assert result.status_code == 200
