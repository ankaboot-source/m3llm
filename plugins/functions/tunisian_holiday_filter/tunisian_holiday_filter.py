# -*- coding: utf-8 -*-
"""
title: Holidays
description: Voeux de fête aux utilisateurs lors des jours fériés tunisiens et islamiques
Version: 2.0.0
"""

from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import Dict, Optional, Tuple
import asyncio
import os
import json

try:
    from hijridate import Gregorian
    HIJRIDATE_AVAILABLE = True
except ImportError:
    HIJRIDATE_AVAILABLE = False

try:
    from aladhan import Client, Coordinates
    ALADHAN_AVAILABLE = True
except ImportError:
    ALADHAN_AVAILABLE = False

SUNRISE_HOUR = 6
TUNIS_COORDS = (36.8065, 10.1815)  # latitude, longitude

TUNISIAN_HOLIDAYS: Dict[date, Tuple[str, str]] = {
    date(1, 1, 1): ("Nouvel An", "رأس سنة إدارية"),
    date(1, 1, 14): ("Fête de la Révolution et de la Jeunesse", "عيد الثورة والشباب"),
    date(1, 3, 20): ("Fête de l'Indépendance", "عيد الاستقلال"),
    date(1, 4, 9): ("Commémoration des Martyrs", "عيد الشهداء"),
    date(1, 5, 1): ("Fête du Travail", "عيد الشغل"),
    date(1, 7, 25): ("Fête de la République", "عيد الجمهورية"),
    date(1, 8, 13): ("Fête de la Femme", "عيد المرأة"),
    date(1, 9, 11): ("Fête nationale de l'Arbre", "عيد الشجرة"),
    date(1, 10, 15): ("Fête de l'Évacuation", "عيد الجلاء"),
    date(1, 12, 17): ("Fête de la Révolution", "عيد الثورة"),
}

# Journées internationales faisant consensus en Tunisie (commémorations, non fériées).
INTERNATIONAL_DAYS: Dict[date, Tuple[str, str]] = {
    date(1, 2, 11): ("Journée internationale des femmes et des filles scientifiques", "اليوم الدولي للمرأة والفتاة في العلم"),
    date(1, 3, 8): ("Journée internationale des droits des femmes", "اليوم العالمي للمرأة"),
    date(1, 3, 22): ("Journée mondiale de l'eau", "اليوم العالمي للمياه"),
    date(1, 4, 7): ("Journée mondiale de la santé", "اليوم العالمي للصحة"),
    date(1, 5, 17): ("Journée mondiale des télécommunications", "اليوم العالمي للاتصالات"),
    date(1, 6, 5): ("Journée mondiale de l'environnement", "اليوم العالمي للبيئة"),
    date(1, 8, 12): ("Journée internationale de la jeunesse", "اليوم الدولي للشباب"),
    date(1, 9, 8): ("Journée internationale de l'alphabétisation", "اليوم الدولي لمحو الأمية"),
    date(1, 9, 21): ("Journée internationale de la paix", "اليوم الدولي للسلام"),
    date(1, 10, 16): ("Journée mondiale de l'alimentation", "اليوم العالمي للغذاء"),
    date(1, 10, 24): ("Journée des Nations Unies", "يوم الأمم المتحدة"),
    date(1, 11, 16): ("Journée internationale de la tolérance", "اليوم الدولي للتسامح"),
    date(1, 11, 25): ("Journée internationale pour l'élimination de la violence à l'égard des femmes", "اليوم الدولي للقضاء على العنف ضد المرأة"),
    date(1, 12, 10): ("Journée des droits de l'homme", "يوم حقوق الإنسان"),
}

RELIGIOUS_HOLIDAYS_HIJRI: Dict[Tuple[int, int], Tuple[str, str]] = {
    (1, 1): ("Nouvel An Hégirien", "رأس السنة الهجرية"),
    (9, 1): ("Entrée du mois de Ramadan / Debut du Ramadan", "أَعْظِمَ اللهُ أَفْضَالَكُمْ - بداية شهر رمضان المبارك"),
    (10, 1): ("Aïd al-Fitr", "عيد الفطر المبارك"),
    (12, 10): ("Aïd al-Adha", "عيد الأضحى المبارك"),
    (3, 12): ("Mawlid an-Nabawi", "المولد النبوي الشريف"),
}

HOLIDAY_EMOJI = {
    "tunisian": "🎉",
    "islamic": "🕌",
}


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
        self._load_greetings()

    def _load_greetings(self):
        try:
            if os.path.exists(self._greetings_file):
                with open(self._greetings_file, "r") as f:
                    data = json.load(f)
                    self._last_greeting = {k: date.fromisoformat(v) for k, v in data.items()}
        except Exception:
            self._last_greeting = {}

    def _save_greetings(self):
        try:
            with open(self._greetings_file, "w") as f:
                data = {k: v.isoformat() for k, v in self._last_greeting.items()}
                json.dump(data, f)
        except Exception:
            pass

    def _get_user_id(self, __user__) -> str:
        if __user__ is None:
            return "anonymous"
        if isinstance(__user__, dict):
            return str(__user__.get("id", "anonymous"))
        return str(__user__)

    def _already_greeted_today(self, user_id: str) -> bool:
        today = date.today()
        last_date = self._last_greeting.get(user_id)
        return last_date == today

    def _mark_greeted(self, user_id: str):
        self._last_greeting[user_id] = date.today()
        self._save_greetings()

    def _get_hijri_date(self) -> Optional[Tuple[int, int]]:
        if not HIJRIDATE_AVAILABLE:
            return None
        today = date.today()
        hijri = Gregorian(today.year, today.month, today.day).to_hijri()
        return (hijri.month, hijri.day)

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

        today = date.today()
        greeting_parts = []

        for holiday_date, holiday_name in TUNISIAN_HOLIDAYS.items():
            if today.month == holiday_date.month and today.day == holiday_date.day:
                fr_name, ar_name = holiday_name
                greeting_parts.append(f"🎉 {fr_name} - {ar_name}! Joyeuse fête à la Tunisie! 🎉")
                break

        if self.valves.wish_international_days:
            for day_date, day_name in INTERNATIONAL_DAYS.items():
                if today.month == day_date.month and today.day == day_date.day:
                    fr_name, ar_name = day_name
                    greeting_parts.append(f"🌍 {fr_name} - {ar_name} 🌍")
                    break

        if self.valves.wish_islamic_holidays:
            hijri_key = self._get_hijri_date()
            if hijri_key and hijri_key in RELIGIOUS_HOLIDAYS_HIJRI:
                fr_name, ar_name = RELIGIOUS_HOLIDAYS_HIJRI[hijri_key]
                greeting_parts.append(f"🕌 {fr_name} - {ar_name} 🕌")

        if self.valves.wish_morning_greeting:
            current_hour = datetime.now().hour
            if current_hour >= SUNRISE_HOUR and current_hour < 12:
                greeting_parts.append("صباح الخير! Sabah el kheyr ☀️")

        hijri_key = self._get_hijri_date()
        is_ramadan = hijri_key and hijri_key[0] == 9
        is_maghrib_passed = await self._is_maghrib_passed()

        if self.valves.wish_morning_greeting and is_maghrib_passed:
            if is_ramadan:
                greeting_parts.append("الله أكبر! C'est l'heure de Salat al-Maghrib! IFTAR - وقت الإفطار! Saha chribtek! 🌙")
            else:
                greeting_parts.append("الله أكبر! C'est l'heure de Salat al-Maghrib! 🌙")

        if self.valves.wish_friday_greeting and today.weekday() == 4:
            greeting_parts.append("جمعة مباركة! Joumou3a Moubarak! 🕌")

        if self.valves.wish_weekend_greeting:
            now = datetime.now()
            if today.weekday() == 4 and now.hour >= 17:
                greeting_parts.append("Bon weekend! 🌴")
            elif today.weekday() == 5:
                greeting_parts.append("Bon weekend! 🌴")

        if greeting_parts:
            greeting_text = "\n".join(greeting_parts)
            instruction = (
                f"[INSTRUCTION POUR L'ASSISTANT: Veuillez saluer l'utilisateur "
                f"en incluant dans votre réponse le message suivant :\n{greeting_text}]"
            )
            first_message["content"] += "\n\n" + instruction
            self._mark_greeted(user_id)

        return body
