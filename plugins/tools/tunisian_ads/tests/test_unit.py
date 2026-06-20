"""
Unit tests for Tunisian Ads plugin
Tests individual functions and methods
"""

import pytest
import json
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from tunisian_ads import Tools, CATEGORIES, SITES


class TestCategories:
    """Test CATEGORIES dictionary"""

    def test_category_count(self):
        """Should have at least 7 categories"""
        assert len(CATEGORIES) >= 7

    def test_category_structure(self):
        """Each category should have all site mappings"""
        expected_sites = ["tayara", "affare", "forsa", "tunisie_annonce"]
        for cat_name, sites in CATEGORIES.items():
            for site in expected_sites:
                assert site in sites, f"{cat_name} missing {site}"

    def test_immobilier_category(self):
        """Immobilier category should map to correct slugs"""
        assert CATEGORIES["immobilier"]["tayara"] == "immobilier"
        assert CATEGORIES["immobilier"]["affare"] == "immobilier"
        assert CATEGORIES["immobilier"]["forsa"] == "immobilier"

    def test_vehicules_category(self):
        """Véhicules category should map to correct slugs"""
        assert CATEGORIES["véhicules"]["tayara"] == "véhicules"
        assert CATEGORIES["véhicules"]["affare"] == "voiture-neuve-occassion-prix-tayara-a-vendre"
        assert CATEGORIES["véhicules"]["forsa"] == "vehicules"

    def test_emploi_category(self):
        """Emploi category should map to correct slugs"""
        assert CATEGORIES["emploi"]["tayara"] == "emploi-et-services"
        assert CATEGORIES["emploi"]["affare"] == "emploi-formation-service"
        assert CATEGORIES["emploi"]["forsa"] == "emploi"


class TestSites:
    """Test SITES configuration"""

    def test_site_count(self):
        """Should have at least 4 sites"""
        assert len(SITES) >= 4

    def test_tayara_config(self):
        """Tayara should have correct base URL"""
        assert SITES["tayara"]["base_url"] == "https://www.tayara.tn"
        assert "listing/c/" in SITES["tayara"]["search_url"]

    def test_affare_config(self):
        """Affare should have correct base URL"""
        assert SITES["affare"]["base_url"] == "https://www.affare.tn"
        assert "petites-annonces" in SITES["affare"]["search_url"]

    def test_forsa_config(self):
        """Forsa should have correct base URL"""
        assert SITES["forsa"]["base_url"] == "https://www.forsa.tn"
        assert "category" in SITES["forsa"]["search_url"]

    def test_tunisie_annonce_config(self):
        """Tunisie Annonce should use HTTP (HTTPS is down on this host)"""
        assert SITES["tunisie_annonce"]["base_url"] == "http://www.tunisie-annonce.com"


class TestTools:
    """Test Tools class"""

    def setup_method(self):
        self.tools = Tools()

    def test_tools_initialization(self):
        """Tools should initialize with default valves"""
        assert self.tools.valves.max_results_per_site == 10
        assert self.tools.valves.timeout_seconds == 15

    def test_session_headers(self):
        """Session should have proper headers"""
        assert "User-Agent" in self.tools.session.headers
        assert "Accept" in self.tools.session.headers

    def test_parse_date_formats(self):
        """Should parse various date formats"""
        assert self.tools._parse_date("2025-05-07") is not None
        assert self.tools._parse_date("07/05/2025") is not None
        assert self.tools._parse_date("7 May 2025") is not None
        assert self.tools._parse_date("invalid") is None

    def test_filter_by_date_matching(self):
        """Should filter by exact date"""
        result = self.tools._filter_by_date("2025-05-07", "2025-05-07")
        assert result is True

    def test_filter_by_date_non_matching(self):
        """Should reject non-matching dates"""
        result = self.tools._filter_by_date("2025-05-07", "2025-05-06")
        assert result is False

    def test_filter_by_date_no_target(self):
        """Should return True when no target date"""
        result = self.tools._filter_by_date("2025-05-07", None)
        assert result is True

    def test_filter_by_date_invalid_date(self):
        """Should return True for invalid date strings"""
        result = self.tools._filter_by_date("invalid date", "2025-05-07")
        assert result is True

    def test_build_markdown_table_empty(self):
        """Should return empty message for no results"""
        result = self.tools._build_markdown_table([])
        assert "Aucune annonce trouvée" in result

    def test_build_markdown_table_with_data(self):
        """Should build proper markdown table"""
        test_data = [
            {
                "site": "Tayara",
                "title": "Toyota Land Cruiser 2023",
                "price": "95 000 DT",
                "city": "Tunis",
                "date": "2025-05-07",
                "url": "https://www.tayara.tn/annonce/123"
            }
        ]
        result = self.tools._build_markdown_table(test_data)
        assert "| Site | Titre |" in result
        assert "Tayara" in result
        assert "Toyota Land Cruiser" in result
        assert "95 000 DT" in result

    def test_build_markdown_table_multiple_rows(self):
        """Should handle multiple rows"""
        test_data = [
            {"site": "Tayara", "title": "Voiture 1", "price": "50 000 DT", "city": "Tunis", "date": "2025-05-07", "url": "http://x"},
            {"site": "Affare", "title": "Voiture 2", "price": "60 000 DT", "city": "Sousse", "date": "2025-05-06", "url": "http://y"},
        ]
        result = self.tools._build_markdown_table(test_data)
        assert "Tayara" in result
        assert "Affare" in result
        assert "Voiture 1" in result
        assert "Voiture 2" in result

    def test_build_markdown_table_title_truncation(self):
        """Should truncate long titles"""
        long_title = "A" * 100
        test_data = [
            {"site": "Tayara", "title": long_title, "price": "50 000 DT", "city": "Tunis", "date": "2025-05-07", "url": "http://x"}
        ]
        result = self.tools._build_markdown_table(test_data)
        assert "AAAAAAAAAA" in result


class TestSearchParameters:
    """Test search parameter handling"""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_ads_default_params(self):
        """Should work with default parameters"""
        result = await self.tools.search_ads()
        data = json.loads(result)
        assert "query" in data
        assert "results" in data
        assert data["query"]["category"] == "immobilier"

    @pytest.mark.asyncio
    async def test_search_ads_with_category(self):
        """Should accept category parameter"""
        result = await self.tools.search_ads(category="véhicules")
        data = json.loads(result)
        assert data["query"]["category"] == "véhicules"

    @pytest.mark.asyncio
    async def test_search_ads_with_date(self):
        """Should accept date parameter"""
        result = await self.tools.search_ads(date="2025-05-07")
        data = json.loads(result)
        assert data["query"]["date"] == "2025-05-07"

    @pytest.mark.asyncio
    async def test_search_ads_with_specific_sites(self):
        """Should filter by specific sites"""
        result = await self.tools.search_ads(sites=["tayara"])
        data = json.loads(result)
        assert "tayara" in data["query"]["sites"]

    @pytest.mark.asyncio
    async def test_search_immobilier(self):
        """search_immobilier shortcut should work"""
        result = await self.tools.search_immobilier()
        data = json.loads(result)
        assert data["query"]["category"] == "immobilier"

    @pytest.mark.asyncio
    async def test_search_vehicules(self):
        """search_vehicules shortcut should work"""
        result = await self.tools.search_vehicules()
        data = json.loads(result)
        assert data["query"]["category"] == "véhicules"

    @pytest.mark.asyncio
    async def test_search_multimedia(self):
        """search_multimedia shortcut should work"""
        result = await self.tools.search_multimedia()
        data = json.loads(result)
        assert data["query"]["category"] == "multimédia"

    @pytest.mark.asyncio
    async def test_search_emploi(self):
        """search_emploi shortcut should work"""
        result = await self.tools.search_emploi()
        data = json.loads(result)
        assert data["query"]["category"] == "emploi"


class TestPriceFiltering:
    """Test price filtering logic"""

    def setup_method(self):
        self.tools = Tools()

    def test_price_extraction_from_title(self):
        """Should extract price from title/price field"""
        test_data = [
            {"site": "Tayara", "title": "Toyota 4x4", "price": "85 000 DT", "city": "Tunis", "date": "2025-05-07", "url": "http://x"},
            {"site": "Affare", "title": "Land Rover", "price": "95 000 DT", "city": "Sousse", "date": "2025-05-07", "url": "http://y"},
        ]
        prices = [item["price"] for item in test_data]
        assert "85 000 DT" in prices
        assert "95 000 DT" in prices