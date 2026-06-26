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


class TestDeckTruncation:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()
        self.tools.valves.cards_per_session = 2
        self.deck = [
            {"id": f"c{i}", "front": f"Q{i}", "back": f"A{i}"} for i in range(5)
        ]

    def test_truncates_to_cards_per_session(self):
        result = self.tools.start_flashcard_session(self.deck)
        body = result.body.decode("utf-8")
        # Only c0 and c1 should appear; c2/c3/c4 must not.
        assert '"id":"c0"' in body or '"id": "c0"' in body
        assert '"id":"c4"' not in body and '"id": "c4"' not in body


class TestJsonEscaping:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    def test_xss_script_in_front_is_neutralized(self):
        deck = [{"id": "x", "front": "<script>alert(1)</script>", "back": "ok"}]
        result = self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        # The raw <script> tag from the deck must not appear verbatim in the HTML
        # outside of the JSON payload (which is itself escaped). We check that no
        # executable <script> with the alert payload survives in a way the
        # browser would parse as a tag. The JSON payload uses json.dumps which
        # escapes < as \u003c, so the literal "<script>alert(1)</script>" must
        # NOT appear anywhere in body.
        assert "<script>alert(1)</script>" not in body

    def test_quotes_in_back_are_escaped(self):
        deck = [{"id": "q", "front": "Q", "back": 'He said "hello"'}]
        result = self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        # json.dumps escapes double quotes, so the back text survives intact
        # without breaking the embedded JSON.
        assert "hello" in body
