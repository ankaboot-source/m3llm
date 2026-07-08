"""Integration smoke tests for flashcards plugin."""

from flashcards import Tools


SAMPLE_DECK = [
    {"id": "a", "front": "F", "options": ["x", "y"], "correct_index": 0},
]


class TestIntegrationSmoke:
    """End-to-end smoke tests — verifies the plugin imports and renders."""

    def setup_method(self):
        self.tools = Tools()

    def test_import_plugin(self):
        """Plugin is importable as a module."""
        from flashcards import Tools  # noqa: F811
        assert Tools is not None

    async def test_minimal_deck_renders(self):
        """A 1-card deck returns valid HTML containing the front text."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "<!DOCTYPE html>" in body
        assert "F" in body

    async def test_brand_colors_present(self):
        """Brand palette colors appear in the CSS output."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "#fff8ed" in body  # Floral White
        assert "#3d2b20" in body  # Dark Coffee

    async def test_flip_structure_present(self):
        """3D flip card CSS transforms are present."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "rotateY(180deg)" in body
        assert "preserve-3d" in body

    async def test_no_external_cdn(self):
        """No external CDN dependencies — self-contained, offline."""
        body = (await self.tools.start_flashcards_session(SAMPLE_DECK)).body.decode("utf-8")
        assert "esm.sh" not in body
        assert "supermemo" not in body