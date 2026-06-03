"""
Unit tests for SciSearch plugin
"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
import subprocess


class TestToolsValves:
    def test_default_mirror(self):
        from scisearch import Tools
        tools = Tools()
        assert tools.valves.scihub_mirror == "https://sci-hub.africa"

    def test_default_providers(self):
        from scisearch import Tools
        tools = Tools()
        assert "openalex" in tools.valves.default_providers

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

    @patch('plugins.tools.scisearch.scisearch.requests.Session.get')
    def test_search_openalex(self, mock_get):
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
        mock_get.return_value = mock_resp

        result = self.tools._search_openalex("test", 5)
        assert len(result) == 1
        assert result[0]["title"] == "Test Paper"
        assert result[0]["authors"][0] == "John Doe"
        assert result[0]["host"] == "Nature"
        assert result[0]["abstract"] == "Test abstract"

    @patch('plugins.tools.scisearch.scisearch.requests.Session.get')
    def test_search_openalex_with_year_filter(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {"results": []}
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        self.tools._search_openalex("test", 5, year_from=2020, year_to=2024)
        call_args = mock_get.call_args
        params = call_args[1]["params"]
        assert params["from_publication_date"] == "2020-01-01"
        assert params["to_publication_date"] == "2024-12-31"

    @patch('plugins.tools.scisearch.scisearch.requests.Session.get')
    def test_search_openalex_year_from_only(self, mock_get):
        mock_resp = Mock()
        mock_resp.json.return_value = {"results": []}
        mock_resp.raise_for_status = Mock()
        mock_get.return_value = mock_resp

        self.tools._search_openalex("test", 5, year_from=2022)
        call_args = mock_get.call_args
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

    def test_format_paper_excludes_no_doi_no_oa(self):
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
        assert self.tools._format_paper(work) is None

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

    @patch('plugins.tools.scisearch.scisearch.requests.Session.get')
    def test_search_openalex_filters_none(self, mock_get):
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
        mock_get.return_value = mock_resp

        result = self.tools._search_openalex("test", 5)
        assert len(result) == 1
        assert result[0]["title"] == "Free"


