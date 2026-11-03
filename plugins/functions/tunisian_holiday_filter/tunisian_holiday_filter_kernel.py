"""Pure kernel for the Tunisian Holiday Filter (issue #244 P1.2 / AC-3).

Holiday tables, the greeting builder over an injected clock / hijri pair /
maghrib flag / valve flags, and the JSON-backed once-per-day GreetingCache.
Zero OWUI imports, zero OWUI dunder params — the Aladhan HTTP maghrib
check stays in the tunisian_holiday_filter.py shell behind an injected
async ``maghrib_checker(coords, day) -> bool``, which passes concrete
values in here.
"""

# ruff: noqa: UP006, UP035, UP045, BLE001, S110, SIM114
# ^ Inherited from VERBATIM-moved legacy holiday tables (Dict/Tuple
#   annotations), legacy-mirrored signatures, best-effort cache I/O that
#   must never raise (blind except / except-pass), and the legacy weekend
#   greeting branch shape. Moved UNCHANGED by design (issue #244 Task 3).

import json
import os
from datetime import date
from typing import Dict, Optional, Tuple

try:
    from hijridate import Gregorian
    HIJRIDATE_AVAILABLE = True
except ImportError:
    HIJRIDATE_AVAILABLE = False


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


def get_hijri_date(d: date) -> Optional[Tuple[int, int]]:
    """Return ``(hijri_month, hijri_day)`` for a Gregorian date.

    None when hijridate is not installed (``HIJRIDATE_AVAILABLE`` is read
    at call time so hosts/tests can toggle it).
    """
    if not HIJRIDATE_AVAILABLE:
        return None
    hijri = Gregorian(d.year, d.month, d.day).to_hijri()
    return (hijri.month, hijri.day)


class GreetingCache:
    """Per-user once-per-day greeting dedupe, persisted as JSON.

    ``state`` lets the OWUI shell share its legacy ``_last_greeting`` dict
    BY REFERENCE — ``load()`` mutates it in place (clear+update) so dict
    identity is preserved. File format is the legacy
    ``{user_id: iso_date}`` JSON; missing/corrupt files and write errors
    are tolerated (best effort, never raises). ``today`` is injectable on
    both methods so tests never depend on the wall clock.
    """

    def __init__(self, path, state: Optional[dict] = None):
        self.path = path
        self.state = {} if state is None else state
        self.load()

    def load(self):
        try:
            if os.path.exists(self.path):
                with open(self.path, "r") as f:
                    data = json.load(f)
                loaded = {k: date.fromisoformat(v) for k, v in data.items()}
                self.state.clear()
                self.state.update(loaded)
        except Exception:
            self.state.clear()

    def save(self):
        try:
            with open(self.path, "w") as f:
                data = {k: v.isoformat() for k, v in self.state.items()}
                json.dump(data, f)
        except Exception:
            pass

    def already_greeted_today(self, user_id: str, today=None) -> bool:
        if today is None:
            today = date.today()
        last_date = self.state.get(user_id)
        return last_date == today

    def mark_greeted(self, user_id: str, today=None):
        if today is None:
            today = date.today()
        self.state[user_id] = today
        self.save()


def build_greeting(now, hijri, *, is_maghrib_passed, flags, cache, user_id,
                   today=None) -> Optional[str]:
    """Build the assistant greeting instruction for one request, or None.

    Pure: the host injects the clock (``now`` datetime / ``today`` date),
    the ``hijri`` (month, day) pair, the ``is_maghrib_passed`` flag (the
    shell resolves it via Aladhan), the valve ``flags`` dict and an
    optional ``GreetingCache`` for the once-per-day dedupe (dedupe and
    marking are skipped when cache is None). The greeting order and texts
    are the legacy ones: civil, international, islamic, morning, maghrib
    (iftar variant during Ramadan), Friday, weekend.
    """
    if today is None:
        today = now.date()

    if cache is not None and cache.already_greeted_today(user_id, today=today):
        return None

    greeting_parts = []

    for holiday_date, holiday_name in TUNISIAN_HOLIDAYS.items():
        if today.month == holiday_date.month and today.day == holiday_date.day:
            fr_name, ar_name = holiday_name
            greeting_parts.append(f"🎉 {fr_name} - {ar_name}! Joyeuse fête à la Tunisie! 🎉")
            break

    if flags.get("wish_international_days"):
        for day_date, day_name in INTERNATIONAL_DAYS.items():
            if today.month == day_date.month and today.day == day_date.day:
                fr_name, ar_name = day_name
                greeting_parts.append(f"🌍 {fr_name} - {ar_name} 🌍")
                break

    if flags.get("wish_islamic_holidays"):
        hijri_key = hijri
        if hijri_key and hijri_key in RELIGIOUS_HOLIDAYS_HIJRI:
            fr_name, ar_name = RELIGIOUS_HOLIDAYS_HIJRI[hijri_key]
            greeting_parts.append(f"🕌 {fr_name} - {ar_name} 🕌")

    if flags.get("wish_morning_greeting"):
        current_hour = now.hour
        if current_hour >= SUNRISE_HOUR and current_hour < 12:
            greeting_parts.append("صباح الخير! Sabah el kheyr ☀️")

    hijri_key = hijri
    is_ramadan = hijri_key and hijri_key[0] == 9

    if flags.get("wish_morning_greeting") and is_maghrib_passed:
        if is_ramadan:
            greeting_parts.append("الله أكبر! C'est l'heure de Salat al-Maghrib! IFTAR - وقت الإفطار! Saha chribtek! 🌙")
        else:
            greeting_parts.append("الله أكبر! C'est l'heure de Salat al-Maghrib! 🌙")

    if flags.get("wish_friday_greeting") and today.weekday() == 4:
        greeting_parts.append("جمعة مباركة! Joumou3a Moubarak! 🕌")

    if flags.get("wish_weekend_greeting"):
        if today.weekday() == 4 and now.hour >= 17:
            greeting_parts.append("Bon weekend! 🌴")
        elif today.weekday() == 5:
            greeting_parts.append("Bon weekend! 🌴")

    if not greeting_parts:
        return None

    greeting_text = "\n".join(greeting_parts)
    instruction = (
        f"[INSTRUCTION POUR L'ASSISTANT: Veuillez saluer l'utilisateur "
        f"en incluant dans votre réponse le message suivant :\n{greeting_text}]"
    )
    if cache is not None:
        cache.mark_greeted(user_id, today=today)
    return instruction
