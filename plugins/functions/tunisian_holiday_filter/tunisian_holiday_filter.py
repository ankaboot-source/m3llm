# -*- coding: utf-8 -*-
"""
title: Holidays
description: Voeux de fête aux utilisateurs lors des jours fériés tunisiens et islamiques
Version: 2.0.0
"""

# ruff: noqa: UP009, UP006, UP035, UP045, BLE001
# ^ Inherited from VERBATIM-moved legacy code: frontmatter coding line,
#   Dict/Tuple/Optional annotations kept byte-exact, and the best-effort
#   blind-except sync-maghrib guard. Task 3 moves code UNCHANGED by design
#   (issue #244 P1.2 / AC-3).

import asyncio
import os
import sys as _sys
from datetime import date, datetime
from typing import Dict, Optional, Tuple

from pydantic import BaseModel, Field

# The kernel lives beside this shell. OpenWebUI loads this file standalone
# (spec_from_file_location), pytest imports it top-level from the plugin
# dir — make the kernel import work in every loading style.
_KERNEL_DIR = os.path.dirname(os.path.abspath(__file__))
if _KERNEL_DIR not in _sys.path:
    _sys.path.insert(0, _KERNEL_DIR)

from tunisian_holiday_filter_kernel import (
    HOLIDAY_EMOJI,
    INTERNATIONAL_DAYS,
    RELIGIOUS_HOLIDAYS_HIJRI,
    SUNRISE_HOUR,
    TUNIS_COORDS,
    TUNISIAN_HOLIDAYS,
    GreetingCache,
    build_greeting,
    get_hijri_date,
)

try:
    from hijridate import Gregorian  # noqa: F401 — availability flag mirrors prod
    HIJRIDATE_AVAILABLE = True
except ImportError:
    HIJRIDATE_AVAILABLE = False

try:
    from aladhan import Client, Coordinates
    ALADHAN_AVAILABLE = True
except ImportError:
    ALADHAN_AVAILABLE = False

# Public API preserved 1:1 from the pre-extraction plugin (issue #244
# Task 3): every moved name stays importable from this shell.
__all__ = [
    "ALADHAN_AVAILABLE",
    "HIJRIDATE_AVAILABLE",
    "HOLIDAY_EMOJI",
    "INTERNATIONAL_DAYS",
    "RELIGIOUS_HOLIDAYS_HIJRI",
    "SUNRISE_HOUR",
    "TUNISIAN_HOLIDAYS",
    "TUNIS_COORDS",
    "Filter",
    "GreetingCache",
    "Valves",
    "build_greeting",
    "get_hijri_date",
]


class Valves(BaseModel):
    enabled: bool = Field(default=True, description="Activer les vœux de fête nationale")
    wish_islamic_holidays: bool = Field(default=True, description="Souhaiter les fêtes islamiques (Aïd)")
    wish_international_days: bool = Field(default=True, description="Souhaiter les journées internationales (femmes, santé, environnement, droits humains...)")
    wish_morning_greeting: bool = Field(default=True, description="Souhaiter Sabah el Kheyr et Bon weekend")
    wish_friday_greeting: bool = Field(default=True, description="Souhaiter Joumou3a Moubarak le vendredi")
    wish_weekend_greeting: bool = Field(default=True, description="Souhaiter Bon weekend le vendredi soir et samedi")


class Filter:
    def __init__(self):
        self.valves = Valves()
        self.toggle = True
        self._last_greeting: Dict[str, date] = {}
        self._greetings_file = os.path.join(os.path.dirname(__file__), "greetings_cache.json")
        # The kernel GreetingCache SHARES _last_greeting by reference so
        # legacy dict access and the cache never diverge.
        self._greeting_cache = GreetingCache(self._greetings_file, self._last_greeting)
        # Injectable seam: hosts/tests may replace _maghrib_checker with
        # any async (coords, day) -> bool callable; the default routes to
        # the Aladhan HTTP check below.
        self._maghrib_checker = self._default_maghrib_checker
        self._load_greetings()

    def _load_greetings(self):
        self._greeting_cache.load()

    def _save_greetings(self):
        self._greeting_cache.save()

    def _get_user_id(self, __user__) -> str:
        if __user__ is None:
            return "anonymous"
        if isinstance(__user__, dict):
            return str(__user__.get("id", "anonymous"))
        return str(__user__)

    def _already_greeted_today(self, user_id: str) -> bool:
        return self._greeting_cache.already_greeted_today(user_id, today=date.today())

    def _mark_greeted(self, user_id: str):
        self._greeting_cache.mark_greeted(user_id, today=date.today())

    def _get_hijri_date(self) -> Optional[Tuple[int, int]]:
        if not HIJRIDATE_AVAILABLE:
            return None
        return get_hijri_date(date.today())

    async def _default_maghrib_checker(self, coords, day) -> Optional[bool]:
        """Default maghrib seam — routes to the Aladhan HTTP check.

        ``_is_maghrib_passed`` is resolved on the instance at call time so
        the historical patch seam keeps working.
        """
        return await self._is_maghrib_passed()

    def _is_maghrib_passed_sync(self) -> Optional[bool]:
        """Synchronous Aladhan call — wrapped in asyncio.to_thread by the async caller."""
        if not ALADHAN_AVAILABLE:
            return None
        try:
            client = Client()
            coords = Coordinates(36.8065, 10.1815)
            timings = client.get_today_times(coords)
            for prayer in timings:
                if prayer.get_en_name() == "Maghrib":
                    maghrib_dt = prayer.datetime_obj
                    now = datetime.now()
                    return now >= maghrib_dt
            return None
        except Exception:
            return None

    async def _is_maghrib_passed(self) -> Optional[bool]:
        """Async wrapper — offloads the blocking Aladhan HTTP call to a thread."""
        return await asyncio.to_thread(self._is_maghrib_passed_sync)

    async def inlet(self, body: dict, __metadata__: dict) -> dict:
        if not self.valves.enabled:
            return body

        messages = body.get("messages", [])
        if not messages:
            return body

        first_message = messages[0]
        if first_message.get("role") not in ("user", "admin"):
            return body

        user_id = self._get_user_id(__metadata__.get("user"))

        if self._already_greeted_today(user_id):
            return body

        # Clock, hijri and maghrib are resolved in the SHELL namespace
        # (historical patch seams: tunisian_holiday_filter.datetime /
        # .date and the instance methods), then injected into the pure
        # kernel builder.
        today = date.today()
        now = datetime.now()
        hijri = self._get_hijri_date()
        is_maghrib_passed = await self._maghrib_checker(TUNIS_COORDS, today)

        instruction = build_greeting(
            now,
            hijri,
            is_maghrib_passed=is_maghrib_passed,
            flags={
                "wish_islamic_holidays": self.valves.wish_islamic_holidays,
                "wish_international_days": self.valves.wish_international_days,
                "wish_morning_greeting": self.valves.wish_morning_greeting,
                "wish_friday_greeting": self.valves.wish_friday_greeting,
                "wish_weekend_greeting": self.valves.wish_weekend_greeting,
            },
            cache=self._greeting_cache,
            user_id=user_id,
            today=today,
        )

        if instruction:
            first_message["content"] += "\n\n" + instruction

        return body
