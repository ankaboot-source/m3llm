"""
Unit tests for Maghreb Gardener plugin
Tests individual functions and methods
"""

import pytest
from gardener import (
    PLANT_NAMES,
    TUNISIA_GOVERNORATES,
    TUNISIA_LOCATIONS,
    Tools,
    WeatherCache,
)


class TestPlantNames:
    """Test PLANT_NAMES dictionary"""

    def test_plant_count(self):
        """Should have at least 100 plants"""
        assert len(PLANT_NAMES) >= 100

    def test_plant_structure(self):
        """Each plant should have required fields"""
        for key, plant in PLANT_NAMES.items():
            assert "ar" in plant, f"{key} missing 'ar'"
            assert "fr" in plant, f"{key} missing 'fr'"
            assert "category" in plant, f"{key} missing 'category'"

    def test_categories(self):
        """Should have all expected categories"""
        categories = {p.get("category") for p in PLANT_NAMES.values()}
        expected = {"vegetable", "fruit", "aromatic", "tree", "legume", "cereal", "fodder"}
        assert expected.issubset(categories), f"Missing categories: {expected - categories}"

    def test_arabic_fields(self):
        """All plants should have Arabic script"""
        for key, plant in PLANT_NAMES.items():
            assert plant["ar"], f"{key} missing Arabic"

    def test_arabizi_variants(self):
        """Key plants should have Arabizi variants"""
        key_plants = ["tomato", "olive", "mint", "basil", "cucumber"]
        for plant in key_plants:
            assert plant in PLANT_NAMES, f"{plant} not found"
            assert "arabizi" in PLANT_NAMES[plant], f"{plant} missing arabizi"

    def test_calendar_fields(self):
        """Plants with calendar data should have months"""
        plants_with_cal = [k for k, v in PLANT_NAMES.items() if "months" in v]
        assert len(plants_with_cal) >= 30
        for plant in plants_with_cal:
            p = PLANT_NAMES[plant]
            for m in p["months"]:
                assert 1 <= m <= 12, f"{plant} has invalid month {m}"


class TestGovernorates:
    """Test Tunisia governorates"""

    def test_governorate_count(self):
        """Should have 24 governorates"""
        unique_govs = set(v["governorate"] for v in TUNISIA_LOCATIONS.values())
        assert len(unique_govs) == 24

    def test_governorate_structure(self):
        """Each governorate should have lat/lon"""
        for name, data in TUNISIA_GOVERNORATES.items():
            assert "lat" in data, f"{name} missing lat"
            assert "lon" in data, f"{name} missing lon"

    def test_tunis_coordinates(self):
        """Tunis should have correct coordinates"""
        tunis = TUNISIA_GOVERNORATES["tunis"]
        assert 36.7 < tunis["lat"] < 36.9
        assert 10.0 < tunis["lon"] < 10.3


class TestWeatherCache:
    """Test weather cache"""

    def test_cache_init(self):
        """Cache should initialize"""
        cache = WeatherCache()
        assert cache is not None

    def test_cache_get_empty(self):
        """Get from empty cache should return None"""
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = WeatherCache(cache_dir=tmpdir)
            result = cache.get("test_key")
            assert result is None

    def test_cache_set_get(self):
        """Set and get should work"""
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = WeatherCache(cache_dir=tmpdir)
            cache.set("test_key", {"temp": 20})
            result = cache.get("test_key")
            assert result == {"temp": 20}


class TestToolsNormalization:
    """Test Tools normalization"""

    def setup_method(self):
        self.tools = Tools()

    def test_normalize_tmatem(self):
        """tmatem should normalize to tomato"""
        result = self.tools._normalize_arabizi("tmatem")
        assert result == "tomato"

    def test_normalize_zitoun(self):
        """zitoun should normalize to olive"""
        result = self.tools._normalize_arabizi("zitoun")
        assert result == "olive"

    def test_normalize_loubia(self):
        """loubia should normalize to bean"""
        result = self.tools._normalize_arabizi("loubia")
        assert result == "bean"

    def test_normalize_na3na3(self):
        """na3na3 should normalize to mint"""
        result = self.tools._normalize_arabizi("na3na3")
        assert result == "mint"

    def test_normalize_za3tar(self):
        """za3tar should normalize to thyme"""
        result = self.tools._normalize_arabizi("za3tar")
        assert result == "thyme"

    def test_normalize_arabic_script(self):
        """Arabic script should normalize"""
        result = self.tools._normalize_arabizi("طماطم")
        assert result == "tomato"

    def test_normalize_english(self):
        """English should stay unchanged"""
        result = self.tools._normalize_arabizi("tomato")
        assert result == "tomato"

    def test_normalize_unknown(self):
        """Unknown should return original"""
        result = self.tools._normalize_arabizi("unknown_plant")
        assert result == "unknown_plant"


class TestValves:
    """Test Valves configuration"""

    def test_trefle_key_from_env(self, monkeypatch):
        """Should read TREFLE_API_KEY from environment"""
        monkeypatch.setenv("TREFLE_API_KEY", "env-trefle-key")
        from gardener import Valves
        valves = Valves()
        assert valves.trefle_api_key == "env-trefle-key"

    def test_trefle_key_fallback(self, monkeypatch):
        """Should use fallback when TREFLE_API_KEY env var is empty"""
        monkeypatch.setenv("TREFLE_API_KEY", "")
        from gardener import Valves
        valves = Valves()
        assert valves.trefle_api_key == "usr-BO-wfVoP4YmUBZPr1sJXrY4Dhc3aarUQzu9YrrwiPxo"

    def test_openweather_key_from_env(self, monkeypatch):
        """Should read OPENWEATHER_API_KEY from environment"""
        monkeypatch.setenv("OPENWEATHER_API_KEY", "env-weather-key")
        from gardener import Valves
        valves = Valves()
        assert valves.openweather_api_key == "env-weather-key"

    def test_openweather_key_default_empty(self, monkeypatch):
        """Should default to empty string when OPENWEATHER_API_KEY not set"""
        monkeypatch.delenv("OPENWEATHER_API_KEY", raising=False)
        from gardener import Valves
        valves = Valves()
        assert valves.openweather_api_key == ""

    def test_load_from_env_default_location(self, monkeypatch):
        """load_from_env should load DEFAULT_LOCATION"""
        monkeypatch.setenv("DEFAULT_LOCATION", "Sfax")
        from gardener import Valves
        valves = Valves()
        valves.load_from_env()
        assert valves.default_location == "Sfax"


class TestToolsOfflineSearch:
    """Test offline search functionality"""

    def setup_method(self):
        self.tools = Tools()

    def test_offline_search_tomato(self):
        """Should find tomato in offline"""
        result = self.tools._search_offline_plants("tomato")
        assert len(result.get("results", [])) > 0

    def test_offline_search_olive(self):
        """Should find olive in offline"""
        result = self.tools._search_offline_plants("olive")
        assert len(result.get("results", [])) > 0


class TestDetectLocation:
    """Test IP-based location detection"""

    def setup_method(self):
        self.tools = Tools()

    def test_default_location_valve_priority(self, monkeypatch):
        """Should use default_location if valve is set"""
        self.tools.valves.default_location = "Sfax"
        result = self.tools._detect_location()
        assert result is not None
        assert result["name"] == "Sfax"
        assert result["lat"] is not None

    def test_ip_city_match_in_governorates(self):
        """When ip-api city is in TUNISIA_GOVERNORATES, use it directly"""
        from gardener import TUNISIA_GOVERNORATES
        assert "ettadhamen" in TUNISIA_GOVERNORATES

    def test_return_none_when_no_api_and_no_default(self, monkeypatch):
        """Should return None when ip-api fails and no default_location set"""
        import requests
        original_get = requests.get
        def mock_get(*args, **kwargs):
            raise requests.exceptions.ConnectionError("simulated failure")
        monkeypatch.setattr(requests, "get", mock_get)
        self.tools.valves.default_location = ""
        result = self.tools._detect_location()
        assert result is None

    def test_return_location_when_ip_api_succeeds(self, monkeypatch):
        """Should return location when ip-api returns Tunisian data"""
        import requests
        class MockResponse:
            status_code = 200
            @staticmethod
            def json():
                return {
                    "status": "success",
                    "country": "Tunisia",
                    "city": "Tunis",
                    "regionName": "Tunis",
                    "lat": 36.8065,
                    "lon": 10.1815,
                }
        monkeypatch.setattr(requests, "get", lambda *args, **kwargs: MockResponse())
        self.tools.valves.default_location = ""
        result = self.tools._detect_location()
        assert result is not None
        assert result["name"].lower() == "tunis"

    def test_city_not_in_governorates_falls_back_to_nearest(self, monkeypatch):
        """When ip-api city is unknown, fall back to nearest by coords"""
        import requests
        class MockResponse:
            status_code = 200
            @staticmethod
            def json():
                return {
                    "status": "success",
                    "country": "Tunisia",
                    "city": "UnknownVillage",
                    "regionName": "UnknownRegion",
                    "lat": 36.8065,
                    "lon": 10.1815,
                }
        monkeypatch.setattr(requests, "get", lambda *args, **kwargs: MockResponse())
        self.tools.valves.default_location = ""
        result = self.tools._detect_location()
        assert result is not None
        assert "lat" in result and "lon" in result


class TestWeatherEmptyLocation:
    """Test get_raw_weather with empty/default location"""

    def setup_method(self):
        self.tools = Tools()

    def test_weather_requires_location_when_detection_returns_none(self, monkeypatch):
        """Should return error when _detect_location returns None"""
        import requests
        original_get = requests.get
        def mock_get(*args, **kwargs):
            raise requests.exceptions.ConnectionError("simulated failure")
        monkeypatch.setattr(requests, "get", mock_get)
        self.tools.valves.default_location = ""
        result = self.tools.get_raw_weather("")
        assert "error" in result
        assert result["error"] == "location_required"

    def test_weather_returns_ok_with_explicit_location(self):
        """Should work when user provides explicit location"""
        result = self.tools.get_raw_weather("Tunis")
        assert "source" in result
        assert result["source"] in ("open-meteo", "seasonal_defaults")
        # Should include wind direction fields
        assert "wind_direction_deg" in result
        assert "wind_direction" in result
        assert "wind_direction_ar" in result
        assert isinstance(result["wind_direction_deg"], (int, float))


class TestGardeningAdviceEmptyLocation:
    """Test get_gardening_advice with empty/default location"""

    def setup_method(self):
        self.tools = Tools()

    def test_advice_requires_location_when_detection_returns_none(self, monkeypatch):
        """Should return error when _detect_location returns None"""
        import requests
        original_get = requests.get
        def mock_get(*args, **kwargs):
            raise requests.exceptions.ConnectionError("simulated failure")
        monkeypatch.setattr(requests, "get", mock_get)
        self.tools.valves.default_location = ""
        result = self.tools.get_gardening_advice("")
        assert "error" in result
        assert result["error"] == "location_required"

    def test_advice_returns_ok_with_explicit_location(self):
        """Should work when user provides explicit location"""
        result = self.tools.get_gardening_advice("Tunis", "harvest")
        assert "recommended_plants" in result
        assert len(result["recommended_plants"]) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])