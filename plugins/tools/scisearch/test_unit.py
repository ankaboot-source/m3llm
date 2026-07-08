"""
Unit tests for SciSearch plugin
"""

import pytest
import json
from unittest.mock import AsyncMock, Mock, patch, MagicMock
import subprocess


@pytest.fixture(autouse=True)
def _clear_provider_cache():
    """Clear the module-level provider cache so each test gets a fresh mock response."""
    import scisearch.scisearch as _scisearch_mod
    _scisearch_mod._provider_cache.clear()
    yield
    _scisearch_mod._provider_cache.clear()


class TestToolsValves:
    def test_default_mirror(self):
        from scisearch import Tools
        tools = Tools()
        assert tools.valves.scihub_mirror == "https://sci-hub.africa"

    def test_default_providers(self):
        from scisearch import Tools
        tools = Tools()
        assert "openalex" in tools.valves.default_providers
        assert "semantic_scholar" in tools.valves.default_providers
        assert "pubmed" in tools.valves.default_providers

    def test_default_max_results(self):
        from scisearch import Tools
        tools = Tools()
        assert tools.valves.max_results == 10


class TestToolsInitialization:
    def test_init(self):
        from scisearch import Tools
        tools = Tools()
        assert tools is not None
        assert tools.valves is not None
        assert tools.session is not None


class TestSearchOpenAlex:
    def setup_method(self):
        from scisearch import Tools
        self.tools = Tools()

    def _make_async_session(self, response):
        """Build a mock async session whose .get() returns *response* (awaitable)."""
        session = MagicMock()
        session.get = AsyncMock(return_value=response)
        return session

    @patch('scisearch.scisearch.Tools._get_async_session')
    async def test_search_openalex(self, mock_get_session):
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {
                    "doi": "10.1234/test",
                    "title": "Test Paper",
                    "authorships": [{"author": {"display_name": "John Doe"}}],
                    "publication_year": 2023,
                    "open_access": {"is_oa": True, "oa_url": "https://example.com"},
                    "primary_location": {"source": {"display_name": "Nature"}},
                    "abstract_inverted_index": {"Test": [0], "abstract": [1]}
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        mock_get_session.return_value = self._make_async_session(mock_resp)

        result = await self.tools._search_openalex("test", 5)
        assert len(result) == 1
        assert result[0]["title"] == "Test Paper"
        assert result[0]["authors"][0] == "John Doe"
        assert result[0]["host"] == "Nature"
        assert result[0]["abstract"] == "Test abstract"

    @patch('scisearch.scisearch.Tools._get_async_session')
    async def test_search_openalex_with_year_filter(self, mock_get_session):
        mock_resp = Mock()
        mock_resp.json.return_value = {"results": []}
        mock_resp.raise_for_status = Mock()
        mock_session = self._make_async_session(mock_resp)
        mock_get_session.return_value = mock_session

        await self.tools._search_openalex("test", 5, year_from=2020, year_to=2024)
        call_args = mock_session.get.call_args
        params = call_args[1]["params"]
        assert params["from_publication_date"] == "2020-01-01"
        assert params["to_publication_date"] == "2024-12-31"

    @patch('scisearch.scisearch.Tools._get_async_session')
    async def test_search_openalex_year_from_only(self, mock_get_session):
        mock_resp = Mock()
        mock_resp.json.return_value = {"results": []}
        mock_resp.raise_for_status = Mock()
        mock_session = self._make_async_session(mock_resp)
        mock_get_session.return_value = mock_session

        await self.tools._search_openalex("test", 5, year_from=2022)
        call_args = mock_session.get.call_args
        params = call_args[1]["params"]
        assert params["from_publication_date"] == "2022-01-01"
        assert "to_publication_date" not in params


class TestBlacklistAndLinks:
    def setup_method(self):
        from scisearch import Tools
        self.tools = Tools()

    def test_is_blacklisted_paywall(self):
        assert self.tools._is_blacklisted("https://sciencedirect.com/article/123")
        assert self.tools._is_blacklisted("https://www.sciencedirect.com/article/123")
        assert self.tools._is_blacklisted("https://link.springer.com/article/123")
        assert self.tools._is_blacklisted("https://onlinelibrary.wiley.com/doi/123")

    def test_is_blacklisted_safe(self):
        assert not self.tools._is_blacklisted("https://arxiv.org/pdf/2301.00001")
        assert not self.tools._is_blacklisted("https://sci-hub.africa/10.1234/test")
        # Empty URL is treated as blacklisted so papers without links are excluded
        assert self.tools._is_blacklisted("")

    def test_format_paper_no_doi_no_oa_included(self):
        """Papers without DOI or OA URL are now included (like Google Scholar), not excluded."""
        work = {
            "doi": None,
            "title": "Trapped Paper",
            "authorships": [],
            "publication_year": 2020,
            "open_access": {"is_oa": False, "oa_url": None},
            "primary_location": {"source": {"display_name": "Elsevier"}},
            "best_oa_location": None,
            "abstract_inverted_index": None,
            "locations": []
        }
        result = self.tools._format_paper(work)
        assert result is not None
        assert result["title"] == "Trapped Paper"
        assert result["oa_url"] == ""

    def test_format_paper_scihub_when_blacklisted_oa(self):
        work = {
            "doi": "10.1234/test",
            "title": "Paywalled Paper",
            "authorships": [],
            "publication_year": 2020,
            "open_access": {"is_oa": True, "oa_url": "https://sciencedirect.com/article/123"},
            "primary_location": {"source": {"display_name": "ScienceDirect"}},
            "best_oa_location": {"landing_page_url": "https://sciencedirect.com/article/123", "url_for_pdf": None},
            "abstract_inverted_index": None,
            "locations": []
        }
        result = self.tools._format_paper(work)
        assert result is not None
        assert result["oa_url"] == "https://sci-hub.africa/10.1234/test"

    def test_format_paper_keeps_good_oa(self):
        work = {
            "doi": "10.5678/ok",
            "title": "Good OA Paper",
            "authorships": [],
            "publication_year": 2021,
            "open_access": {"is_oa": True, "oa_url": "https://journals.plos.org/plosone/article?id=10.5678/ok"},
            "primary_location": {"source": {"display_name": "PLOS ONE"}},
            "best_oa_location": {"landing_page_url": "https://journals.plos.org/plosone/article?id=10.5678/ok", "url_for_pdf": None},
            "abstract_inverted_index": None,
            "locations": []
        }
        result = self.tools._format_paper(work)
        assert result is not None
        assert "plos.org" in result["oa_url"]

    def test_format_paper_force_arxiv(self):
        work = {
            "doi": "10.9999/arxiv",
            "title": "ArXiv Paper",
            "authorships": [],
            "publication_year": 2022,
            "open_access": {"is_oa": True, "oa_url": "https://arxiv.org/abs/2201.00001"},
            "primary_location": {"source": {"display_name": "arXiv"}},
            "best_oa_location": {"landing_page_url": "https://arxiv.org/abs/2201.00001", "url_for_pdf": None},
            "abstract_inverted_index": None,
            "locations": [{"landing_page_url": "https://arxiv.org/abs/2201.00001"}]
        }
        result = self.tools._format_paper(work)
        assert result is not None
        assert result["oa_url"] == "https://arxiv.org/pdf/2201.00001"

    @patch('scisearch.scisearch.Tools._get_async_session')
    async def test_search_openalex_includes_no_doi(self, mock_get_session):
        """Both papers should be returned — no longer filtered by access status."""
        mock_resp = Mock()
        mock_resp.json.return_value = {
            "results": [
                {
                    "doi": None,
                    "title": "Trapped",
                    "authorships": [],
                    "publication_year": 2020,
                    "open_access": {"is_oa": False, "oa_url": None},
                    "primary_location": {"source": {"display_name": "Elsevier"}},
                    "best_oa_location": None,
                    "abstract_inverted_index": None
                },
                {
                    "doi": "10.1234/ok",
                    "title": "Free",
                    "authorships": [{"author": {"display_name": "Alice"}}],
                    "publication_year": 2021,
                    "open_access": {"is_oa": True, "oa_url": "https://example.com/free.pdf"},
                    "primary_location": {"source": {"display_name": "Good Journal"}},
                    "best_oa_location": {"landing_page_url": "https://example.com/free.pdf", "url_for_pdf": "https://example.com/free.pdf"},
                    "abstract_inverted_index": {"Free": [0], "access": [1]}
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        session = MagicMock()
        session.get = AsyncMock(return_value=mock_resp)
        mock_get_session.return_value = session

        result = await self.tools._search_openalex("test", 5)
        assert len(result) == 2
        titles = [r["title"] for r in result]
        assert "Trapped" in titles
        assert "Free" in titles


class TestSearchSemanticScholar:
    def setup_method(self):
        from scisearch import Tools
        self.tools = Tools()

    @patch('scisearch.scisearch.Tools._get_async_session')
    async def test_search_semantic_scholar(self, mock_get_session):
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "data": [
                {
                    "paperId": "abc123",
                    "title": "Attention Is All You Need",
                    "authors": [{"name": "A. Vaswani"}, {"name": "N. Shazeer"}],
                    "year": 2017,
                    "abstract": "We propose a new architecture...",
                    "openAccessPdf": {"url": "https://arxiv.org/pdf/1706.03762"},
                    "externalIds": {"DOI": "10.5555/3295222.3295349", "ArXiv": "1706.03762"},
                    "venue": "NeurIPS"
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        session = MagicMock()
        session.get = AsyncMock(return_value=mock_resp)
        mock_get_session.return_value = session

        result = await self.tools._search_semantic_scholar("attention", 5)
        assert len(result) == 1
        assert result[0]["title"] == "Attention Is All You Need"
        assert result[0]["doi"] == "10.5555/3295222.3295349"
        assert "arxiv.org/pdf" in result[0]["oa_url"]

    @patch('scisearch.scisearch.Tools._get_async_session')
    async def test_search_semantic_scholar_rate_limited(self, mock_get_session):
        """Should return empty list on 429 (rate limit), not crash."""
        mock_resp = Mock()
        mock_resp.status_code = 429
        session = MagicMock()
        session.get = AsyncMock(return_value=mock_resp)
        mock_get_session.return_value = session

        result = await self.tools._search_semantic_scholar("test", 5)
        assert result == []

    @patch('scisearch.scisearch.Tools._get_async_session')
    async def test_search_semantic_scholar_paywalled_uses_scihub(self, mock_get_session):
        """Paywalled papers should get Sci-Hub URL via DOI."""
        mock_resp = Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "data": [
                {
                    "paperId": "xyz",
                    "title": "Paywalled Paper",
                    "authors": [{"name": "J. Doe"}],
                    "year": 2020,
                    "abstract": None,
                    "openAccessPdf": {"url": ""},
                    "externalIds": {"DOI": "10.1234/paywalled"},
                    "venue": "Nature"
                }
            ]
        }
        mock_resp.raise_for_status = Mock()
        session = MagicMock()
        session.get = AsyncMock(return_value=mock_resp)
        mock_get_session.return_value = session

        result = await self.tools._search_semantic_scholar("test", 5)
        assert len(result) == 1
        assert "sci-hub.africa" in result[0]["oa_url"]
        assert "10.1234/paywalled" in result[0]["oa_url"]


class TestSearchPubMed:
    def setup_method(self):
        from scisearch import Tools
        self.tools = Tools()

    @patch('scisearch.scisearch.Tools._get_async_session')
    async def test_search_pubmed(self, mock_get_session):
        """Two calls: esearch (IDs) then esummary (details)."""
        search_resp = Mock()
        search_resp.json.return_value = {
            "esearchresult": {"idlist": ["12345"]}
        }
        search_resp.raise_for_status = Mock()

        summary_resp = Mock()
        summary_resp.json.return_value = {
            "result": {
                "uids": ["12345"],
                "12345": {
                    "title": "A Medical Paper",
                    "source": "Nature Medicine",
                    "pubdate": "2023 Jan 15",
                    "authors": [{"name": "Smith J"}, {"name": "Doe A"}],
                    "articleids": [{"idtype": "doi", "value": "10.1038/nmed.2023.001"}],
                    "elocationid": "doi: 10.1038/nmed.2023.001"
                }
            }
        }
        summary_resp.raise_for_status = Mock()

        session = MagicMock()
        session.get = AsyncMock(side_effect=[search_resp, summary_resp])
        mock_get_session.return_value = session

        result = await self.tools._search_pubmed("cancer", 5)
        assert len(result) == 1
        assert result[0]["title"] == "A Medical Paper"
        assert result[0]["doi"] == "10.1038/nmed.2023.001"
        assert result[0]["year"] == "2023"
        assert "sci-hub.africa" in result[0]["oa_url"]

    @patch('scisearch.scisearch.Tools._get_async_session')
    async def test_search_pubmed_empty(self, mock_get_session):
        mock_resp = Mock()
        mock_resp.json.return_value = {"esearchresult": {"idlist": []}}
        mock_resp.raise_for_status = Mock()
        session = MagicMock()
        session.get = AsyncMock(return_value=mock_resp)
        mock_get_session.return_value = session

        result = await self.tools._search_pubmed("nonexistent", 5)
        assert result == []


class TestDeduplication:
    def setup_method(self):
        from scisearch import Tools
        self.tools = Tools()

    def test_deduplicate_by_doi(self):
        papers = [
            {"doi": "10.1234/a", "title": "Paper A"},
            {"doi": "10.1234/a", "title": "Paper A Duplicate"},
            {"doi": "10.1234/b", "title": "Paper B"},
        ]
        result = self.tools._deduplicate(papers)
        assert len(result) == 2
        assert result[0]["title"] == "Paper A"
        assert result[1]["title"] == "Paper B"

    def test_deduplicate_by_title(self):
        papers = [
            {"doi": "", "title": "Deep Learning for Medical Imaging"},
            {"doi": "10.5678/x", "title": "Deep Learning for Medical Imaging!"},
        ]
        result = self.tools._deduplicate(papers)
        assert len(result) == 1

    def test_deduplicate_preserves_order(self):
        papers = [
            {"doi": "10.1/a", "title": "First"},
            {"doi": "10.2/b", "title": "Second"},
            {"doi": "10.3/c", "title": "Third"},
        ]
        result = self.tools._deduplicate(papers)
        assert [r["title"] for r in result] == ["First", "Second", "Third"]


class TestInterleave:
    def setup_method(self):
        from scisearch import Tools
        self.tools = Tools()

    def test_interleave_round_robin(self):
        a = [{"title": "A1"}, {"title": "A2"}, {"title": "A3"}]
        b = [{"title": "B1"}, {"title": "B2"}]
        result = self.tools._interleave([a, b])
        titles = [r["title"] for r in result]
        assert titles == ["A1", "B1", "A2", "B2", "A3"]

    def test_interleave_single_provider(self):
        a = [{"title": "A1"}, {"title": "A2"}]
        result = self.tools._interleave([a])
        assert len(result) == 2

    def test_interleave_empty(self):
        result = self.tools._interleave([])
        assert result == []
