# -*- coding: utf-8 -*-
"""Kernel tests for tunisian_holiday_filter (issue #244 P1.2 / AC-3).

Table-driven greeting construction with injected clock/hijri/maghrib,
GreetingCache dedupe on tmp_path, and shell seams (injected
maghrib_checker, plugin-dir default cache path, public-name re-exports).
No network — the Aladhan HTTP call never runs.
"""
import os
import sys
import uuid
from datetime import date, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest

import tunisian_holiday_filter_kernel as k


ALL_OFF = {
    "wish_islamic_holidays": False,
    "wish_international_days": False,
    "wish_morning_greeting": False,
    "wish_friday_greeting": False,
    "wish_weekend_greeting": False,
}


def _flags(**over):
    flags = dict(ALL_OFF)
    flags.update(over)
    return flags


def _greet(now, hijri=None, *, maghrib=False, flags=None, cache=None, user_id="u1", today=None):
    return k.build_greeting(
        now,
        hijri,
        is_maghrib_passed=maghrib,
        flags=_flags() if flags is None else flags,
        cache=cache,
        user_id=user_id,
        today=today if today is not None else now.date(),
    )


# --- data tables -------------------------------------------------------------

def test_holiday_tables_moved_intact():
    assert len(k.TUNISIAN_HOLIDAYS) == 10
    assert len(k.INTERNATIONAL_DAYS) == 14
    assert len(k.RELIGIOUS_HOLIDAYS_HIJRI) == 5
    assert k.TUNISIAN_HOLIDAYS[date(1, 1, 1)] == ("Nouvel An", "رأس سنة إدارية")
    assert (9, 1) in k.RELIGIOUS_HOLIDAYS_HIJRI
    assert k.HOLIDAY_EMOJI == {"tunisian": "🎉", "islamic": "🕌"}
    assert k.SUNRISE_HOUR == 6
    assert k.TUNIS_COORDS == (36.8065, 10.1815)


# --- civil / international / hijri hits --------------------------------------

def test_civil_holiday_hit(tmp_path):
    out = _greet(datetime(2026, 3, 20, 15, 0))
    assert out is not None
    assert "Fête de l'Indépendance" in out
    assert "عيد الاستقلال" in out
    assert out.startswith("[INSTRUCTION POUR L'ASSISTANT:")


def test_civil_holiday_miss(tmp_path):
    # 2026-03-21: no civil holiday, no international day, all flags off
    assert _greet(datetime(2026, 3, 21, 15, 0)) is None


def test_international_day_flag_gated():
    out = _greet(datetime(2026, 3, 8, 15, 0), flags=_flags(wish_international_days=True))
    assert out is not None
    assert "Journée internationale des droits des femmes" in out
    # flag off → no greeting that day
    assert _greet(datetime(2026, 3, 8, 15, 0)) is None


def test_hijri_holiday_hit_with_fake_hijri():
    out = _greet(datetime(2026, 3, 21, 15, 0), hijri=(10, 1), flags=_flags(wish_islamic_holidays=True))
    assert out is not None
    assert "Aïd al-Fitr" in out
    assert "عيد الفطر المبارك" in out
    # flag off → nothing
    assert _greet(datetime(2026, 3, 21, 15, 0), hijri=(10, 1)) is None


# --- morning / maghrib / friday / weekend ------------------------------------

MORNING_CASES = [
    (5, False), (6, True), (10, True), (11, True), (12, False), (19, False),
]


@pytest.mark.parametrize("hour,fires", MORNING_CASES)
def test_morning_greeting_window(hour, fires):
    out = _greet(datetime(2026, 3, 21, hour, 30), flags=_flags(wish_morning_greeting=True))
    assert ("Sabah el kheyr" in out) is fires if out else not fires


def test_maghrib_greeting_ramadan_vs_not():
    flags = _flags(wish_morning_greeting=True)
    out_ramadan = _greet(datetime(2026, 3, 21, 19, 0), hijri=(9, 15), maghrib=True, flags=flags)
    assert "Saha chribtek" in out_ramadan
    assert "الله أكبر" in out_ramadan
    out_plain = _greet(datetime(2026, 3, 21, 19, 0), hijri=(5, 15), maghrib=True, flags=flags)
    assert "الله أكبر" in out_plain
    assert "Saha chribtek" not in out_plain
    # maghrib not passed → nothing
    assert _greet(datetime(2026, 3, 21, 19, 0), hijri=(5, 15), maghrib=False, flags=flags) is None


def test_friday_greeting():
    friday = datetime(2026, 11, 6, 15, 0)  # a real Friday
    assert friday.weekday() == 4
    out = _greet(friday, flags=_flags(wish_friday_greeting=True))
    assert "Joumou3a Moubarak" in out
    assert "جمعة مباركة" in out
    # other day → nothing
    assert _greet(datetime(2026, 11, 4, 15, 0), flags=_flags(wish_friday_greeting=True)) is None


WEEKEND_CASES = [
    (datetime(2026, 11, 6, 17, 30), True),   # Friday evening
    (datetime(2026, 11, 6, 20, 0), True),    # Friday night
    (datetime(2026, 11, 6, 10, 0), False),   # Friday morning
    (datetime(2026, 11, 7, 9, 0), True),     # Saturday
    (datetime(2026, 11, 8, 9, 0), False),    # Sunday
]


@pytest.mark.parametrize("now,fires", WEEKEND_CASES)
def test_weekend_greeting(now, fires):
    out = _greet(now, flags=_flags(wish_weekend_greeting=True))
    fired = out is not None and "Bon weekend" in out
    assert fired is fires


# --- GreetingCache ------------------------------------------------------------

def test_greeting_cache_dedupe_once_per_day(tmp_path):
    cache = k.GreetingCache(tmp_path / "greetings_cache.json")
    out1 = _greet(datetime(2026, 3, 20, 15, 0), cache=cache, user_id="u1")
    assert out1 is not None
    # second call same day → deduped
    out2 = _greet(datetime(2026, 3, 20, 16, 0), cache=cache, user_id="u1")
    assert out2 is None
    # different user still greeted
    out3 = _greet(datetime(2026, 3, 20, 16, 0), cache=cache, user_id="u2")
    assert out3 is not None
    # cache file written
    assert (tmp_path / "greetings_cache.json").exists()


def test_greeting_cache_survives_reload(tmp_path):
    path = tmp_path / "greetings_cache.json"
    cache = k.GreetingCache(path)
    cache.mark_greeted("u1", today=date(2026, 3, 20))
    reloaded = k.GreetingCache(path)
    assert reloaded.already_greeted_today("u1", today=date(2026, 3, 20)) is True
    assert reloaded.already_greeted_today("u1", today=date(2026, 3, 21)) is False
    assert reloaded.already_greeted_today("nobody", today=date(2026, 3, 20)) is False


def test_greeting_cache_corrupt_file_is_tolerated(tmp_path):
    path = tmp_path / "greetings_cache.json"
    path.write_text("{not json", encoding="utf-8")
    cache = k.GreetingCache(path)
    assert cache.state == {}
    assert cache.already_greeted_today("u1") is False


def test_greeting_cache_shared_state_dict(tmp_path):
    shared = {}
    cache = k.GreetingCache(tmp_path / "c.json", shared)
    cache.mark_greeted("u1", today=date(2026, 1, 1))
    assert shared["u1"] == date(2026, 1, 1)


# --- get_hijri_date -------------------------------------------------------------

@pytest.mark.skipif(not k.HIJRIDATE_AVAILABLE, reason="hijridate not installed")
def test_get_hijri_date_real():
    result = k.get_hijri_date(date(2026, 11, 2))
    assert result is not None
    month, day = result
    assert 1 <= month <= 12
    assert 1 <= day <= 30


def test_get_hijri_date_unavailable(monkeypatch):
    monkeypatch.setattr(k, "HIJRIDATE_AVAILABLE", False)
    assert k.get_hijri_date(date(2026, 11, 2)) is None


# --- shell seams ------------------------------------------------------------------

def test_shell_reexports_public_names():
    import tunisian_holiday_filter as shell

    for name in (
        "TUNISIAN_HOLIDAYS", "INTERNATIONAL_DAYS", "RELIGIOUS_HOLIDAYS_HIJRI",
        "HOLIDAY_EMOJI", "SUNRISE_HOUR", "TUNIS_COORDS",
    ):
        assert getattr(shell, name) is getattr(k, name), name
    assert hasattr(shell, "HIJRIDATE_AVAILABLE")
    assert hasattr(shell, "ALADHAN_AVAILABLE")
    assert shell.GreetingCache is k.GreetingCache
    assert shell.build_greeting is k.build_greeting
    assert shell.get_hijri_date is k.get_hijri_date
    assert hasattr(shell, "Filter")
    assert hasattr(shell, "Valves")


def test_shell_default_cache_path_and_shared_state(tmp_path):
    import tunisian_holiday_filter as shell

    f = shell.Filter()
    assert f._greetings_file.endswith(os.path.join("tunisian_holiday_filter", "greetings_cache.json"))
    assert f._greeting_cache.path == f._greetings_file
    assert f._greeting_cache.state is f._last_greeting
    # methods kept for existing tests
    for meth in ("_load_greetings", "_save_greetings", "_already_greeted_today",
                 "_mark_greeted", "_get_hijri_date", "_is_maghrib_passed",
                 "_is_maghrib_passed_sync", "_get_user_id"):
        assert callable(getattr(f, meth)), meth


@pytest.mark.asyncio
async def test_shell_inlet_uses_injected_maghrib_checker(tmp_path, monkeypatch):
    import tunisian_holiday_filter as shell

    f = shell.Filter()
    # redirect cache writes to tmp
    f._greeting_cache = k.GreetingCache(tmp_path / "cache.json", f._last_greeting)

    captured = {}

    async def fake_checker(coords, day):
        captured["coords"] = coords
        captured["day"] = day
        return True

    f._maghrib_checker = fake_checker
    f.valves.wish_morning_greeting = True
    f.valves.wish_islamic_holidays = False
    f.valves.wish_international_days = False
    f.valves.wish_friday_greeting = False
    f.valves.wish_weekend_greeting = False
    monkeypatch.setattr(f, "_get_hijri_date", lambda: (5, 15))

    class _FakeDatetime:
        @staticmethod
        def now():
            return datetime(2026, 3, 21, 19, 30)

    monkeypatch.setattr(shell, "datetime", _FakeDatetime)

    user_id = f"kernel-test-{uuid.uuid4().hex}"
    body = {"messages": [{"role": "user", "content": "Hello"}]}
    result = await f.inlet(body, {"user": {"id": user_id}})

    content = result["messages"][0]["content"]
    assert "Hello" in content
    assert "Salat al-Maghrib" in content
    assert "Saha chribtek" not in content
    assert captured["coords"] == k.TUNIS_COORDS
    # once-per-day dedupe went through the tmp cache
    assert f._greeting_cache.already_greeted_today(user_id) is True


@pytest.mark.asyncio
async def test_shell_inlet_dedupe_and_disabled_paths(tmp_path):
    import tunisian_holiday_filter as shell

    f = shell.Filter()
    f._greeting_cache = k.GreetingCache(tmp_path / "cache.json", f._last_greeting)
    f.valves.enabled = False
    body = {"messages": [{"role": "user", "content": "Hello"}]}
    assert await f.inlet(body, {"user": {"id": "x"}}) == body

    f.valves.enabled = True
    f._mark_greeted("dedup-user")
    body2 = {"messages": [{"role": "user", "content": "Hello"}]}
    out = await f.inlet(body2, {"user": {"id": "dedup-user"}})
    assert out["messages"][0]["content"] == "Hello"
