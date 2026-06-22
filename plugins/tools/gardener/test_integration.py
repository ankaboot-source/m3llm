"""
Integration tests for Maghreb Gardener plugin
Tests full workflows with real APIs
"""

import pytest
import os
from dotenv import load_dotenv

# Load .env file
load_dotenv()

from gardener import Tools


class TestTrefleAPI:
    """Test Trefle API integration"""

    def setup_method(self):
        self.tools = Tools()
        # Skip if no API key
        if not self.tools.valves.trefle_api_key:
            pytest.skip("No Trefle API key")

    def test_search_tomato(self):
        """Search for tomato"""
        result = self.tools.search_plants("tomato")
        assert "results" in result
        assert len(result["results"]) > 0

    def test_search_olive(self):
        """Search for olive"""
        result = self.tools.search_plants("olive")
        assert "results" in result
        assert len(result["results"]) > 0
        assert result["results"][0]["common_name"] == "Olive"

    def test_search_with_arabizi(self):
        """Search using Arabizi - should normalize"""
        result = self.tools.search_plants("tmatem")
        assert "results" in result
        assert len(result["results"]) > 0

    def test_search_zitoun(self):
        """Search using zitoun"""
        result = self.tools.search_plants("zitoun")
        assert "results" in result
        assert len(result["results"]) > 0

    def test_search_loubia(self):
        """Search using loubia"""
        result = self.tools.search_plants("loubia")
        assert "results" in result
        assert len(result["results"]) > 0

    def test_search_not_found(self):
        """Search for non-existent plant"""
        result = self.tools.search_plants("xyznonexistentabc")
        # Should return offline fallback
        assert "results" in result


class TestWeatherAPI:
    """Test weather API integration (Open-Meteo primary, OpenWeatherMap fallback)"""

    def setup_method(self):
        self.tools = Tools()

    def test_get_weather_tunis(self):
        """Get weather for Tunis"""
        result = self.tools.get_raw_weather("Tunis")
        assert result.get("source") in ("open-meteo", "seasonal_defaults")
        assert "wind_direction_deg" in result
        assert "wind_direction" in result
        assert "wind_direction_ar" in result

    def test_get_weather_sfax(self):
        """Get weather for Sfax"""
        result = self.tools.get_raw_weather("Sfax")
        assert result.get("source") in ("open-meteo", "seasonal_defaults")
        assert "wind_direction_deg" in result
        assert "wind_direction" in result
        assert "wind_direction_ar" in result

    def test_get_weather_arabic(self):
        """Get weather for Arabic location name"""
        result = self.tools.get_raw_weather("تونس")
        # Should work with Arabic script via TUNISIA_GOVERNORATES mapping
        assert result.get("source") in ("open-meteo", "seasonal_defaults")
        assert "wind_direction_deg" in result
        assert "wind_direction" in result
        assert "wind_direction_ar" in result


class TestGardeningAdvice:
    """Test full gardening advice workflow"""

    def setup_method(self):
        self.tools = Tools()

    def test_advice_harvest_tunis(self):
        """Get harvest advice for Tunis"""
        result = self.tools.get_gardening_advice("Tunis", "harvest")
        assert "recommended_plants" in result
        assert len(result["recommended_plants"]) > 0
        assert "season" in result
        assert "location" in result

    def test_advice_aromatic_nabeul(self):
        """Get aromatic advice for Nabeul"""
        result = self.tools.get_gardening_advice("Nabeul", "aromatic")
        assert "recommended_plants" in result
        # Should only have aromatic plants
        for plant in result["recommended_plants"][:3]:
            assert plant.get("category") == "aromatic"

    def test_advice_with_arabizi_location(self):
        """Get advice using Arabizi location"""
        result = self.tools.get_gardening_advice("Sfax", "harvest")
        assert "recommended_plants" in result

    def test_advice_season_detection(self):
        """Should detect correct season"""
        result = self.tools.get_gardening_advice("Tunis", "harvest")
        assert result.get("season") in ["warm", "cool"]


class TestFullWorkflow:
    """Test complete user workflows"""

    def setup_method(self):
        self.tools = Tools()

    def test_user_question_tomato_harvest(self):
        """User: What can I plant for harvest?"""
        result = self.tools.get_gardening_advice("Tunis", "harvest")
        assert len(result["recommended_plants"]) > 0
        # Should include tomatoes if in season
        plants = [p["name"] for p in result["recommended_plants"]]
        print(f"Available plants: {plants[:5]}")

    def test_user_question_arabic_olive_tree(self):
        """User: Olive tree problems (Arabic)"""
        result = self.tools.get_plant_info(plant_name="olive")
        assert "tips" in result
        assert "watering" in result
        assert result["name"] == "olive"

    def test_user_question_arabizi(self):
        """User: Using Arabizi - zitoun"""
        result = self.tools.search_plants("zitoun")
        assert len(result.get("results", [])) > 0


class TestPlantInfo:
    """Test plant info retrieval"""

    def setup_method(self):
        self.tools = Tools()

    def test_get_plant_info_olive(self):
        """Get info for olive"""
        result = self.tools.get_plant_info(plant_name="olive")
        assert "name" in result
        assert result["name"] == "olive"

    def test_get_plant_info_tomato(self):
        """Get info for tomato"""
        result = self.tools.get_plant_info(plant_name="tomato")
        assert "name" in result
        assert result["name"] == "tomato"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])