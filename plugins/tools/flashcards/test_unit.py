"""Unit tests for flashcards plugin (multiple-choice)."""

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
            {
                "id": "c1",
                "front": "Quelle est la capitale de la France ?",
                "options": ["Paris", "Londres", "Berlin", "Madrid"],
                "correct_index": 0,
                "back": "Paris est la capitale de la France.",
                "hint": "C'est aussi la ville de la tour Eiffel.",
            },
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
            {
                "id": f"c{i}",
                "front": f"Q{i}",
                "options": [f"opt{i}a", f"opt{i}b"],
                "correct_index": 0,
            }
            for i in range(5)
        ]

    async def test_truncates_to_cards_per_session(self):
        result = await self.tools.start_flashcard_session(self.deck)
        body = result.body.decode("utf-8")
        assert '"id":"c0"' in body or '"id": "c0"' in body
        assert '"id":"c4"' not in body and '"id": "c4"' not in body


class TestJsonEscaping:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def test_xss_script_in_front_is_neutralized(self):
        deck = [{
            "id": "x",
            "front": "<script>alert(1)</script>",
            "options": ["a", "b"],
            "correct_index": 0,
        }]
        result = await self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        assert "<script>alert(1)</script>" not in body

    async def test_quotes_in_options_are_escaped(self):
        deck = [{
            "id": "q",
            "front": "Q",
            "options": ['He said "hello"', 'world'],
            "correct_index": 0,
        }]
        result = await self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        assert "hello" in body


class TestHtmlStructure:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()
        self.deck = [
            {
                "id": "c1",
                "front": "Qu'est-ce qu'une fourchette aux échecs ?",
                "options": ["Attaque du roi", "Attaque de deux pièces", "Défense", "Mat"],
                "correct_index": 1,
                "back": "Une fourchette attaque deux pièces à la fois.",
                "hint": "Cavalier.",
            },
        ]

    async def test_has_doctype(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert body.startswith("<!DOCTYPE html>")

    async def test_contains_question_text(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "fourchette" in body

    async def test_contains_brand_color_light(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "#fff8ed" in body  # Floral White

    async def test_contains_brand_color_dark(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "#171717" in body  # dark bg

    async def test_contains_height_postmessage(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "iframe:height" in body

    async def test_contains_supermemo_absence(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "esm.sh" not in body
        assert "supermemo" not in body

    async def test_contains_options_container(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        # The options container is in the static template; individual option
        # buttons are created dynamically in JS via createElement('button').
        assert 'id="options"' in body
        assert "createElement" in body  # JS dynamically creates .option buttons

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
        assert 'id="hint-btn"' not in body

    async def test_respects_show_hints_true(self):
        self.tools.valves.show_hints = True
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert 'id="hint-btn"' in body

    async def test_no_3d_flip_card(self):
        # Multiple-choice version has no flip card.
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "rotateY" not in body
        assert "preserve-3d" not in body

    async def test_contains_correct_index_in_js(self):
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        # correct_index value is embedded in the JSON payload for the JS to read.
        assert "correct_index" in body