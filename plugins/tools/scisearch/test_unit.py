"""
Unit tests for SciSearch plugin
Tests individual functions and methods without external API calls
"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
import subprocess
import asyncio


class TestToolsValves:
    """Test Tools Valves configuration"""

    def test_default_mirror(self):
        """Should have default Sci-Hub mirror"""
        from scisearch import Tools
        tools = Tools()
        assert tools.valves.scihub_mirror == "https://sci-hub.africa"

    def test_default_providers(self):
        """Should have default providers"""
        from scisearch import Tools
        tools = Tools()
        assert "openalex" in tools.valves.default_providers
        assert "arxiv" in tools.valves.default_providers

    def test_default_max_results(self):
        """Should have default max results"""
        from scisearch import Tools
        tools = Tools()
        assert tools.valves.max_results == 10


class TestToolsInitialization:
    """Test Tools initialization"""

    def test_init(self):
        """Tools should initialize"""
        from scisearch import Tools
        tools = Tools()
        assert tools is not None
        assert tools.valves is not None


class TestSearchPapers:
    """Test search_papers method"""

    def test_search_basic_query(self):
        """Should execute search with basic query"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(
                returncode=0,
                stdout='[{"title": "Test Paper"}]',
                stderr=""
            )
            result = asyncio.run(tools.search_papers("attention"))
            
            assert mock_run.called
            args = mock_run.call_args[0][0]
            assert "search" in args
            assert "attention" in args

    def test_search_with_providers(self):
        """Should search with specified providers"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0, stdout='[]', stderr="")
            result = asyncio.run(
                tools.search_papers("BERT", providers="arxiv,semantic_scholar")
            )
            
            args = mock_run.call_args[0][0]
            assert "-p" in args
            assert "arxiv,semantic_scholar" in args

    def test_search_with_max_results(self):
        """Should search with max results"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0, stdout='[]', stderr="")
            result = asyncio.run(tools.search_papers("transformer", max_results=5))
            
            args = mock_run.call_args[0][0]
            assert "-n" in args
            assert "5" in args

    def test_search_bibtex_format(self):
        """Should output BibTeX format"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0, stdout='@article{test}', stderr="")
            result = asyncio.run(tools.search_papers("attention", output_format="bibtex"))
            
            args = mock_run.call_args[0][0]
            assert "-f" in args
            assert "bibtex" in args


class TestGetPaper:
    """Test get_paper method"""

    def test_get_by_doi(self):
        """Should get paper by DOI"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(
                returncode=0,
                stdout='{"doi": "10.1038/nature14539", "title": "AlphaGo"}',
                stderr=""
            )
            result = asyncio.run(tools.get_paper("10.1038/nature14539"))
            
            args = mock_run.call_args[0][0]
            assert "get" in args
            assert "10.1038/nature14539" in args

    def test_get_by_arxiv_id(self):
        """Should get paper by arXiv ID"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0, stdout='{}', stderr="")
            result = asyncio.run(tools.get_paper("arXiv:1706.03762"))
            
            args = mock_run.call_args[0][0]
            assert "get" in args
            assert "arXiv:1706.03762" in args or "1706.03762" in args


class TestGetCitations:
    """Test get_citations method"""

    def test_citations_in(self):
        """Should get papers citing this paper"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0, stdout='[]', stderr="")
            result = asyncio.run(
                tools.get_citations("10.1038/nature14539", direction="in")
            )
            
            args = mock_run.call_args[0][0]
            assert "--direction" in args
            assert "in" in args

    def test_citations_out(self):
        """Should get papers cited by this paper"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0, stdout='[]', stderr="")
            result = asyncio.run(
                tools.get_citations("10.1038/nature14539", direction="out")
            )
            
            args = mock_run.call_args[0][0]
            assert "--direction" in args
            assert "out" in args


class TestDownloadPdf:
    """Test download_pdf method"""

    def test_download_basic(self):
        """Should download PDF"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0, stdout='/path/to/pdf', stderr="")
            result = asyncio.run(tools.download_pdf("10.1038/nature14539"))
            
            args = mock_run.call_args[0][0]
            assert "download" in args

    def test_download_with_scihub(self):
        """Should use Sci-Hub fallback"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(returncode=0, stdout='/path/to/pdf', stderr="")
            result = asyncio.run(
                tools.download_pdf("10.1038/nature14539", use_scihub=True)
            )
            
            args = mock_run.call_args[0][0]
            assert "--scihub" in args


class TestGetBibtex:
    """Test get_bibtex method"""

    def test_get_bibtex(self):
        """Should get BibTeX citation"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(
                returncode=0,
                stdout='@article{test, title={Test}}',
                stderr=""
            )
            result = asyncio.run(tools.get_bibtex("10.1038/nature14539"))
            
            args = mock_run.call_args[0][0]
            assert "-f" in args
            assert "bibtex" in args


class TestGetScihubUrl:
    """Test get_scihub_url method"""

    def test_get_url_available(self):
        """Should return available when PDF exists"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('requests.head') as mock_head:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.url = "https://sci-hub.africa/10.1038/nature14539"
            mock_head.return_value = mock_response
            
            result = asyncio.run(tools.get_scihub_url("10.1038/nature14539"))
            
            data = json.loads(result)
            assert data["available"] is True
            assert data["mirror_used"] == "https://sci-hub.africa"

    def test_get_url_not_available(self):
        """Should return not available when PDF doesn't exist"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('requests.head') as mock_head:
            mock_response = Mock()
            mock_response.status_code = 404
            mock_head.return_value = mock_response
            
            result = asyncio.run(tools.get_scihub_url("10.1038/nonexistent"))
            
            data = json.loads(result)
            assert data["available"] is False


class TestSearchAndDownload:
    """Test search_and_download method"""

    def test_search_and_download(self):
        """Should search and download first result"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = Mock(
                returncode=0,
                stdout='[{"doi": "10.1038/nature14539", "title": "Test"}]',
                stderr=""
            )
            result = asyncio.run(
                tools.search_and_download("attention", download_first=False)
            )
            
            data = json.loads(result)
            assert "search_query" in data
            assert "papers_found" in data


class TestErrorHandling:
    """Test error handling"""

    def test_scimesh_not_found(self):
        """Should handle scimesh not installed"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.side_effect = FileNotFoundError("scimesh not found")
            result = asyncio.run(tools.search_papers("test"))
            
            assert "error" in result

    def test_command_timeout(self):
        """Should handle command timeout"""
        from scisearch import Tools
        tools = Tools()
        
        with patch('subprocess.run') as mock_run:
            mock_run.side_effect = subprocess.TimeoutExpired("cmd", 60)
            result = asyncio.run(tools.search_papers("test"))
            
            assert "error" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])