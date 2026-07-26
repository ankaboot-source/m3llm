"""
Unit tests for the Diagrams plugin (Mermaid diagram generation only).

These tests do NOT hit the network — the Diagrams tool is pure string/HTML.
The goal is to validate the tool surface, the text/embed mode selection,
and the HTML escaping behavior.
"""

import json
import pytest

import diagrams.diagrams as eng


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def tools():
    """Fresh Tools() instance with default valves."""
    return eng.Tools()


# ---------------------------------------------------------------------------
# generate_schematic
# ---------------------------------------------------------------------------

class TestGenerateSchematic:
    def setup_method(self):
        self.tools = eng.Tools()

    @pytest.mark.asyncio
    async def test_requires_code(self):
        out = await self.tools.generate_schematic("")
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_text_mode_returns_markdown_block(self):
        out = await self.tools.generate_schematic(
            "sequenceDiagram\n  A->>B: hi", mode="text"
        )
        assert isinstance(out, str)
        assert "```mermaid" in out
        assert "sequenceDiagram" in out

    @pytest.mark.asyncio
    async def test_auto_defaults_to_text_mode(self):
        # Default mode is "text", so "auto" (resolved via valve) returns text.
        out = await self.tools.generate_schematic("graph TD\n  A-->B", mode="auto")
        assert isinstance(out, str)
        assert "```mermaid" in out

    @pytest.mark.asyncio
    async def test_embed_mode_returns_htmlresponse_when_fastapi_present(self):
        # Only run this assertion if fastapi is importable in the test env.
        if eng.HTMLResponse is None:
            pytest.skip("fastapi not installed in test environment")
        out = await self.tools.generate_schematic(
            "sequenceDiagram\n  A->>B: hi", mode="embed"
        )
        # HTMLResponse instance.
        assert hasattr(out, "body") or hasattr(out, "content")
        body = bytes(getattr(out, "body", b"") or getattr(out, "content", b""))
        assert b"mermaid" in body.lower()
        assert b"cdn.jsdelivr.net" in body

    @pytest.mark.asyncio
    async def test_embed_escapes_script_close(self):
        if eng.HTMLResponse is None:
            pytest.skip("fastapi not installed in test environment")
        out = await self.tools.generate_schematic(
            "graph TD\n  A-->B</script>", mode="embed"
        )
        body = bytes(getattr(out, "body", b"") or getattr(out, "content", b""))
        # The </script> sequence must not appear verbatim inside the mermaid
        # div (it is escaped to <\/ so it cannot break out of the page).
        mermaid_div = body.split(b"<div class=\"mermaid\">")[1].split(b"</div>")[0]
        assert b"</script>" not in mermaid_div
        # The dangerous sequence is broken up.
        assert b"<\\/" in body


# ---------------------------------------------------------------------------
# Valves defaults
# ---------------------------------------------------------------------------

class TestValves:
    def test_default_mode_valve_text(self):
        # default_mode must be "text" so auto-mode returns a native markdown
        # block (no CDN dependency for the common case).
        assert eng.Tools().valves.default_mode == "text"

    def test_allow_external_cdn_valve_default_true(self):
        assert eng.Tools().valves.allow_external_cdn is True


# ---------------------------------------------------------------------------
# Mode resolution
# ---------------------------------------------------------------------------

class TestModeResolution:
    def setup_method(self):
        self.tools = eng.Tools()

    @pytest.mark.asyncio
    async def test_empty_mode_uses_default_valve(self):
        # No mode arg => resolve via valves.default_mode.
        self.tools.valves.default_mode = "embed"
        if eng.HTMLResponse is None:
            pytest.skip("fastapi not installed in test environment")
        out = await self.tools.generate_schematic("graph TD\n  A-->B")
        # default_mode="embed" + cdn allowed => HTMLResponse.
        assert hasattr(out, "body") or hasattr(out, "content")

    @pytest.mark.asyncio
    async def test_explicit_embed_mode_works(self):
        if eng.HTMLResponse is None:
            pytest.skip("fastapi not installed in test environment")
        out = await self.tools.generate_schematic(
            "graph TD\n  A-->B", mode="embed"
        )
        assert hasattr(out, "body") or hasattr(out, "content")
        body = bytes(getattr(out, "body", b"") or getattr(out, "content", b""))
        assert b"mermaid" in body.lower()
