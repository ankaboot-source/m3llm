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

    async def test_returns_htmlresponse(self):
        result = await self.tools.start_flashcard_session(self.deck)
        assert isinstance(result, HTMLResponse)

    async def test_status_code_200(self):
        result = await self.tools.start_flashcard_session(self.deck)
        assert result.status_code == 200


class TestDeckTruncation:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()
        self.tools.valves.cards_per_session = 2
        self.deck = [
            {"id": f"c{i}", "front": f"Q{i}", "back": f"A{i}"} for i in range(5)
        ]

    async def test_truncates_to_cards_per_session(self):
        result = await self.tools.start_flashcard_session(self.deck)
        body = result.body.decode("utf-8")
        # Only c0 and c1 should appear; c2/c3/c4 must not.
        assert '"id":"c0"' in body or '"id": "c0"' in body
        assert '"id":"c4"' not in body and '"id": "c4"' not in body


class TestJsonEscaping:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def test_xss_script_in_front_is_neutralized(self):
        deck = [{"id": "x", "front": "<script>alert(1)</script>", "back": "ok"}]
        result = await self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        # The raw <script> tag from the deck must not appear verbatim in the HTML
        # outside of the JSON payload (which is itself escaped). We check that no
        # executable <script> with the alert payload survives in a way the
        # browser would parse as a tag. The JSON payload uses json.dumps which
        # escapes < as \u003c, so the literal "<script>alert(1)</script>" must
        # NOT appear anywhere in body.
        assert "<script>alert(1)</script>" not in body

    async def test_quotes_in_back_are_escaped(self):
        deck = [{"id": "q", "front": "Q", "back": 'He said "hello"'}]
        result = await self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        # json.dumps escapes double quotes, so the back text survives intact
        # without breaking the embedded JSON.
        assert "hello" in body


class TestHtmlStructure:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()
        self.deck = [
            {"id": "c1", "front": "Qu'est-ce qu'une fourchette ?", "back": "Attaque de deux pièces.", "hint": "Cavalier."},
        ]

    async def test_has_doctype(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert body.startswith("<!DOCTYPE html>")

    async def test_contains_card_front_text(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "fourchette" in body

    async def test_contains_brand_color_light(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "#fff8ed" in body  # Floral White (card face light)

    async def test_contains_brand_color_dark(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "#171717" in body  # dark bg

    async def test_contains_flip_transform(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "rotateY(180deg)" in body

    async def test_contains_height_postmessage(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "iframe:height" in body

    async def test_contains_supermemo_absence(self):
        # No external CDN dependency — self-contained.
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "esm.sh" not in body
        assert "supermemo" not in body

    async def test_contains_grade_buttons_0_to_5(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        for g in range(6):
            assert f'data-grade="{g}"' in body

    async def test_contains_export_button(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "Exporter" in body

    async def test_contains_restart_button(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "Recommencer" in body

    async def test_respects_show_hints_false(self):
        self.tools.valves.show_hints = False
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        # When hints are disabled, the hint button must not be rendered.
        # The deck still carries the hint field, but the UI flag is off.
        assert 'id="hint-btn"' not in body

    async def test_respects_show_hints_true(self):
        self.tools.valves.show_hints = True
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert 'id="hint-btn"' in body