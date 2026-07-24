"""Integration tests for the engineer tool against the live EPO OPS API.

These tests are SKIPPED unless EPO OPS credentials are present in the
environment (EPO_CONSUMER_KEY / EPO_CONSUMER_SECRET). Run with:

    EPO_CONSUMER_KEY=... EPO_CONSUMER_SECRET=... pytest plugins/tools/engineer/test_integration.py -s

They exercise the real OAuth2 flow, search, biblio, drawing retrieval, and
CPC browsing against https://ops.epo.org/3.2.
"""

import json
import os
import pytest


def _creds_present() -> bool:
    return bool(os.environ.get("EPO_CONSUMER_KEY") and os.environ.get("EPO_CONSUMER_SECRET"))


pytestmark = pytest.mark.skipif(
    not _creds_present(),
    reason="Set EPO_CONSUMER_KEY and EPO_CONSUMER_SECRET to run EPO OPS integration tests.",
)


@pytest.fixture
def tools_with_creds():
    from engineer import Tools
    t = Tools()
    t.valves.epo_consumer_key = os.environ["EPO_CONSUMER_KEY"]
    t.valves.epo_consumer_secret = os.environ["EPO_CONSUMER_SECRET"]
    t.valves.max_results = 3
    return t


class TestLiveSearchPatents:
    async def test_search_returns_results(self, tools_with_creds):
        result = await tools_with_creds.search_patents("centrifugal clutch")
        parsed = json.loads(result)
        if "error" in parsed:
            pytest.skip(f"EPO OPS unavailable or quota exceeded: {parsed['error']}")
        assert "results" in parsed
        assert isinstance(parsed["results"], list)

    async def test_search_with_cpc_filter(self, tools_with_creds):
        result = await tools_with_creds.search_patents("clutch", cpc_prefix="F16D")
        parsed = json.loads(result)
        if "error" in parsed:
            pytest.skip(f"EPO OPS unavailable or quota exceeded: {parsed['error']}")
        assert "results" in parsed


class TestLiveGetPatent:
    async def test_get_known_patent(self, tools_with_creds):
        # EP3221665A1 is a long-standing published EP application.
        result = await tools_with_creds.get_patent("EP3221665A1")
        parsed = json.loads(result)
        if "error" in parsed:
            pytest.skip(f"EPO OPS unavailable or patent not found: {parsed['error']}")
        assert parsed.get("id") == "EP3221665A1"


class TestLiveGetPatentDrawing:
    async def test_get_drawing_page1(self, tools_with_creds):
        result = await tools_with_creds.get_patent_drawing("EP3221665A1", 1)
        parsed = json.loads(result)
        if "error" in parsed:
            pytest.skip(f"EPO OPS drawing unavailable: {parsed['error']}")
        assert "image" in parsed
        assert parsed["image"].startswith("data:image/png;base64,")


class TestLiveBrowseCpc:
    async def test_browse_f16(self, tools_with_creds):
        result = await tools_with_creds.browse_cpc("F16")
        parsed = json.loads(result)
        if "error" in parsed:
            pytest.skip(f"EPO OPS CPC unavailable: {parsed['error']}")
        assert parsed["prefix"] == "F16"
        assert isinstance(parsed["entries"], list)