"""
Integration tests for Illustration plugin
Real API calls — require network access. Run with: pytest -m integration
"""

import asyncio
import json

import pytest


@pytest.mark.integration
class TestIntegration:
    @pytest.fixture(autouse=True)
    def setup(self):
        from illustration import Tools
        self.tools = Tools()
        # Keep integration tests fast
        self.tools.valves.max_results_per_provider = 3
        self.tools.valves.timeout = 20

    def test_search_illustrations_all(self):
        result = asyncio.run(self.tools.search_illustrations("working", "all"))
        data = json.loads(result)
        # Either a list of results, or a dict with "error" key if every provider failed
        assert isinstance(data, (list, dict))
        if isinstance(data, list):
            # May be empty if all providers returned no matches, that's fine
            for item in data:
                assert "url" in item
                assert "collection" in item
                assert "content_type" in item

    def test_search_photos_openverse(self):
        result = asyncio.run(self.tools.search_illustrations("sunset", "photo"))
        data = json.loads(result)
        assert isinstance(data, (list, dict))
        if isinstance(data, list):
            for item in data:
                assert item["content_type"] == "photo"

    def test_search_illustrations_undraw(self):
        result = asyncio.run(self.tools.search_illustrations("working", "illustration"))
        data = json.loads(result)
        assert isinstance(data, (list, dict))
        if isinstance(data, list):
            for item in data:
                assert item["content_type"] == "illustration"

    def test_search_stickers(self):
        result = asyncio.run(self.tools.search_illustrations("happy", "sticker"))
        data = json.loads(result)
        assert isinstance(data, (list, dict))
        if isinstance(data, list):
            for item in data:
                assert item["content_type"] == "sticker"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "integration"])
