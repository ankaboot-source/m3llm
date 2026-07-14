import pytest
from tunisian_news import Tools


class TestTunisianNews:
    def setup_method(self):
        self.tools = Tools()

    def test_tools_initialization(self):
        assert self.tools is not None
        assert hasattr(self.tools, 'valves')
        assert hasattr(self.tools, 'session')

    def test_valves_default_values(self):
        assert self.tools.valves.max_articles_per_source == 10
        assert self.tools.valves.timeout_seconds == 8
        assert self.tools.valves.prefer_rss is True

    def test_get_tunisia_news_returns_json(self):
        import asyncio
        result = asyncio.run(self.tools.get_tunisia_news())
        assert isinstance(result, str)
        import json
        data = json.loads(result)
        assert "count" in data
        assert "scope" in data
        assert data["scope"] == "tunisie"

    def test_get_international_news_returns_json(self):
        import asyncio
        result = asyncio.run(self.tools.get_international_news())
        assert isinstance(result, str)
        import json
        data = json.loads(result)
        assert "count" in data
        assert "scope" in data
        assert data["scope"] == "international"

    def test_get_all_news_returns_json(self):
        import asyncio
        result = asyncio.run(self.tools.get_all_news())
        assert isinstance(result, str)
        import json
        data = json.loads(result)
        assert "count" in data
        assert "scope" in data
        assert data["scope"] == "both"
        assert "query" in data

    def test_get_news_by_source_valid_source(self):
        import asyncio
        result = asyncio.run(self.tools.get_news_by_source("webdo"))
        assert isinstance(result, str)
        import json
        data = json.loads(result)
        assert "source" in data

    def test_get_news_by_source_includes_source_url(self):
        import asyncio, json
        result = asyncio.run(self.tools.get_news_by_source("tekiano"))
        data = json.loads(result)
        assert "articles" in data
        for article in data["articles"]:
            assert article.get("source_url"), "Each article must have a source_url"
            assert article.get("url"), "Each article must have a url"

    def test_get_news_by_source_invalid_source(self):
        import asyncio
        result = asyncio.run(self.tools.get_news_by_source("invalid_source"))
        import json
        data = json.loads(result)
        assert "error" in data

    def test_search_news(self):
        import asyncio
        result = asyncio.run(self.tools.search_news("tunisie"))
        assert isinstance(result, str)
        import json
        data = json.loads(result)
        assert "query" in data
        assert data["query"] == "tunisie"

    def test_resolve_url_makes_relative_absolute(self):
        assert self.tools._resolve_url("/article/1", "https://example.com/") == "https://example.com/article/1"
        assert self.tools._resolve_url("article/1", "https://example.com/news") == "https://example.com/article/1"
        assert self.tools._resolve_url("https://other.com/1", "https://example.com/") == "https://other.com/1"
        assert self.tools._resolve_url("", "https://example.com/") == ""
        assert self.tools._resolve_url("mailto:x@y.com", "https://example.com/") == ""
        assert self.tools._resolve_url("javascript:void(0)", "https://example.com/") == ""


class TestSourceAttribution:
    """Integration tests ensuring every article carries url, source_url, and source."""

    def setup_method(self):
        self.tools = Tools()

    def _assert_articles_have_attribution(self, result_json: str):
        import json
        data = json.loads(result_json)
        assert "articles" in data, f"Expected 'articles' key, got: {list(data.keys())}"
        for article in data["articles"]:
            assert article.get("url"), f"Article missing 'url': {article.get('title', '?')}"
            assert article.get("source_url"), f"Article missing 'source_url': {article.get('title', '?')}"
            assert article.get("source"), f"Article missing 'source': {article.get('title', '?')}"
            assert article.get("source_favicon"), f"Article missing 'source_favicon': {article.get('title', '?')}"
            # url must be absolute
            assert article["url"].startswith("http"), f"Article url not absolute: {article['url']}"

    def test_get_tunisia_news_attribution(self):
        import asyncio
        result = asyncio.run(self.tools.get_tunisia_news(max_articles=3))
        self._assert_articles_have_attribution(result)

    def test_get_international_news_attribution(self):
        import asyncio
        result = asyncio.run(self.tools.get_international_news(max_articles=3))
        self._assert_articles_have_attribution(result)

    def test_get_all_news_attribution(self):
        import asyncio
        result = asyncio.run(self.tools.get_all_news(max_articles=3))
        self._assert_articles_have_attribution(result)

    def test_search_news_attribution(self):
        import asyncio
        result = asyncio.run(self.tools.search_news("Tunisie"))
        self._assert_articles_have_attribution(result)


class TestPresentationInstruction:
    """The link-formatting instruction must travel with every article payload
    so the model surfaces clickable source links instead of paraphrasing them away."""

    def setup_method(self):
        self.tools = Tools()

    def _assert_instruction_present(self, result_json: str):
        import json
        data = json.loads(result_json)
        assert "_instruction" in data, f"Missing '_instruction' in payload keys: {list(data.keys())}"
        assert "url" in data["_instruction"].lower()
        assert "source" in data["_instruction"].lower()

    def test_get_news_carries_instruction(self):
        import asyncio
        result = asyncio.run(self.tools.get_news(scope="tunisie", max_articles=2))
        self._assert_instruction_present(result)

    def test_get_news_by_source_carries_instruction(self):
        import asyncio
        result = asyncio.run(self.tools.get_news_by_source("tekiano"))
        self._assert_instruction_present(result)

    def test_search_news_carries_instruction(self):
        import asyncio
        result = asyncio.run(self.tools.search_news("tunisie"))
        self._assert_instruction_present(result)