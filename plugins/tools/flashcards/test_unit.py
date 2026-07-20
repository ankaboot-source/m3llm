"""Unit tests for flashcards plugin."""

import re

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
        assert tools.valves.cards_per_session == 50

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
        result = await self.tools.start_flashcards_session(SAMPLE_DECK)
        assert isinstance(result, HTMLResponse)

    async def test_status_code_200(self):
        result = await self.tools.start_flashcards_session(SAMPLE_DECK)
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
        result = await self.tools.start_flashcards_session(self.deck)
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
        result = await self.tools.start_flashcards_session(deck)
        body = result.body.decode("utf-8")
        assert "<script>alert(1)</script>" not in body

    async def test_xss_in_option_is_neutralized(self):
        deck = [{"id": "x", "front": "Q?", "options": ["<img src=x onerror=alert(1)>", "safe"], "correct_index": 1}]
        result = await self.tools.start_flashcards_session(deck)
        body = result.body.decode("utf-8")
        assert "<img src=x onerror=alert(1)>" not in body

    async def test_quotes_in_back_are_escaped(self):
        deck = [{"id": "q", "front": "Q?", "options": ["a", "b"], "correct_index": 0, "back": 'He said "hello"'}]
        result = await self.tools.start_flashcards_session(deck)
        body = result.body.decode("utf-8")
        # json.dumps escapes double quotes, so the back text survives intact
        # without breaking the embedded JSON.
        assert "hello" in body


class TestHtmlStructure:
    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def test_has_doctype(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert body.startswith("<!DOCTYPE html>")

    async def test_contains_question_text(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "fourchette" in body

    async def test_contains_brand_color_light(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "#fff8ed" in body  # Floral White (card face light)

    async def test_contains_brand_color_dark(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "#171717" in body  # dark bg

    async def test_contains_flip_transform(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "rotateY(180deg)" in body

    async def test_contains_preserve_3d(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "preserve-3d" in body

    async def test_contains_backface_visibility(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "backface-visibility" in body

    async def test_contains_height_postmessage(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "iframe:height" in body

    async def test_contains_no_external_cdn(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "esm.sh" not in body
        assert "supermemo" not in body

    async def test_contains_suivant_button(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="next-btn"' in body
        assert "Suivant" in body

    async def test_no_grade_buttons(self):
        # Grade buttons (0-5 confidence) are removed in favor of a single Suivant button.
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "data-grade=" not in body
        assert "Évaluez votre confiance" not in body

    async def test_contains_answers_button(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="answers-btn"' in body
        assert "Voir la correction" in body
        # The old "Recommencer" button is gone
        assert "Recommencer" not in body
        assert 'id="restart-btn"' not in body

    async def test_correction_shows_user_answer_and_status(self):
        # The toggleAllAnswers function must render a full correction:
        # user's answer, correct/wrong status, correct answer, explanation.
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "Votre réponse" in body
        assert "Bonne réponse" in body
        assert "answer-status" in body
        assert "is-correct" in body
        assert "is-wrong" in body
        assert "is-unanswered" in body
        assert "answer-user" in body
        assert "Non répondu" in body

    async def test_contains_send_button(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="send-btn"' in body
        assert "Envoyer les résultats à m3llm" in body

    async def test_contains_postmessage_bridge(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # The sendToModel function must use the OpenWebUI postMessage bridge
        assert "input:prompt:submit" in body
        assert "window.parent.postMessage" in body

    async def test_contains_build_session_summary(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # buildSessionSummary must include score + missed questions for the model
        assert "buildSessionSummary" in body
        assert "Bonnes réponses" in body or "Bonne réponse" in body
        assert "Ma réponse" in body

    async def test_contains_flip_card_structure(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="card-stage"' in body
        assert 'id="card"' in body
        assert 'class="face front"' in body
        assert 'class="face back"' in body

    async def test_contains_result_badge(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="result-badge"' in body

    async def test_contains_answer_reveal_area(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="answer-reveal"' in body

    async def test_contains_explanation_element(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="explanation"' in body

    async def test_contains_progress_bar(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="progress-bar"' in body
        assert 'id="progress-wrap"' in body

    async def test_contains_title_element(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="title"' in body

    async def test_contains_keyboard_hints(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="keyboard-hint"' in body
        # Must mention all major shortcuts (updated for QCM flow without grades)
        assert "choisir" in body
        assert "suivant" in body
        assert "indice" in body
        assert "copier" in body
        # The "R recommencer" shortcut is gone (restart button removed)
        assert "recommencer" not in body
        # Old grade-related shortcuts must be gone
        assert "noter" not in body

    async def test_keyboard_hint_uses_dynamic_max_option_count(self):
        """The footer hint must say '1-N choisir' and update dynamically based on option count."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # Initial placeholder uses N, not a hard-coded 9
        assert "1-N choisir" in body or "1-" in body and "choisir" in body
        # updateKeyboardHint function must exist
        assert "function updateKeyboardHint" in body

    async def test_options_have_number_prefix(self):
        """Each option button must contain a numbered prefix so the user can map keys 1-N."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "option-number" in body
        assert "option-text" in body

    async def test_answer_reveal_shows_option_numbers(self):
        """Correct / user answer labels must include the option number (e.g. 'Réponse correcte (2)')."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "Réponse correcte (" in body
        assert "Votre réponse (" in body

    async def test_iframe_height_reduced_then_increased(self):
        """The iframe height reporter must multiply the natural height by 5/6 (1/3 less then +25%)."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        script_match = re.search(r"<script>\s*\(function\(\) \{(.*?)\}\)\(\);\s*</script>", body, re.DOTALL)
        assert script_match, "IIFE script not found"
        script_body = script_match.group(1)
        assert "natural * 5 / 6" in script_body or "* 5 / 6" in script_body

    async def test_card_area_reduced_by_one_third(self):
        """The card/options area min-height must be reduced by ~1/3 (500px -> 333px)."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "min-height: 333px;" in body
        assert "padding: 11px;" in body
        assert "padding: 7px 10px;" in body
        assert "gap: 5px;" in body

    async def test_results_play_brand_sound(self):
        """The session must play the brand notification sound when showing final results."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "function playBrandSound" in body
        assert "playBrandSound()" in body
        assert "new Audio('/audio/notification.mp3')" in body
        # Must NOT access window.parent.location — throws SecurityError in sandboxed iframe
        assert "window.parent.location" not in body

    async def test_respects_show_hints_false(self):
        self.tools.valves.show_hints = False
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="hint-btn"' not in body

    async def test_respects_show_hints_true(self):
        self.tools.valves.show_hints = True
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert 'id="hint-btn"' in body

    async def test_hint_btn_disabled_when_card_has_no_hint(self):
        """The hint button must be disabled on cards that have no hint field,
        so the user doesn't click a button that does nothing."""
        deck_no_hint = [
            {"id": "x1", "front": "Q?", "options": ["A", "B"], "correct_index": 0},
        ]
        self.tools.valves.show_hints = True
        body = (await self.tools.start_flashcards_session(deck_no_hint)).body.decode("utf-8")
        # The JS showCard() sets hintBtn.disabled = !c.hint — verify the logic is present
        assert "!c.hint" in body

    async def test_contains_correct_index_in_deck(self):
        # The correct_index value should be embedded in the rendered HTML
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert '"correct_index":1' in body or '"correct_index": 1' in body

    async def test_contains_options_in_deck(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # Options array should be present in the embedded JSON
        assert "Attaque du roi" in body
        assert "Attaque de deux pièces" in body

    async def test_embedded_deck_json_is_valid(self):
        """The deck JSON embedded in the HTML must be parseable by JSON.parse in the browser.

        Regression test for the JSON.parse bug where the f-string produced
        `JSON.parse([{...}])` (array literal) instead of `JSON.parse('[{...}]')` (string).
        """
        import json
        import re
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # Extract the DECK assignment from the script
        match = re.search(r"const DECK = (\[.*?\]);", body, re.DOTALL)
        assert match, "const DECK = [...] not found in HTML"
        deck_literal = match.group(1)
        # The literal must be valid JSON (which is also valid JS for an array)
        parsed = json.loads(deck_literal)
        assert isinstance(parsed, list)
        assert len(parsed) == len(SAMPLE_DECK)
        assert parsed[0]["front"] == SAMPLE_DECK[0]["front"]

    async def test_embedded_title_json_is_valid(self):
        """The title JSON embedded in the HTML must be parseable."""
        import json
        import re
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK, title="Test Title")).body.decode("utf-8")
        match = re.search(r'const TITLE = ("[^"]*");', body)
        assert match, "const TITLE = \"...\"; not found in HTML"
        title_literal = match.group(1)
        parsed = json.loads(title_literal)
        assert parsed == "Test Title"

    async def test_no_json_parse_in_script(self):
        """Regression: the script must not call JSON.parse on the deck/title.

        The deck_json and title_json are already valid JSON; embedding them
        directly avoids the f-string quoting bug where JSON.parse received
        an array literal instead of a string.
        """
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # Extract just the IIFE script
        script_match = re.search(r"<script>\s*\(function\(\) \{(.*?)\}\)\(\);\s*</script>", body, re.DOTALL)
        assert script_match, "IIFE script not found"
        script_body = script_match.group(1)
        assert "JSON.parse(" not in script_body, "Script should embed JSON directly, not call JSON.parse"

    async def test_no_raw_closing_script_in_script_body(self):
        """Regression: the IIFE script must not contain a raw </script> token.

        A literal </script> anywhere inside the <script>...</script> block closes
        the script tag prematurely in the HTML parser. Python f-strings interpret
        \\u003c as `<`, so any </script> written in the template becomes a literal
        closing tag in the rendered HTML. Must be written as <\\/script> instead.
        """
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        script_match = re.search(r"<script>\s*\(function\(\) \{(.*?)\}\)\(\);\s*</script>", body, re.DOTALL)
        assert script_match, "IIFE script not found"
        script_body = script_match.group(1)
        assert "</script>" not in script_body.lower(), (
            "Script body contains raw </script> which would close the script tag prematurely"
        )

    async def test_embedded_script_is_valid_javascript(self):
        """Regression: the embedded IIFE must be syntactically valid JS.

        A Python escape sequence inside the f-string (e.g. '\n') can become a
        literal newline in the rendered JS, breaking the script and preventing
        the title/card from rendering. node --check catches these syntax errors.
        """
        import re
        import shutil
        import subprocess

        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        script_match = re.search(r"<script>\s*\(function\(\) \{(.*?)\}\)\(\);\s*</script>", body, re.DOTALL)
        assert script_match, "IIFE script not found"
        script_body = "(function() {\n" + script_match.group(1) + "\n})();\n"

        node = shutil.which("node")
        if not node:
            pytest.skip("node not available")

        result = subprocess.run(
            [node, "--check", "-"],
            input=script_body,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Embedded script has JS syntax error:\n{result.stderr}\n--- script ---\n{script_body[:500]}"


class TestDeckValidation:
    """When the deck is malformed (missing options, invalid correct_index, etc.),
    the plugin must return a JSON error to the LLM (not an HTMLResponse) so the
    model can correct the deck and retry the tool call."""

    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def _err(self, deck):
        """Call the tool and return the JSON error payload as a dict."""
        import json as _json
        result = await self.tools.start_flashcards_session(deck)
        # Error path returns a JSON string, not an HTMLResponse.
        assert isinstance(result, str), "validation error must return JSON string, not HTMLResponse"
        return _json.loads(result)

    async def test_missing_options_renders_error(self):
        deck = [{"id": "x", "front": "Q?", "back": "old format"}]  # no options
        payload = await self._err(deck)
        assert "error" in payload
        assert "errors" in payload
        # Error message should mention the options schema requirement
        joined = payload["error"] + " ".join(payload["errors"])
        assert "options" in joined.lower()

    async def test_old_format_full_deck_renders_error(self):
        # The exact bug report: LLM sent full deck in old {front, back} format
        deck = [
            {"id": "1", "front": "What is X?", "back": "It is Y.", "hint": "Think."},
            {"id": "2", "front": "What is A?", "back": "It is B."},
        ]
        payload = await self._err(deck)
        assert "error" in payload
        # Should mention each problematic card
        joined = " ".join(payload["errors"])
        assert "Carte #1" in joined
        assert "Carte #2" in joined

    async def test_invalid_correct_index_renders_error(self):
        deck = [{"id": "x", "front": "Q?", "options": ["A", "B"], "correct_index": 5}]
        payload = await self._err(deck)
        assert "error" in payload
        joined = payload["error"] + " ".join(payload["errors"])
        assert "correct_index" in joined or "correct" in joined.lower()

    async def test_negative_correct_index_renders_error(self):
        deck = [{"id": "x", "front": "Q?", "options": ["A", "B"], "correct_index": -1}]
        payload = await self._err(deck)
        assert "error" in payload

    async def test_empty_front_renders_error(self):
        deck = [{"id": "x", "front": "", "options": ["A", "B"], "correct_index": 0}]
        payload = await self._err(deck)
        assert "error" in payload
        joined = payload["error"] + " ".join(payload["errors"])
        assert "front" in joined.lower()

    async def test_single_option_renders_error(self):
        deck = [{"id": "x", "front": "Q?", "options": ["only one"], "correct_index": 0}]
        payload = await self._err(deck)
        assert "error" in payload

    async def test_non_dict_card_renders_error(self):
        deck = ["not a dict"]
        payload = await self._err(deck)
        assert "error" in payload

    async def test_string_deck_renders_single_error(self):
        # Regression: LLM sent malformed JSON (e.g. stray `]]`), OpenWebUI passes
        # the raw string. Must NOT report every char as a card error.
        deck = '[{"id": "q1", "front": "Q?", "options": ["A", "B"], "correct_index": 0}]]'
        payload = await self._err(deck)
        assert "error" in payload
        # Single actionable message, not one-per-char
        assert "chaîne" in payload["error"].lower() or "json" in payload["error"].lower()

    async def test_error_payload_xss_safe(self):
        # XSS attempt in deck data must not produce raw <script> in the JSON error
        deck = [{"id": "x", "front": "<script>alert(1)</script>", "options": [], "correct_index": 0}]
        payload = await self._err(deck)
        serialized = str(payload)
        assert "<script>" not in serialized

    async def test_valid_deck_still_renders_session(self):
        # Sanity check: validation doesn't break the happy path
        result = await self.tools.start_flashcards_session(SAMPLE_DECK)
        # Happy path returns an HTMLResponse, not a JSON string
        assert hasattr(result, "body"), "valid deck must return HTMLResponse"
        body = result.body.decode("utf-8")
        assert 'id="card-stage"' in body


class TestMarkdownRendering:
    """The JS must convert inline Markdown (**bold**, *italic*, `code`) to HTML
    before sanitising, so card text renders rich instead of showing raw markers."""

    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def test_mdtohtml_function_exists(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "function mdToHtml" in body

    async def test_mdtohtml_converts_bold(self):
        deck = [{"id": "m", "front": "C'est **méchant**", "options": ["A", "B"], "correct_index": 0}]
        body = (await self.tools.start_flashcards_session(deck)).body.decode("utf-8")
        # The mdToHtml regex for bold must be present
        assert "strong" in body
        assert "\\*\\*" in body or "**" in body  # regex pattern present

    async def test_mdtohtml_converts_italic(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # italic regex pattern present
        assert "<em>" in body

    async def test_mdtohtml_converts_code(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # code regex pattern present
        assert "<code>" in body

    async def test_sanitizehtml_wraps_mdtohtml(self):
        """All sanitizeHtml call sites must now wrap mdToHtml(...)."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # No bare sanitizeHtml( calls should remain — all must be sanitizeHtml(mdToHtml(
        assert "sanitizeHtml(mdToHtml(" in body
        # Count occurrences: should be at least 6 (question, options, correct, user, explanation, hint)
        assert body.count("sanitizeHtml(mdToHtml(") >= 6


class TestTimeTracking:
    """The session must track total time, per-card time, and attempts,
    replacing the misleading 100% score with useful metrics."""

    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def test_formattime_function_exists(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "function formatTime" in body

    async def test_state_has_session_start(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "sessionStart" in body

    async def test_card_state_has_total_time(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "totalTimeMs" in body

    async def test_card_state_has_start_time(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "startTime" in body

    async def test_init_sets_session_start(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "state.sessionStart = Date.now()" in body

    async def test_showcard_sets_start_time(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "c.startTime = Date.now()" in body

    async def test_selectoption_accumulates_time(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "c.totalTimeMs += Date.now() - c.startTime" in body


class TestBackVerdictStripping:
    """The LLM often pre-writes a verdict ("✅ Exact ! ...") in the card back.
    Showing that verbatim on a wrong answer contradicts the ✗ Incorrect badge.
    The plugin must strip leading verdict prefixes from the back before display."""

    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def test_strip_logic_present(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "Exact" in body  # the strip regex references "Exact"
        assert "Incorrect" in body  # also strips "❌ Incorrect"

    async def test_strip_regex_targets_verdict_prefix(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # The regex must strip ✅ Exact, ✓ Correct, and bare "Correct !" prefixes
        assert "✅" in body or "Exact" in body
        assert "Correct" in body
        # Must use case-insensitive flag
        assert "/i" in body


class TestSummaryNoScore:
    """The old percentage score is gone; the summary now shows a merged
    'Questions à réviser' section (cards missed at least once, slowest first)."""

    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def test_no_correctes_text(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # "correctes" was part of the old "X correctes" score line
        assert "correctes" not in body

    async def test_no_percentage_score(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # The old "Score :" percentage line is removed
        assert "Score :" not in body

    async def test_summary_shows_temps_total(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "Temps total" in body

    async def test_summary_shows_questions_a_reviser(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "Questions à réviser" in body

    async def test_summary_no_old_slowest_section(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "Questions les plus lentes" not in body

    async def test_summary_no_old_repeated_section(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "Questions les plus répétées" not in body

    async def test_summary_has_stat_total_class(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "stat-total" in body

    async def test_summary_has_stat_section_class(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "stat-section" in body

    async def test_summary_has_stat_line_class(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "stat-line" in body


class TestMarkdownExport:
    """The copy/paste Markdown export lists only 'Questions à réviser'
    (cards missed at least once, slowest first). It intentionally omits
    correct answers and the card back — every completed card was eventually
    answered correctly, so the back (often '✅ Exact !') is noise."""

    def setup_method(self):
        from flashcards import Tools
        self.tools = Tools()

    async def test_export_has_temps_total(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "**Temps total :**" in body

    async def test_export_has_questions_a_reviser_section(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "## Questions à réviser" in body

    async def test_export_no_old_slowest_section(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "## Questions les plus lentes" not in body

    async def test_export_no_old_repeated_section(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "## Questions les plus répétées" not in body

    async def test_export_no_detail_par_carte_section(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "## Détail par carte" not in body

    async def test_export_no_correct_answer_leak(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # The export (buildMarkdown) must not dump the correct answer or the
        # card back. The live-session flip UI legitimately shows "Réponse
        # correcte", so scope the check to the buildMarkdown function body.
        # Strip JS comments before checking so explanatory comments don't trip it.
        m = re.search(r"function buildMarkdown\(\) \{(.*?)\n  \}", body, re.DOTALL)
        assert m, "buildMarkdown function not found"
        md_fn = re.sub(r"//[^\n]*", "", m.group(1))  # drop // comments
        assert "c.back" not in md_fn, "export must not emit the card back"
        assert "c.options" not in md_fn, "export must not emit the correct option"
        assert "Réponse correcte" not in md_fn

    async def test_export_no_tentatives_label(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        # The old per-card "Tentatives :" label is gone
        assert "- **Tentatives :**" not in body

    async def test_export_no_temps_per_card_label(self):
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "- **Temps :**" not in body

    async def test_export_no_mastered_field(self):
        """The buildMarkdown function must not reference the old `mastered` field."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        m = re.search(r"function buildMarkdown\(\) \{(.*?)\n  \}", body, re.DOTALL)
        assert m, "buildMarkdown function not found"
        assert "mastered" not in m.group(1)