"""Unit tests for the engineer tool — no network, all HTTP mocked.

Covers: Valves defaults, initialization, OAuth2 token handling, EPO OPS search/biblio
parsing, TIFF→PNG conversion (mocked), CPC browsing (static + live XML), Mermaid
schematic generation, error routing.
"""

import json
import base64
import io
import pytest
from unittest.mock import AsyncMock, MagicMock, Mock, patch


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _clear_response_cache():
    """Clear the module-level response cache so each test gets a fresh state."""
    import engineer.engineer as _mod
    _mod._response_cache.clear()
    yield
    _mod._response_cache.clear()


def _make_async_session(response=None, responses=None, status=200, headers=None, post_response=None):
    """Build a mock AsyncSession whose .get()/.post() return awaitable responses.

    post_response overrides the default token response returned by .post()
    (useful for tests that assert on a specific access_token value).
    """
    session = MagicMock()

    def _build_resp(resp_body, resp_status=status, resp_headers=None):
        r = Mock()
        r.status_code = resp_status
        r.headers = resp_headers or {}
        if isinstance(resp_body, (dict, list)):
            r.json.return_value = resp_body
            r.text = json.dumps(resp_body)
        else:
            r.json.side_effect = ValueError("not json")
            r.text = str(resp_body)
        r.content = resp_body if isinstance(resp_body, bytes) else b""
        r.raise_for_status = Mock()
        return r

    if responses is not None:
        # Sequence of responses for successive calls.
        call_count = {"n": 0}

        async def _get(*args, **kwargs):
            idx = call_count["n"]
            call_count["n"] += 1
            return _build_resp(*responses[idx])

        session.get = AsyncMock(side_effect=_get)
    else:
        session.get = AsyncMock(return_value=_build_resp(response))

    token_body = post_response if post_response is not None else {"access_token": "fake-token", "expires_in": 1200}
    session.post = AsyncMock(return_value=_build_resp(token_body))
    return session


# ---------------------------------------------------------------------------
# Valves & initialization
# ---------------------------------------------------------------------------


class TestToolsValves:
    def test_default_max_results(self):
        from engineer import Tools
        tools = Tools()
        assert tools.valves.max_results == 10

    def test_default_cache_ttl(self):
        from engineer import Tools
        tools = Tools()
        assert tools.valves.cache_ttl == 3600

    def test_default_timeout(self):
        from engineer import Tools
        tools = Tools()
        assert tools.valves.request_timeout == 30

    def test_default_credentials_empty(self):
        from engineer import Tools
        tools = Tools()
        assert tools.valves.epo_consumer_key == ""
        assert tools.valves.epo_consumer_secret == ""


class TestToolsInitialization:
    def test_init(self):
        from engineer import Tools
        tools = Tools()
        assert tools is not None
        assert tools.valves is not None
        assert tools.session is not None
        assert tools.async_session is None  # lazily created
        assert tools._token is None
        assert tools._token_expires_at == 0.0

    def test_get_async_session_creates_once(self):
        from engineer import Tools
        tools = Tools()
        s1 = tools._get_async_session()
        s2 = tools._get_async_session()
        assert s1 is s2


# ---------------------------------------------------------------------------
# OAuth2 token handling
# ---------------------------------------------------------------------------


class TestTokenHandling:
    def setup_method(self):
        from engineer import Tools
        self.tools = Tools()
        self.tools.valves.epo_consumer_key = "ck"
        self.tools.valves.epo_consumer_secret = "cs"

    async def test_get_token_success(self):
        mock_session = _make_async_session(post_response={"access_token": "abc123", "expires_in": 1200})
        with patch.object(self.tools, "_get_async_session", return_value=mock_session):
            token = await self.tools._get_token()
        assert token == "abc123"
        assert self.tools._token == "abc123"
        assert self.tools._token_expires_at > 0

    async def test_get_token_cached(self):
        mock_session = _make_async_session(response={"access_token": "abc123", "expires_in": 1200})
        with patch.object(self.tools, "_get_async_session", return_value=mock_session):
            await self.tools._get_token()
            # Second call should not hit the session again (token cached).
            mock_session.post.reset_mock()
            await self.tools._get_token()
        assert mock_session.post.call_count == 0

    async def test_get_token_no_credentials(self):
        self.tools.valves.epo_consumer_key = ""
        self.tools.valves.epo_consumer_secret = ""
        result = await self.tools._get_token()
        parsed = json.loads(result)
        assert "error" in parsed
        assert "credentials" in parsed["error"].lower()


# ---------------------------------------------------------------------------
# search_patents
# ---------------------------------------------------------------------------


class TestSearchPatents:
    def setup_method(self):
        from engineer import Tools
        self.tools = Tools()
        self.tools.valves.epo_consumer_key = "ck"
        self.tools.valves.epo_consumer_secret = "cs"

    async def test_empty_query_returns_error(self):
        result = await self.tools.search_patents("")
        parsed = json.loads(result)
        assert "error" in parsed

    async def test_search_returns_results(self):
        search_response = {
            "ops:world-patent-data": {
                "ops:search": {
                    "exchange-documents": [
                        {
                            "document": [
                                {
                                    "@attributes": {"country": "EP", "doc-number": "3221665", "kind": "A1"},
                                    "bibliographic-data": {
                                        "invention-title": {"$": "Centrifugal clutch"},
                                        "parties": {
                                            "applicants": {"applicant": [{"applicant-name": {"$": "Bosch"}}]},
                                            "inventors": {"inventor": [{"inventor-name": {"$": "Müller"}}]},
                                        },
                                        "classifications-cpc": {"classification-cpc": [{"text": "F16D43/00"}]},
                                        "dates-of-publication": {"date-of-publication": [{"$": "20170927"}]},
                                    },
                                }
                            ]
                        }
                    ]
                }
            }
        }
        mock_session = _make_async_session(response=search_response)
        with patch.object(self.tools, "_get_async_session", return_value=mock_session), \
             patch.object(self.tools, "_get_token", return_value="fake-token"):
            result = await self.tools.search_patents("centrifugal clutch")
        parsed = json.loads(result)
        assert "results" in parsed
        assert len(parsed["results"]) == 1
        assert parsed["results"][0]["id"] == "EP3221665A1"
        assert parsed["results"][0]["title"] == "Centrifugal clutch"
        assert "Bosch" in parsed["results"][0]["applicants"]

    async def test_search_with_cpc_prefix(self):
        search_response = {"ops:world-patent-data": {"ops:search": {"exchange-documents": []}}}
        mock_session = _make_async_session(response=search_response)
        with patch.object(self.tools, "_get_async_session", return_value=mock_session), \
             patch.object(self.tools, "_get_token", return_value="fake-token"):
            await self.tools.search_patents("clutch", cpc_prefix="F16")
        call_args = mock_session.get.call_args
        params = call_args.kwargs.get("params", {})
        assert "cpc=\"F16\"" in params["q"]

    async def test_search_no_results(self):
        search_response = {"ops:world-patent-data": {"ops:search": {"exchange-documents": []}}}
        mock_session = _make_async_session(response=search_response)
        with patch.object(self.tools, "_get_async_session", return_value=mock_session), \
             patch.object(self.tools, "_get_token", return_value="fake-token"):
            result = await self.tools.search_patents("nonexistent")
        parsed = json.loads(result)
        assert parsed["results"] == []


# ---------------------------------------------------------------------------
# get_patent
# ---------------------------------------------------------------------------


class TestGetPatent:
    def setup_method(self):
        from engineer import Tools
        self.tools = Tools()
        self.tools.valves.epo_consumer_key = "ck"
        self.tools.valves.epo_consumer_secret = "cs"

    async def test_empty_id_returns_error(self):
        result = await self.tools.get_patent("")
        parsed = json.loads(result)
        assert "error" in parsed

    async def test_get_patent_success(self):
        biblio_response = {
            "ops:world-patent-data": {
                "exchange-documents": {
                    "document": {
                        "@attributes": {"country": "EP", "doc-number": "3221665", "kind": "A1"},
                        "bibliographic-data": {
                            "invention-title": {"$": "Centrifugal clutch"},
                            "abstract": {"p": "A clutch device."},
                            "parties": {
                                "applicants": {"applicant": [{"applicant-name": {"$": "Bosch"}}]},
                            },
                        },
                    }
                }
            }
        }
        mock_session = _make_async_session(response=biblio_response)
        with patch.object(self.tools, "_get_async_session", return_value=mock_session), \
             patch.object(self.tools, "_get_token", return_value="fake-token"):
            result = await self.tools.get_patent("EP3221665A1")
        parsed = json.loads(result)
        assert parsed["id"] == "EP3221665A1"
        assert parsed["title"] == "Centrifugal clutch"
        assert parsed["abstract"] == "A clutch device."


# ---------------------------------------------------------------------------
# get_patent_drawing
# ---------------------------------------------------------------------------


class TestGetPatentDrawing:
    def setup_method(self):
        from engineer import Tools
        self.tools = Tools()
        self.tools.valves.epo_consumer_key = "ck"
        self.tools.valves.epo_consumer_secret = "cs"

    async def test_empty_id_returns_error(self):
        result = await self.tools.get_patent_drawing("")
        parsed = json.loads(result)
        assert "error" in parsed

    async def test_drawing_returns_png_data_url(self):
        # Build a tiny valid TIFF in-memory via Pillow, then mock the image fetch to return it.
        from PIL import Image
        tiff_buf = io.BytesIO()
        Image.new("RGB", (4, 4), (255, 0, 0)).save(tiff_buf, format="TIFF")
        tiff_bytes = tiff_buf.getvalue()

        inquiry_response = {
            "ops:world-patent-data": {
                "document-instance": [{"@attributes": {"link": "published-data/images/EP/3221665/A1/fullimage"}}]
            }
        }
        # First call = inquiry (JSON), second call = image fetch (bytes).
        mock_session = MagicMock()
        inquiry_resp = Mock()
        inquiry_resp.status_code = 200
        inquiry_resp.headers = {}
        inquiry_resp.json.return_value = inquiry_response
        image_resp = Mock()
        image_resp.status_code = 200
        image_resp.headers = {}
        image_resp.content = tiff_bytes
        mock_session.get = AsyncMock(side_effect=[inquiry_resp, image_resp])
        with patch.object(self.tools, "_get_async_session", return_value=mock_session), \
             patch.object(self.tools, "_get_token", return_value="fake-token"):
            result = await self.tools.get_patent_drawing("EP3221665A1", 1)
        parsed = json.loads(result)
        assert "image" in parsed
        assert parsed["image"].startswith("data:image/png;base64,")
        assert parsed["patent_id"] == "EP3221665A1"
        assert parsed["drawing_number"] == 1


# ---------------------------------------------------------------------------
# browse_cpc
# ---------------------------------------------------------------------------


class TestBrowseCpc:
    def setup_method(self):
        from engineer import Tools
        self.tools = Tools()
        self.tools.valves.epo_consumer_key = "ck"
        self.tools.valves.epo_consumer_secret = "cs"

    async def test_top_level_sections_no_api(self):
        result = await self.tools.browse_cpc("")
        parsed = json.loads(result)
        assert parsed["prefix"] == ""
        symbols = [e["symbol"] for e in parsed["entries"]]
        assert "A" in symbols and "F" in symbols and "H" in symbols
        # F = mechanical engineering
        f_entry = [e for e in parsed["entries"] if e["symbol"] == "F"][0]
        assert "mechanical" in f_entry["text"].lower()

    async def test_browse_prefix_returns_entries(self):
        # Real EPO CPC XML shape: each <classification-item> wraps a
        # <classification-symbol> and a sibling <class-title> → <title-part>
        # → <text> branch. The <text> is NOT a child of <classification-symbol>.
        cpc_xml = """<?xml version="1.0"?>
        <classification-scheme>
          <classification-item>
            <classification-symbol>F16B</classification-symbol>
            <class-title>
              <title-part>
                <text>Bolts, screws</text>
              </title-part>
            </class-title>
          </classification-item>
          <classification-item>
            <classification-symbol>F16D</classification-symbol>
            <class-title>
              <title-part>
                <text>Clutches</text>
              </title-part>
            </class-title>
          </classification-item>
        </classification-scheme>"""
        mock_session = MagicMock()
        resp = Mock()
        resp.status_code = 200
        resp.headers = {}
        resp.text = cpc_xml
        mock_session.get = AsyncMock(return_value=resp)
        with patch.object(self.tools, "_get_async_session", return_value=mock_session), \
             patch.object(self.tools, "_get_token", return_value="fake-token"):
            result = await self.tools.browse_cpc("F16")
        parsed = json.loads(result)
        assert parsed["prefix"] == "F16"
        assert len(parsed["entries"]) >= 1
        # Regression guard: the descriptive text must be extracted from the
        # sibling <class-title> branch, not left empty (the production bug).
        by_symbol = {e["symbol"]: e["text"] for e in parsed["entries"]}
        assert by_symbol.get("F16B") == "Bolts, screws"
        assert by_symbol.get("F16D") == "Clutches"
        assert all(e["text"] for e in parsed["entries"])


# ---------------------------------------------------------------------------
# generate_schematic
# ---------------------------------------------------------------------------


class TestGenerateSchematic:
    def setup_method(self):
        from engineer import Tools
        self.tools = Tools()

    async def test_sequence_diagram(self):
        spec = json.dumps({
            "title": "Clutch engagement",
            "actors": ["Driver", "Clutch", "Engine"],
            "messages": [
                {"from": "Driver", "to": "Clutch", "text": "presses pedal"},
                {"from": "Clutch", "to": "Engine", "text": "disengages"},
            ],
        })
        result = await self.tools.generate_schematic(spec, "sequence")
        parsed = json.loads(result)
        assert parsed["diagram_type"] == "sequence"
        # Title must be in Mermaid frontmatter, not a bare `title:` line above
        # the diagram type — a bare title line is invalid Mermaid syntax.
        assert parsed["mermaid"].startswith("---\ntitle: Clutch engagement\n---")
        assert "sequenceDiagram" in parsed["mermaid"]
        assert "participant Driver" in parsed["mermaid"]
        assert "Driver ->> Clutch: presses pedal" in parsed["mermaid"]
        # Regression guard: a bare `title:` line before `sequenceDiagram`
        # must never appear (it breaks Mermaid's detectType parser). The
        # only `title:` line allowed is inside the `---` frontmatter block.
        body_after_frontmatter = parsed["mermaid"].split("\n---\n", 1)[1]
        assert "title:" not in body_after_frontmatter
        assert body_after_frontmatter.startswith("sequenceDiagram")

    async def test_sequence_diagram_no_title(self):
        spec = json.dumps({
            "actors": ["A", "B"],
            "messages": [{"from": "A", "to": "B", "text": "hi"}],
        })
        result = await self.tools.generate_schematic(spec, "sequence")
        parsed = json.loads(result)
        assert parsed["mermaid"].startswith("sequenceDiagram")

    async def test_sequence_diagram_sanitizes_newline_and_quote(self):
        # A newline in a label must not inject a new diagram line; a double
        # quote must not break the `"..."` label (Mermaid uses #quot;).
        spec = json.dumps({
            "title": "T\ninjected?",
            "actors": [{"id": "A", "label": 'x"\ny'}],
            "messages": [
                {"from": "A", "to": "B", "text": 'has "quote"\nand newline'},
                # An arbitrary arrow must be rejected (structure control).
                {"from": "A", "to": "B", "text": "ok", "arrow": "->>\nNote over A: injected"},
            ],
        })
        result = await self.tools.generate_schematic(spec, "sequence")
        parsed = json.loads(result)
        m = parsed["mermaid"]
        # The title frontmatter must be exactly 3 lines: `---`, `title: ...`,
        # `---`. A newline in the title must be flattened to a space so it
        # cannot break out of the frontmatter block.
        frontmatter = m.split("\n", 3)[:3]
        assert frontmatter[0] == "---"
        assert frontmatter[1] == "title: T injected?"
        assert frontmatter[2] == "---"
        assert "#quot;" in m  # quote was escaped
        # The injected `Note over` arrow must NOT appear — bad arrow falls
        # back to the default `->>`.
        assert "Note over" not in m
        assert "A ->> B: ok" in m

    async def test_flowchart_diagram_sanitizes_newline_and_quote(self):
        spec = json.dumps({
            "title": "F\ninjected?",
            "nodes": [{"id": "a", "label": 'x"\nflowchart TD\n  evil["injected"]'}],
            "edges": [{"from": "a", "to": "b", "label": 'l"\ninject'}],
        })
        result = await self.tools.generate_schematic(spec, "flowchart")
        parsed = json.loads(result)
        m = parsed["mermaid"]
        # Title frontmatter is a single line; the injected newline is flattened.
        frontmatter = m.split("\n", 3)[:3]
        assert frontmatter[0] == "---"
        assert frontmatter[1] == "title: F injected?"
        assert frontmatter[2] == "---"
        assert "#quot;" in m  # quotes escaped
        # The injected `flowchart TD` and `evil[...]` must NOT become real
        # diagram lines — they are flattened into a single label string.
        # Exactly one line equals the real `flowchart TD` directive.
        body_lines = m.split("\n")[3:]
        assert body_lines[0] == "flowchart TD"
        assert sum(1 for ln in body_lines if ln == "flowchart TD") == 1
        # No injected node line of the form `    evil[...]` exists.
        assert not any(ln.strip().startswith("evil[") for ln in body_lines)

    async def test_flowchart_diagram(self):
        spec = json.dumps({
            "title": "Engine start",
            "nodes": [{"id": "start", "label": "Ignition"}, {"id": "run", "label": "Running"}],
            "edges": [{"from": "start", "to": "run", "label": "fires"}],
        })
        result = await self.tools.generate_schematic(spec, "flowchart")
        parsed = json.loads(result)
        assert parsed["diagram_type"] == "flowchart"
        assert "flowchart TD" in parsed["mermaid"]
        assert 'start["Ignition"]' in parsed["mermaid"]
        assert "start -->|fires| run" in parsed["mermaid"]

    async def test_flowchart_labeled_edges_no_double_pipe(self):
        # Regression guard: every allowlisted flow arrow must render a labeled
        # edge with a single `|label|` — never `||label|` (double pipe), which
        # Mermaid rejects with a parse error.
        from engineer.engineer import _MERMAID_FLOW_ARROWS
        for arrow in sorted(_MERMAID_FLOW_ARROWS):
            spec = json.dumps({
                "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                "edges": [{"from": "a", "to": "b", "label": "lbl", "arrow": arrow}],
            })
            result = await self.tools.generate_schematic(spec, "flowchart")
            parsed = json.loads(result)
            m = parsed["mermaid"]
            assert "||" not in m, f"double pipe in output for arrow {arrow!r}: {m!r}"
            # The edge line must contain the arrow followed by |lbl|.
            assert f"a {arrow}|lbl| b" in m

    async def test_sequence_skips_empty_participants(self):
        # Regression guard: a message with an empty `from` or `to` must be
        # skipped — Mermaid refuses to render a sequenceDiagram with an empty
        # participant id on either side of the arrow.
        spec = json.dumps({
            "actors": ["A", "B"],
            "messages": [
                {"from": "", "to": "B", "text": "no source"},
                {"from": "A", "to": "", "text": "no dest"},
                {"from": "A", "to": "B", "text": "ok"},
            ],
        })
        result = await self.tools.generate_schematic(spec, "sequence")
        parsed = json.loads(result)
        m = parsed["mermaid"]
        assert "A ->> B: ok" in m
        assert "no source" not in m
        assert "no dest" not in m

    async def test_flowchart_skips_empty_nodes(self):
        # Regression guard: an edge with an empty `from` or `to` must be
        # skipped — Mermaid refuses to render a flowchart with an empty node id.
        spec = json.dumps({
            "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
            "edges": [
                {"from": "", "to": "b", "label": "no source"},
                {"from": "a", "to": "", "label": "no dest"},
                {"from": "a", "to": "b", "label": "ok"},
            ],
        })
        result = await self.tools.generate_schematic(spec, "flowchart")
        parsed = json.loads(result)
        m = parsed["mermaid"]
        assert "a -->|ok| b" in m
        assert "no source" not in m
        assert "no dest" not in m

    async def test_invalid_diagram_type(self):
        result = await self.tools.generate_schematic("{}", "radial")
        parsed = json.loads(result)
        assert "error" in parsed

    async def test_invalid_json_spec(self):
        result = await self.tools.generate_schematic("not json", "sequence")
        parsed = json.loads(result)
        assert "error" in parsed

    async def test_accepts_dict_spec(self):
        result = await self.tools.generate_schematic({"actors": ["A"], "messages": []}, "sequence")
        parsed = json.loads(result)
        assert "mermaid" in parsed


# ---------------------------------------------------------------------------
# Error routing
# ---------------------------------------------------------------------------


class TestErrorRouting:
    def setup_method(self):
        from engineer import Tools
        self.tools = Tools()
        self.tools.valves.epo_consumer_key = "ck"
        self.tools.valves.epo_consumer_secret = "cs"

    async def test_quota_error_returns_error_envelope(self):
        mock_session = MagicMock()
        resp = Mock()
        resp.status_code = 403
        resp.headers = {"X-Rejection-Reason": "RegisteredQuotaPerWeek"}
        resp.text = "forbidden"
        mock_session.get = AsyncMock(return_value=resp)
        with patch.object(self.tools, "_get_async_session", return_value=mock_session), \
             patch.object(self.tools, "_get_token", return_value="fake-token"):
            result = await self.tools.search_patents("test")
        parsed = json.loads(result)
        assert "error" in parsed
        assert "quota" in parsed["error"].lower()

    async def test_404_returns_error_envelope(self):
        mock_session = MagicMock()
        resp = Mock()
        resp.status_code = 404
        resp.headers = {}
        resp.text = "not found"
        mock_session.get = AsyncMock(return_value=resp)
        with patch.object(self.tools, "_get_async_session", return_value=mock_session), \
             patch.object(self.tools, "_get_token", return_value="fake-token"):
            result = await self.tools.get_patent("EP9999999A1")
        parsed = json.loads(result)
        assert "error" in parsed