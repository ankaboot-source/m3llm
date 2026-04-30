"""
Integration tests for SciSearch plugin
Tests full workflows with real APIs
"""

import pytest
import subprocess


class TestScimeshInstallation:
    def test_scimesh_available(self):
        try:
            subprocess.run(["scimesh", "--version"], capture_output=True, timeout=5)
        except FileNotFoundError:
            pytest.skip("scimesh not installed")


class TestSearchPapers:
    @pytest.fixture(autouse=True)
    def setup(self):
        from scisearch import Tools
        self.tools = Tools()
        self.tools.valves.use_scimesh = False

    def test_search_tunisia(self):
        import asyncio
        result = asyncio.run(self.tools.search_papers("Tunisia", providers="openalex,arxiv", max_results=5))
        assert result
        import json
        data = json.loads(result)
        assert len(data) > 0
        assert all(r.get("title") for r in data)

    def test_search_arxiv_only(self):
        import asyncio
        result = asyncio.run(self.tools.search_papers("machine learning", providers="arxiv", max_results=3))
        import json
        data = json.loads(result)
        assert len(data) > 0
        assert all(r.get("host") == "arXiv" for r in data)


class TestSciHub:
    def test_scihub_url(self):
        from scisearch import Tools
        tools = Tools()
        import asyncio
        result = asyncio.run(tools.get_scihub_url("10.1038/nature14539"))
        import json
        data = json.loads(result)
        assert "sci-hub.africa" in data["scihub_url"]


class TestFullWorkflow:
    @pytest.fixture(autouse=True)
    def setup(self):
        from scisearch import Tools
        self.tools = Tools()
        self.tools.valves.use_scimesh = False

    def test_search_and_get_url(self):
        import asyncio
        result = asyncio.run(self.tools.search_and_download("attention", max_results=3, download_first=False))
        import json
        data = json.loads(result)
        assert "paper" in data or "query" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])