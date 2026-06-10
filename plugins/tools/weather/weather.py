"""
title: Météo
description: Carte météo interactive bilingue (français/arabe) avec conditions de baignade inspirée de OpenWebui-Tools/weather.
author: M3LLM Team
requirements: requests
version: 1.0.0
"""

import requests
from datetime import datetime
from typing import Optional, Callable, Awaitable
from pydantic import BaseModel, Field
from fastapi.responses import HTMLResponse

# ---------------------------------------------------------------------------
# WMO Weather Code → French / Arabic label + emoji
# ---------------------------------------------------------------------------

WMO_CODES = {
    0: ("Ciel dégagé", "السماء صافية", "☀️"),
    1: ("Majoritairement dégagé", "السماء صافية شوية", "🌤️"),
    2: ("Partiellement nuageux", "غيوم جزئية", "⛅"),
    3: ("Couvert", "غيوم كثيفة", "☁️"),
    45: ("Brouillard", "ضباب", "🌫️"),
    48: ("Brouillard givrant", "ضباب جليدي", "🌫️"),
    51: ("Bruine légère", "نقاط مطر خفيفة", "🌦️"),
    53: ("Bruine modérée", "نقاط مطر متوسطة", "🌦️"),
    55: ("Bruine dense", "نقاط مطر كثيفة", "🌧️"),
    61: ("Pluie légère", "مطر خفيف", "🌧️"),
    63: ("Pluie modérée", "مطر متوسط", "🌧️"),
    65: ("Pluie forte", "مطر غزير", "🌧️"),
    71: ("Neige légère", "ثلج خفيف", "🌨️"),
    73: ("Neige modérée", "ثلج متوسط", "❄️"),
    75: ("Neige forte", "ثلج كثيف", "❄️"),
    77: ("Grains de neige", "حبيبات ثلج", "🌨️"),
    80: ("Averses légères", "زخات خفيفة", "🌦️"),
    81: ("Averses modérées", "زخات متوسطة", "🌧️"),
    82: ("Averses violentes", "زخات عنيفة", "⛈️"),
    85: ("Averses de neige", "زخات ثلج", "🌨️"),
    86: ("Averses de neige fortes", "زخات ثلج كثيفة", "❄️"),
    95: ("Orage", "عواصف رعدية", "⛈️"),
    96: ("Orage + grêle", "عواصف + برد", "⛈️"),
    99: ("Orage + grêle forte", "عواصف + برد كثيف", "⛈️"),
}

UNSAFE_SWIM_CODES = {
    51, 53, 55, 61, 63, 65, 71, 73, 75, 77,
    80, 81, 82, 85, 86, 95, 96, 99,
}

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"


# --- helpers ---

def _wmo(code: int):
    return WMO_CODES.get(code, ("Conditions inconnues", "حالة غير معروفة", "🌡️"))


def _wind_dir(deg: float) -> str:
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return dirs[round(deg / 45) % 8]


def _wind_dir_ar(deg: float) -> str:
    dirs = [
        "شمال", "شمال شرقي", "شرق", "جنوب شرقي",
        "جنوب", "جنوب غربي", "غرب", "شمال غربي",
    ]
    return dirs[round(deg / 45) % 8]


def _uv_label(uv: float) -> dict:
    if uv < 3:
        return {"fr": "Faible", "ar": "ضعيف", "color": "#6d3b07"}
    if uv < 6:
        return {"fr": "Modéré", "ar": "متوسط", "color": "#8B6B4B"}
    if uv < 8:
        return {"fr": "Élevé", "ar": "مرتفع", "color": "#A85B2A"}
    if uv < 11:
        return {"fr": "Très élevé", "ar": "مرتفع جداً", "color": "#8B3A1A"}
    return {"fr": "Extrême", "ar": "متطرف", "color": "#6B2020"}


def _swim_conditions(
    temp: float, wind_spd: float, code: int, temp_min: int, wind_max: int
) -> dict:
    reasons = []
    reasons_ar = []
    if temp < temp_min:
        reasons.append(f"Température trop basse ({round(temp)}°C)")
        reasons_ar.append(f"درجة الحرارة منخفضة جداً ({round(temp)}°C)")
    if wind_spd > wind_max:
        reasons.append(f"Vent trop fort ({round(wind_spd)} km/h)")
        reasons_ar.append(f"رياح قوية جداً ({round(wind_spd)} كم/س)")
    if code in UNSAFE_SWIM_CODES:
        reasons.append("Mauvaises conditions météo")
        reasons_ar.append("حالة الطقس سيئة")

    if not reasons:
        return {
            "possible": True,
            "label_fr": "Baignade possible",
            "label_ar": "السباحة ممكنة",
            "badge_color": "#6d3b07",
            "badge_bg": "rgba(109, 59, 7, 0.15)",
        }
    return {
        "possible": False,
        "label_fr": "Baignade déconseillée",
        "label_ar": "السباحة غير ممكنة",
        "reasons_fr": "; ".join(reasons),
        "reasons_ar": "; ".join(reasons_ar),
        "badge_color": "#8B3A1A",
        "badge_bg": "rgba(139, 58, 26, 0.15)",
    }


def _geocode(location: str, session: requests.Session) -> dict:
    r = session.get(
        GEO_URL,
        params={"name": location, "count": 1, "language": "en", "format": "json"},
        timeout=10,
    )
    r.raise_for_status()
    data = r.json()
    results = data.get("results")
    if not results:
        raise ValueError(f"Localisation introuvable : '{location}'")
    return results[0]


def _fetch_weather(lat: float, lon: float, session: requests.Session) -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": [
            "temperature_2m",
            "relative_humidity_2m",
            "apparent_temperature",
            "is_day",
            "precipitation",
            "weather_code",
            "wind_speed_10m",
            "wind_direction_10m",
            "surface_pressure",
            "visibility",
            "uv_index",
        ],
        "hourly": [
            "temperature_2m",
            "precipitation_probability",
            "weather_code",
        ],
        "daily": [
            "weather_code",
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_probability_max",
            "uv_index_max",
            "sunrise",
            "sunset",
        ],
        "timezone": "auto",
        "forecast_days": 7,
    }
    r = session.get(WEATHER_URL, params=params, timeout=10)
    r.raise_for_status()
    return r.json()


# Label helpers
LABELS_MAP = {
    "humidity": {"fr": "Humidité", "ar": "الرطوبة"},
    "wind": {"fr": "Vent", "ar": "الرياح"},
    "pressure": {"fr": "Pression", "ar": "الضغط"},
    "precip": {"fr": "Précipitations", "ar": "الهطول"},
    "visibility": {"fr": "Visibilité", "ar": "الرؤية"},
    "uv_index": {"fr": "Indice UV", "ar": "فهرس الأشعة فوق البنفسجية"},
    "sunrise": {"fr": "Lever", "ar": "الشروق"},
    "sunset": {"fr": "Coucher", "ar": "الغروب"},
    "hourly": {"fr": "Aujourd'hui — Horaire", "ar": "اليوم — كل ساعة"},
    "forecast": {"fr": "Prévisions 7 jours", "ar": "التوقعات 7 أيام"},
    "powered_by": {"fr": "Propulsé par Open-Meteo", "ar": "مدعوم من Open-Meteo"},
    "feels_like": {"fr": "Ressenti", "ar": "الشعور"},
}


def _lbl(key: str, locale: str) -> str:
    mapping = LABELS_MAP.get(key, {})
    if locale == "fr":
        return mapping.get("fr", "")
    if locale == "tun_ar":
        return mapping.get("ar", "")
    fr = mapping.get("fr", "")
    ar = mapping.get("ar", "")
    return f"{fr} / {ar}" if fr and ar else (fr or ar)


# --- HTML generator ---

def _build_card(
    geo: dict,
    w: dict,
    unit: str,
    locale: str,
    swim_temp_min: int,
    swim_wind_max: int,
) -> str:
    c = w["current"]
    daily = w["daily"]
    hourly = w["hourly"]
    tz = w.get("timezone_abbreviation", "")

    temp_unit = "°C" if unit == "celsius" else "°F"
    speed_unit = "km/h"

    temp = c["temperature_2m"]
    feels = c["apparent_temperature"]
    humidity = c["relative_humidity_2m"]
    wind_spd = c["wind_speed_10m"]
    wind_dir_deg = c["wind_direction_10m"]
    wind_dir = _wind_dir(wind_dir_deg)
    wind_dir_ar = _wind_dir_ar(wind_dir_deg)
    pressure = c["surface_pressure"]
    precip = c["precipitation"]
    code = c["weather_code"]
    is_day = c.get("is_day", 1)
    uv = c.get("uv_index", 0) or 0
    visibility = c.get("visibility", None)

    label_fr, label_ar, icon = _wmo(code)

    if locale == "fr":
        label = label_fr
    elif locale == "tun_ar":
        label = label_ar
    else:
        label = f"{label_fr} / {label_ar}"

    uv_data = _uv_label(uv)
    if locale == "fr":
        uv_lbl = uv_data["fr"]
    elif locale == "tun_ar":
        uv_lbl = uv_data["ar"]
    else:
        uv_lbl = f"{uv_data['fr']} / {uv_data['ar']}"
    uv_color = uv_data["color"]

    city = geo.get("name", "Inconnu")
    country = geo.get("country", "")
    region = geo.get("admin1", "")
    seen = set()
    parts = []
    for p in [city, region, country]:
        key = p.strip().lower() if p else ""
        if p and key not in seen:
            seen.add(key)
            parts.append(p)
    location_str = ", ".join(parts)

    # m3llm colour palette — warm earth tones instead of blues
    if not is_day:
        bg = "linear-gradient(135deg, #3D2B20, #2a1d15, #1a1008)"
        text_color = "#FFF8ED"
        card_bg = "rgba(61, 43, 32, 0.85)"
    elif code in (0, 1):
        bg = "linear-gradient(135deg, #FFF8ED, #F5EFE6, #EBE4DA)"
        text_color = "#3D2B20"
        card_bg = "rgba(255, 248, 237, 0.85)"
    elif code in (2, 3):
        bg = "linear-gradient(135deg, #EBE4DA, #D4C4B4, #C4B4A4)"
        text_color = "#3D2B20"
        card_bg = "rgba(235, 228, 218, 0.85)"
    elif code >= 61:
        bg = "linear-gradient(135deg, #7B6B5B, #6B5B4B, #5B4B3B)"
        text_color = "#FFF8ED"
        card_bg = "rgba(107, 91, 75, 0.85)"
    else:
        bg = "linear-gradient(135deg, #FFF8ED, #F5EFE6, #EBE4DA)"
        text_color = "#3D2B20"
        card_bg = "rgba(255, 248, 237, 0.85)"

    sunrise = (
        daily["sunrise"][0].split("T")[1] if daily.get("sunrise") else ""
    )
    sunset = (
        daily["sunset"][0].split("T")[1] if daily.get("sunset") else ""
    )

    # 7-day forecast
    forecast_items = []
    _FR_DAYS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
    _AR_DAYS = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]

    for i in range(min(7, len(daily["time"]))):
        _, _, d_icon = _wmo(daily["weather_code"][i])
        d_max = round(daily["temperature_2m_max"][i])
        d_min = round(daily["temperature_2m_min"][i])
        d_rain = daily["precipitation_probability_max"][i] or 0
        date_obj = datetime.strptime(daily["time"][i], "%Y-%m-%d")
        idx = date_obj.weekday()

        if locale == "fr":
            d_name = "Auj." if i == 0 else _FR_DAYS[idx]
        elif locale == "tun_ar":
            d_name = "الآن" if i == 0 else _AR_DAYS[idx]
        else:
            d_name = f"{'Auj.' if i == 0 else _FR_DAYS[idx]} / {'الآن' if i == 0 else _AR_DAYS[idx]}"

        forecast_items.append(
            f"""
            <div class="day-item">
              <div class="day-name">{d_name}</div>
              <div class="day-icon">{d_icon}</div>
              <div class="day-temps">
                <span class="day-max">{d_max}{temp_unit}</span>
                <span class="day-min">{d_min}{temp_unit}</span>
              </div>
              <div class="day-rain">💧{d_rain}%</div>
            </div>"""
        )
    forecast_html = "".join(forecast_items)

    # Hourly forecast
    now_hour = datetime.now().hour
    now_date = datetime.now().strftime("%Y-%m-%d")
    hourly_items = []
    shown = 0
    for i, time_str in enumerate(hourly["time"]):
        h = int(time_str.split("T")[1].split(":")[0])
        day_str = time_str.split("T")[0]
        if day_str != now_date:
            continue
        if h < now_hour:
            continue
        if shown >= 8:
            break
        h_temp = round(hourly["temperature_2m"][i])
        h_rain = hourly["precipitation_probability"][i] or 0
        _, _, h_icon = _wmo(hourly["weather_code"][i])
        hourly_items.append(
            f"""
            <div class="hour-item">
              <div class="hour-label">{h:02d}:00</div>
              <div class="hour-icon">{h_icon}</div>
              <div class="hour-temp">{h_temp}{temp_unit}</div>
              <div class="hour-rain">💧{h_rain}%</div>
            </div>"""
        )
        shown += 1
    hourly_html = "".join(hourly_items)

    vis_str = f"{int(visibility / 1000)} km" if visibility else "N/A"
    now_str = datetime.now().strftime("%A, %d %b %Y · %H:%M")

    # Baignade badge
    swim = _swim_conditions(
        temp, wind_spd, code, swim_temp_min, swim_wind_max
    )
    if locale == "fr":
        swim_label = swim["label_fr"]
    elif locale == "tun_ar":
        swim_label = swim["label_ar"]
    else:
        swim_label = f"{swim['label_fr']} / {swim['label_ar']}"

    swim_icon = "🏊" if swim["possible"] else "🚫"
    swim_details = ""
    if not swim["possible"]:
        if locale == "fr":
            detail = swim["reasons_fr"]
        elif locale == "tun_ar":
            detail = swim["reasons_ar"]
        else:
            detail = f"{swim['reasons_fr']} / {swim['reasons_ar']}"
        swim_details = f"""
        <div style="font-size:0.72rem;opacity:0.8;margin-top:4px">{detail}</div>
        """

    swim_badge = f"""
    <div class="swim-badge" style="background:{swim['badge_bg']};color:{swim['badge_color']};border:1px solid {swim['badge_color']}">
      <span class="swim-icon">{swim_icon}</span>
      <span class="swim-label">{swim_label}</span>
    </div>
    """

    # Localised labels
    lbl_humidity = _lbl("humidity", locale)
    lbl_wind = _lbl("wind", locale)
    lbl_pressure = _lbl("pressure", locale)
    lbl_precip = _lbl("precip", locale)
    lbl_visibility = _lbl("visibility", locale)
    lbl_uv = _lbl("uv_index", locale)
    lbl_sunrise = _lbl("sunrise", locale)
    lbl_sunset = _lbl("sunset", locale)
    lbl_hourly = _lbl("hourly", locale)
    lbl_forecast = _lbl("forecast", locale)
    lbl_powered = _lbl("powered_by", locale)
    lbl_feels = _lbl("feels_like", locale)

    # Wind text
    if locale == "fr":
        wind_text = f"{round(wind_spd)} {speed_unit} {wind_dir}"
    elif locale == "tun_ar":
        wind_text = f"{round(wind_spd)} كم/س {wind_dir_ar}"
    else:
        wind_text = f"{round(wind_spd)} {speed_unit} {wind_dir} / {wind_dir_ar}"

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
html,body{{
  background:transparent;
  font-family:'Lexend Deca','Archivo','Vazirmatn',sans-serif;
  padding:6px;
}}
.wx-card {{
  background: {bg};
  color: {text_color};
  border-radius: 20px;
  padding: 24px;
  max-width: 620px;
  box-shadow: 0 8px 32px rgba(61,43,32,0.25);
  overflow: hidden;
}}
.wx-header {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 4px; }}
.wx-location {{ font-size: 1.1rem; font-weight: 700; opacity: 0.95; }}
.wx-date {{ font-size: 0.72rem; opacity: 0.7; margin-top: 3px; }}
.wx-main {{ display: flex; align-items: center; gap: 12px; margin: 16px 0 8px; }}
.wx-icon {{ font-size: 4.5rem; line-height: 1; filter: drop-shadow(0 2px 6px rgba(61,43,32,0.3)); }}
.wx-temp {{ font-size: 3.8rem; font-weight: 800; line-height: 1; letter-spacing: -2px; }}
.wx-feels {{ font-size: 0.8rem; opacity: 0.75; margin-top: 4px; }}
.wx-condition {{ font-size: 1.05rem; font-weight: 600; opacity: 0.9; margin: 6px 0 16px; }}
.wx-stats {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 14px 0; }}
.wx-stat {{ background: {card_bg}; border-radius: 12px; padding: 10px 12px; backdrop-filter: blur(10px); }}
.wx-stat-label {{ font-size: 0.65rem; opacity: 0.7; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 4px; }}
.wx-stat-val {{ font-size: 0.95rem; font-weight: 700; }}
.wx-divider {{ border: none; border-top: 1px solid rgba(61,43,32,0.15); margin: 16px 0; }}
.wx-section-title {{ font-size: 0.7rem; text-transform: uppercase; letter-spacing: 1px; opacity: 0.65; margin-bottom: 10px; }}
.wx-hourly {{ display: flex; gap: 8px; overflow-x: auto; padding-bottom: 4px; scrollbar-width: none; }}
.wx-hourly::-webkit-scrollbar {{ display: none; }}
.hour-item {{ background: {card_bg}; border-radius: 12px; padding: 10px; text-align: center; min-width: 62px; backdrop-filter: blur(10px); flex-shrink: 0; }}
.hour-label {{ font-size: 0.68rem; opacity: 0.7; }}
.hour-icon {{ font-size: 1.3rem; margin: 4px 0; }}
.hour-temp {{ font-size: 0.85rem; font-weight: 700; }}
.hour-rain {{ font-size: 0.65rem; opacity: 0.7; margin-top: 2px; }}
.wx-forecast {{ display: flex; flex-direction: column; gap: 6px; }}
.day-item {{ display: flex; align-items: center; background: {card_bg}; border-radius: 10px; padding: 8px 14px; backdrop-filter: blur(10px); }}
.day-name {{ min-width: 48px; font-size: 0.82rem; font-weight: 600; opacity: 0.85; }}
.day-icon {{ font-size: 1.2rem; min-width: 36px; text-align: center; }}
.day-temps {{ display: flex; gap: 10px; flex: 1; justify-content: flex-end; font-size: 0.85rem; }}
.day-max {{ font-weight: 700; }}
.day-min {{ opacity: 0.6; }}
.day-rain {{ min-width: 44px; text-align: right; font-size: 0.72rem; opacity: 0.7; }}
.wx-sun {{ display: flex; gap: 16px; font-size: 0.82rem; opacity: 0.8; margin-top: 10px; }}
.wx-footer {{ font-size: 0.62rem; opacity: 0.4; text-align: right; margin-top: 14px; }}
.swim-badge {{ display: inline-flex; align-items: center; gap: 6px; border-radius: 20px; padding: 6px 14px; font-size: 0.85rem; font-weight: 600; margin-bottom: 12px; }}
.swim-icon {{ font-size: 1.2rem; }}
</style>
</head>
<body>
<div class="wx-card">
  <div class="wx-header">
    <div>
      <div class="wx-location">📍 {location_str}</div>
      <div class="wx-date">{now_str} {tz}</div>
    </div>
  </div>
  {swim_badge}
  {swim_details}
  <div class="wx-main">
    <div class="wx-icon">{icon}</div>
    <div class="wx-temp-block">
      <div class="wx-temp">{round(temp)}{temp_unit}</div>
      <div class="wx-feels">{lbl_feels} {round(feels)}{temp_unit}</div>
    </div>
  </div>
  <div class="wx-condition">{label}</div>
  <div class="wx-stats">
    <div class="wx-stat"><div class="wx-stat-label">💧 {lbl_humidity}</div><div class="wx-stat-val">{humidity}%</div></div>
    <div class="wx-stat"><div class="wx-stat-label">💨 {lbl_wind}</div><div class="wx-stat-val">{wind_text}</div></div>
    <div class="wx-stat"><div class="wx-stat-label">🌡️ {lbl_pressure}</div><div class="wx-stat-val">{round(pressure)} hPa</div></div>
    <div class="wx-stat"><div class="wx-stat-label">☁️ {lbl_precip}</div><div class="wx-stat-val">{precip} mm</div></div>
    <div class="wx-stat"><div class="wx-stat-label">👁️ {lbl_visibility}</div><div class="wx-stat-val">{vis_str}</div></div>
    <div class="wx-stat"><div class="wx-stat-label">🔆 {lbl_uv}</div><div class="wx-stat-val" style="color:{uv_color}">{round(uv)} · {uv_lbl}</div></div>
  </div>
  <div class="wx-sun">
    <span>🌅 {lbl_sunrise} {sunrise}</span>
    <span>🌇 {lbl_sunset} {sunset}</span>
  </div>
  <hr class="wx-divider">
  <div class="wx-section-title">{lbl_hourly}</div>
  <div class="wx-hourly">{hourly_html}</div>
  <hr class="wx-divider">
  <div class="wx-section-title">{lbl_forecast}</div>
  <div class="wx-forecast">{forecast_html}</div>
  <div class="wx-footer">{lbl_powered}</div>
</div>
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


async def _emit(emitter, desc: str, done: bool = False):
    if emitter:
        await emitter({"type": "status", "data": {"description": desc, "done": done}})


class Tools:
    class Valves(BaseModel):
        default_location: str = Field(
            default="",
            description="Localisation par défaut si aucune n'est fournie (ex: 'Tunis').",
        )
        locale: str = Field(
            default="bilingual",
            description="Langue de la réponse : 'fr', 'tun_ar', ou 'bilingual'.",
        )
        swim_temp_min: int = Field(
            default=22,
            description="Température minimale pour la baignade (°C).",
        )
        swim_wind_max: int = Field(
            default=30,
            description="Vitesse maximale du vent pour la baignade (km/h).",
        )
        default_unit: str = Field(
            default="celsius",
            description="Unité de température : 'celsius' ou 'fahrenheit'.",
        )

    def __init__(self):
        self.valves = self.Valves()
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "M3LLM-Weather/1.0"})

    async def get_weather(
        self,
        location: Optional[str] = None,
        locale: Optional[str] = None,
        unit: Optional[str] = None,
        __event_emitter__: Optional[Callable[[dict], Awaitable[None]]] = None,
    ) -> "HTMLResponse | str":
        """
        Obtenir une carte météo interactive pour n'importe quelle ville du monde.
        Affiche les conditions actuelles, le prévisions horaires pour aujourd'hui,
        les prévisions sur 7 jours, et indique si la baignade est possible.
        Utilisez cet outil chaque fois que l'utilisateur demande le temps, la température,
        les prévisions, la pluie, le vent ou le climat pour un lieu.

        IMPORTANT : Ne définissez 'location' que si l'utilisateur mentionne EXPLICITEMENT
        une ville ou un lieu. S'il dit simplement 'météo' ou 'quel temps fait-il' sans
        préciser de lieu, laissez 'location' à null — un localisation par défaut sera utilisée.
        N'inférez PAS la localisation depuis le contexte, l'IP ou l'historique.

        :param location: Ville explicitement mentionnée par l'utilisateur. Null si non précisée.
        :param locale: 'fr', 'tun_ar', ou 'bilingual'. Null pour utiliser la valeur par défaut.
        :param unit: 'celsius' ou 'fahrenheit'. Null pour utiliser la valeur par défaut.
        :return: Carte HTML météo interactive.
        """
        loc = location or self.valves.default_location
        u = (unit or self.valves.default_unit).lower()
        lcl = (locale or self.valves.locale).lower()
        if u not in ("celsius", "fahrenheit"):
            u = "celsius"
        if lcl not in ("fr", "tun_ar", "bilingual"):
            lcl = "bilingual"

        if not loc:
            msg = (
                "Veuillez préciser une localisation, ex: 'météo à Tunis'.\n\n"
                "قولنا على المدينة اللي تحب تعرف الطقس متاعها."
            )
            await _emit(__event_emitter__, msg, done=True)
            return msg

        try:
            await _emit(__event_emitter__, f"📍 Recherche de {loc}…")
            geo = _geocode(loc, self.session)

            await _emit(
                __event_emitter__, f"🌤️ Récupération météo pour {geo['name']}…"
            )
            weather = _fetch_weather(
                geo["latitude"], geo["longitude"], self.session
            )

            if u == "fahrenheit":
                c = weather["current"]
                for key in ("temperature_2m", "apparent_temperature"):
                    c[key] = round(c[key] * 9 / 5 + 32, 1)
                for i in range(len(weather["hourly"]["temperature_2m"])):
                    weather["hourly"]["temperature_2m"][i] = round(
                        weather["hourly"]["temperature_2m"][i] * 9 / 5 + 32, 1
                    )
                for key in ("temperature_2m_max", "temperature_2m_min"):
                    weather["daily"][key] = [
                        round(t * 9 / 5 + 32, 1) for t in weather["daily"][key]
                    ]

            html = _build_card(
                geo,
                weather,
                u,
                lcl,
                self.valves.swim_temp_min,
                self.valves.swim_wind_max,
            )

            await _emit(
                __event_emitter__,
                f"✅ Météo chargée pour {geo['name']}.",
                done=True,
            )

            return HTMLResponse(
                content=html, headers={"content-disposition": "inline"}
            )

        except ValueError as ve:
            if lcl == "fr":
                msg = f"❌ {ve}"
            elif lcl == "tun_ar":
                msg = f"❌ {ve}"
            else:
                msg = f"❌ {ve}\n\nخطأ: {ve}"
            await _emit(__event_emitter__, msg, done=True)
            return msg
        except Exception as exc:
            if lcl == "fr":
                msg = f"❌ Impossible de récupérer la météo: {exc}"
            elif lcl == "tun_ar":
                msg = f"❌ فشل جلب الطقس: {exc}"
            else:
                msg = (
                    f"❌ Impossible de récupérer la météo: {exc}\n\n"
                    f"فشل جلب الطقس: {exc}"
                )
            await _emit(__event_emitter__, msg, done=True)
            return msg
