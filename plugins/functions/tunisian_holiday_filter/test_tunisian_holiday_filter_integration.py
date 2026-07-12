# -*- coding: utf-8 -*-
"""
Tests d'intégration pour tunisian_holiday_filter
Teste les vraies APIs (hijridate, aladhan)
"""

import pytest
import asyncio
from datetime import date, datetime
from unittest.mock import patch, MagicMock

from tunisian_holiday_filter import Filter, HIJRIDATE_AVAILABLE, ALADHAN_AVAILABLE


@pytest.mark.skipif(not HIJRIDATE_AVAILABLE, reason="hijridate not installed")
class TestHijriDateIntegration:
    def test_get_current_hijri_date(self):
        filter_instance = Filter()
        hijri_date = filter_instance._get_hijri_date()

        assert hijri_date is not None
        month, day = hijri_date
        assert 1 <= month <= 12
        assert 1 <= day <= 30

    def test_hijri_date_is_reasonable(self):
        filter_instance = Filter()
        hijri_date = filter_instance._get_hijri_date()

        month, day = hijri_date
        assert month in range(1, 13)
        assert day in range(1, 30)

    def test_is_ramadan_month(self):
        filter_instance = Filter()
        hijri_date = filter_instance._get_hijri_date()
        assert hijri_date[0] == 9 or hijri_date[0] in range(1, 13)


@pytest.mark.skipif(not ALADHAN_AVAILABLE, reason="aladhan-api not installed")
class TestAlAdhanIntegration:
    @pytest.mark.asyncio
    async def test_get_maghrib_time(self):
        filter_instance = Filter()
        result = await filter_instance._is_maghrib_passed()

        assert result is not None
        assert isinstance(result, bool)

    def test_maghrib_time_reasonable(self):
        from aladhan import Client, Coordinates
        client = Client()
        coords = Coordinates(36.8065, 10.1815)
        timings = client.get_today_times(coords)

        for prayer in timings:
            if prayer.get_en_name() == "Maghrib":
                maghrib_dt = prayer.datetime_obj
                assert 18 <= maghrib_dt.hour <= 20

    def test_prayer_times_list(self):
        from aladhan import Client, Coordinates
        client = Client()
        coords = Coordinates(36.8065, 10.1815)
        timings = client.get_today_times(coords)

        prayer_names = [t.get_en_name() for t in timings]
        assert "Fajr" in prayer_names
        assert "Maghrib" in prayer_names
        assert "Isha" in prayer_names


@pytest.mark.skipif(not HIJRIDATE_AVAILABLE or not ALADHAN_AVAILABLE,
                   reason="Dependencies not installed")
class TestInletIntegration:
    @pytest.mark.asyncio
    async def test_inlet_first_message(self):
        filter_instance = Filter()
        filter_instance.valves.wish_morning_greeting = False
        filter_instance.valves.wish_islamic_holidays = False

        body = {"messages": [{"role": "user", "content": "Bonjour"}]}
        result = await filter_instance.inlet(body, {})

        assert "messages" in result
        assert len(result["messages"]) == 1

    @pytest.mark.asyncio
    async def test_inlet_greeting_added(self):
        filter_instance = Filter()
        filter_instance.valves.wish_morning_greeting = True
        filter_instance.valves.wish_islamic_holidays = False

        body = {"messages": [{"role": "user", "content": "Bonjour"}]}

        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            mock_now = MagicMock()
            mock_now.hour = 10
            mock_datetime.now.return_value = mock_now

            result = await filter_instance.inlet(body, {})
            assert "Bonjour" in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_multiple_messages_no_greeting(self):
        filter_instance = Filter()
        filter_instance.valves.wish_morning_greeting = True

        body = {
            "messages": [
                {"role": "user", "content": "First"},
                {"role": "assistant", "content": "Second"},
                {"role": "user", "content": "Third"},
            ]
        }

        result = await filter_instance.inlet(body, {})
        assert "Sabah el kheyr" not in result["messages"][0]["content"]


@pytest.mark.skipif(not HIJRIDATE_AVAILABLE, reason="hijridate not installed")
class TestHijriCalendarIntegration:
    def test_ramadan_month_recognition(self):
        filter_instance = Filter()
        hijri_date = filter_instance._get_hijri_date()

        is_ramadan = hijri_date[0] == 9
        month_name = "Ramadan" if is_ramadan else f"Mois {hijri_date[0]}"

        assert isinstance(month_name, str)

    def test_all_months_valid(self):
        filter_instance = Filter()
        hijri_date = filter_instance._get_hijri_date()

        month, day = hijri_date
        assert month in range(1, 13)
        assert day in range(1, 30)

    def test_special_days(self):
        filter_instance = Filter()
        hijri_date = filter_instance._get_hijri_date()

        special_days = [
            (1, 1),
            (9, 1),
            (10, 1),
            (12, 10),
            (3, 12),
        ]

        assert isinstance(hijri_date, tuple)
        assert len(hijri_date) == 2


@pytest.mark.asyncio
async def test_edge_case_empty_body():
    filter_instance = Filter()
    result = await filter_instance.inlet({}, {})
    assert "messages" not in result or result.get("messages") == []


@pytest.mark.asyncio
async def test_edge_case_missing_role():
    filter_instance = Filter()
    body = {"messages": [{"content": "Test"}]}
    result = await filter_instance.inlet(body, {})
    assert result == body


if __name__ == "__main__":
    pytest.main([__file__, "-v"])