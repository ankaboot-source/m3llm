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


class TestSearchNewsTokenMatching:
    """search_news must tokenize multi-word queries and match token-by-token,
    not as a single contiguous substring. Regression for Arabic queries like
    'كهرباء تونس الجزائر الربط الكهربائي' that returned 0 results."""

    def setup_method(self):
        self.tools = Tools()

    def test_tokenize_query_splits_whitespace(self):
        tokens = self.tools._tokenize_query("كهرباء تونس الجزائر")
        assert tokens == ["كهرباء", "تونس", "الجزائر"]

    def test_tokenize_query_strips_punctuation(self):
        tokens = self.tools._tokenize_query("Tunisie, Algérie !")
        assert tokens == ["tunisie", "algérie"]

    def test_tokenize_query_drops_short_tokens(self):
        # Arabic و (conjunction) and single-char tokens are dropped
        tokens = self.tools._tokenize_query("تونس و الجزائر")
        assert tokens == ["تونس", "الجزائر"]

    def test_tokenize_query_empty(self):
        assert self.tools._tokenize_query("") == []
        assert self.tools._tokenize_query("   ") == []

    def test_score_article_counts_distinct_tokens(self):
        article = {"title": "الربط الكهربائي بين تونس والجزائر", "summary": ""}
        tokens = ["تونس", "الجزائر", "الربط"]
        assert self.tools._score_article(article, tokens) == 3

    def test_score_article_partial_match(self):
        article = {"title": "انقطاع الكهرباء في تونس", "summary": ""}
        tokens = ["كهرباء", "تونس", "الجزائر"]
        # "كهرباء" matches as substring of "الكهرباء" (Arabic prefix ال),
        # "تونس" matches, "الجزائر" does not → score 2.
        assert self.tools._score_article(article, tokens) == 2

    def test_search_news_multi_word_arabic_returns_results(self):
        """Regression: a multi-word Arabic query must not require contiguous
        substring match. With token-based OR fallback, at least one article
        mentioning any token should surface."""
        import asyncio, json
        result = asyncio.run(
            self.tools.search_news("كهرباء تونس", scope="tunisie")
        )
        data = json.loads(result)
        assert data["query"] == "كهرباء تونس"
        # We cannot guarantee live articles, but the search must not crash
        # and must return a well-formed payload.
        assert "count" in data
        assert "articles" in data
        assert isinstance(data["articles"], list)

    def test_search_news_and_match_preferred_over_or(self):
        """When articles exist matching ALL tokens, only those are returned."""
        import asyncio, json
        # "tunisie" is a very common token — AND on a single token == OR
        result = asyncio.run(self.tools.search_news("tunisie", scope="tunisie"))
        data = json.loads(result)
        # Every returned article should contain "tunisie" (AND == OR for 1 token)
        for a in data["articles"]:
            hay = (a.get("title", "") + " " + a.get("summary", "")).lower()
            assert "tunisie" in hay