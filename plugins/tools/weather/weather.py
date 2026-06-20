"""
title: Météo
description: Carte météo interactive bilingue (français/arabe) avec conditions de baignade inspirée de OpenWebui-Tools/weather.
author: M3LLM Team
requirements: requests
version: 1.1.1
"""

import requests
import time
from datetime import datetime
from typing import Optional, Callable, Awaitable
from pydantic import BaseModel, Field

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
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            r = session.get(
                GEO_URL,
                params={"name": location, "count": 1, "language": "en", "format": "json"},
                timeout=15,
            )
            r.raise_for_status()
            data = r.json()
            results = data.get("results")
            if not results:
                raise ValueError(f"Localisation introuvable : '{location}'")
            return results[0]
        except requests.exceptions.Timeout as exc:
            last_err = exc
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise last_err or RuntimeError("Geocoding failed after 3 attempts")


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
            "wind_speed_10m",
            "wind_direction_10m",
        ],
        "daily": [
            "weather_code",
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_probability_max",
            "uv_index_max",
            "sunrise",
            "sunset",
            "wind_speed_10m_max",
            "wind_direction_10m_dominant",
        ],
        "timezone": "auto",
        "forecast_days": 7,
    }
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            r = session.get(WEATHER_URL, params=params, timeout=15)
            r.raise_for_status()
            return r.json()
        except requests.exceptions.Timeout as exc:
            last_err = exc
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise last_err or RuntimeError("Weather fetch failed after 3 attempts")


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
    "temp_tab": {"fr": "Temp", "ar": "حرارة"},
    "precip_tab": {"fr": "Pluie", "ar": "مطر"},
    "wind_tab": {"fr": "Vent", "ar": "رياح"},
    "list_view": {"fr": "Liste", "ar": "قائمة"},
    "grid_view": {"fr": "Grille", "ar": "شبكة"},
    "summary": {"fr": "Résumé", "ar": "ملخص"},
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


# --- SVG helpers ---

def _wind_arrow_svg(deg: float, color: str = "#3D2B20", size: int = 24) -> str:
    """Return an inline SVG wind-direction arrow rotated to deg."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'style="vertical-align:middle;transform:rotate({deg}deg);transition:transform 0.3s">'
        f'<path d="M12 2L12 20M12 20L6 14M12 20L18 14" stroke="{color}" stroke-width="2.5" '
        f'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


# --- HTML generator (inline styles only — no <style> block) ---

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

    # m3llm colour palette — warm earth tones
    if not is_day:
        bg = "linear-gradient(135deg, #3D2B20, #2a1d15, #1a1008)"
        text_color = "#FFF8ED"
        card_bg = "rgba(61, 43, 32, 0.85)"
        svg_color = "#FFF8ED"
    elif code in (0, 1):
        bg = "linear-gradient(135deg, #FFF8ED, #F5EFE6, #EBE4DA)"
        text_color = "#3D2B20"
        card_bg = "rgba(255, 248, 237, 0.85)"
        svg_color = "#3D2B20"
    elif code in (2, 3):
        bg = "linear-gradient(135deg, #EBE4DA, #D4C4B4, #C4B4A4)"
        text_color = "#3D2B20"
        card_bg = "rgba(235, 228, 218, 0.85)"
        svg_color = "#3D2B20"
    elif code >= 61:
        bg = "linear-gradient(135deg, #7B6B5B, #6B5B4B, #5B4B3B)"
        text_color = "#FFF8ED"
        card_bg = "rgba(107, 91, 75, 0.85)"
        svg_color = "#FFF8ED"
    else:
        bg = "linear-gradient(135deg, #FFF8ED, #F5EFE6, #EBE4DA)"
        text_color = "#3D2B20"
        card_bg = "rgba(255, 248, 237, 0.85)"
        svg_color = "#3D2B20"

    sunrise = (
        daily["sunrise"][0].split("T")[1] if daily.get("sunrise") else ""
    )
    sunset = (
        daily["sunset"][0].split("T")[1] if daily.get("sunset") else ""
    )

    # Wind SVG
    wind_svg = _wind_arrow_svg(wind_dir_deg, svg_color)

    # --- 7-day forecast ---
    _FR_DAYS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
    _AR_DAYS = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]

    forecast_items_list = []
    forecast_items_grid = []
    for i in range(min(7, len(daily["time"]))):
        _, _, d_icon = _wmo(daily["weather_code"][i])
        d_max = round(daily["temperature_2m_max"][i])
        d_min = round(daily["temperature_2m_min"][i])
        d_rain = daily["precipitation_probability_max"][i] or 0
        d_wind = round(daily.get("wind_speed_10m_max", [0] * 7)[i])
        d_wind_dir = daily.get("wind_direction_10m_dominant", [0] * 7)[i]
        date_obj = datetime.strptime(daily["time"][i], "%Y-%m-%d")
        idx = date_obj.weekday()

        if locale == "fr":
            d_name = "Auj." if i == 0 else _FR_DAYS[idx]
        elif locale == "tun_ar":
            d_name = "الآن" if i == 0 else _AR_DAYS[idx]
        else:
            d_name = f"{'Auj.' if i == 0 else _FR_DAYS[idx]} / {'الآن' if i == 0 else _AR_DAYS[idx]}"

        # List view item
        forecast_items_list.append(
            f"""
            <div style="display:flex;align-items:center;background:{card_bg};border-radius:10px;padding:8px 14px;backdrop-filter:blur(10px);gap:8px;">
              <div style="min-width:48px;font-size:0.82rem;font-weight:600;opacity:0.85;font-family:'Harmattan',sans-serif;">{d_name}</div>
              <div style="font-size:1.2rem;min-width:36px;text-align:center;">{d_icon}</div>
              <div style="display:flex;gap:10px;flex:1;justify-content:flex-end;font-size:0.85rem;font-family:'Harmattan',sans-serif;">
                <span style="font-weight:700;">{d_max}{temp_unit}</span>
                <span style="opacity:0.6;">{d_min}{temp_unit}</span>
              </div>
              <div style="min-width:44px;text-align:right;font-size:0.72rem;opacity:0.7;">💧{d_rain}%</div>
            </div>"""
        )

        # Grid view item
        wind_svg_daily = _wind_arrow_svg(d_wind_dir, svg_color, 16)
        forecast_items_grid.append(
            f"""
            <div style="background:{card_bg};border-radius:10px;padding:10px;text-align:center;backdrop-filter:blur(10px);font-family:'Harmattan',sans-serif;">
              <div style="font-size:0.75rem;font-weight:600;opacity:0.85;margin-bottom:4px;">{d_name}</div>
              <div style="font-size:1.4rem;margin:4px 0;">{d_icon}</div>
              <div style="font-size:0.9rem;font-weight:700;">{d_max}{temp_unit}</div>
              <div style="font-size:0.8rem;opacity:0.6;margin-bottom:4px;">{d_min}{temp_unit}</div>
              <div style="font-size:0.7rem;opacity:0.7;">💧{d_rain}%</div>
              <div style="font-size:0.7rem;opacity:0.7;margin-top:2px;display:flex;align-items:center;justify-content:center;gap:2px;">{wind_svg_daily} {d_wind} {speed_unit}</div>
            </div>"""
        )

    forecast_list_html = "".join(forecast_items_list)
    forecast_grid_html = "".join(forecast_items_grid)

    # --- Hourly data (3 tabs) ---
    now_hour = datetime.now().hour
    now_date = datetime.now().strftime("%Y-%m-%d")

    hourly_temp_items = []
    hourly_precip_items = []
    hourly_wind_items = []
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
        h_wind = round(hourly["wind_speed_10m"][i])
        h_wind_dir = hourly["wind_direction_10m"][i]
        h_wind_svg = _wind_arrow_svg(h_wind_dir, svg_color, 16)

        item_style = (
            f"background:{card_bg};border-radius:12px;padding:10px;text-align:center;"
            f"min-width:62px;backdrop-filter:blur(10px);flex-shrink:0;font-family:'Harmattan',sans-serif;"
        )

        # Temp tab item
        hourly_temp_items.append(
            f"""
            <div style="{item_style}">
              <div style="font-size:0.68rem;opacity:0.7;">{h:02d}:00</div>
              <div style="font-size:1.3rem;margin:4px 0;">{h_icon}</div>
              <div style="font-size:0.85rem;font-weight:700;">{h_temp}{temp_unit}</div>
              <div style="font-size:0.65rem;opacity:0.7;margin-top:2px;">💧{h_rain}%</div>
            </div>"""
        )

        # Precip tab item
        hourly_precip_items.append(
            f"""
            <div style="{item_style}">
              <div style="font-size:0.68rem;opacity:0.7;">{h:02d}:00</div>
              <div style="font-size:1.3rem;margin:4px 0;">{h_icon}</div>
              <div style="font-size:0.85rem;font-weight:700;">💧{h_rain}%</div>
              <div style="font-size:0.65rem;opacity:0.7;margin-top:2px;">{h_temp}{temp_unit}</div>
            </div>"""
        )

        # Wind tab item
        wind_label = f"{h_wind} {speed_unit}" if locale != "tun_ar" else f"{h_wind} كم/س"
        hourly_wind_items.append(
            f"""
            <div style="{item_style}">
              <div style="font-size:0.68rem;opacity:0.7;">{h:02d}:00</div>
              <div style="font-size:1.3rem;margin:2px 0;display:flex;justify-content:center;">{h_wind_svg}</div>
              <div style="font-size:0.85rem;font-weight:700;">{wind_label}</div>
              <div style="font-size:0.65rem;opacity:0.7;margin-top:2px;">{h_temp}{temp_unit} · 💧{h_rain}%</div>
            </div>"""
        )
        shown += 1

    hourly_temp_html = "".join(hourly_temp_items)
    hourly_precip_html = "".join(hourly_precip_items)
    hourly_wind_html = "".join(hourly_wind_items)

    vis_str = f"{int(visibility / 1000)} km" if visibility else "N/A"
    now_str = datetime.now().strftime("%A, %d %b %Y · %H:%M")

    # --- Baignade badge ---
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
        swim_details = f'<div style="font-size:0.72rem;opacity:0.8;margin-top:4px;font-family:\'Harmattan\',sans-serif;">{detail}</div>'

    swim_badge = (
        '<div style="display:inline-flex;align-items:center;gap:6px;border-radius:20px;'
        'padding:6px 14px;font-size:0.85rem;font-weight:600;margin-bottom:12px;'
        "font-family:'Harmattan',sans-serif;background:" + swim["badge_bg"] + ";"
        "color:" + swim["badge_color"] + ";border:1px solid " + swim["badge_color"] + '">'
        '<span style="font-size:1.2rem;">' + swim_icon + '</span>'
        '<span>' + swim_label + '</span></div>'
    )

    # --- Localised labels ---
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
    lbl_temp_tab = _lbl("temp_tab", locale)
    lbl_precip_tab = _lbl("precip_tab", locale)
    lbl_wind_tab = _lbl("wind_tab", locale)
    lbl_list = _lbl("list_view", locale)
    lbl_grid = _lbl("grid_view", locale)
    lbl_summary = _lbl("summary", locale)

    # --- Wind text ---
    if locale == "fr":
        wind_text = f"{round(wind_spd)} {speed_unit} {wind_dir}"
    elif locale == "tun_ar":
        wind_text = f"{round(wind_spd)} كم/س {wind_dir_ar}"
    else:
        wind_text = f"{round(wind_spd)} {speed_unit} {wind_dir} / {wind_dir_ar}"

    # --- Text summary for LLM / accessibility ---
    d0_max = round(daily["temperature_2m_max"][0])
    d0_min = round(daily["temperature_2m_min"][0])
    d0_rain = daily["precipitation_probability_max"][0] or 0
    days_range = f"{d0_min}–{d0_max}{temp_unit}"

    if locale == "fr":
        summary_text = (
            f"Il fait {round(temp)}{temp_unit} ({lbl_feels} {round(feels)}{temp_unit}) à {city}. "
            f"{label_fr}. Vent {round(wind_spd)} {speed_unit} depuis le {wind_dir}. "
            f"Humidité {humidity}%, pression {round(pressure)} hPa, UV {round(uv)} ({uv_lbl}). "
            f"Prévisions : {days_range}, pluie {d0_rain}%. "
            f"{'Baignade possible.' if swim['possible'] else 'Baignade déconseillée : ' + swim['reasons_fr'] + '.'}"
        )
    elif locale == "tun_ar":
        summary_text = (
            f"درجة الحرارة {round(temp)}{temp_unit} ({lbl_feels} {round(feels)}{temp_unit}) في {city}. "
            f"{label_ar}. رياح {round(wind_spd)} كم/س من {wind_dir_ar}. "
            f"رطوبة {humidity}%, ضغط {round(pressure)} hPa, UV {round(uv)} ({uv_lbl}). "
            f"التوقعات: {days_range}, مطر {d0_rain}%. "
            f"{'السباحة ممكنة.' if swim['possible'] else 'السباحة غير ممكنة: ' + swim['reasons_ar'] + '.'}"
        )
    else:
        summary_text = (
            f"Il fait {round(temp)}{temp_unit} ({lbl_feels} {round(feels)}{temp_unit}) à {city} / "
            f"درجة الحرارة {round(temp)}{temp_unit} ({lbl_feels} {round(feels)}{temp_unit}) في {city}. "
            f"{label_fr} / {label_ar}. Vent {round(wind_spd)} {speed_unit} {wind_dir} / رياح {round(wind_spd)} كم/س {wind_dir_ar}. "
            f"Humidité {humidity}% / رطوبة {humidity}%, pression {round(pressure)} hPa / ضغط {round(pressure)} hPa, "
            f"UV {round(uv)} ({uv_lbl}). "
            f"Prévisions / التوقعات: {days_range}, pluie / مطر {d0_rain}%. "
            f"{'Baignade possible. / السباحة ممكنة.' if swim['possible'] else 'Baignade déconseillée: ' + swim['reasons_fr'] + ' / السباحة غير ممكنة: ' + swim['reasons_ar'] + '.'}"
        )

    # Common style strings
    card_style = (
        f"background:{bg};color:{text_color};border-radius:20px;padding:24px;"
        f"max-width:620px;box-shadow:0 8px 32px rgba(61,43,32,0.25);"
        f"overflow:hidden;font-family:'Harmattan',sans-serif;"
    )
    stat_style = (
        f"background:{card_bg};border-radius:12px;padding:10px 12px;"
        f"backdrop-filter:blur(10px);font-family:'Harmattan',sans-serif;"
    )
    section_title_style = (
        f"font-size:0.7rem;text-transform:uppercase;letter-spacing:1px;"
        f"opacity:0.65;font-family:'Harmattan',sans-serif;"
    )
    tab_btn_style = (
        f"background:{card_bg};border:1px solid rgba(61,43,32,0.2);"
        f"border-radius:8px;padding:4px 10px;font-size:0.72rem;"
        f"cursor:pointer;font-family:'Harmattan',sans-serif;"
        f"color:{text_color};margin-right:4px;"
    )
    active_btn_text = "#3D2B20" if not is_day else "#FFF8ED"
    tab_btn_active = (
        f"background:{svg_color};color:{active_btn_text};"
        f"border:1px solid {svg_color};border-radius:8px;"
        f"padding:4px 10px;font-size:0.72rem;cursor:pointer;"
        f"font-family:'Harmattan',sans-serif;margin-right:4px;"
    )
    divider = (
        f'<hr style="border:none;border-top:1px solid rgba(61,43,32,0.15);margin:16px 0;">'
    )

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="background:transparent;font-family:'Harmattan',sans-serif;padding:6px;margin:0;">
<div style="{card_style}">

  <!-- Summary (visible, LLM-readable) -->
  <div style="font-size:0.8rem;opacity:0.9;line-height:1.5;margin-bottom:12px;">
    <strong style="font-size:0.7rem;opacity:0.65;text-transform:uppercase;letter-spacing:1px;display:block;margin-bottom:4px;">
      {lbl_summary}
    </strong>
    {summary_text}
  </div>

  <!-- Header -->
  <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:4px;">
    <div>
      <div style="font-size:1.1rem;font-weight:700;opacity:0.95;font-family:'Harmattan',sans-serif;">📍 {location_str}</div>
      <div style="font-size:0.72rem;opacity:0.7;margin-top:3px;font-family:'Harmattan',sans-serif;">{now_str} {tz}</div>
    </div>
  </div>

  {swim_badge}
  {swim_details}

  <!-- Main current -->
  <div style="display:flex;align-items:center;gap:12px;margin:16px 0 8px;">
    <div style="font-size:4.5rem;line-height:1;filter:drop-shadow(0 2px 6px rgba(61,43,32,0.3));">{icon}</div>
    <div>
      <div style="font-size:3.8rem;font-weight:800;line-height:1;letter-spacing:-2px;font-family:'Harmattan',sans-serif;">{round(temp)}{temp_unit}</div>
      <div style="font-size:0.8rem;opacity:0.75;margin-top:4px;font-family:'Harmattan',sans-serif;">{lbl_feels} {round(feels)}{temp_unit}</div>
    </div>
  </div>

  <div style="font-size:1.05rem;font-weight:600;opacity:0.9;margin:6px 0 16px;font-family:'Harmattan',sans-serif;">{label}</div>

  <!-- Stats grid -->
  <div style="display:grid;grid-template-columns:repeat(3, 1fr);gap:10px;margin:14px 0;">
    <div style="{stat_style}">
      <div style="font-size:0.65rem;opacity:0.7;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:4px;font-family:'Harmattan',sans-serif;">💧 {lbl_humidity}</div>
      <div style="font-size:0.95rem;font-weight:700;font-family:'Harmattan',sans-serif;">{humidity}%</div>
    </div>
    <div style="{stat_style}">
      <div style="font-size:0.65rem;opacity:0.7;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:4px;font-family:'Harmattan',sans-serif;">💨 {lbl_wind}</div>
      <div style="font-size:0.95rem;font-weight:700;font-family:'Harmattan',sans-serif;display:flex;align-items:center;gap:4px;">
        {wind_svg} {wind_text}
      </div>
    </div>
    <div style="{stat_style}">
      <div style="font-size:0.65rem;opacity:0.7;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:4px;font-family:'Harmattan',sans-serif;">🌡️ {lbl_pressure}</div>
      <div style="font-size:0.95rem;font-weight:700;font-family:'Harmattan',sans-serif;">{round(pressure)} hPa</div>
    </div>
    <div style="{stat_style}">
      <div style="font-size:0.65rem;opacity:0.7;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:4px;font-family:'Harmattan',sans-serif;">☁️ {lbl_precip}</div>
      <div style="font-size:0.95rem;font-weight:700;font-family:'Harmattan',sans-serif;">{precip} mm</div>
    </div>
    <div style="{stat_style}">
      <div style="font-size:0.65rem;opacity:0.7;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:4px;font-family:'Harmattan',sans-serif;">👁️ {lbl_visibility}</div>
      <div style="font-size:0.95rem;font-weight:700;font-family:'Harmattan',sans-serif;">{vis_str}</div>
    </div>
    <div style="{stat_style}">
      <div style="font-size:0.65rem;opacity:0.7;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:4px;font-family:'Harmattan',sans-serif;">🔆 {lbl_uv}</div>
      <div style="font-size:0.95rem;font-weight:700;font-family:'Harmattan',sans-serif;color:{uv_color}">{round(uv)} · {uv_lbl}</div>
    </div>
  </div>

  <!-- Sun -->
  <div style="display:flex;gap:16px;font-size:0.82rem;opacity:0.8;margin-top:10px;font-family:'Harmattan',sans-serif;">
    <span>🌅 {lbl_sunrise} {sunrise}</span>
    <span>🌇 {lbl_sunset} {sunset}</span>
  </div>

  {divider}

  <!-- Hourly with tabs -->
  <div style="{section_title_style};margin-bottom:10px;">{lbl_hourly}</div>
  <div style="margin-bottom:10px;">
    <button style="{tab_btn_active}" id="tab-temp" onclick="showTab('temp')">{lbl_temp_tab}</button>
    <button style="{tab_btn_style}" id="tab-precip" onclick="showTab('precip')">{lbl_precip_tab}</button>
    <button style="{tab_btn_style}" id="tab-wind" onclick="showTab('wind')">{lbl_wind_tab}</button>
  </div>
  <div id="hourly-temp" style="display:flex;gap:8px;overflow-x:auto;padding-bottom:4px;scrollbar-width:none;">
    {hourly_temp_html}
  </div>
  <div id="hourly-precip" style="display:none;gap:8px;overflow-x:auto;padding-bottom:4px;scrollbar-width:none;">
    {hourly_precip_html}
  </div>
  <div id="hourly-wind" style="display:none;gap:8px;overflow-x:auto;padding-bottom:4px;scrollbar-width:none;">
    {hourly_wind_html}
  </div>

  {divider}

  <!-- 7-day forecast with list/grid toggle -->
  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
    <div style="{section_title_style};margin-bottom:0;">{lbl_forecast}</div>
    <div>
      <button style="{tab_btn_active}" id="view-list" onclick="setView('list')">{lbl_list}</button>
      <button style="{tab_btn_style}" id="view-grid" onclick="setView('grid')">{lbl_grid}</button>
    </div>
  </div>
  <div id="forecast-list" style="display:flex;flex-direction:column;gap:6px;">
    {forecast_list_html}
  </div>
  <div id="forecast-grid" style="display:none;grid-template-columns:repeat(4, 1fr);gap:8px;">
    {forecast_grid_html}
  </div>

  <!-- Footer -->
  <div style="font-size:0.62rem;opacity:0.4;text-align:right;margin-top:14px;font-family:'Harmattan',sans-serif;">{lbl_powered}</div>
</div>

<script>
  function showTab(tab) {{
    ['temp','precip','wind'].forEach(function(t) {{
      var el = document.getElementById('hourly-'+t);
      var btn = document.getElementById('tab-'+t);
      if(t === tab) {{
        el.style.display = 'flex';
        btn.style.background = '{svg_color}';
        btn.style.color = '{active_btn_text}';
        btn.style.border = '1px solid {svg_color}';
      }} else {{
        el.style.display = 'none';
        btn.style.background = '{card_bg}';
        btn.style.color = '{text_color}';
        btn.style.border = '1px solid rgba(61,43,32,0.2)';
      }}
    }});
  }}
  function setView(view) {{
    var listEl = document.getElementById('forecast-list');
    var gridEl = document.getElementById('forecast-grid');
    var listBtn = document.getElementById('view-list');
    var gridBtn = document.getElementById('view-grid');
    if(view === 'list') {{
      listEl.style.display = 'flex';
      gridEl.style.display = 'none';
      listBtn.style.background = '{svg_color}';
      listBtn.style.color = '{active_btn_text}';
      listBtn.style.border = '1px solid {svg_color}';
      gridBtn.style.background = '{card_bg}';
      gridBtn.style.color = '{text_color}';
      gridBtn.style.border = '1px solid rgba(61,43,32,0.2)';
    }} else {{
      listEl.style.display = 'none';
      gridEl.style.display = 'grid';
      gridBtn.style.background = '{svg_color}';
      gridBtn.style.color = '{active_btn_text}';
      gridBtn.style.border = '1px solid {svg_color}';
      listBtn.style.background = '{card_bg}';
      listBtn.style.color = '{text_color}';
      listBtn.style.border = '1px solid rgba(61,43,32,0.2)';
    }}
  }}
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
        self.session.headers.update({"User-Agent": "M3LLM-Weather/1.1"})

    async def get_weather(
        self,
        location: Optional[str] = None,
        locale: Optional[str] = None,
        unit: Optional[str] = None,
        __event_emitter__: Optional[Callable[[dict], Awaitable[None]]] = None,
    ) -> "str":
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

            if __event_emitter__:
                await __event_emitter__(
                    {
                        "type": "message",
                        "data": {"content": html},
                    }
                )

            await _emit(
                __event_emitter__,
                f"✅ Météo chargée pour {geo['name']}.",
                done=True,
            )

            # Compact plain-text summary for the LLM (never return HTML)
            c = weather["current"]
            daily = weather["daily"]
            tz = weather.get("timezone_abbreviation", "")
            temp_unit = "°C" if u == "celsius" else "°F"

            if lcl == "tun_ar":
                wmo_label = _wmo(c["weather_code"])[1]
                wind_dir_str = _wind_dir_ar(c["wind_direction_10m"])
                loc_fmt = "الموقع: {name}, {admin1}, {country} ({lat}, {lon})"
                current_fmt = "— {label}: {temp}{unit}, الشعور {apparent}{unit}, الرطوبة {humidity}%, الرياح {wind} كم/س {dir}, الهطول {precip} مم, الأشعة UV {uv}, الرؤية {vis} كم"
                forecast_header = "توقعات 3 أيام:"
                forecast_fmt = "{date} {label} {tmax}/{tmin}{unit} مطر {prob}%"
                sun_fmt = "الشروق/الغروب: {sunrise}/{sunset}. المنطقة الزمنية: {tz}"
            else:
                wmo_label = _wmo(c["weather_code"])[0]
                wind_dir_str = _wind_dir(c["wind_direction_10m"])
                loc_fmt = "Météo actuelle pour {name}, {admin1}, {country} ({lat}, {lon})"
                current_fmt = "— {label}: {temp}{unit}, ressenti {apparent}{unit}, humidité {humidity}%, vent {wind} km/h {dir}, précip {precip} mm, UV {uv}, visibilité {vis} km"
                forecast_header = "Prévisions 3 jours:"
                forecast_fmt = "{date} {label} {tmax}/{tmin}{unit} pluie {prob}%"
                sun_fmt = "Lever/coucher: {sunrise}/{sunset}. Fuseau: {tz}"

            loc_part = loc_fmt.format(
                name=geo.get("name", ""),
                admin1=geo.get("admin1", ""),
                country=geo.get("country", ""),
                lat=round(geo.get("latitude", 0), 2),
                lon=round(geo.get("longitude", 0), 2),
            )
            current_part = current_fmt.format(
                label=wmo_label,
                temp=round(c.get("temperature_2m", 0)),
                unit=temp_unit,
                apparent=round(c.get("apparent_temperature", 0)),
                humidity=c.get("relative_humidity_2m", 0),
                wind=round(c.get("wind_speed_10m", 0)),
                dir=wind_dir_str,
                precip=round(c.get("precipitation", 0), 1),
                uv=c.get("uv_index", 0),
                vis=round(c.get("visibility", 0) / 1000, 1),
            )

            forecast_parts = []
            for i in range(min(3, len(daily.get("time", [])))):
                f_label = _wmo(daily["weather_code"][i])[0 if lcl != "tun_ar" else 1]
                forecast_parts.append(
                    forecast_fmt.format(
                        date=daily["time"][i],
                        label=f_label,
                        tmax=round(daily["temperature_2m_max"][i]),
                        tmin=round(daily["temperature_2m_min"][i]),
                        unit=temp_unit,
                        prob=daily.get("precipitation_probability_max", [0] * 7)[i],
                    )
                )
            forecast_str = "; ".join(forecast_parts)

            sunrise = daily.get("sunrise", [""] * 7)[0]
            sunset = daily.get("sunset", [""] * 7)[0]
            sun_part = sun_fmt.format(
                sunrise=sunrise[11:16] if sunrise else "",
                sunset=sunset[11:16] if sunset else "",
                tz=tz,
            )

            summary = f"{loc_part} {current_part}. {forecast_header} [{forecast_str}]. {sun_part}"
            return summary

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