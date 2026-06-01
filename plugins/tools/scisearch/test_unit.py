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


class TestSearchArxiv:
    def setup_method(self):
        from scisearch import Tools
        self.tools = Tools()

    @patch('plugins.tools.scisearch.scisearch.requests.Session.get')
    def test_search_arxiv(self, mock_get):
        import xml.etree.ElementTree as ET
        xml_content = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2301.00001v1</id>
    <title>Test ArXiv Paper</title>
    <summary>Abstract text</summary>
    <author><name>Jane Doe</name></author>
    <published>2023-01-15T00:00:00Z</published>
  </entry>
</feed>"""
        mock_resp = Mock()
        mock_resp.content = xml_content.encode()
        mock_get.return_value = mock_resp

        result = self.tools._search_arxiv("test", 5)
        assert len(result) == 1
        assert result[0]["title"] == "Test ArXiv Paper"
        assert result[0]["host"] == "arXiv"


class TestSearchPapers:
    def test_search_with_fallback(self):
        from scisearch import Tools
        tools = Tools()
        tools.valves.use_scimesh = False

        with patch('plugins.tools.scisearch.scisearch.OPENALEX_API', "https://api.openalex.org"):
            with patch.object(tools, '_search_openalex', return_value=[{"title": "Test", "doi": "10.1234", "authors": [], "year": 2023, "open_access": False, "oa_url": "", "host": "Test", "abstract": ""}]):
                import asyncio
                result = asyncio.run(tools.search_papers("test", providers="openalex"))
                
                data = json.loads(result)
                assert len(data) >= 1
                assert any(r.get("title") == "Test" for r in data)


class TestGetScihubUrl:
    def test_get_url_structure(self):
        from scisearch import Tools
        tools = Tools()

        with patch('plugins.tools.scisearch.scisearch.requests.Session.head') as mock_head:
            mock_resp = Mock()
            mock_resp.status_code = 200
            mock_head.return_value = mock_resp

            import asyncio
            result = asyncio.run(tools.get_scihub_url("10.1234/test"))
            
            data = json.loads(result)
            assert "scihub_url" in data
            assert "available" in data
            assert "doi" in data
            assert data["doi"] == "10.1234/test"


class TestErrorHandling:
    def setup_method(self):
        from scisearch import Tools
        self.tools = Tools()

    def test_get_paper_not_found(self):
        import asyncio
        self.tools.valves.use_scimesh = False
        
        with patch.object(self.tools.session, 'get') as mock_get:
            mock_get.side_effect = Exception("Not found")
            result = asyncio.run(self.tools.get_paper("10.9999/nonexistent"))
            data = json.loads(result)
            assert "error" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])