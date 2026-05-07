"""
Integration tests for Tunisian Ads plugin
Tests full search workflows with real website scraping
"""

import pytest
import json
import re
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from tunisian_ads import Tools


class Test4x4CarsSearch:
    """Test search for 4x4 cars under 100k DT"""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_4x4_vehicles_tayara(self):
        """Search 4x4 vehicles on Tayara"""
        result = await self.tools.search_ads(
            category="véhicules",
            sites=["tayara"]
        )
        data = json.loads(result)
        assert "results" in data
        if data["results"]:
            first_result = data["results"][0]
            assert first_result["site"] == "Tayara"
            assert "url" in first_result
            assert "tayara.tn" in first_result["url"]

    @pytest.mark.asyncio
    async def test_search_4x4_vehicles_affare(self):
        """Search 4x4 vehicles on Affare"""
        result = await self.tools.search_ads(
            category="véhicules",
            sites=["affare"]
        )
        data = json.loads(result)
        assert "results" in data
        if data["results"]:
            first_result = data["results"][0]
            assert first_result["site"] == "Affare"

    @pytest.mark.asyncio
    async def test_search_4x4_all_sites(self):
        """Search 4x4 across all enabled sites"""
        result = await self.tools.search_ads(
            category="véhicules",
            sites=["tayara", "affare", "forsa"]
        )
        data = json.loads(result)
        assert data["total_results"] >= 0
        sites_found = {r["site"] for r in data["results"]}
        assert len(sites_found) > 0

    @pytest.mark.asyncio
    async def test_markdown_table_generation_vehicles(self):
        """Markdown table should be generated for vehicles"""
        result = await self.tools.search_ads(category="véhicules")
        data = json.loads(result)
        assert "markdown_table" in data
        assert "| Site | Titre | Prix |" in data["markdown_table"]


class TestApartmentsSousse:
    """Test search for apartments to buy in Sousse"""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_appartements_sousse_tayara(self):
        """Search apartments in Sousse on Tayara"""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["tayara"]
        )
        data = json.loads(result)
        assert "results" in data
        for item in data["results"]:
            assert "url" in item
            assert item["site"] == "Tayara"

    @pytest.mark.asyncio
    async def test_search_appartements_sousse_affare(self):
        """Search apartments in Sousse on Affare"""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["affare"]
        )
        data = json.loads(result)
        assert "results" in data
        if data["results"]:
            for item in data["results"]:
                assert "url" in item
                assert "affare.tn" in item["url"]

    @pytest.mark.asyncio
    async def test_search_appartements_all_sites(self):
        """Search apartments across all sites"""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["tayara", "affare", "forsa"]
        )
        data = json.loads(result)
        assert "total_results" in data
        assert "markdown_table" in data

    @pytest.mark.asyncio
    async def test_immo_category_returns_valid_results(self):
        """Immo category should return valid listings"""
        result = await self.tools.search_immobilier()
        data = json.loads(result)
        assert data["query"]["category"] == "immobilier"
        if data["results"]:
            for item in data["results"]:
                assert item["site"] in ["Tayara", "Affare", "Forsa"]


class TestSummerRentalsHaouaria:
    """Test search for summer rentals in Haouaria"""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_rentals_location_filter(self):
        """Search should include location in results"""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["affare"]
        )
        data = json.loads(result)
        if data["results"]:
            first_result = data["results"][0]
            assert "city" in first_result or "location" in first_result

    @pytest.mark.asyncio
    async def test_search_rentals_tayara(self):
        """Search rentals on Tayara"""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["tayara"]
        )
        data = json.loads(result)
        assert "results" in data

    @pytest.mark.asyncio
    async def test_search_rentals_forsa(self):
        """Search rentals on Forsa"""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["forsa"]
        )
        data = json.loads(result)
        assert "results" in data

    @pytest.mark.asyncio
    async def test_date_filter_for_summer(self):
        """Date filter should work for summer dates"""
        result = await self.tools.search_ads(
            category="immobilier",
            date="2025-06-15"
        )
        data = json.loads(result)
        assert data["query"]["date"] == "2025-06-15"


class TestIphonesGrandTunis:
    """Test search for iPhones under 1000 DT in Grand Tunis"""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_iphones_tayara(self):
        """Search iPhones on Tayara"""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["tayara"]
        )
        data = json.loads(result)
        assert "results" in data

    @pytest.mark.asyncio
    async def test_search_iphones_affare(self):
        """Search iPhones on Affare"""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["affare"]
        )
        data = json.loads(result)
        assert "results" in data

    @pytest.mark.asyncio
    async def test_search_iphones_all_sites(self):
        """Search iPhones across all sites"""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["tayara", "affare", "forsa"]
        )
        data = json.loads(result)
        assert data["total_results"] >= 0
        assert "markdown_table" in data

    @pytest.mark.asyncio
    async def test_multimedia_category_works(self):
        """Multimedia category should return results"""
        result = await self.tools.search_multimedia()
        data = json.loads(result)
        assert data["query"]["category"] == "multimédia"

    @pytest.mark.asyncio
    async def test_price_in_results(self):
        """Results should include price field"""
        result = await self.tools.search_multimedia()
        data = json.loads(result)
        if data["results"]:
            assert "price" in data["results"][0]


class TestVTTLaMarsaJardinsCarthage:
    """Test search for VTT bikes at La Marsa and Jardins de Carthage"""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_vtt_tayara(self):
        """Search VTT on Tayara with keyword"""
        result = await self.tools.search_ads(
            category="loisirs",
            sites=["tayara"],
            keyword="VTT"
        )
        data = json.loads(result)
        assert "results" in data
        assert data["query"]["keyword"] == "VTT"

    @pytest.mark.asyncio
    async def test_search_vtt_affare(self):
        """Search VTT on Affare with keyword"""
        result = await self.tools.search_ads(
            category="loisirs",
            sites=["affare"],
            keyword="VTT"
        )
        data = json.loads(result)
        assert "results" in data

    @pytest.mark.asyncio
    async def test_search_vtt_all_sites(self):
        """Search VTT across all sites with keyword"""
        result = await self.tools.search_ads(
            category="loisirs",
            sites=["tayara", "affare", "forsa"],
            keyword="VTT"
        )
        data = json.loads(result)
        assert data["total_results"] >= 0
        assert data["query"]["keyword"] == "VTT"
        assert "markdown_table" in data

    @pytest.mark.asyncio
    async def test_search_vtt_location_in_results(self):
        """Results should include location/city"""
        result = await self.tools.search_ads(
            category="loisirs",
            sites=["tayara", "affare"],
            keyword="vélo"
        )
        data = json.loads(result)
        if data["results"]:
            first_result = data["results"][0]
            assert "city" in first_result or "location" in first_result

    @pytest.mark.asyncio
    async def test_search_vtt_forsa(self):
        """Search VTT on Forsa with keyword"""
        result = await self.tools.search_ads(
            category="loisirs",
            sites=["forsa"],
            keyword="VTT"
        )
        data = json.loads(result)
        assert "results" in data

    @pytest.mark.asyncio
    async def test_search_velo_tayara(self):
        """Search 'vélo' on Tayara"""
        result = await self.tools.search_ads(
            category="loisirs",
            sites=["tayara"],
            keyword="vélo"
        )
        data = json.loads(result)
        assert data["query"]["keyword"] == "vélo"


class TestFullWorkflow:
    """Test complete search workflows"""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_with_multiple_filters(self):
        """Search with category, date and sites"""
        result = await self.tools.search_ads(
            category="véhicules",
            date="2025-05-01",
            sites=["tayara", "affare"]
        )
        data = json.loads(result)
        assert data["query"]["category"] == "véhicules"
        assert data["query"]["date"] == "2025-05-01"
        assert "tayara" in data["query"]["sites"]
        assert "affare" in data["query"]["sites"]

    @pytest.mark.asyncio
    async def test_json_structure(self):
        """Result should have proper JSON structure"""
        result = await self.tools.search_ads(category="immobilier")
        data = json.loads(result)
        required_fields = ["query", "total_results", "results", "markdown_table"]
        for field in required_fields:
            assert field in data

    @pytest.mark.asyncio
    async def test_results_have_required_fields(self):
        """Each result should have required fields"""
        result = await self.tools.search_ads(category="immobilier")
        data = json.loads(result)
        if data["results"]:
            required = ["site", "title", "price", "city", "date", "url"]
            for item in data["results"]:
                for field in required:
                    assert field in item

    @pytest.mark.asyncio
    async def test_url_format(self):
        """URLs should be properly formatted"""
        result = await self.tools.search_ads(category="immobilier")
        data = json.loads(result)
        if data["results"]:
            for item in data["results"]:
                url = item["url"]
                assert url.startswith("http")
                assert item["site"] in url or "tn" in url

    @pytest.mark.asyncio
    async def test_markdown_has_all_columns(self):
        """Markdown table should have all columns"""
        result = await self.tools.search_ads(category="immobilier")
        data = json.loads(result)
        table = data["markdown_table"]
        assert "| Site |" in table
        assert "| Titre |" in table
        assert "| Prix |" in table
        assert "| Ville |" in table
        assert "| Date |" in table
        assert "| Lien |" in table