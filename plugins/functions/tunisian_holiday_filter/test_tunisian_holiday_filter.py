# -*- coding: utf-8 -*-
"""
Tests unitaires pour tunisian_holiday_filter
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import date, datetime
from pydantic import ValidationError

from tunisian_holiday_filter import (
    Filter,
    Valves,
    TUNISIAN_HOLIDAYS,
    INTERNATIONAL_DAYS,
    RELIGIOUS_HOLIDAYS_HIJRI,
    SUNRISE_HOUR,
    HIJRIDATE_AVAILABLE,
    ALADHAN_AVAILABLE,
)


class TestValves:
    def test_valves_defaults(self):
        valves = Valves()
        assert valves.enabled is True
        assert valves.wish_islamic_holidays is True
        assert valves.wish_morning_greeting is True
        assert valves.wish_friday_greeting is True
        assert valves.wish_weekend_greeting is True

    def test_valves_custom_values(self):
        valves = Valves(enabled=False, wish_islamic_holidays=False, wish_morning_greeting=False, wish_friday_greeting=False, wish_weekend_greeting=False)
        assert valves.enabled is False
        assert valves.wish_islamic_holidays is False
        assert valves.wish_morning_greeting is False
        assert valves.wish_friday_greeting is False
        assert valves.wish_weekend_greeting is False


class TestFilterInit:
    def test_filter_init(self):
        filter_instance = Filter()
        assert filter_instance.valves.enabled is True
        assert filter_instance.toggle is True


class TestHijriDate:
    @patch("tunisian_holiday_filter.HIJRIDATE_AVAILABLE", False)
    def test_get_hijri_date_unavailable(self):
        filter_instance = Filter()
        result = filter_instance._get_hijri_date()
        assert result is None

    @pytest.mark.skipif(not HIJRIDATE_AVAILABLE, reason="hijridate not installed")
    def test_get_hijri_date_available(self):
        filter_instance = Filter()
        result = filter_instance._get_hijri_date()
        assert result is not None
        assert isinstance(result, tuple)
        assert len(result) == 2


class TestMaghribPassed:
    @pytest.mark.asyncio
    @patch("tunisian_holiday_filter.ALADHAN_AVAILABLE", False)
    async def test_is_maghrib_passed_unavailable(self):
        filter_instance = Filter()
        result = await filter_instance._is_maghrib_passed()
        assert result is None

    @pytest.mark.asyncio
    @patch("tunisian_holiday_filter.ALADHAN_AVAILABLE", True)
    @patch("tunisian_holiday_filter.Client", create=True)
    @patch("tunisian_holiday_filter.Coordinates", create=True)
    async def test_is_maghrib_passed_before(self, mock_coords_class, mock_client_class):
        mock_prayer = MagicMock()
        mock_prayer.get_en_name.return_value = "Maghrib"
        mock_prayer.datetime_obj = datetime(2026, 4, 24, 18, 30)
        mock_client = MagicMock()
        mock_client.get_today_times.return_value = [mock_prayer]
        mock_client_class.return_value = mock_client

        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            mock_now = MagicMock()
            mock_now.__ge__ = lambda self, other: False
            mock_datetime.now.return_value = mock_now

            filter_instance = Filter()
            result = await filter_instance._is_maghrib_passed()
            assert result is False

    @pytest.mark.asyncio
    @patch("tunisian_holiday_filter.ALADHAN_AVAILABLE", True)
    @patch("tunisian_holiday_filter.Client", create=True)
    @patch("tunisian_holiday_filter.Coordinates", create=True)
    async def test_is_maghrib_passed_after(self, mock_coords_class, mock_client_class):
        mock_prayer = MagicMock()
        mock_prayer.get_en_name.return_value = "Maghrib"
        mock_prayer.datetime_obj = datetime(2026, 4, 24, 18, 30)
        mock_client = MagicMock()
        mock_client.get_today_times.return_value = [mock_prayer]
        mock_client_class.return_value = mock_client

        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            mock_now = datetime(2026, 4, 24, 19, 0)
            mock_datetime.now.return_value = mock_now

            filter_instance = Filter()
            result = await filter_instance._is_maghrib_passed()
            assert result is True


class TestInlet:
    @pytest.mark.asyncio
    async def test_inlet_disabled(self):
        filter_instance = Filter()
        filter_instance.valves.enabled = False

        body = {"messages": [{"role": "user", "content": "Hello"}]}
        result = await filter_instance.inlet(body, {"user": {"id": "test_user_1"}})

        assert result == body
        assert "Sabah el kheyr" not in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_empty_messages(self):
        filter_instance = Filter()
        body = {"messages": []}
        result = await filter_instance.inlet(body, {"user": {"id": "test_user_2"}})
        assert result == body

    @pytest.mark.asyncio
    async def test_inlet_no_messages(self):
        filter_instance = Filter()
        body = {}
        result = await filter_instance.inlet(body, {"user": {"id": "test_user_3"}})
        assert result == body

    @pytest.mark.asyncio
    async def test_inlet_system_message(self):
        filter_instance = Filter()
        body = {"messages": [{"role": "system", "content": "System"}]}
        result = await filter_instance.inlet(body, {"user": {"id": "test_user_4"}})
        assert result == body

    @pytest.mark.asyncio
    async def test_inlet_second_message(self):
        filter_instance = Filter()
        filter_instance.valves.wish_morning_greeting = True
        filter_instance.valves.wish_islamic_holidays = False
        filter_instance.valves.wish_friday_greeting = False
        filter_instance.valves.wish_weekend_greeting = False

        body = {
            "messages": [
                {"role": "user", "content": "First"},
                {"role": "assistant", "content": "Second"},
            ]
        }
        result = await filter_instance.inlet(body, {"user": {"id": "test_user_5"}})

        assert "Sabah el kheyr" not in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_sabah_el_kheyr_morning(self):
        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            mock_now = MagicMock()
            mock_now.hour = 10
            mock_datetime.now.return_value = mock_now

            filter_instance = Filter()
            filter_instance.valves.wish_morning_greeting = True
            filter_instance.valves.wish_islamic_holidays = False
            filter_instance.valves.wish_friday_greeting = False
            filter_instance.valves.wish_weekend_greeting = False

            body = {"messages": [{"role": "user", "content": "Hello"}]}
            result = await filter_instance.inlet(body, {"user": {"id": "test_user_6"}})

            assert "Sabah el kheyr" in result["messages"][0]["content"]
            assert "صباح الخير" in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_no_sabah_el_kheyr_evening(self):
        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            mock_now = MagicMock()
            mock_now.hour = 20
            mock_datetime.now.return_value = mock_now

            filter_instance = Filter()
            filter_instance.valves.wish_morning_greeting = True
            filter_instance.valves.wish_islamic_holidays = False
            filter_instance.valves.wish_friday_greeting = False
            filter_instance.valves.wish_weekend_greeting = False

            body = {"messages": [{"role": "user", "content": "Hello"}]}
            result = await filter_instance.inlet(body, {"user": {"id": "test_user_7"}})

            assert "Sabah el kheyr" not in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_maghrib_ramadan(self):
        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            mock_now = MagicMock()
            mock_now.hour = 19
            mock_now.minute = 30
            mock_datetime.now.return_value = mock_now

            filter_instance = Filter()
            filter_instance.valves.wish_morning_greeting = True
            filter_instance.valves.wish_islamic_holidays = False
            filter_instance.valves.wish_friday_greeting = False
            filter_instance.valves.wish_weekend_greeting = False

            with patch.object(filter_instance, "_is_maghrib_passed", new=AsyncMock(return_value=True)):
                with patch.object(filter_instance, "_get_hijri_date", return_value=(9, 15)):
                    body = {"messages": [{"role": "user", "content": "Hello"}]}
                    result = await filter_instance.inlet(body, {"user": {"id": "test_user_8"}})

                    assert "Saha chribtek" in result["messages"][0]["content"]
                    assert "الله أكبر" in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_maghrib_no_ramadan(self):
        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            mock_now = MagicMock()
            mock_now.hour = 19
            mock_now.minute = 30
            mock_datetime.now.return_value = mock_now

            filter_instance = Filter()
            filter_instance.valves.wish_morning_greeting = True
            filter_instance.valves.wish_islamic_holidays = False
            filter_instance.valves.wish_friday_greeting = False
            filter_instance.valves.wish_weekend_greeting = False

            with patch.object(filter_instance, "_is_maghrib_passed", new=AsyncMock(return_value=True)):
                with patch.object(filter_instance, "_get_hijri_date", return_value=(5, 15)):
                    body = {"messages": [{"role": "user", "content": "Hello"}]}
                    result = await filter_instance.inlet(body, {"user": {"id": "test_user_9"}})

                    assert "Saha chribtek" not in result["messages"][0]["content"]
                    assert "الله أكبر" in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_friday_greeting(self):
        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            mock_now = MagicMock()
            mock_now.hour = 10
            mock_datetime.now.return_value = mock_now
            mock_datetime.strptime = datetime.strptime

            with patch("tunisian_holiday_filter.date") as mock_date:
                mock_date.today.return_value = MagicMock(weekday=lambda: 4)

                filter_instance = Filter()
                filter_instance.valves.wish_friday_greeting = True
                filter_instance.valves.wish_morning_greeting = False
                filter_instance.valves.wish_islamic_holidays = False
                filter_instance.valves.wish_weekend_greeting = False

                with patch.object(filter_instance, "_get_hijri_date", return_value=(5, 15)):
                    body = {"messages": [{"role": "user", "content": "Hello"}]}
                    result = await filter_instance.inlet(body, {"user": {"id": "test_user_10"}})

                    assert "Joumou3a Moubarak" in result["messages"][0]["content"]
                    assert "جمعة مباركة" in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_friday_no_greeting_when_disabled(self):
        filter_instance = Filter()
        filter_instance.valves.wish_friday_greeting = False
        filter_instance.valves.wish_morning_greeting = False
        filter_instance.valves.wish_islamic_holidays = False
        filter_instance.valves.wish_weekend_greeting = False

        with patch.object(filter_instance, "_get_hijri_date", return_value=(5, 15)):
            body = {"messages": [{"role": "user", "content": "Hello"}]}
            result = await filter_instance.inlet(body, {"user": {"id": "test_user_11"}})

            assert "Joumou3a Moubarak" not in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_saturday_weekend_greeting(self):
        filter_instance = Filter()
        filter_instance.valves.wish_weekend_greeting = True
        filter_instance.valves.wish_morning_greeting = False
        filter_instance.valves.wish_islamic_holidays = False
        filter_instance.valves.wish_friday_greeting = False

        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            with patch.object(filter_instance, "_get_hijri_date", return_value=(5, 15)):
                mock_now = MagicMock()
                mock_now.hour = 10
                mock_datetime.now.return_value = mock_now

                with patch("tunisian_holiday_filter.date") as mock_date:
                    mock_date.today.return_value = MagicMock(weekday=lambda: 5)

                    body = {"messages": [{"role": "user", "content": "Hello"}]}
                    result = await filter_instance.inlet(body, {"user": {"id": "test_user_12"}})

                    assert "Bon weekend" in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_friday_evening_weekend_greeting(self):
        filter_instance = Filter()
        filter_instance.valves.wish_weekend_greeting = True
        filter_instance.valves.wish_morning_greeting = False
        filter_instance.valves.wish_islamic_holidays = False
        filter_instance.valves.wish_friday_greeting = False

        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            with patch.object(filter_instance, "_get_hijri_date", return_value=(5, 15)):
                mock_now = MagicMock()
                mock_now.hour = 18
                mock_datetime.now.return_value = mock_now

                with patch("tunisian_holiday_filter.date") as mock_date:
                    mock_date.today.return_value = MagicMock(weekday=lambda: 4)

                    body = {"messages": [{"role": "user", "content": "Hello"}]}
                    result = await filter_instance.inlet(body, {"user": {"id": "test_user_13"}})

                    assert "Bon weekend" in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_friday_before_17_no_weekend(self):
        filter_instance = Filter()
        filter_instance.valves.wish_weekend_greeting = True
        filter_instance.valves.wish_morning_greeting = False
        filter_instance.valves.wish_islamic_holidays = False
        filter_instance.valves.wish_friday_greeting = False

        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            with patch.object(filter_instance, "_get_hijri_date", return_value=(5, 15)):
                mock_now = MagicMock()
                mock_now.hour = 10
                mock_datetime.now.return_value = mock_now

                with patch("tunisian_holiday_filter.date") as mock_date:
                    mock_date.today.return_value = MagicMock(weekday=lambda: 4)

                    body = {"messages": [{"role": "user", "content": "Hello"}]}
                    result = await filter_instance.inlet(body, {"user": {"id": "test_user_14"}})

                    assert "Bon weekend" not in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_friday_20h_weekend_greeting(self):
        filter_instance = Filter()
        filter_instance.valves.wish_weekend_greeting = True
        filter_instance.valves.wish_morning_greeting = False
        filter_instance.valves.wish_islamic_holidays = False
        filter_instance.valves.wish_friday_greeting = False

        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            with patch.object(filter_instance, "_get_hijri_date", return_value=(5, 15)):
                mock_now = MagicMock()
                mock_now.hour = 20
                mock_now.minute = 10
                mock_datetime.now.return_value = mock_now

                with patch("tunisian_holiday_filter.date") as mock_date:
                    mock_date.today.return_value = MagicMock(weekday=lambda: 4)

                    body = {"messages": [{"role": "user", "content": "Hello"}]}
                    result = await filter_instance.inlet(body, {"user": {"id": "test_user_15"}})

                    assert "Bon weekend" in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_already_greeted_today(self):
        filter_instance = Filter()
        filter_instance.valves.wish_morning_greeting = True
        filter_instance.valves.wish_islamic_holidays = False
        filter_instance.valves.wish_friday_greeting = False
        filter_instance.valves.wish_weekend_greeting = False

        filter_instance._last_greeting["already_greeted_user"] = date.today()

        body = {"messages": [{"role": "user", "content": "Hello"}]}
        result = await filter_instance.inlet(body, {"user": {"id": "already_greeted_user"}})

        assert "Sabah el kheyr" not in result["messages"][0]["content"]

    @pytest.mark.asyncio
    async def test_inlet_different_user_gets_greeting(self):
        filter_instance = Filter()
        filter_instance.valves.wish_morning_greeting = True
        filter_instance.valves.wish_islamic_holidays = False
        filter_instance.valves.wish_friday_greeting = False
        filter_instance.valves.wish_weekend_greeting = False

        filter_instance._last_greeting["other_user"] = date.today()

        with patch("tunisian_holiday_filter.datetime") as mock_datetime:
            mock_now = MagicMock()
            mock_now.hour = 10
            mock_datetime.now.return_value = mock_now

            body = {"messages": [{"role": "user", "content": "Hello"}]}
            result = await filter_instance.inlet(body, {"user": {"id": "new_user"}})

            assert "Sabah el kheyr" in result["messages"][0]["content"]


class TestTunisianHolidays:
    def test_holidays_count(self):
        assert len(TUNISIAN_HOLIDAYS) == 10

    def test_holidays_format(self):
        for holiday_date, holiday_names in TUNISIAN_HOLIDAYS.items():
            assert isinstance(holiday_date, date)
            assert isinstance(holiday_names, tuple)
            assert len(holiday_names) == 2
            assert isinstance(holiday_names[0], str)
            assert isinstance(holiday_names[1], str)

    def test_new_year(self):
        assert date(1, 1, 1) in TUNISIAN_HOLIDAYS
        assert TUNISIAN_HOLIDAYS[date(1, 1, 1)] == ("Nouvel An", "رأس سنة إدارية")

    def test_all_holidays_have_unique_dates(self):
        dates = list(TUNISIAN_HOLIDAYS.keys())
        assert len(dates) == len(set(dates))


class TestReligiousHolidays:
    def test_holidays_count(self):
        assert len(RELIGIOUS_HOLIDAYS_HIJRI) == 5

    def test_holidays_format(self):
        for hijri_key, holiday_names in RELIGIOUS_HOLIDAYS_HIJRI.items():
            assert isinstance(hijri_key, tuple)
            assert len(hijri_key) == 2
            assert isinstance(holiday_names, tuple)
            assert len(holiday_names) == 2

    def test_ramadan_entry(self):
        assert (9, 1) in RELIGIOUS_HOLIDAYS_HIJRI
        assert "Ramadan" in RELIGIOUS_HOLIDAYS_HIJRI[(9, 1)][0]


class TestSunriseHour:
    def test_sunrise_hour_value(self):
        assert SUNRISE_HOUR == 6


class TestDependenciesAvailable:
    def test_hijridate_status(self):
        assert HIJRIDATE_AVAILABLE is True

    def test_aladhan_status(self):
        assert ALADHAN_AVAILABLE is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])