"""Unit tests for football_tunisia_tool.py"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

import sys
sys.path.insert(0, str(__file__).rsplit('/tests/', 1)[0])
from football_tunisia import Tools


class TestToolsInit:
    """Tests for Tools class initialization."""

    def test_tools_init(self):
        tool = Tools()
        assert tool.BASE_URL_KAWARJI == "https://www.kawarji.com"
        assert tool.BASE_URL_FTF == "https://www.ftf.org.tn"
        assert tool.CURRENT_SEASON == "2025-2026"
        assert hasattr(tool, 'valves')
        assert hasattr(tool.valves, 'jina_api_key')
        assert hasattr(tool.valves, 'timeout')

    def test_valves_defaults(self):
        tool = Tools()
        assert tool.valves.jina_api_key == ""
        assert tool.valves.timeout == 30


class TestFetchUrl:
    """Tests for _fetch_url helper method."""

    @pytest.mark.asyncio
    async def test_fetch_url_success_via_jina(self):
        """When curl_cffi is not installed, falls back to Jina reader."""
        tool = Tools()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "Test content"

        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)
            result = await tool._fetch_url("https://example.com")
            assert "Test content" in result

    @pytest.mark.asyncio
    async def test_fetch_url_error_returns_empty(self):
        tool = Tools()

        with patch('httpx.AsyncClient') as mock_client:
            mock_instance = MagicMock()
            mock_instance.get = AsyncMock(side_effect=Exception("Network error"))
            mock_client.return_value.__aenter__.return_value = mock_instance

            result = await tool._fetch_url("https://example.com")
            assert result == ""


class TestGetLigue1Standings:
    """Tests for get_ligue1_standings function."""

    @pytest.mark.asyncio
    async def test_standings_fallback_returns_unavailable(self):
        tool = Tools()
        result = tool._get_standings_fallback()
        assert "Classement Ligue 1" in result
        assert "2025/2026" in result
        assert "pas disponibles" in result
        assert "kawarji.com" in result

    @pytest.mark.asyncio
    async def test_standings_emits_event(self):
        tool = Tools()
        event_mock = AsyncMock()
        await tool.get_ligue1_standings(__event_emitter__=event_mock)
        event_mock.assert_called_once()


class TestGetLigue1Results:
    """Tests for get_ligue1_results function."""

    @pytest.mark.asyncio
    async def test_results_unavailable_shows_round_number(self):
        tool = Tools()
        result = tool._get_results_unavailable(30)
        assert "30" in result
        assert "non disponibles" in result
        assert "kawarji.com" in result

    @pytest.mark.asyncio
    async def test_results_unavailable_with_round(self):
        tool = Tools()
        result = tool._get_results_unavailable(15)
        assert "15" in result
        assert "kawarji.com" in result

    @pytest.mark.asyncio
    async def test_results_emits_event(self):
        tool = Tools()
        event_mock = AsyncMock()
        await tool.get_ligue1_results(round_number=26, __event_emitter__=event_mock)
        event_mock.assert_called_once()

    @pytest.mark.asyncio
    async def test_detect_returns_zero_when_all_fail(self):
        tool = Tools()
        with patch.object(tool, '_fetch_url', AsyncMock(return_value="")):
            result = await tool._detect_latest_round()
            assert result == 0


class TestGetTopScorers:
    """Tests for get_top_scorers function."""

    @pytest.mark.asyncio
    async def test_scorers_fallback_unavailable(self):
        tool = Tools()
        result = tool._get_scorers_fallback()
        assert "Top Buteurs" in result
        assert "pas disponibles" in result
        assert "kawarji.com" in result


class TestGetTeamInfo:
    """Tests for get_team_info function."""

    @pytest.mark.asyncio
    async def test_team_info_fallback_unavailable(self):
        tool = Tools()
        result = tool._get_team_info_fallback("Espérance de Tunis")
        assert "Espérance de Tunis" in result
        assert "non disponibles" in result
        assert "kawarji.com" in result

    @pytest.mark.asyncio
    async def test_get_team_info_unknown_team(self):
        tool = Tools()
        result = await tool.get_team_info("Unknown Team")
        assert "non trouvée" in result


class TestGetUpcomingMatches:
    """Tests for get_upcoming_matches function."""

    @pytest.mark.asyncio
    async def test_upcoming_fallback_season_finished(self):
        tool = Tools()
        result = tool._get_upcoming_fallback(next_round=31)
        assert "saison" in result.lower()
        assert "terminée" in result.lower()

    @pytest.mark.asyncio
    async def test_upcoming_fallback_with_next_round(self):
        tool = Tools()
        result = tool._get_upcoming_fallback(next_round=28)
        assert "Journée 28" in result
        assert "kawarji.com" in result


class TestGetCupResults:
    """Tests for get_cup_results function."""

    @pytest.mark.asyncio
    async def test_cup_fallback_unavailable(self):
        tool = Tools()
        result = tool._get_cup_fallback()
        assert "Coupe de Tunisie" in result
        assert "pas disponibles" in result
        assert "kawarji.com" in result


class TestGetLigue2Standings:
    """Tests for get_ligue2_standings function."""

    @pytest.mark.asyncio
    async def test_ligue2_standings_emits_event(self):
        tool = Tools()
        event_mock = AsyncMock()
        await tool.get_ligue2_standings(group="A", __event_emitter__=event_mock)
        event_mock.assert_called_once()


class TestSearchTeam:
    """Tests for search_team function."""

    @pytest.mark.asyncio
    async def test_search_team_found(self):
        tool = Tools()
        result = await tool.search_team("Espérance de Tunis")
        assert "Espérance de Tunis" in result
        assert "EST" in result

    @pytest.mark.asyncio
    async def test_search_team_partial_match(self):
        tool = Tools()
        result = await tool.search_team("Sfaxien")
        assert "Club Sportif Sfaxien" in result
        assert "CSS" in result

    @pytest.mark.asyncio
    async def test_search_team_not_found(self):
        tool = Tools()
        result = await tool.search_team("XYZ Team")
        assert "Aucune équipe trouvée" in result
        assert "Ligue 1" in result


class TestGetSeasonHistory:
    """Tests for get_season_history function."""

    @pytest.mark.asyncio
    async def test_season_history_emits_event(self):
        tool = Tools()
        event_mock = AsyncMock()
        await tool.get_season_history(season="2024-2025", __event_emitter__=event_mock)
        event_mock.assert_called_once()


class TestGetHeadToHead:
    """Tests for get_head_to_head function."""

    @pytest.mark.asyncio
    async def test_head_to_head_emits_event(self):
        tool = Tools()
        event_mock = AsyncMock()
        await tool.get_head_to_head("Espérance de Tunis", "Club Africain", __event_emitter__=event_mock)
        event_mock.assert_called_once()


class TestGetPlayerInfo:
    """Tests for get_player_info function."""

    @pytest.mark.asyncio
    async def test_player_info_emits_event(self):
        tool = Tools()
        event_mock = AsyncMock()
        await tool.get_player_info("Firas Chawat", __event_emitter__=event_mock)
        event_mock.assert_called_once()


class TestGetTeamCalendar:
    """Tests for get_team_calendar function."""

    @pytest.mark.asyncio
    async def test_team_calendar_emits_event(self):
        tool = Tools()
        event_mock = AsyncMock()
        await tool.get_team_calendar("Espérance de Tunis", __event_emitter__=event_mock)
        event_mock.assert_called_once()


class TestGetFtfNews:
    """Tests for get_ftf_news function."""

    @pytest.mark.asyncio
    async def test_ftf_fallback(self):
        tool = Tools()
        result = tool._get_ftf_fallback()
        assert "FTF" in result
        assert "ftf.org.tn" in result


class TestIntegration:
    """Integration tests for complete workflows."""

    @pytest.mark.asyncio
    async def test_full_standings_returns_something(self):
        tool = Tools()
        result = tool._get_standings_fallback()
        assert result  # non-empty

    @pytest.mark.asyncio
    async def test_team_slugs_coverage(self):
        from football_tunisia import Tools as T
        expected_teams = [
            "espérance de tunis", "club africain", "club sportif sfaxien",
            "etoile du sahel", "stade tunisien"
        ]
        # The team_slugs dict is inside get_team_info, but teams are stored in the class
        # We validate by checking that the search_team method returns results for these teams
        tool = Tools()
        for team in expected_teams:
            result = await tool.search_team(team)
            assert team.lower() in result.lower()
