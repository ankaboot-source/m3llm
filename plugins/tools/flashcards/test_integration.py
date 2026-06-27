"""Integration smoke tests for flashcards plugin (multiple-choice)."""

from flashcards import Tools


class TestIntegrationSmoke:
    """End-to-end smoke tests — verifies the plugin imports and renders."""

    def setup_method(self):
        self.tools = Tools()
        self.deck = [
            {
                "id": "a",
                "front": "F",
                "options": ["A", "B"],
                "correct_index": 0,
            },
        ]

    def test_import_plugin(self):
        """Plugin is importable as a module."""
        from flashcards import Tools  # noqa: F811
        assert Tools is not None

    async def test_minimal_deck_renders(self):
        """A 1-card deck returns valid HTML containing the front text."""
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "<!DOCTYPE html>" in body
        assert "F" in body

    async def test_brand_colors_present(self):
        """Brand palette colors appear in the CSS output."""
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "#fff8ed" in body  # Floral White
        assert "#3d2b20" in body  # Dark Coffee

    async def test_options_container_present(self):
        """Multiple-choice options container is present in the HTML."""
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert 'id="options"' in body

    async def test_no_external_cdn(self):
        """No external CDN dependencies — self-contained, offline."""
        body = (await self.tools.start_flashcard_session(self.deck)).body.decode("utf-8")
        assert "esm.sh" not in body
        assert "supermemo" not in body