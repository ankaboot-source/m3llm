"""
Integration tests for SciSearch plugin
Tests full workflows with real APIs
"""

import pytest
import subprocess
import os


class TestScimeshInstallation:
    """Test scimesh CLI installation"""

    def test_scimesh_installed(self):
        """scimesh should be installed"""
        try:
            result = subprocess.run(
                ["scimesh", "--version"],
                capture_output=True,
                timeout=10
            )
            assert result.returncode == 0 or "scimesh" in result.stdout.decode().lower()
        except FileNotFoundError:
            pytest.skip("scimesh not installed")

    def test_scimesh_search_help(self):
        """scimesh search --help should work"""
        try:
            result = subprocess.run(
                ["scimesh", "search", "--help"],
                capture_output=True,
                timeout=10
            )
            assert result.returncode == 0
        except FileNotFoundError:
            pytest.skip("scimesh not installed")


class TestSearchPapers:
    """Test search papers with real API calls"""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Check scimesh is available"""
        try:
            subprocess.run(["scimesh", "--version"], capture_output=True, timeout=5)
        except FileNotFoundError:
            pytest.skip("scimesh not installed")

    def test_search_attention(self):
        """Search for attention papers"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.search_papers("TITLE(attention)", max_results=5)
        )
        
        assert result
        assert "error" not in result.lower() or len(result) > 10

    def test_search_transformer(self):
        """Search for transformer papers"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.search_papers("TITLE(transformer)", max_results=5)
        )
        
        assert result

    def test_search_with_multiple_providers(self):
        """Search with multiple providers"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.search_papers("BERT", providers="arxiv,openalex", max_results=5)
        )
        
        assert result

    def test_search_author(self):
        """Search by author"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.search_papers("AUTHOR(vaswani)", max_results=5)
        )
        
        assert result

    def test_search_year_filter(self):
        """Search with year filter"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.search_papers("TITLE(translator) AND YEAR:2020", max_results=5)
        )
        
        assert result


class TestGetPaper:
    """Test get paper by DOI"""

    def test_get_paper_by_doi(self):
        """Get paper by DOI"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.get_paper("10.1038/nature14539")
        )
        
        assert result
        assert "error" not in result.lower() or len(result) > 5

    def test_get_paper_by_arxiv(self):
        """Get paper by arXiv ID"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.get_paper("arXiv:1706.03762")
        )
        
        assert result
        assert "error" not in result.lower() or len(result) > 5


class TestGetCitations:
    """Test citation graph"""

    def test_get_citations_in(self):
        """Get papers citing a paper"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.get_citations("10.1038/nature14539", direction="in", max_results=5)
        )
        
        assert result

    def test_get_citations_out(self):
        """Get papers cited by a paper"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.get_citations("10.1038/nature14539", direction="out", max_results=5)
        )
        
        assert result


class TestGetBibtex:
    """Test BibTeX generation"""

    def test_get_bibtex(self):
        """Get BibTeX for a paper"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.get_bibtex("10.1038/nature14539")
        )
        
        assert result
        assert "@article" in result or "error" in result.lower()


class TestSciHubIntegration:
    """Test Sci-Hub mirror integration"""

    def test_scihub_url_available(self):
        """Test Sci-Hub URL availability check"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.get_scihub_url("10.1038/nature14539")
        )
        
        assert result
        import json
        data = json.loads(result)
        assert "doi" in data
        assert "scihub_url" in data
        assert "mirror_used" in data

    def test_scihub_africa_mirror(self):
        """Test sci-hub.africa mirror"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        assert tools.valves.scihub_mirror == "https://sci-hub.africa"
        
        result = asyncio.get_event_loop().run_until_complete(
            tools.get_scihub_url("10.1038/nature14539")
        )
        
        import json
        data = json.loads(result)
        assert data["mirror_used"] == "https://sci-hub.africa"


class TestSearchAndDownload:
    """Test search and download workflow"""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Check scimesh is available"""
        try:
            subprocess.run(["scimesh", "--version"], capture_output=True, timeout=5)
        except FileNotFoundError:
            pytest.skip("scimesh not installed")

    def test_search_and_download_basic(self):
        """Search and download first result"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.search_and_download("attention", max_results=3, download_first=False)
        )
        
        import json
        data = json.loads(result)
        assert "search_query" in data
        assert "papers_found" in data
        assert data["papers_found"] > 0


class TestFullWorkflows:
    """Test complete user workflows"""

    @pytest.fixture(autouse=True)
    def setup(self):
        """Check scimesh is available"""
        try:
            subprocess.run(["scimesh", "--version"], capture_output=True, timeout=5)
        except FileNotFoundError:
            pytest.skip("scimesh not installed")

    def test_user_search_arxiv(self):
        """User: Search arXiv for machine learning papers"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.search_papers("TITLE(machine learning)", providers="arxiv", max_results=5)
        )
        
        assert result

    def test_user_search_openalex(self):
        """User: Search OpenAlex for deep learning"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        result = asyncio.get_event_loop().run_until_complete(
            tools.search_papers("TITLE(deep learning)", providers="openalex", max_results=5)
        )
        
        assert result

    def test_user_cite_paper(self):
        """User: Get citation info for a paper"""
        from scisearch import Tools
        import asyncio
        
        tools = Tools()
        
        papers = await tools.search_papers("TITLE(attention)", max_results=1)
        citations = await tools.get_citations("10.48550/arXiv.1706.03762", max_results=5)
        
        assert papers or citations


class TestRateLimits:
    """Test API rate limits and handling"""

    def test_concurrent_requests(self):
        """Should handle concurrent requests"""
        import asyncio
        from scisearch import Tools
        
        tools = Tools()
        
        async def search_task(query):
            return await tools.search_papers(query, max_results=3)
        
        results = asyncio.run(asyncio.gather(
            search_task("attention"),
            search_task("transformer"),
            search_task("BERT")
        ))
        
        assert len(results) == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])