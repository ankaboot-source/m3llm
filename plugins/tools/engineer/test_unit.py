"""
Unit tests for the Engineer plugin (EPO OPS patent search + Mermaid schematics).

These tests do NOT hit the network — all HTTP calls are mocked with AsyncMock.
The goal is to validate the tool surface, argument handling, parsing logic,
and the Mermaid text/embed fallback behavior.
"""

import json
import time
import pytest
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import engineer.engineer as eng


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _reset_token_cache():
    """Clear the module-level EPO token cache between tests."""
    eng._token_cache.clear()
    yield
    eng._token_cache.clear()


@pytest.fixture
def tools():
    """Fresh Tools() instance with anonymous (no-key) valves."""
    t = eng.Tools()
    # Force a mock async session so _get_async_session never creates a real one.
    t.async_session = MagicMock()
    return t


def _mock_response(json_data=None, status_code=200, content=b""):
    """Build a mock curl_cffi response object."""
    resp = Mock()
    resp.status_code = status_code
    resp.raise_for_status = Mock()
    if json_data is not None:
        resp.json.return_value = json_data
    resp.content = content
    return resp


# ---------------------------------------------------------------------------
# Initialization & Valves
# ---------------------------------------------------------------------------

class TestToolsInitialization:
    def test_init_creates_sync_session(self):
        t = eng.Tools()
        assert t is not None
        assert t.valves is not None
        assert t.session is not None
        # Anonymous by default.
        assert t.valves.epo_consumer_key == ""
        assert t.valves.epo_consumer_secret == ""

    def test_valves_defaults(self):
        t = eng.Tools()
        assert t.valves.default_max_results == 10
        assert t.valves.drawing_format == "png"
        assert t.valves.allow_external_cdn is True
        assert t.valves.request_timeout == 20

    def test_get_async_session_lazy(self):
        t = eng.Tools()
        assert t.async_session is None
        s1 = t._get_async_session()
        assert s1 is not None
        s2 = t._get_async_session()
        # Same instance reused.
        assert s1 is s2


class TestTokenHandling:
    def test_get_token_anonymous_when_no_credentials(self):
        t = eng.Tools()
        # No key/secret => anonymous, no HTTP call.
        assert t._get_token() is None

    def test_auth_headers_empty_when_anonymous(self):
        t = eng.Tools()
        assert t._auth_headers() == {}

    def test_get_token_caches(self):
        t = eng.Tools()
        t.valves.epo_consumer_key = "k"
        t.valves.epo_consumer_secret = "s"
        mock_resp = _mock_response(
            json_data={"access_token": "abc", "expires_in": 3600}
        )
        with patch.object(t.session, "post", return_value=mock_resp) as m:
            tok1 = t._get_token()
            tok2 = t._get_token()
            assert tok1 == "abc"
            assert tok2 == "abc"
            # Token endpoint called only once (cached).
            assert m.call_count == 1

    def test_get_token_sets_content_type_header(self):
        # Regression for issue #210: EPO OPS requires
        # Content-Type: application/x-www-form-urlencoded on the token
        # exchange — without it the endpoint returns 400 "Content type or
        # grant_type payload improperly formed" and the tool silently fell
        # back to anonymous, producing a confusing 403 on the search call.
        t = eng.Tools()
        t.valves.epo_consumer_key = "k"
        t.valves.epo_consumer_secret = "s"
        mock_resp = _mock_response(
            json_data={"access_token": "abc", "expires_in": 1200}
        )
        with patch.object(t.session, "post", return_value=mock_resp) as m:
            t._get_token()
            assert m.call_count == 1
            sent_headers = m.call_args.kwargs.get("headers", {})
            assert sent_headers.get("Content-Type") == "application/x-www-form-urlencoded"

    def test_get_token_records_error_on_exchange_failure(self):
        # When credentials are present but the token exchange fails, the
        # real auth error must be recorded (not silently swallowed) so the
        # caller can surface it instead of a confusing 403.
        t = eng.Tools()
        t.valves.epo_consumer_key = "k"
        t.valves.epo_consumer_secret = "s"
        with patch.object(t.session, "post", side_effect=Exception("HTTP 400 bad creds")):
            tok = t._get_token()
            assert tok is None
            assert t._token_error is not None
            assert "HTTP 400 bad creds" in t._token_error

    def test_get_token_records_error_when_credentials_missing(self):
        # No credentials => a clear "credentials missing" error is recorded
        # so search_patents can report it instead of an empty 403.
        t = eng.Tools()
        tok = t._get_token()
        assert tok is None
        assert t._token_error is not None
        assert "credentials missing" in t._token_error.lower()


class TestLoadFromEnv:
    """Valves.load_from_env() populates empty valves from EPO_OPS_KEY /
    EPO_OPS_SECRET. Existing non-empty valve values take precedence."""

    def test_loads_key_and_secret_from_env(self):
        with patch.dict("os.environ", {"EPO_OPS_KEY": "envkey", "EPO_OPS_SECRET": "envsecret"}):
            t = eng.Tools()
            assert t.valves.epo_consumer_key == "envkey"
            assert t.valves.epo_consumer_secret == "envsecret"

    def test_explicit_valve_takes_precedence_over_env(self):
        # A valve set explicitly (e.g. via the OpenWebUI admin panel) must
        # NOT be overwritten by an env var of the same name.
        with patch.dict("os.environ", {"EPO_OPS_KEY": "envkey", "EPO_OPS_SECRET": "envsecret"}):
            t = eng.Tools()
            t.valves.epo_consumer_key = "panelkey"
            t.valves.epo_consumer_secret = "panelsecret"
            t.valves.load_from_env()
            assert t.valves.epo_consumer_key == "panelkey"
            assert t.valves.epo_consumer_secret == "panelsecret"

    def test_no_env_vars_leaves_valves_empty(self):
        with patch.dict("os.environ", {}, clear=True):
            t = eng.Tools()
            assert t.valves.epo_consumer_key == ""
            assert t.valves.epo_consumer_secret == ""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class TestHelpers:
    def test_normalize_patent_number(self):
        assert eng.Tools._normalize_patent_number("EP 1234 567 A1") == "EP1234567A1"
        assert eng.Tools._normalize_patent_number("us-20180123456-a1") == "us20180123456a1"
        assert eng.Tools._normalize_patent_number("  EP1234567A1  ") == "EP1234567A1"

    def test_split_patent_number_digit_kind_codes(self):
        # Digit-bearing kind codes (A1/B1/B2/A2) are the majority of real
        # patent numbers and must split into cc/num/kind correctly.
        assert eng.Tools._split_patent_number("EP1234567A1") == ("EP", "1234567", "A1")
        assert eng.Tools._split_patent_number("EP1234567B1") == ("EP", "1234567", "B1")
        assert eng.Tools._split_patent_number("EP1234567B2") == ("EP", "1234567", "B2")
        assert eng.Tools._split_patent_number("US20180123456A1") == ("US", "20180123456", "A1")
        assert eng.Tools._split_patent_number("WO2020123456A1") == ("WO", "2020123456", "A1")

    def test_split_patent_number_pure_alpha_kind_code(self):
        # Purely-alphabetic kind codes (rare) still split correctly.
        assert eng.Tools._split_patent_number("EP1234567A") == ("EP", "1234567", "A")

    def test_split_patent_number_no_kind_code(self):
        # No kind code: kind is empty, num is the full rest.
        assert eng.Tools._split_patent_number("EP1234567") == ("EP", "1234567", "")

    def test_extract_text_string(self):
        assert eng.Tools._extract_text("hello") == "hello"

    def test_extract_text_dict_with_dollar(self):
        assert eng.Tools._extract_text({"$": "title"}) == "title"

    def test_extract_text_nested(self):
        node = {"a": {"value": "x"}, "b": ["y", "z"]}
        result = eng.Tools._extract_text(node)
        assert "x" in result and "y" in result and "z" in result

    def test_extract_text_none(self):
        assert eng.Tools._extract_text(None) == ""

    def test_err_format(self):
        out = eng.Tools._err("boom")
        assert json.loads(out) == {"error": "boom"}


# ---------------------------------------------------------------------------
# search_patents
# ---------------------------------------------------------------------------

class TestSearchPatents:
    def setup_method(self):
        self.tools = eng.Tools()
        self.tools.async_session = MagicMock()
        # Provide credentials + a pre-cached token so the success-path tests
        # don't hit the token endpoint. EPO OPS has no anonymous quota (issue
        # #210), so search_patents now requires a valid token. Tests that
        # exercise the no-credentials / token-failure paths override these.
        self.tools.valves.epo_consumer_key = "testkey"
        self.tools.valves.epo_consumer_secret = "testsecret"
        eng._token_cache["testkey"] = ("cachedtoken", time.time() + 3600)

    @pytest.mark.asyncio
    async def test_search_requires_at_least_one_param(self):
        out = await self.tools.search_patents("")
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_search_builds_cql_and_parses(self):
        # Mock the async session.get to return a minimal OPS search response.
        fake = {
            "ops:world-patent-data": {
                "ops:biblio-search": {
                    "ops:search-result": [
                        {
                            "exchange-document": {
                                "@country": "EP",
                                "@doc-number": "1234567",
                                "@kind": "A1",
                                "bibliographic-data": {
                                    "invention-title": {"$": "Lego brick"},
                                    "parties": {
                                        "applicants": {
                                            "applicant": [
                                                {"applicant-name": {"$": "LEO A/S"}}
                                            ]
                                        }
                                    },
                                    "dates-of-publication": {
                                        "date-of-publication": {"$": "20200101"}
                                    },
                                    "classification-cpc": {
                                        "classification-cpc": [
                                            {"classification-symbol": {"$": "A63H9/00"}}
                                        ]
                                    },
                                },
                            }
                        }
                    ]
                }
            }
        }
        resp = _mock_response(json_data=fake)
        self.tools.async_session.get = AsyncMock(return_value=resp)

        out = await self.tools.search_patents("lego brick", max_results=5)
        data = json.loads(out)
        assert data["count"] == 1
        assert data["patents"][0]["number"] == "EP1234567A1"
        assert data["patents"][0]["title"] == "Lego brick"
        assert data["patents"][0]["applicant"] == "LEO A/S"
        assert data["patents"][0]["cpc"] == ["A63H9/00"]

        # Verify the CQL was built correctly.
        call_kwargs = self.tools.async_session.get.call_args.kwargs
        assert "ta=(lego brick)" in call_kwargs["params"]["q"]
        assert call_kwargs["params"]["Range"] == "1-5"

    @pytest.mark.asyncio
    async def test_search_with_filters(self):
        resp = _mock_response(json_data={"ops:world-patent-data": {}})
        self.tools.async_session.get = AsyncMock(return_value=resp)
        await self.tools.search_patents(
            "engine", cpc_class="F16", applicant="Tesla", year_from=2020, year_to=2024
        )
        q = self.tools.async_session.get.call_args.kwargs["params"]["q"]
        assert "ta=(engine)" in q
        assert "cpc=F16" in q
        assert 'pa="Tesla"' in q
        assert "20200101 20241231" in q

    @pytest.mark.asyncio
    async def test_search_hits_correct_ops_endpoint(self):
        # Regression for issue #179: the OPS REST base MUST be
        # /3.2/rest-services (not /3.2/rest, which 404s). Assert the search
        # call targets the versioned rest-services search path.
        resp = _mock_response(json_data={"ops:world-patent-data": {}})
        self.tools.async_session.get = AsyncMock(return_value=resp)
        await self.tools.search_patents("FPV drone quadcopter", max_results=10)
        called_url = self.tools.async_session.get.call_args.args[0]
        assert called_url == eng.OPS_SEARCH
        assert "/3.2/rest-services/published-data/search" in called_url
        assert "/3.2/rest/" not in called_url  # the old 404-causing base

    @pytest.mark.asyncio
    async def test_search_http_error(self):
        resp = Mock()
        resp.raise_for_status.side_effect = Exception("HTTP 500")
        self.tools.async_session.get = AsyncMock(return_value=resp)
        out = await self.tools.search_patents("anything")
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_search_max_results_capped(self):
        resp = _mock_response(json_data={"ops:world-patent-data": {}})
        self.tools.async_session.get = AsyncMock(return_value=resp)
        await self.tools.search_patents("x", max_results=500)
        assert self.tools.async_session.get.call_args.kwargs["params"]["Range"] == "1-100"

    @pytest.mark.asyncio
    async def test_search_surfaces_missing_credentials_error(self):
        # Regression for issue #210: when no EPO OPS credentials are
        # configured, search_patents must return a clear "credentials
        # missing" error instead of letting the request 403 with an empty
        # reason. EPO OPS has no anonymous quota on the search endpoint.
        self.tools.valves.epo_consumer_key = ""
        self.tools.valves.epo_consumer_secret = ""
        out = await self.tools.search_patents("coffee")
        data = json.loads(out)
        assert "error" in data
        assert "credentials missing" in data["error"].lower()
        # The async session must NOT have been called (no point sending a
        # request we know will 403).
        assert not self.tools.async_session.get.called

    @pytest.mark.asyncio
    async def test_search_surfaces_token_exchange_failure(self):
        # Regression for issue #210: when credentials are present but the
        # token exchange fails, search_patents must surface the real auth
        # error instead of a confusing empty 403.
        self.tools.valves.epo_consumer_key = "k"
        self.tools.valves.epo_consumer_secret = "s"
        with patch.object(self.tools.session, "post", side_effect=Exception("HTTP 401 invalid_client")):
            out = await self.tools.search_patents("coffee")
        data = json.loads(out)
        assert "error" in data
        assert "token exchange failed" in data["error"].lower()
        assert "invalid_client" in data["error"]
        assert not self.tools.async_session.get.called


# ---------------------------------------------------------------------------
# get_patent
# ---------------------------------------------------------------------------

class TestGetPatent:
    def setup_method(self):
        self.tools = eng.Tools()
        self.tools.async_session = MagicMock()

    @pytest.mark.asyncio
    async def test_requires_number(self):
        out = await self.tools.get_patent("")
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_biblio_failure_returns_error(self):
        resp = Mock()
        resp.raise_for_status.side_effect = Exception("not found")
        self.tools.async_session.get = AsyncMock(return_value=resp)
        out = await self.tools.get_patent("EP9999999B1")
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_biblio_parsed_and_optional_calls_skipped_on_error(self):
        biblio = {
            "ops:world-patent-data": {
                "exchange-documents": {
                    "exchange-document": {
                        "bibliographic-data": {
                            "invention-title": {"$": "Wing mechanism"},
                            "parties": {
                                "applicants": {"applicant": [
                                    {"applicant-name": {"$": "Airbus"}}
                                ]},
                                "inventors": {"inventor": [
                                    {"inventor-name": {"$": "J. Doe"}}
                                ]},
                            },
                            "dates-of-publication": {"date-of-publication": {"$": "20210101"}},
                            "classification-cpc": {
                                "classification-cpc": [
                                    {"classification-symbol": {"$": "B64C3/00"}}
                                ]
                            },
                        }
                    }
                }
            }
        }
        # abstract + claims endpoints return non-200 (skipped).
        biblio_resp = _mock_response(json_data=biblio)
        not_found = Mock()
        not_found.status_code = 404
        not_found.raise_for_status = Mock(side_effect=Exception("404"))
        self.tools.async_session.get = AsyncMock(
            side_effect=[biblio_resp, not_found, not_found]
        )
        out = await self.tools.get_patent("EP1234567A1", include_claims=True)
        data = json.loads(out)
        assert data["number"] == "EP1234567A1"
        assert data["title"] == "Wing mechanism"
        assert data["applicant"] == "Airbus"
        assert data["inventors"] == ["J. Doe"]
        assert data["cpc"] == ["B64C3/00"]
        # abstract + claims absent because endpoints 404'd.
        assert "abstract" not in data
        assert "claims" not in data


# ---------------------------------------------------------------------------
# get_patent_drawing
# ---------------------------------------------------------------------------

class TestGetPatentDrawing:
    def setup_method(self):
        self.tools = eng.Tools()
        self.tools.async_session = MagicMock()

    @pytest.mark.asyncio
    async def test_requires_number(self):
        out = await self.tools.get_patent_drawing("")
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_rejects_invalid_page(self):
        out = await self.tools.get_patent_drawing("EP1234567A1", page=0)
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_manifest_unavailable_returns_error(self):
        resp = Mock()
        resp.status_code = 404
        self.tools.async_session.get = AsyncMock(return_value=resp)
        out = await self.tools.get_patent_drawing("EP1234567A1")
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_page_out_of_range(self):
        manifest_resp = _mock_response(
            json_data={"ops:world-patent-data": {"document-inquiry": {"inquiry-result": [{"@number-of-pages": 3}]}}}
        )
        self.tools.async_session.get = AsyncMock(return_value=manifest_resp)
        out = await self.tools.get_patent_drawing("EP1234567A1", page=99)
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_tiff_to_png_returns_htmlresponse(self):
        # Build a tiny valid TIFF in-memory with Pillow.
        from PIL import Image
        import io as _io
        buf = _io.BytesIO()
        Image.new("RGB", (4, 4), (255, 255, 255)).save(buf, format="TIFF")
        tiff_bytes = buf.getvalue()

        manifest_resp = _mock_response(
            json_data={"ops:world-patent-data": {"document-inquiry": {"inquiry-result": [{"@number-of-pages": 2}]}}}
        )
        image_resp = _mock_response(content=tiff_bytes)
        self.tools.async_session.get = AsyncMock(
            side_effect=[manifest_resp, image_resp]
        )
        result = await self.tools.get_patent_drawing("EP1234567A1", page=1)
        # In a test context without fastapi, HTMLResponse is None => JSON fallback.
        if hasattr(result, "body"):
            # fastapi present: HTMLResponse object.
            body = result.body if hasattr(result, "body") else getattr(result, "content", b"")
            assert b"data:image/png;base64," in bytes(body)
        else:
            data = json.loads(result)
            assert data["format"] == "png"
            assert data["data_base64"]
            assert data["page"] == 1


# ---------------------------------------------------------------------------
# browse_cpc
# ---------------------------------------------------------------------------

class TestBrowseCpc:
    def setup_method(self):
        self.tools = eng.Tools()
        self.tools.async_session = MagicMock()

    @pytest.mark.asyncio
    async def test_top_level_returns_nine_sections(self):
        out = await self.tools.browse_cpc("")
        data = json.loads(out)
        assert data["code"] == ""
        codes = [c["code"] for c in data["children"]]
        assert set(codes) == {"A", "B", "C", "D", "E", "F", "G", "H", "Y"}
        # F is mechanical engineering.
        f = next(c for c in data["children"] if c["code"] == "F")
        assert "Mechanical" in f["title"]

    @pytest.mark.asyncio
    async def test_rejects_unknown_section(self):
        out = await self.tools.browse_cpc("Z")
        assert "error" in json.loads(out)

    @pytest.mark.asyncio
    async def test_browse_subclass_parses(self):
        fake = {
            "ops:world-patent-data": {
                "classification-cpc": {
                    "classification-cpc": {
                        "classification-symbol": {"$": "F16"},
                        "classification-cpc": [
                            {"classification-symbol": {"$": "F16B"}},
                            {"classification-symbol": {"$": "F16C"}},
                        ],
                    }
                }
            }
        }
        resp = _mock_response(json_data=fake)
        self.tools.async_session.get = AsyncMock(return_value=resp)
        out = await self.tools.browse_cpc("F16")
        data = json.loads(out)
        assert data["code"] == "F16"
        assert data["title"] == "F16"
        codes = [c["code"] for c in data["children"]]
        assert "F16B" in codes and "F16C" in codes

    @pytest.mark.asyncio
    async def test_browse_http_error(self):
        resp = Mock()
        resp.raise_for_status.side_effect = Exception("timeout")
        self.tools.async_session.get = AsyncMock(return_value=resp)
        out = await self.tools.browse_cpc("F")
        assert "error" in json.loads(out)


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
    async def test_auto_falls_back_to_text_when_cdn_disabled(self):
        self.tools.valves.allow_external_cdn = False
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