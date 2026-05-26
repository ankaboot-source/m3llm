"""
title: Islam
author: Badreddine
description: Outils islamiques pour Tunisie - horaires prieres, citations Coran et Hadith, audio Coran (Rich UI)
requirements: requests
version: 1.1.0
"""

import json
import re
from datetime import datetime
from typing import Optional, Union, Callable, Any
import requests
from pydantic import BaseModel, Field


API_VERSION = "1"
QURAN_API_BASE = "https://api.alquran.cloud/v1"
HADITH_API_BASE = "https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api"
PRAYER_API_BASE = "https://api.aladhan.com/v1"

TASHKEEL_PATTERN = re.compile(r'[\u064B-\u0652\u0670]')


def strip_tashkeel(text: str) -> str:
    return TASHKEEL_PATTERN.sub('', text)


DEFAULT_RECITER = "Husary_Mujawwad"
RECITER_FALLBACKS = [
    "Husary_Mujawwad",
    "Minshawy_Murattal",
    "Hudhaify",
    "Abdul_Basit_Murattal"
]

RECITER_NAMES = {
    "Husary_Mujawwad": "Mahmoud Khalil Al Husary (Qaloun)",
    "Minshawy_Murattal": "Muhammad Siddiq Al Minshawi (Nafi3)",
    "Hudhaify": "Ali Hudhaify",
    "Abdul_Basit_Murattal": "Abdul Basit"
}

RECITER_CDN_MAP = {
    "Husary_Mujawwad": "https://everyayah.com/data/Husary_128kbps_Mujawwad",
    "Minshawy_Murattal": "https://everyayah.com/data/Minshawy_Murattal_128kbps",
    "Hudhaify": "https://everyayah.com/data/Hudhaify_128kbps",
    "Abdul_Basit_Murattal": "https://everyayah.com/data/Abdul_Basit_Murattal_192kbps"
}

HADITH_COLLECTIONS = {
    "bukhari": {"ar": "ara-bukhari", "fr": "fra-bukhari"},
    "muslim": {"ar": "ara-muslim", "fr": "fra-muslim"},
    "abudawud": {"ar": "ara-abudawud", "fr": "fra-abudawud"},
    "tirmidhi": {"ar": "ara-tirmidhi", "fr": "fra-tirmidhi"},
    "nasai": {"ar": "ara-nasai", "fr": "fra-nasai"},
    "ibnmajah": {"ar": "ara-ibnmajah", "fr": "fra-ibnmajah"},
    "malik": {"ar": "ara-malik", "fr": "fra-malik"},
    "nawawi": {"ar": "ara-nawawi", "fr": "fra-nawawi"}
}

COUNTRY_PRAYER_METHODS = {
    "Tunisia": 18,
    "Algeria": 19,
    "Morocco": 21,
    "France": 12,
    "Turkey": 13,
    "Egypt": 5,
    "Makkah": 4,
    "Saudi arabia": 4,
    "Dubai": 16,
    "UAE": 16,
    "Kuwait": 9,
    "Qatar": 10,
    "singapore": 11,
    "Russia": 14,
    "Indonesia": 20,
    "Portugal": 22,
    "Jordan": 23,
    "USA": 2,
    "Canada": 2,
    "Iran": 7
}

TUNISIAN_CITIES = {
    "tunis": {"lat": 36.8065, "lng": 10.1815},
    "sfax": {"lat": 34.7025, "lng": 10.6354},
    "sousse": {"lat": 35.8254, "lng": 10.6089},
    "kairouan": {"lat": 35.6782, "lng": 10.0965},
    "bizerte": {"lat": 37.2744, "lng": 9.8739},
    "gabes": {"lat": 33.8815, "lng": 10.0983},
    "ariana": {"lat": 36.8965, "lng": 10.1935},
    "nabeul": {"lat": 36.4606, "lng": 10.7354},
    "benarous": {"lat": 36.7453, "lng": 10.2133},
    "mahdia": {"lat": 35.5047, "lng": 11.0622},
    "monastir": {"lat": 35.7642, "lng": 10.8233},
    "tataouin": {"lat": 33.0142, "lng": 10.0598},
    "medenine": {"lat": 33.3458, "lng": 10.4959},
    "gafsa": {"lat": 34.4227, "lng": 8.8323},
    "tozeur": {"lat": 33.9182, "lng": 8.1340},
    "sidibouzid": {"lat": 35.0381, "lng": 9.5153},
    "kasserine": {"lat": 35.1707, "lng": 8.8366},
    "jendouba": {"lat": 36.5003, "lng": 8.9391},
    "elkef": {"lat": 36.1802, "lng": 8.7118},
    "siliana": {"lat": 36.3736, "lng": 9.3683},
    "kebili": {"lat": 33.7306, "lng": 8.9712},
    "zaghouan": {"lat": 36.4101, "lng": 10.1429},
    "benihassen": {"lat": 36.6515, "lng": 10.3478},
    "manouba": {"lat": 36.7539, "lng": 10.0987}
}

ARABIC_CITY_NAMES = {
    "تونس": "tunis",
    "صفاقس": "sfax",
    "سوسة": "sousse",
    "القيروان": "kairouan",
    "بنزرت": "bizerte",
    "قابس": "gabes",
    "أريانة": "ariana",
    "نابل": "nabeul",
    "بن عروس": "benarous",
    "المهدية": "mahdia",
    "المنستير": "monastir",
    "تطاوين": "tataouin",
    "مدنين": "medenine",
    "قفصة": "gafsa",
    "توزر": "tozeur",
    "سيدي بوزيد": "sidibouzid",
    "القصرين": "kasserine",
    "جندوبة": "jendouba",
    "الكاف": "elkef",
    "سليانة": "siliana",
    "قبلي": "kebili",
    "زغوان": "zaghouan",
    "بني حسن": "benihassen",
    "منوبة": "manouba",
}

FRENCH_CITY_NAMES = {
    "tunis": "tunis",
    "sfax": "sfax",
    "sousse": "sousse",
    "kairouan": "kairouan",
    "bizerte": "bizerte",
    "gabes": "gabes",
    "gabès": "gabes",
    "ariana": "ariana",
    "la ariana": "ariana",
    "nabeul": "nabeul",
    "ben arous": "benarous",
    "benarous": "benarous",
    "mahdia": "mahdia",
    "monastir": "monastir",
    "tataouine": "tataouin",
    "tataouin": "tataouin",
    "medenine": "medenine",
    "médénine": "medenine",
    "gafsa": "gafsa",
    "tozeur": "tozeur",
    "sidi bouzid": "sidibouzid",
    "sidibouzid": "sidibouzid",
    "kasserine": "kasserine",
    "le kef": "elkef",
    "el kef": "elkef",
    "elkef": "elkef",
    "jendouba": "jendouba",
    "siliana": "siliana",
    "kebili": "kebili",
    "zaghouan": "zaghouan",
    "beni hassen": "benihassen",
    "benihassen": "benihassen",
    "manouba": "manouba",
}

PRAYER_NAMES = {
    "Fajr": {"ar": "الفجر", "fr": "Fajr"},
    "Sunrise": {"ar": "الشروق", "fr": "Lever"},
    "Dhuhr": {"ar": "الظهر", "fr": "Dhuhr"},
    "Asr": {"ar": "العصر", "fr": "Asr"},
    "Maghrib": {"ar": "المغرب", "fr": "Maghrib"},
    "Isha": {"ar": "العشاء", "fr": "Isha"},
    "Imsak": {"ar": "الإمساك", "fr": "Imsak"}
}


def create_rich_html(data: dict, context: str) -> str:
    """Create Rich UI HTML for prayer times"""
    html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        :root {{
            --primary: #2563eb;
            --secondary: #7c3aed;
            --bg: #ffffff;
            --bg-dark: #1e293b;
            --text: #1e293b;
            --text-light: #64748b;
            --card: #f8fafc;
            --border: #e2e8f0;
        }}
        @media (prefers-color-scheme: dark) {{
            :root {{
                --bg: #1e293b;
                --bg-dark: #0f172a;
                --text: #f1f5f9;
                --text-light: #94a3b8;
                --card: #334155;
                --border: #475569;
            }}
        }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: var(--bg);
            color: var(--text);
            padding: 16px;
            line-height: 1.5;
        }}
        .header {{
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 16px;
            padding-bottom: 12px;
            border-bottom: 1px solid var(--border);
        }}
        .icon {{
            width: 40px;
            height: 40px;
            background: linear-gradient(135deg, var(--primary), var(--secondary));
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-size: 20px;
        }}
        .title {{
            font-size: 1.1em;
            font-weight: 600;
        }}
        .subtitle {{
            font-size: 0.85em;
            color: var(--text-light);
        }}
        .location {{
            display: flex;
            align-items: center;
            gap: 8px;
            background: var(--card);
            padding: 8px 12px;
            border-radius: 8px;
            margin-bottom: 16px;
            font-size: 0.9em;
        }}
        .location-icon {{ color: var(--primary); }}
        .date-info {{
            display: flex;
            gap: 16px;
            margin-bottom: 16px;
            font-size: 0.85em;
        }}
        .date {{
            background: var(--card);
            padding: 6px 12px;
            border-radius: 6px;
        }}
        .date-label {{
            color: var(--text-light);
            font-size: 0.8em;
        }}
        .timings-table {{
            width: 100%;
            border-collapse: collapse;
            background: var(--card);
            border-radius: 12px;
            overflow: hidden;
        }}
        .timings-table th {{
            background: var(--bg-dark);
            color: white;
            padding: 10px 12px;
            text-align: left;
            font-size: 0.85em;
            font-weight: 500;
        }}
        .timings-table td {{
            padding: 12px;
            border-bottom: 1px solid var(--border);
            font-size: 0.9em;
        }}
        .timings-table tr:last-child td {{ border-bottom: none; }}
        .prayer-name {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .prayer-icon {{
            width: 28px;
            height: 28px;
            background: linear-gradient(135deg, var(--primary), var(--secondary));
            border-radius: 6px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-size: 14px;
        }}
        .time {{
            font-weight: 600;
            color: var(--primary);
            text-align: right;
        }}
        .current {{
            background: rgba(37, 99, 235, 0.1);
        }}
        .current td {{ font-weight: 500; }}
        .source {{
            margin-top: 12px;
            text-align: center;
            font-size: 0.75em;
            color: var(--text-light);
        }}
    </style>
</head>
<body>
    <div class="header">
        <div class="icon">🕌</div>
        <div>
            <div class="title">Horaires de Prières</div>
            <div class="subtitle">{data.get('city', 'Tunisie')}</div>
        </div>
    </div>
    <div class="location">
        <span class="location-icon">📍</span>
        <span>{data.get('city', '')}, {data.get('country', 'Tunisie')}</span>
    </div>
    <div class="date-info">
        <div class="date">
            <div class="date-label">Grégorien</div>
            <div>{data.get('date', '')}</div>
        </div>
        <div class="date">
            <div class="date-label">Hijri</div>
            <div>{data.get('hijri', '')}</div>
        </div>
    </div>
    <table class="timings-table">
        <tr>
            <th>Prière</th>
            <th style="text-align:right">Heure</th>
        </tr>
        {context}
    </table>
    <div class="source">Source: AlAdhan.com</div>
    <script>
        function reportHeight() {{
            const h = document.documentElement.scrollHeight;
            parent.postMessage({{ type: 'iframe:height', height: h }}, '*');
        }}
        window.addEventListener('load', reportHeight);
        new ResizeObserver(reportHeight).observe(document.body);
    </script>
</body>
</html>"""
    return html


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0"
        })

    class Valves(BaseModel):
        timeout_seconds: int = Field(default=15, description="Request timeout")
        default_city: str = Field(default="tunis", description="Default city in Tunisia")
        rich_ui_enabled: bool = Field(default=True, description="Enable Rich UI HTML output")

    def _normalize_city(self, city: str) -> str:
        normalized = city.strip().lower().replace(" ", "")
        if normalized in TUNISIAN_CITIES:
            return normalized
        if city.strip() in ARABIC_CITY_NAMES:
            return ARABIC_CITY_NAMES[city.strip()]
        stripped = city.strip().lower()
        if stripped in FRENCH_CITY_NAMES:
            return FRENCH_CITY_NAMES[stripped]
        stripped_nospace = stripped.replace(" ", "")
        if stripped_nospace in TUNISIAN_CITIES:
            return stripped_nospace
        if stripped_nospace in FRENCH_CITY_NAMES:
            return FRENCH_CITY_NAMES[stripped_nospace]
        return normalized

    def _get_audio_url(self, surah: int, reciter: str = DEFAULT_RECITER) -> str:
        cdn_base = RECITER_CDN_MAP.get(reciter, RECITER_CDN_MAP[DEFAULT_RECITER])
        return f"{cdn_base}/{surah:03d}001.mp3"

    def _validate_reciter(self, reciter: str) -> bool:
        return reciter in RECITER_FALLBACKS

    async def get_prayer_times(
        self,
        city: Optional[str] = None,
        country: str = "Tunisia",
        date: Optional[str] = None,
        school: int = 0,
        method: Optional[int] = None,
        rich_ui: bool = True,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        original_city = city or self.valves.default_city
        city = original_city.lower().replace(" ", "")
        
        if city not in TUNISIAN_CITIES:
            available = list(TUNISIAN_CITIES.keys())
            return json.dumps({
                "error": f"Ville '{original_city}' non trouvee",
                "available_cities": available[:10]
            }, ensure_ascii=False, indent=2)

        if not date:
            date = datetime.now().strftime("%Y-%m-%d")
        if method is not None:
            PRAYER_METHOD = method
        else:
            PRAYER_METHOD = COUNTRY_PRAYER_METHODS.get(country)
        params = {
            "city": city.capitalize(),
            "country": country,
            "method": PRAYER_METHOD,
            "school": school
        }

        try:
            url = f"{PRAYER_API_BASE}/timingsByCity/{date}"
            resp = self.session.get(url, params=params, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            data = resp.json()

            if "data" not in data:
                return json.dumps({"error": "Aucune donnee recue"}, indent=2)

            timings = data["data"]["timings"]
            hijri = data["data"].get("date", {}).get("hijri", {})
            
            result = {
                "city": city.capitalize(),
                "country": country,
                "date": date,
                "hijri": hijri.get("date", ""),
                "timings": {}
            }
            
            for key in ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]:
                result["timings"][key] = {
                    "fr": timings.get(key, ""),
                    "ar": PRAYER_NAMES.get(key, {}).get("ar", "")
                }

            if rich_ui and self.valves.rich_ui_enabled and __event_emitter__:
                rows = []
                for prayer, times in result["timings"].items():
                    rows.append(f"""
                    <tr>
                        <td>
                            <div class="prayer-name">
                                <div class="prayer-icon">{prayer[0]}</div>
                                <span>{prayer}</span>
                            </div>
                        </td>
                        <td class="time">{times['fr']}</td>
                    </tr>""")
                
                html = create_rich_html(result, "".join(rows))
                
                await __event_emitter__({
                    "type": "message", 
                    "data": {"content": html}
                })
            
            return json.dumps(result, ensure_ascii=False, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)}, indent=2)

    async def get_quran_verse(
        self,
        surah: int,
        ayah: int,
        language: str = "ar"
    ) -> str:
        language = language or "ar"
        if surah < 1 or surah > 114:
            return json.dumps({"error": "Numeros de sourate invalide (1-114)"}, indent=2)

        try:
            url = f"{QURAN_API_BASE}/ayah/{surah}:{ayah}"
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            data = resp.json()

            verse_data = data.get("data", {})
            text = verse_data.get("text", "")
            surah_info = verse_data.get("surah", {})
            surah_name = surah_info.get("name", "")

            return json.dumps({
                "surah": surah,
                "surah_name": surah_name,
                "ayah": ayah,
                "text": text,
                "language": "ar"
            }, ensure_ascii=False, indent=2)

        except requests.RequestException as e:
            return json.dumps({"error": f"Erreur: {str(e)}"}, indent=2)

    async def get_quran_audio(
        self,
        surah: int,
        ayah: Optional[int] = None,
        reciter: Optional[str] = None
    ) -> str:
        if surah < 1 or surah > 114:
            return json.dumps({"error": "Numeros de sourate invalide (1-114)"}, indent=2)
        
        selected_reciter = reciter if (reciter and self._validate_reciter(reciter)) else DEFAULT_RECITER
        cdn_base = RECITER_CDN_MAP.get(selected_reciter, RECITER_CDN_MAP[DEFAULT_RECITER])
        
        if ayah:
            verse_num = surah * 1000 + ayah
            audio_url = f"{cdn_base}/{verse_num:06d}.mp3"
        else:
            audio_url = f"{cdn_base}/{surah:03d}001.mp3"

        return json.dumps({
            "surah": surah,
            "ayah": ayah,
            "verse_key": f"{surah}:{ayah}" if ayah else None,
            "reciter": selected_reciter,
            "reciter_name": RECITER_NAMES.get(selected_reciter, selected_reciter),
            "audio_url": audio_url,
            "format": "mp3",
            "source": "EveryAyah.com"
        }, ensure_ascii=False, indent=2)

    async def get_hadith(
        self,
        collection: str,
        hadith_number: int,
        language: str = "fr"
    ) -> str:
        language = language or "fr"
        collection = collection.lower()
        
        if collection not in HADITH_COLLECTIONS:
            available = list(HADITH_COLLECTIONS.keys())
            return json.dumps({
                "error": f"Recueil '{collection}' non trouve",
                "available_collections": available
            }, ensure_ascii=False, indent=2)

        lang = "fr" if language.lower().startswith("fr") else "ar"
        if lang not in HADITH_COLLECTIONS[collection]:
            lang = "fr"
        edition = HADITH_COLLECTIONS[collection][lang]

        try:
            url = f"{HADITH_API_BASE}@{API_VERSION}/editions/{edition}/{hadith_number}.json"
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            data = resp.json()

            hadiths = data.get("hadiths", [])
            hadith_text = ""
            grade = ""
            
            for h in hadiths:
                if h.get("hadithnumber") == hadith_number:
                    hadith_text = h.get("text", h.get("hadith", ""))
                    grade = h.get("grades", h.get("grade", ""))
                    break

            if not hadith_text:
                return json.dumps({
                    "error": f"Hadith {hadith_number} non trouve"
                }, ensure_ascii=False, indent=2)

            collection_names = {
                "bukhari": "Sahih Bukhari",
                "muslim": "Sahih Muslim",
                "abudawud": "Sunan Abi Dawud",
                "tirmidhi": "Jami at-Tirmidhi",
                "nasai": "Sunan an-Nasai",
                "ibnmajah": "Sunan Ibn Majah",
                "malik": "Muwatta Malik",
                "nawawi": "40 Nawawi"
            }

            return json.dumps({
                "collection": collection,
                "collection_name": collection_names.get(collection, collection),
                "hadith_number": hadith_number,
                "text": hadith_text,
                "grade": grade if grade else "Sahih",
                "language": lang,
                "source": "Hadith API"
            }, ensure_ascii=False, indent=2)

        except requests.RequestException as e:
            return json.dumps({"error": f"Erreur: {str(e)}"}, indent=2)
        except json.JSONDecodeError:
            return json.dumps({
                "error": f"Hadith {hadith_number} non trouve"
            }, ensure_ascii=False, indent=2)

    async def search_hadith(
        self,
        query: str,
        collection: Optional[str] = None,
        language: str = "fr"
    ) -> str:
        language = language or "fr"
        results = []
        lang = "fr" if language.lower().startswith("fr") else "ar"

        collections_to_search = [collection] if collection and collection.lower() in HADITH_COLLECTIONS else list(HADITH_COLLECTIONS.keys())

        for coll in collections_to_search:
            if lang not in HADITH_COLLECTIONS[coll]:
                continue
            edition = HADITH_COLLECTIONS[coll][lang]
            try:
                url = f"{HADITH_API_BASE}@{API_VERSION}/editions/{edition}.min.json"
                resp = self.session.get(url, timeout=max(30, self.valves.timeout_seconds))
                if resp.status_code != 200:
                    continue
                data = resp.json()

                normalized_query = strip_tashkeel(query.lower())
                for hadith in data.get("hadiths", []):
                    text = hadith.get("text", "")
                    if normalized_query in strip_tashkeel(text.lower()):
                        results.append({
                            "collection": coll,
                            "hadith_number": int(hadith.get("hadithnumber", 0)),
                            "text": text[:200] + "..." if len(text) > 200 else text,
                            "grade": hadith.get("grades", "")
                        })
                        if len(results) >= 20:
                            break
                if len(results) >= 20:
                    break

            except (requests.RequestException, json.JSONDecodeError):
                continue

        return json.dumps({
            "query": query,
            "results": results,
            "count": len(results)
        }, ensure_ascii=False, indent=2)


class Meta:
    name = "Islam"
    description = "Outils islamiques pour Tunisie: horaires prieres (Rich UI), citations Coran, Hadith, audio Coran"
    icon_url = "https://favicon.shopeer.com/https://aladhan.com"
    category = "religion"
