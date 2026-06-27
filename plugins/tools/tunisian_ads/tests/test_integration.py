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
                # Tunisie Annonce and Spark Auto are now in default enabled_sites.
                assert item["site"] in ["Tayara", "Affare", "Forsa", "Tunisie Annonce", "Spark Auto"]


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
                # URL must contain the site's domain (not just the site name).
                # "Tunisie Annonce" and "Spark Auto" names don't appear in URLs,
                # so check the base domain instead.
                site_domains = {
                    "Tayara": "tayara.tn",
                    "Affare": "affare.tn",
                    "Forsa": "forsa.tn",
                    "Tunisie Annonce": "tunisie-annonce.com",
                    "Spark Auto": "sparkauto.tn",
                }
                assert site_domains[item["site"]] in url, f"{item['site']} URL {url} missing domain"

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


class TestSpacenetNewProducts:
    """End-to-end tests for Spacenet.tn (new products, PrestaShop)."""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_pc_gaming_spacenet(self):
        """Search 'PC gaming' on Spacenet — should return new products."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["spacenet"],
            keyword="PC gaming"
        )
        data = json.loads(result)
        assert "results" in data
        assert data["query"]["keyword"] == "PC gaming"
        # If results exist, they should be Spacenet with valid URLs.
        for item in data["results"]:
            assert item["site"] == "Spacenet"
            assert "url" in item
            assert "spacenet.tn" in item["url"]

    @pytest.mark.asyncio
    async def test_search_climatiseur_spacenet(self):
        """Search 'climatiseur' on Spacenet — should return AC units."""
        result = await self.tools.search_ads(
            category="maison",
            sites=["spacenet"],
            keyword="climatiseur"
        )
        data = json.loads(result)
        assert "results" in data
        for item in data["results"]:
            assert item["site"] == "Spacenet"
            assert "url" in item

    @pytest.mark.asyncio
    async def test_search_spacenet_no_keyword(self):
        """Search Spacenet with category only (no keyword) — uses category slug."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["spacenet"]
        )
        data = json.loads(result)
        assert "results" in data
        # Should not crash; may return 0 results if category slug is empty.

    @pytest.mark.asyncio
    async def test_search_spacenet_unsupported_category(self):
        """Spacenet should return empty for immobilier (no equivalent)."""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["spacenet"]
        )
        data = json.loads(result)
        assert data["total_results"] == 0


class TestTunisianetNewProducts:
    """End-to-end tests for Tunisianet.com.tn (new products, PrestaShop)."""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_iphone_tunisianet(self):
        """Search 'iPhone' on Tunisianet — should return new iPhones."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["tunisianet"],
            keyword="iPhone"
        )
        data = json.loads(result)
        assert "results" in data
        assert data["query"]["keyword"] == "iPhone"
        for item in data["results"]:
            assert item["site"] == "Tunisianet"
            assert "url" in item
            assert "tunisianet.com.tn" in item["url"]

    @pytest.mark.asyncio
    async def test_search_tv_tunisianet(self):
        """Search 'TV LED' on Tunisianet — should return TVs."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["tunisianet"],
            keyword="TV LED"
        )
        data = json.loads(result)
        assert "results" in data
        for item in data["results"]:
            assert item["site"] == "Tunisianet"

    @pytest.mark.asyncio
    async def test_search_tunisianet_no_keyword(self):
        """Search Tunisianet with category only."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["tunisianet"]
        )
        data = json.loads(result)
        assert "results" in data

    @pytest.mark.asyncio
    async def test_search_tunisianet_unsupported_category(self):
        """Tunisianet should return empty for immobilier."""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["tunisianet"]
        )
        data = json.loads(result)
        assert data["total_results"] == 0


class TestMyTekNewProducts:
    """End-to-end tests for MyTek.tn (new products, Magento)."""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_tv_led_mytek(self):
        """Search 'TV LED' on MyTek — should return TVs."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["mytek"],
            keyword="TV LED"
        )
        data = json.loads(result)
        assert "results" in data
        assert data["query"]["keyword"] == "TV LED"
        for item in data["results"]:
            assert item["site"] == "MyTek"
            assert "url" in item
            assert "mytek.tn" in item["url"]

    @pytest.mark.asyncio
    async def test_search_laptop_mytek(self):
        """Search 'laptop' on MyTek — should return laptops."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["mytek"],
            keyword="laptop"
        )
        data = json.loads(result)
        assert "results" in data
        for item in data["results"]:
            assert item["site"] == "MyTek"

    @pytest.mark.asyncio
    async def test_search_mytek_no_keyword(self):
        """Search MyTek with category only."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["mytek"]
        )
        data = json.loads(result)
        assert "results" in data

    @pytest.mark.asyncio
    async def test_search_mytek_unsupported_category(self):
        """MyTek should return empty for immobilier."""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["mytek"]
        )
        data = json.loads(result)
        assert data["total_results"] == 0


class TestAllEcommerceSites:
    """End-to-end tests searching across all 3 e-commerce sites."""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_search_climatiseur_all_ecommerce(self):
        """Search 'climatiseur' across all 3 e-commerce sites."""
        result = await self.tools.search_ads(
            category="maison",
            sites=["mytek", "spacenet", "tunisianet"],
            keyword="climatiseur"
        )
        data = json.loads(result)
        assert "results" in data
        assert "markdown_table" in data
        # All results should be from one of the 3 e-commerce sites.
        for item in data["results"]:
            assert item["site"] in ["MyTek", "Spacenet", "Tunisianet"]

    @pytest.mark.asyncio
    async def test_search_smartphone_all_ecommerce(self):
        """Search 'smartphone' across all 3 e-commerce sites."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["mytek", "spacenet", "tunisianet"],
            keyword="smartphone"
        )
        data = json.loads(result)
        assert "results" in data
        for item in data["results"]:
            assert item["site"] in ["MyTek", "Spacenet", "Tunisianet"]

    @pytest.mark.asyncio
    async def test_ecommerce_results_have_valid_urls(self):
        """All e-commerce results should have valid HTTP URLs."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["mytek", "spacenet", "tunisianet"],
            keyword="iPhone"
        )
        data = json.loads(result)
        for item in data["results"]:
            assert item["url"].startswith("http")
            assert ".tn" in item["url"]

    @pytest.mark.asyncio
    async def test_ecommerce_results_have_prices(self):
        """All e-commerce results should have a price field."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["mytek", "spacenet", "tunisianet"],
            keyword="laptop"
        )
        data = json.loads(result)
        for item in data["results"]:
            assert "price" in item
            # Price should either be "-" or contain "DT"
            assert item["price"] == "-" or "DT" in item["price"]

    @pytest.mark.asyncio
    async def test_ecommerce_mixed_with_classifieds(self):
        """E-commerce sites can be mixed with classifieds sites."""
        result = await self.tools.search_ads(
            category="multimédia",
            sites=["tayara", "spacenet", "tunisianet"],
            keyword="iPhone"
        )
        data = json.loads(result)
        assert "results" in data
        # Results can be from any of the enabled sites.
        valid_sites = {"Tayara", "Spacenet", "Tunisianet"}
        for item in data["results"]:
            assert item["site"] in valid_sites


class TestConditionRouting:
    """End-to-end tests for the `condition` parameter routing."""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_condition_neuf_routes_to_ecommerce(self):
        """condition='neuf' should query e-commerce sites."""
        result = await self.tools.search_ads(
            condition="neuf",
            keyword="Huawei laptop"
        )
        data = json.loads(result)
        assert set(data["query"]["sites"]) == {"mytek", "spacenet", "tunisianet"}
        # Results (if any) should only be from e-commerce sites.
        for item in data["results"]:
            assert item["site"] in ["MyTek", "Spacenet", "Tunisianet"]

    @pytest.mark.asyncio
    async def test_condition_occasion_routes_to_classifieds(self):
        """condition='occasion' should query classifieds sites."""
        result = await self.tools.search_ads(
            condition="occasion",
            keyword="Huawei laptop"
        )
        data = json.loads(result)
        sites = set(data["query"]["sites"])
        assert "tayara" in sites
        assert "affare" in sites
        # E-commerce sites must NOT be queried.
        assert "mytek" not in sites
        assert "spacenet" not in sites
        assert "tunisianet" not in sites

    @pytest.mark.asyncio
    async def test_no_category_uses_autres_default(self):
        """Omitting category should default to 'autres' (safe for all sites)."""
        result = await self.tools.search_ads(
            condition="neuf",
            keyword="iPhone 15 Pro Max"
        )
        data = json.loads(result)
        assert data["query"]["category"] == "autres"
        # Should not crash and should have results structure.
        assert "results" in data
        assert "markdown_table" in data

    @pytest.mark.asyncio
    async def test_search_new_shortcut_works(self):
        """search_new() shortcut should work end-to-end."""
        result = await self.tools.search_new(keyword="iPhone")
        data = json.loads(result)
        assert set(data["query"]["sites"]) == {"mytek", "spacenet", "tunisianet"}

    @pytest.mark.asyncio
    async def test_search_used_shortcut_works(self):
        """search_used() shortcut should work end-to-end."""
        result = await self.tools.search_used(keyword="iPhone")
        data = json.loads(result)
        sites = set(data["query"]["sites"])
        assert "tayara" in sites
        assert "affare" in sites

    @pytest.mark.asyncio
    async def test_explicit_sites_override_condition(self):
        """Explicit sites= should override condition= for advanced use."""
        result = await self.tools.search_ads(
            condition="neuf",
            sites=["tayara", "affare"],
            keyword="iPhone"
        )
        data = json.loads(result)
        assert set(data["query"]["sites"]) == {"tayara", "affare"}


class TestURLFormatValidation:
    """Regression tests for URL encoding bugs (spaces, HTML entities)."""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_tunisie_annonce_urls_have_no_spaces(self):
        """Tunisie Annonce URLs must not contain unencoded spaces."""
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["tunisie_annonce"]
        )
        data = json.loads(result)
        if data["results"]:
            for item in data["results"]:
                assert " " not in item["url"], f"URL has unencoded space: {item['url']}"

    @pytest.mark.asyncio
    async def test_tayara_urls_have_no_html_entities(self):
        """Tayara URLs must not contain raw HTML entities like &#x27;."""
        result = await self.tools.search_ads(
            category="véhicules",
            sites=["tayara"]
        )
        data = json.loads(result)
        if data["results"]:
            for item in data["results"]:
                assert "&#" not in item["url"], f"URL has HTML entity: {item['url']}"

    @pytest.mark.asyncio
    async def test_all_urls_are_valid_http(self):
        """All result URLs must be valid http(s) URLs."""
        result = await self.tools.search_ads(category="immobilier")
        data = json.loads(result)
        if data["results"]:
            for item in data["results"]:
                assert item["url"].startswith("http"), f"Invalid URL: {item['url']}"


class TestSparkAutoIntegration:
    """Tests for Spark Auto (used-car dealership) integration."""

    def setup_method(self):
        self.tools = Tools()

    @pytest.mark.asyncio
    async def test_sparkauto_in_sites_config(self):
        """Spark Auto must be registered in SITES dict."""
        from tunisian_ads import SITES
        assert "sparkauto" in SITES
        assert SITES["sparkauto"]["name"] == "Spark Auto"
        assert "sparkauto.tn" in SITES["sparkauto"]["base_url"]

    @pytest.mark.asyncio
    async def test_sparkauto_in_default_enabled_sites(self):
        """Spark Auto must be in default enabled_sites."""
        assert "sparkauto" in self.tools.valves.enabled_sites

    @pytest.mark.asyncio
    async def test_sparkauto_only_for_vehicules(self):
        """Spark Auto should only return results for véhicules category."""
        # For immobilier, sparkauto should return empty (no slug).
        result = await self.tools.search_ads(
            category="immobilier",
            sites=["sparkauto"]
        )
        data = json.loads(result)
        assert data["total_results"] == 0

    @pytest.mark.asyncio
    async def test_sparkauto_vehicules_returns_results(self):
        """Spark Auto should return car listings for véhicules."""
        result = await self.tools.search_ads(
            category="véhicules",
            sites=["sparkauto"]
        )
        data = json.loads(result)
        assert "results" in data
        if data["results"]:
            for item in data["results"]:
                assert item["site"] == "Spark Auto"
                assert "sparkauto.tn" in item["url"]
                assert item["url"].startswith("http")

    @pytest.mark.asyncio
    async def test_sparkauto_results_have_required_fields(self):
        """Spark Auto results must have all required fields."""
        result = await self.tools.search_ads(
            category="véhicules",
            sites=["sparkauto"]
        )
        data = json.loads(result)
        if data["results"]:
            required = ["site", "title", "price", "city", "date", "url"]
            for item in data["results"]:
                for field in required:
                    assert field in item, f"Missing field {field} in {item}"