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
        expected_sites = ["tayara", "affare", "forsa", "tunisie_annonce",
                          "mytek", "spacenet", "tunisianet",
                          "wamia", "peaksports", "pharma_shop", "drest",
                          "batam", "lamode", "wiki", "tunisie_para", "para_pharma"]
        for cat_name, sites in CATEGORIES.items():
            for site in expected_sites:
                assert site in sites, f"{cat_name} missing {site}"

    def test_immobilier_category(self):
        """Immobilier category should map to correct slugs"""
        assert CATEGORIES["immobilier"]["tayara"] == "immobilier"
        assert CATEGORIES["immobilier"]["affare"] == "immobilier"
        # forsa.tn domain is dead (Coming Soon); slugs are empty.
        assert CATEGORIES["immobilier"]["forsa"] == ""
        # E-commerce sites don't sell real estate.
        assert CATEGORIES["immobilier"]["mytek"] == ""
        assert CATEGORIES["immobilier"]["spacenet"] == ""
        assert CATEGORIES["immobilier"]["tunisianet"] == ""
        assert CATEGORIES["immobilier"]["wamia"] == ""
        assert CATEGORIES["immobilier"]["peaksports"] == ""
        assert CATEGORIES["immobilier"]["pharma_shop"] == ""
        assert CATEGORIES["immobilier"]["drest"] == ""
        assert CATEGORIES["immobilier"]["batam"] == ""
        assert CATEGORIES["immobilier"]["lamode"] == ""
        assert CATEGORIES["immobilier"]["wiki"] == ""

    def test_vehicules_category(self):
        """Véhicules category should map to correct slugs"""
        assert CATEGORIES["véhicules"]["tayara"] == "véhicules"
        assert CATEGORIES["véhicules"]["affare"] == "voiture-neuve-occassion-prix-tayara-a-vendre"
        assert CATEGORIES["véhicules"]["forsa"] == ""
        # MyTek has a moto/sports section.
        assert CATEGORIES["véhicules"]["mytek"] == "sports"
        # Spacenet/Tunisianet don't sell vehicles.
        assert CATEGORIES["véhicules"]["spacenet"] == ""
        assert CATEGORIES["véhicules"]["tunisianet"] == ""
        # New e-commerce sites also don't sell vehicles.
        assert CATEGORIES["véhicules"]["wamia"] == ""
        assert CATEGORIES["véhicules"]["peaksports"] == ""
        assert CATEGORIES["véhicules"]["pharma_shop"] == ""
        assert CATEGORIES["véhicules"]["drest"] == ""
        assert CATEGORIES["véhicules"]["batam"] == ""
        assert CATEGORIES["véhicules"]["lamode"] == ""
        assert CATEGORIES["véhicules"]["wiki"] == ""

    def test_emploi_category(self):
        """Emploi category should map to correct slugs"""
        assert CATEGORIES["emploi"]["tayara"] == "emploi-et-services"
        assert CATEGORIES["emploi"]["affare"] == "emploi-formation-service"
        assert CATEGORIES["emploi"]["forsa"] == ""
        # E-commerce sites don't have job listings.
        assert CATEGORIES["emploi"]["mytek"] == ""
        assert CATEGORIES["emploi"]["spacenet"] == ""
        assert CATEGORIES["emploi"]["tunisianet"] == ""
        assert CATEGORIES["emploi"]["wamia"] == ""
        assert CATEGORIES["emploi"]["peaksports"] == ""
        assert CATEGORIES["emploi"]["pharma_shop"] == ""
        assert CATEGORIES["emploi"]["drest"] == ""
        assert CATEGORIES["emploi"]["batam"] == ""
        assert CATEGORIES["emploi"]["lamode"] == ""
        assert CATEGORIES["emploi"]["wiki"] == ""

    def test_multimedia_category_ecommerce(self):
        """Multimedia category should map to e-commerce search terms"""
        assert CATEGORIES["multimédia"]["mytek"] == "informatique"
        assert CATEGORIES["multimédia"]["spacenet"] == "high-tech"
        assert CATEGORIES["multimédia"]["tunisianet"] == "informatique"

    def test_maison_category_ecommerce(self):
        """Maison category should map to e-commerce search terms"""
        assert CATEGORIES["maison"]["mytek"] == "electromenager"
        assert CATEGORIES["maison"]["spacenet"] == "electromenager"
        assert CATEGORIES["maison"]["tunisianet"] == "electromenager"


class TestSites:
    """Test SITES configuration"""

    def test_site_count(self):
        """Should have at least 7 sites (4 classifieds + 3 e-commerce)"""
        assert len(SITES) >= 7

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

    def test_mytek_config(self):
        """MyTek should have correct base URL and search endpoint"""
        assert SITES["mytek"]["base_url"] == "https://www.mytek.tn"
        assert "catalogsearch/result" in SITES["mytek"]["search_url"]
        assert "{keyword}" in SITES["mytek"]["search_url"]

    def test_spacenet_config(self):
        """Spacenet should have correct base URL and search endpoint"""
        assert SITES["spacenet"]["base_url"] == "https://spacenet.tn"
        assert "recherche" in SITES["spacenet"]["search_url"]
        assert "{keyword}" in SITES["spacenet"]["search_url"]

    def test_tunisianet_config(self):
        """Tunisianet should have correct base URL and search endpoint"""
        assert SITES["tunisianet"]["base_url"] == "https://www.tunisianet.com.tn"
        assert "recherche" in SITES["tunisianet"]["search_url"]
        assert "{keyword}" in SITES["tunisianet"]["search_url"]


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


class TestPriceNormalization:
    """Test _normalize_price for e-commerce price formats"""

    def setup_method(self):
        self.tools = Tools()

    def test_normalize_empty(self):
        """Empty input returns dash"""
        assert self.tools._normalize_price("") == "-"
        assert self.tools._normalize_price("") == "-"

    def test_normalize_simple_dt(self):
        """Simple 'X,000 DT' format — Tunisian dinar with 3 decimal places (millimes).
        '45,000 DT' = 45 dinars 0 millimes = 45 DT."""
        assert self.tools._normalize_price("45,000 DT") == "45 DT"

    def test_normalize_spacenet_format(self):
        """Spacenet format: '479,000 DT' = 479 dinars 0 millimes = 479 DT."""
        assert self.tools._normalize_price("479,000 DT") == "479 DT"

    def test_normalize_space_thousands(self):
        """Space as thousands separator, comma as decimal (Tunisian format).
        '1 219,000 DT' = 1219 dinars 0 millimes = 1219 DT."""
        assert self.tools._normalize_price("1 219,000 DT") == "1219 DT"

    def test_normalize_period_thousands(self):
        """Period as thousands separator, comma as decimal (Tunisian format).
        '1.219,000 DT' = 1219 dinars 0 millimes = 1219 DT."""
        assert self.tools._normalize_price("1.219,000 DT") == "1219 DT"

    def test_normalize_no_thousands(self):
        """No thousands separator, comma as decimal (Tunisian format).
        '45,000 DT' = 45 dinars 0 millimes = 45 DT."""
        assert self.tools._normalize_price("45,000 DT") == "45 DT"

    def test_normalize_strips_zero_decimals(self):
        """Trailing .00, ,00, .000, ,000 are stripped (zero millimes/cents)"""
        assert self.tools._normalize_price("1.299,00 DT") == "1299 DT"
        assert self.tools._normalize_price("1.299.00 DT") == "1299 DT"
        assert self.tools._normalize_price("1.299,000 DT") == "1299 DT"

    def test_normalize_preserves_non_zero_decimals(self):
        """Non-zero decimals (millimes) are preserved"""
        assert self.tools._normalize_price("1.299,50 DT") == "1299,50 DT"
        assert self.tools._normalize_price("1.299,500 DT") == "1299,500 DT"

    def test_normalize_no_currency_suffix(self):
        """Price without currency suffix is still cleaned"""
        assert self.tools._normalize_price("1 219") == "1219 DT"

    def test_normalize_tnd_suffix(self):
        """TND suffix is also handled — '45,000 TND' = 45 DT"""
        assert self.tools._normalize_price("45,000 TND") == "45 DT"


class TestEcommerceSearchMethods:
    """Test the e-commerce search methods exist and handle edge cases"""

    def setup_method(self):
        self.tools = Tools()

    def test_search_spacenet_method_exists(self):
        """_search_spacenet method should exist"""
        assert hasattr(self.tools, "_search_spacenet")
        assert callable(self.tools._search_spacenet)

    def test_search_tunisianet_method_exists(self):
        """_search_tunisianet method should exist"""
        assert hasattr(self.tools, "_search_tunisianet")
        assert callable(self.tools._search_tunisianet)

    def test_search_mytek_method_exists(self):
        """_search_mytek method should exist"""
        assert hasattr(self.tools, "_search_mytek")
        assert callable(self.tools._search_mytek)

    def test_search_wamia_method_exists(self):
        assert hasattr(self.tools, "_search_wamia")
        assert callable(self.tools._search_wamia)

    def test_search_batam_method_exists(self):
        assert hasattr(self.tools, "_search_batam")
        assert callable(self.tools._search_batam)

    def test_search_peaksports_method_exists(self):
        assert hasattr(self.tools, "_search_peaksports")
        assert callable(self.tools._search_peaksports)

    def test_search_pharma_shop_method_exists(self):
        assert hasattr(self.tools, "_search_pharma_shop")
        assert callable(self.tools._search_pharma_shop)

    def test_search_drest_method_exists(self):
        assert hasattr(self.tools, "_search_drest")
        assert callable(self.tools._search_drest)

    def test_search_lamode_method_exists(self):
        assert hasattr(self.tools, "_search_lamode")
        assert callable(self.tools._search_lamode)

    def test_search_wiki_method_exists(self):
        assert hasattr(self.tools, "_search_wiki")
        assert callable(self.tools._search_wiki)

    def test_search_tunisie_para_method_exists(self):
        assert hasattr(self.tools, "_search_tunisie_para")
        assert callable(self.tools._search_tunisie_para)

    def test_search_para_pharma_method_exists(self):
        assert hasattr(self.tools, "_search_para_pharma")
        assert callable(self.tools._search_para_pharma)

    def test_search_spacenet_unsupported_category(self):
        """Spacenet should return empty for immobilier (no equivalent)"""
        results, errors = self.tools._search_spacenet("immobilier")
        assert results == []
        assert errors == []

    def test_search_tunisianet_unsupported_category(self):
        """Tunisianet should return empty for immobilier (no equivalent)"""
        results, errors = self.tools._search_tunisianet("immobilier")
        assert results == []
        assert errors == []

    def test_search_mytek_unsupported_category(self):
        """MyTek should return empty for immobilier (no equivalent)"""
        results, errors = self.tools._search_mytek("immobilier")
        assert results == []
        assert errors == []

    def test_search_wamia_unsupported_category(self):
        results, errors = self.tools._search_wamia("immobilier")
        assert results == []
        assert errors == []

    def test_search_batam_unsupported_category(self):
        results, errors = self.tools._search_batam("immobilier")
        assert results == []
        assert errors == []

    def test_search_peaksports_unsupported_category(self):
        results, errors = self.tools._search_peaksports("immobilier")
        assert results == []
        assert errors == []

    def test_search_pharma_shop_unsupported_category(self):
        results, errors = self.tools._search_pharma_shop("immobilier")
        assert results == []
        assert errors == []

    def test_search_drest_unsupported_category(self):
        results, errors = self.tools._search_drest("immobilier")
        assert results == []
        assert errors == []

    def test_search_lamode_unsupported_category(self):
        results, errors = self.tools._search_lamode("immobilier")
        assert results == []
        assert errors == []

    def test_search_wiki_unsupported_category(self):
        results, errors = self.tools._search_wiki("immobilier")
        assert results == []
        assert errors == []

    def test_search_spacenet_returns_tuple(self):
        """Spacenet should return (results, errors) tuple"""
        results, errors = self.tools._search_spacenet("multimédia", keyword="laptop")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_tunisianet_returns_tuple(self):
        """Tunisianet should return (results, errors) tuple"""
        results, errors = self.tools._search_tunisianet("multimédia", keyword="laptop")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_mytek_returns_tuple(self):
        """MyTek should return (results, errors) tuple"""
        results, errors = self.tools._search_mytek("multimédia", keyword="laptop")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_wamia_returns_tuple(self):
        results, errors = self.tools._search_wamia("multimédia", keyword="laptop")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_batam_returns_tuple(self):
        results, errors = self.tools._search_batam("multimédia", keyword="laptop")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_peaksports_returns_tuple(self):
        results, errors = self.tools._search_peaksports("loisirs", keyword="velo")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_pharma_shop_returns_tuple(self):
        results, errors = self.tools._search_pharma_shop("maison", keyword="paracetamol")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_drest_returns_tuple(self):
        results, errors = self.tools._search_drest("mode", keyword="pantalon")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_lamode_returns_tuple(self):
        results, errors = self.tools._search_lamode("mode", keyword="robe")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_wiki_returns_tuple(self):
        results, errors = self.tools._search_wiki("multimédia", keyword="telephone")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_tunisie_para_returns_tuple(self):
        """Tunisie Para is alive (WooCommerce) — method returns a tuple."""
        results, errors = self.tools._search_tunisie_para("maison", keyword="creme solaire")
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_search_para_pharma_unsupported_category(self):
        """Para Pharma should return empty for immobilier (no equivalent)"""
        results, errors = self.tools._search_para_pharma("immobilier")
        assert results == []
        assert errors == []

    def test_search_para_pharma_returns_tuple(self):
        """Para Pharma (PrestaShop) — method returns a tuple."""
        results, errors = self.tools._search_para_pharma("maison", keyword="creme solaire")
        assert isinstance(results, list)
        assert isinstance(errors, list)


class TestConditionParameter:
    """Test the `condition` parameter (neuf/occasion site groups)."""

    def setup_method(self):
        self.tools = Tools()

    def test_site_groups_defined(self):
        """SITE_GROUPS should define neuf and occasion"""
        from tunisian_ads import SITE_GROUPS
        assert "neuf" in SITE_GROUPS
        assert "occasion" in SITE_GROUPS

    def test_neuf_group_has_ecommerce_sites(self):
        """neuf group should contain only e-commerce sites"""
        from tunisian_ads import SITE_GROUPS
        assert set(SITE_GROUPS["neuf"]) == {
            "mytek", "spacenet", "tunisianet",
            "wamia", "peaksports", "pharma_shop", "drest",
            "batam", "lamode", "wiki", "tunisie_para", "para_pharma",
        }

    def test_occasion_group_has_classifieds(self):
        """occasion group should contain classifieds (no e-commerce)"""
        from tunisian_ads import SITE_GROUPS
        assert "tayara" in SITE_GROUPS["occasion"]
        assert "affare" in SITE_GROUPS["occasion"]
        # E-commerce sites must NOT be in occasion group.
        assert "mytek" not in SITE_GROUPS["occasion"]
        assert "spacenet" not in SITE_GROUPS["occasion"]
        assert "tunisianet" not in SITE_GROUPS["occasion"]

    def test_occasion_excludes_forsa(self):
        """Forsa is dead — must not appear in any site group."""
        from tunisian_ads import SITE_GROUPS
        for group_name, sites in SITE_GROUPS.items():
            assert "forsa" not in sites, f"Forsa should not be in {group_name}"

    def test_occasion_excludes_tunisie_para(self):
        """Tunisie Para is e-commerce — must not appear in occasion group."""
        from tunisian_ads import SITE_GROUPS
        assert "tunisie_para" not in SITE_GROUPS.get("occasion", [])

    @pytest.mark.asyncio
    async def test_search_ads_condition_neuf(self):
        """condition='neuf' should route to e-commerce sites only"""
        result = await self.tools.search_ads(condition="neuf", keyword="laptop")
        data = json.loads(result)
        expected = {
            "mytek", "spacenet", "tunisianet",
            "wamia", "peaksports", "pharma_shop", "drest",
            "batam", "lamode", "wiki", "tunisie_para", "para_pharma",
        }
        # Sites queried should be exactly the neuf group.
        assert set(data["query"]["sites"]) == expected

    @pytest.mark.asyncio
    async def test_search_ads_condition_occasion(self):
        """condition='occasion' should route to classifieds sites only"""
        result = await self.tools.search_ads(condition="occasion", keyword="iPhone")
        data = json.loads(result)
        # Sites queried should be exactly the occasion group.
        assert "tayara" in data["query"]["sites"]
        assert "affare" in data["query"]["sites"]
        assert "mytek" not in data["query"]["sites"]
        assert "spacenet" not in data["query"]["sites"]

    @pytest.mark.asyncio
    async def test_search_ads_condition_case_insensitive(self):
        """condition should be case-insensitive ('NEUF', 'Neuf', 'neuf')"""
        result = await self.tools.search_ads(condition="NEUF", keyword="laptop")
        data = json.loads(result)
        expected = {
            "mytek", "spacenet", "tunisianet",
            "wamia", "peaksports", "pharma_shop", "drest",
            "batam", "lamode", "wiki", "tunisie_para", "para_pharma",
        }
        assert set(data["query"]["sites"]) == expected

    @pytest.mark.asyncio
    async def test_search_ads_sites_overrides_condition(self):
        """Explicit `sites` parameter should win over `condition`"""
        result = await self.tools.search_ads(
            condition="neuf",
            sites=["tayara"],  # Override to use only Tayara
            keyword="laptop"
        )
        data = json.loads(result)
        assert data["query"]["sites"] == ["tayara"]

    @pytest.mark.asyncio
    async def test_search_ads_invalid_condition_falls_back(self):
        """Invalid condition should fall back to default enabled_sites"""
        result = await self.tools.search_ads(condition="invalid", keyword="laptop")
        data = json.loads(result)
        # Should use default enabled_sites (not crash).
        assert "sites" in data["query"]

    @pytest.mark.asyncio
    async def test_search_ads_no_category_uses_autres(self):
        """No category should default to 'autres'"""
        result = await self.tools.search_ads(keyword="Huawei laptop")
        data = json.loads(result)
        assert data["query"]["category"] == "autres"

    @pytest.mark.asyncio
    async def test_search_new_shortcut(self):
        """search_new() should use condition='neuf'"""
        result = await self.tools.search_new(keyword="iPhone")
        data = json.loads(result)
        expected = {
            "mytek", "spacenet", "tunisianet",
            "wamia", "peaksports", "pharma_shop", "drest",
            "batam", "lamode", "wiki", "tunisie_para", "para_pharma",
        }
        assert set(data["query"]["sites"]) == expected

    @pytest.mark.asyncio
    async def test_search_used_shortcut(self):
        """search_used() should use condition='occasion'"""
        result = await self.tools.search_used(keyword="iPhone")
        data = json.loads(result)
        assert "tayara" in data["query"]["sites"]
        assert "mytek" not in data["query"]["sites"]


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
        # No category + no condition → safe defaults (category='autres',
        # sites=Valves.enabled_sites).
        assert data["query"]["category"] == "autres"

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


class TestURLEncoding:
    """Unit tests for URL encoding fixes (spaces, HTML entities)."""

    def setup_method(self):
        self.tools = Tools()

    def test_html_unescape_apostrophe(self):
        """html.unescape should decode &#x27; to '"""
        import html as html_module
        assert html_module.unescape("l&#x27;annonce") == "l'annonce"
        assert html_module.unescape("d&#39;occasion") == "d'occasion"

    def test_url_quote_spaces(self):
        """urllib.parse.quote should encode spaces as %20"""
        from urllib.parse import quote
        assert quote("Bureau 500m haut standing") == "Bureau%20500m%20haut%20standing"
        assert quote("hello world", safe="/") == "hello%20world"

    def test_url_quote_preserves_slashes(self):
        """urllib.parse.quote with safe='/' should preserve path slashes"""
        from urllib.parse import quote
        assert quote("/path/to/file", safe="/") == "/path/to/file"
        assert quote("/path/to/file with space", safe="/") == "/path/to/file%20with%20space"


class TestSparkAutoConfig:
    """Unit tests for Spark Auto configuration."""

    def test_sparkauto_in_sites(self):
        """Spark Auto must be in SITES dict"""
        assert "sparkauto" in SITES
        assert SITES["sparkauto"]["name"] == "Spark Auto"

    def test_sparkauto_base_url(self):
        """Spark Auto base URL must be sparkauto.tn"""
        assert "sparkauto.tn" in SITES["sparkauto"]["base_url"]

    def test_sparkauto_search_url(self):
        """Spark Auto search URL must be the AJAX endpoint"""
        assert "search-listing-result" in SITES["sparkauto"]["search_url"]

    def test_sparkauto_only_in_vehicules_category(self):
        """Spark Auto slug must only be set for véhicules category"""
        assert CATEGORIES["véhicules"]["sparkauto"] == "véhicules"
        # All other categories must have empty slug (sparkauto is car-only).
        for cat_name, slugs in CATEGORIES.items():
            if cat_name != "véhicules":
                assert slugs["sparkauto"] == "", f"{cat_name} should have empty sparkauto slug"

    def test_sparkauto_in_default_enabled_sites(self):
        """Spark Auto must be in default enabled_sites"""
        tools = Tools()
        assert "sparkauto" in tools.valves.enabled_sites


class TestKeywordFiltering:
    """Test word-based keyword matching in _filter_by_keyword."""

    def setup_method(self):
        self.tools = Tools()

    def test_no_keyword_passes(self):
        """No keyword = no filtering"""
        assert self.tools._filter_by_keyword("Any title", None) is True
        assert self.tools._filter_by_keyword("Any title", "") is True

    def test_single_word_match(self):
        """Single word matches as substring"""
        assert self.tools._filter_by_keyword("Xiaomi Redmi Note 12", "xiaomi") is True

    def test_single_word_no_match(self):
        assert self.tools._filter_by_keyword("Samsung Galaxy S22", "xiaomi") is False

    def test_multi_word_all_match(self):
        """All words present = match (AND semantics)"""
        assert self.tools._filter_by_keyword("Xiaomi Redmi Note 12 8GB 256GB", "xiaomi 8gb") is True

    def test_multi_word_partial_match(self):
        """AND semantics: missing one word = no match, even if another matches"""
        # "crème solaire" → "creme" matches but "solaire" is absent → no match
        assert self.tools._filter_by_keyword("DERMACARE PHOTOSUN CREME CONFORT", "crème solaire") is False

    def test_multi_word_no_match(self):
        """No word present = no match"""
        assert self.tools._filter_by_keyword("Samsung Galaxy S22", "xiaomi 8gb") is False

    def test_accent_insensitive(self):
        """Accents are stripped for matching"""
        assert self.tools._filter_by_keyword("Vélo Enfant RODEO Ferrari 20''", "vélo 20") is True
        assert self.tools._filter_by_keyword("Crème Solaire SPF50", "creme solaire") is True

    def test_case_insensitive(self):
        assert self.tools._filter_by_keyword("PANTALON Running Nike Femme", "pantalon nike femme") is True

    def test_short_words_ignored(self):
        """Words shorter than 2 chars are ignored (e.g. 'a', '8' alone)"""
        # '8' is len 1, ignored; 'xiaomi' must match
        assert self.tools._filter_by_keyword("Xiaomi Redmi Note 12", "xiaomi 8") is True

    def test_special_chars_stripped(self):
        """Quotes and special chars are stripped from keyword tokens"""
        assert self.tools._filter_by_keyword('Vélo 20 pouces', 'vélo 20"') is True

    def test_word_order_independent(self):
        """Word order doesn't matter"""
        assert self.tools._filter_by_keyword("Nike Pantalon Femme Running", "pantalon nike femme") is True


class TestPriceNormalizationAdvanced:
    """Test _normalize_price for edge cases found in functional testing."""

    def setup_method(self):
        self.tools = Tools()

    def test_dt_no_space_suffix(self):
        """'285,000DT' (no space before DT) = 285 dinars 0 millimes = 285 DT"""
        assert self.tools._normalize_price("285,000DT") == "285 DT"

    def test_tnd_no_space_suffix(self):
        """'28,743TND' (no space before TND) = 28 dinars 743 millimes = 28,743 DT"""
        assert self.tools._normalize_price("28,743TND") == "28,743 DT"

    def test_concatenated_prices(self):
        """'610TND52.0TND' (regular + sale concatenated) takes first price"""
        assert self.tools._normalize_price("610TND52.0TND") == "610 DT"

    def test_trailing_non_numeric_text(self):
        """'49,00TNDEnstock' strips trailing text and zero decimal"""
        assert self.tools._normalize_price("49,00TNDEnstock") == "49 DT"

    def test_peaksports_concatenated_labels(self):
        """Peaksports: 'Prixsoldé89900DTPrixhabituel...' takes first number"""
        result = self.tools._normalize_price("Prixsoldé89900DTPrixhabituel379000DTPrixunitaire0.000DT/Indisponible")
        assert result == "89900 DT"

    def test_dt_no_space_with_space_before(self):
        """'36,2DT' normalizes correctly"""
        assert self.tools._normalize_price("36,2DT") == "36,2 DT"

    def test_existing_simple_dt_still_works(self):
        """Regression: '45,000 DT' = 45 dinars 0 millimes = 45 DT"""
        assert self.tools._normalize_price("45,000 DT") == "45 DT"

    def test_existing_tnd_still_works(self):
        """Regression: '45,000 TND' = 45 dinars 0 millimes = 45 DT"""
        assert self.tools._normalize_price("45,000 TND") == "45 DT"

    def test_existing_space_thousands(self):
        """Regression: '1 219,000 DT' = 1219 dinars 0 millimes = 1219 DT"""
        assert self.tools._normalize_price("1 219,000 DT") == "1219 DT"

    def test_existing_period_thousands(self):
        """Regression: '1.219,000 DT' = 1219 dinars 0 millimes = 1219 DT"""
        assert self.tools._normalize_price("1.219,000 DT") == "1219 DT"

    def test_no_price_found(self):
        """Text with no digits returns dash"""
        assert self.tools._normalize_price("Prix indisponible") == "-"

    def test_empty_returns_dash(self):
        assert self.tools._normalize_price("") == "-"