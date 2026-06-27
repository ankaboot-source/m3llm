"""Unit tests for flashcards plugin."""

import pytest
from fastapi.responses import HTMLResponse


# Sample multiple-choice deck: each card has front (question), options, correct_index, optional back/hint.
SAMPLE_DECK = [
    {
        "id": "c1",
        "front": "Qu'est-ce qu'une fourchette ?",
        "options": ["Attaque du roi", "Attaque de deux pièces", "Défense du pion", " Roque"],
        "correct_index": 1,
        "back": "Une fourchette vise deux pièces simultanément.",
        "hint": "Le cavalier en est capable.",
    },
    {
        "id": "c2",
        "front": "Qu'est-ce que le clouage ?",
        "options": ["Pièce qui protège le roi", "Pièce immobilisée", "Pion passé", "Échec et mat"],
        "correct_index": 1,
        "back": "Le clouage empêche une pièce de bouger car elle en protège une autre derrière.",
        "hint": "Le fou en est souvent victime.",
    },
]

MINIMAL_DECK = [
    {"id": "a", "front": "Q?", "options": ["A", "B"], "correct_index": 0},
]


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

    async def test_returns_htmlresponse(self):
        result = await self.tools.start_flashcard_session(SAMPLE_DECK)
        assert isinstance(result, HTMLResponse)

    async def test_status_code_200(self):
        result = await self.tools.start_flashcard_session(SAMPLE_DECK)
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
                "options": [f"A{i}", f"B{i}"],
                "correct_index": 0,
            }
            for i in range(5)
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
        deck = [{"id": "x", "front": "<script>alert(1)</script>", "options": ["a", "b"], "correct_index": 0}]
        result = await self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        assert "<script>alert(1)</script>" not in body

    async def test_xss_in_option_is_neutralized(self):
        deck = [{"id": "x", "front": "Q?", "options": ["<img src=x onerror=alert(1)>", "safe"], "correct_index": 1}]
        result = await self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        assert "<img src=x onerror=alert(1)>" not in body

    async def test_quotes_in_back_are_escaped(self):
        deck = [{"id": "q", "front": "Q?", "options": ["a", "b"], "correct_index": 0, "back": 'He said "hello"'}]
        result = await self.tools.start_flashcard_session(deck)
        body = result.body.decode("utf-8")
        # json.dumps escapes double quotes, so the back text survives intact
        # without breaking the embedded JSON.
        assert "hello" in body


class TestHtmlStructure:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def test_has_doctype(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert body.startswith("<!DOCTYPE html>")

    async def test_contains_question_text(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "fourchette" in body

    async def test_contains_brand_color_light(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "#fff8ed" in body  # Floral White (card face light)

    async def test_contains_brand_color_dark(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "#171717" in body  # dark bg

    async def test_contains_flip_transform(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "rotateY(180deg)" in body

    async def test_contains_preserve_3d(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "preserve-3d" in body

    async def test_contains_backface_visibility(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "backface-visibility" in body

    async def test_contains_height_postmessage(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "iframe:height" in body

    async def test_contains_no_external_cdn(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "esm.sh" not in body
        assert "supermemo" not in body

    async def test_contains_grade_buttons_0_to_5(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        for g in range(6):
            assert f'data-grade="{g}"' in body

    async def test_contains_export_button(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "Exporter" in body

    async def test_contains_restart_button(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "Recommencer" in body

    async def test_contains_flip_card_structure(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="card-stage"' in body
        assert 'id="card"' in body
        assert 'class="face front"' in body
        assert 'class="face back"' in body

    async def test_contains_result_badge(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="result-badge"' in body

    async def test_contains_answer_reveal_area(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="answer-reveal"' in body

    async def test_contains_explanation_element(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="explanation"' in body

    async def test_contains_progress_bar(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="progress-bar"' in body
        assert 'id="progress-wrap"' in body

    async def test_contains_title_element(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="title"' in body

    async def test_contains_keyboard_hints(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="keyboard-hint"' in body
        # Must mention all major shortcuts
        assert "choisir" in body
        assert "noter" in body
        assert "indice" in body
        assert "recommencer" in body

    async def test_respects_show_hints_false(self):
        self.tools.valves.show_hints = False
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="hint-btn"' not in body

    async def test_respects_show_hints_true(self):
        self.tools.valves.show_hints = True
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="hint-btn"' in body

    async def test_contains_correct_index_in_deck(self):
        # The correct_index value should be embedded in the rendered HTML
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        assert '"correct_index":1' in body or '"correct_index": 1' in body

    async def test_contains_options_in_deck(self):
        body = (await self.tools.start_flashcard_session(SAMPLE_DECK)).body.decode("utf-8")
        # Options array should be present in the embedded JSON
        assert "Attaque du roi" in body
        assert "Attaque de deux pièces" in body