"""
title: Gardener
description: Gardening assistant for Tunisia and Maghreb
Version: 1.0.0
Description: Provides gardening and farming advice tailored to Tunisia climate and seasons, with weather integration

Tools:
  - get_weather: Get current weather and forecast for Tunisia cities
  - search_plants: Search plant database (vegetables, fruits, herbs, trees)
  - get_plant_info: Get detailed plant care information
  - get_gardening_advice: Combined weather + plant advice for your garden

Features:
  - Weather integration via OpenWeatherMap API
  - Plant database via Trefle API
  - Offline fallback with Tunisia planting calendar
  - Arabic (Tunisian) + French plant names
  - Caching for weather data

Valves:
  - trefle_api_key: Trefle plant API key (get from trefle.io)
  - openweather_api_key: OpenWeatherMap API key (optional)
  - use_open_meteo: Use Open-Meteo instead of OpenWeatherMap (default: true)
  - cache_ttl_minutes: Weather cache TTL (default: 10 minutes)

Author: Maghreb Gardener Team
"""

import json
import os
import time
from datetime import datetime
from typing import Any

import re

import requests

from pydantic import BaseModel, Field

import httpx

try:
    from plugins.functions.msa_tunisien_filter.msa_tunisien_filter import replace_exact_words
except ImportError:
    def replace_exact_words(text: str) -> str:
        return text


# =============================================================================
# TUNISIA GOVERNORATES - For weather lookup
# =============================================================================
# =============================================================================
# TUNISIA LOCATIONS - Cities mapped to Governorates
# Format: "city_name": {"lat": lat, "lon": lon, "governorate": "GovernorateName"}
# Top 100+ cities with coordinates (2024 census data)
# =============================================================================
TUNISIA_LOCATIONS = {
    # =============================================================================
    # GOVERNORATE CAPITALS (24 governorates)
    # =============================================================================
    "tunis": {"lat": 36.8065, "lon": 10.1815, "governorate": "Tunis"},
    "sfax": {"lat": 34.7395, "lon": 10.5888, "governorate": "Sfax"},
    "sousse": {"lat": 35.8254, "lon": 10.6090, "governorate": "Sousse"},
    "nabeul": {"lat": 36.4514, "lon": 10.7883, "governorate": "Nabeul"},
    "kairouan": {"lat": 35.6781, "lon": 10.0966, "governorate": "Kairouan"},
    "bizerte": {"lat": 37.2744, "lon": 9.8742, "governorate": "Bizerte"},
    "ariana": {"lat": 36.8624, "lon": 10.1953, "governorate": "Ariana"},
    "gabes": {"lat": 33.8817, "lon": 10.0982, "governorate": "Gabes"},
    "gafsa": {"lat": 34.4154, "lon": 9.4695, "governorate": "Gafsa"},
    "le kef": {"lat": 36.1738, "lon": 8.7040, "governorate": "Le Kef"},
    "sidi bouzid": {"lat": 35.0379, "lon": 9.5103, "governorate": "Sidi Bou Zid"},
    "ben arous": {"lat": 36.6474, "lon": 10.2188, "governorate": "Ben Arous"},
    "mahdia": {"lat": 35.5037, "lon": 11.0623, "governorate": "Mahdia"},
    "medenine": {"lat": 33.3548, "lon": 10.5056, "governorate": "Medenine"},
    "tataouine": {"lat": 32.9297, "lon": 10.4478, "governorate": "Tataouine"},
    "zaghouan": {"lat": 36.4141, "lon": 10.1421, "governorate": "Zaghouan"},
    "beja": {"lat": 36.6906, "lon": 9.2294, "governorate": "Beja"},
    "jendouba": {"lat": 36.5012, "lon": 8.7543, "governorate": "Jendouba"},
    "kef": {"lat": 36.1738, "lon": 8.7040, "governorate": "Le Kef"},
    "siliana": {"lat": 36.0838, "lon": 9.4249, "governorate": "Siliana"},
    "manouba": {"lat": 36.8389, "lon": 10.0929, "governorate": "Manouba"},
    "monastir": {"lat": 35.7780, "lon": 10.8267, "governorate": "Monastir"},
    "tozeur": {"lat": 33.9297, "lon": 8.1337, "governorate": "Tozeur"},
    "kebili": {"lat": 33.2053, "lon": 9.5160, "governorate": "Kebili"},
    "kasserine": {"lat": 35.1706, "lon": 8.8366, "governorate": "Kasserine"},
    # =============================================================================
    # MAJOR CITIES - Tunis Governorate
    # =============================================================================
    "la goulette": {"lat": 36.7964, "lon": 10.1580, "governorate": "Tunis"},
    "le bardo": {"lat": 36.8103, "lon": 10.1329, "governorate": "Tunis"},
    "le kram": {"lat": 36.8317, "lon": 10.2060, "governorate": "Tunis"},
    "carthage": {"lat": 36.8065, "lon": 10.1815, "governorate": "Tunis"},
    "sidi bou said": {"lat": 36.8693, "lon": 10.1864, "governorate": "Tunis"},
    "la marsa": {"lat": 36.8893, "lon": 10.1969, "governorate": "Tunis"},
    "sidi hassine": {"lat": 36.7833, "lon": 10.2167, "governorate": "Tunis"},
    # =============================================================================
    # MAJOR CITIES - Ariana Governorate
    # =============================================================================
    "la soukra": {"lat": 36.9078, "lon": 10.2878, "governorate": "Ariana"},
    "raoued": {"lat": 36.9103, "lon": 10.1659, "governorate": "Ariana"},
    "ettadhamen": {"lat": 36.8500, "lon": 10.2500, "governorate": "Ariana"},
    "mnihla": {"lat": 36.9500, "lon": 10.1167, "governorate": "Ariana"},
    "kalaat el-andalous": {"lat": 37.0167, "lon": 10.0500, "governorate": "Ariana"},
    "sidi thabet": {"lat": 36.9500, "lon": 9.9667, "governorate": "Ariana"},
    # =============================================================================
    # MAJOR CITIES - Ben Arous Governorate
    # =============================================================================
    "el mourouj": {"lat": 36.6833, "lon": 10.2500, "governorate": "Ben Arous"},
    "hammam lif": {"lat": 36.7000, "lon": 10.3333, "governorate": "Ben Arous"},
    "hammam chott": {"lat": 36.7167, "lon": 10.2833, "governorate": "Ben Arous"},
    "bou mhel el-bassatine": {"lat": 36.7167, "lon": 10.2167, "governorate": "Ben Arous"},
    "ez zahra": {"lat": 36.7333, "lon": 10.3000, "governorate": "Ben Arous"},
    "rades": {"lat": 36.7685, "lon": 10.2862, "governorate": "Ben Arous"},
    "megrine": {"lat": 36.7500, "lon": 10.2333, "governorate": "Ben Arous"},
    "mohamedia": {"lat": 36.7167, "lon": 10.1500, "governorate": "Ben Arous"},
    "mornag": {"lat": 36.7617, "lon": 10.3417, "governorate": "Ben Arous"},
    "khalidia": {"lat": 36.7333, "lon": 10.3167, "governorate": "Ben Arous"},
    "fouchana": {"lat": 36.7167, "lon": 10.0667, "governorate": "Ben Arous"},
    "naassen": {"lat": 36.6667, "lon": 10.2000, "governorate": "Ben Arous"},
    # =============================================================================
    # MAJOR CITIES - Nabeul Governorate
    # =============================================================================
    "kelibia": {"lat": 36.1667, "lon": 10.4833, "governorate": "Nabeul"},
    "hammamet": {"lat": 36.4514, "lon": 10.7883, "governorate": "Nabeul"},
    "korba": {"lat": 36.5167, "lon": 10.8333, "governorate": "Nabeul"},
    "menzel temime": {"lat": 36.1667, "lon": 10.4833, "governorate": "Nabeul"},
    "soliman": {"lat": 36.4333, "lon": 10.6167, "governorate": "Nabeul"},
    "grombalia": {"lat": 36.3333, "lon": 10.7167, "governorate": "Nabeul"},
    "tazarka": {"lat": 36.3833, "lon": 10.8667, "governorate": "Nabeul"},
    "dar chabane el fehri": {"lat": 36.6167, "lon": 10.7667, "governorate": "Nabeul"},
    "beni khiar": {"lat": 36.4333, "lon": 10.8667, "governorate": "Nabeul"},
    "bou argoub": {"lat": 36.2667, "lon": 10.6500, "governorate": "Nabeul"},
    "el maamoura": {"lat": 36.5000, "lon": 10.9000, "governorate": "Nabeul"},
    "somaa": {"lat": 36.5667, "lon": 10.7000, "governorate": "Nabeul"},
    "menzel horr": {"lat": 36.1000, "lon": 10.5667, "governorate": "Nabeul"},
    "el ida": {"lat": 36.0833, "lon": 10.7000, "governorate": "Nabeul"},
    "azmour": {"lat": 36.0333, "lon": 10.8000, "governorate": "Nabeul"},
    "el haouaria": {"lat": 36.0333, "lon": 10.4167, "governorate": "Nabeul"},
    "takelsa": {"lat": 36.1000, "lon": 10.2333, "governorate": "Nabeul"},
    "koubous": {"lat": 36.1833, "lon": 10.5667, "governorate": "Nabeul"},
    # =============================================================================
    # MAJOR CITIES - Sousse Governorate
    # =============================================================================
    "ksibet thrayet": {"lat": 35.8000, "lon": 10.6333, "governorate": "Sousse"},
    "ezzouhour": {"lat": 35.7833, "lon": 10.5333, "governorate": "Sousse"},
    "zaouiet sousse": {"lat": 35.8500, "lon": 10.5667, "governorate": "Sousse"},
    "hammam sousse": {"lat": 35.8667, "lon": 10.6000, "governorate": "Sousse"},
    "akouda": {"lat": 35.8500, "lon": 10.5667, "governorate": "Sousse"},
    "kalaa kebira": {"lat": 35.7500, "lon": 10.5500, "governorate": "Sousse"},
    "sidi bou ali": {"lat": 35.9333, "lon": 10.5667, "governorate": "Sousse"},
    "hergla": {"lat": 35.9667, "lon": 10.4000, "governorate": "Sousse"},
    "enfidha": {"lat": 35.9667, "lon": 10.2000, "governorate": "Sousse"},
    "bouficha": {"lat": 35.9000, "lon": 10.1500, "governorate": "Sousse"},
    "sidi el hani": {"lat": 35.9500, "lon": 10.6167, "governorate": "Sousse"},
    "msaken": {"lat": 35.7333, "lon": 10.6833, "governorate": "Sousse"},
    "kalaa seghira": {"lat": 35.7167, "lon": 10.5500, "governorate": "Sousse"},
    "messaadine": {"lat": 35.8500, "lon": 10.7333, "governorate": "Sousse"},
    "kondar": {"lat": 35.9333, "lon": 10.3500, "governorate": "Sousse"},
    "chott mariem": {"lat": 36.0000, "lon": 10.3000, "governorate": "Sousse"},
    # =============================================================================
    # MAJOR CITIES - Monastir Governorate
    # =============================================================================
    "khniss": {"lat": 35.6667, "lon": 10.6167, "governorate": "Monastir"},
    "ouerdanine": {"lat": 35.8000, "lon": 10.4667, "governorate": "Monastir"},
    "sahline": {"lat": 35.7500, "lon": 10.5000, "governorate": "Monastir"},
    "sidi ameur": {"lat": 35.8167, "lon": 10.3000, "governorate": "Monastir"},
    "zeramdine": {"lat": 35.8667, "lon": 10.8333, "governorate": "Monastir"},
    "beni hasen": {"lat": 35.7167, "lon": 10.5667, "governorate": "Monastir"},
    "ghenade": {"lat": 35.5500, "lon": 10.9833, "governorate": "Monastir"},
    "jemmal": {"lat": 35.5667, "lon": 10.7333, "governorate": "Monastir"},
    "menzel kamel": {"lat": 35.6167, "lon": 10.9333, "governorate": "Monastir"},
    "bembla": {"lat": 35.5667, "lon": 10.8000, "governorate": "Monastir"},
    "moknine": {"lat": 35.5667, "lon": 10.9833, "governorate": "Monastir"},
    "bekalta": {"lat": 35.5667, "lon": 10.8667, "governorate": "Monastir"},
    "teboulba": {"lat": 35.5000, "lon": 11.0167, "governorate": "Monastir"},
    "ksar hellal": {"lat": 35.5333, "lon": 10.8500, "governorate": "Monastir"},
    "sayada": {"lat": 35.5000, "lon": 10.9500, "governorate": "Monastir"},
    "lemta": {"lat": 35.5000, "lon": 10.8833, "governorate": "Monastir"},
    "bouhjar": {"lat": 35.5167, "lon": 10.7000, "governorate": "Monastir"},
    # =============================================================================
    # MAJOR CITIES - Mahdia Governorate
    # =============================================================================
    "rejiche": {"lat": 35.3333, "lon": 10.8000, "governorate": "Mahdia"},
    "bou merdes": {"lat": 35.4167, "lon": 10.9333, "governorate": "Mahdia"},
    "ouled chamekh": {"lat": 35.3000, "lon": 10.8500, "governorate": "Mahdia"},
    "chorbane": {"lat": 35.2500, "lon": 10.9333, "governorate": "Mahdia"},
    "hebira": {"lat": 35.2833, "lon": 10.6833, "governorate": "Mahdia"},
    "essouassi": {"lat": 35.2000, "lon": 10.6833, "governorate": "Mahdia"},
    "el djem": {"lat": 35.2833, "lon": 10.9667, "governorate": "Mahdia"},
    "kerker": {"lat": 35.1500, "lon": 10.9833, "governorate": "Mahdia"},
    "chebba": {"lat": 35.1333, "lon": 10.9833, "governorate": "Mahdia"},
    "mellouleche": {"lat": 35.1000, "lon": 10.8500, "governorate": "Mahdia"},
    "sidi alouane": {"lat": 35.0333, "lon": 10.8833, "governorate": "Mahdia"},
    "ksour essef": {"lat": 35.0333, "lon": 10.9833, "governorate": "Mahdia"},
    # =============================================================================
    # MAJOR CITIES - Sfax Governorate
    # =============================================================================
    "sakiet ezzit": {"lat": 34.7833, "lon": 10.6500, "governorate": "Sfax"},
    "chihia": {"lat": 34.8167, "lon": 10.5500, "governorate": "Sfax"},
    "sakiet eddaer": {"lat": 34.8833, "lon": 10.5500, "governorate": "Sfax"},
    "gremda": {"lat": 34.7500, "lon": 10.6167, "governorate": "Sfax"},
    "el ain": {"lat": 34.7333, "lon": 10.5500, "governorate": "Sfax"},
    "thyna": {"lat": 34.7000, "lon": 10.5333, "governorate": "Sfax"},
    "agareb": {"lat": 34.6500, "lon": 10.5167, "governorate": "Sfax"},
    "jebiniana": {"lat": 34.6167, "lon": 10.4833, "governorate": "Sfax"},
    "el hencha": {"lat": 34.6000, "lon": 10.5167, "governorate": "Sfax"},
    "menzel chaker": {"lat": 34.5833, "lon": 10.5667, "governorate": "Sfax"},
    "ghraiba": {"lat": 34.5500, "lon": 10.4833, "governorate": "Sfax"},
    "bir ali ben khalifa": {"lat": 34.5500, "lon": 10.9333, "governorate": "Sfax"},
    "skhira": {"lat": 34.2500, "lon": 10.0667, "governorate": "Sfax"},
    "mahares": {"lat": 34.5500, "lon": 10.2500, "governorate": "Sfax"},
    "kerkennah": {"lat": 34.6833, "lon": 11.0167, "governorate": "Sfax"},
    "el amra": {"lat": 34.4500, "lon": 10.2000, "governorate": "Sfax"},
    # =============================================================================
    # MAJOR CITIES - Bizerte Governorate
    # =============================================================================
    "sejnane": {"lat": 37.0500, "lon": 9.9667, "governorate": "Bizerte"},
    "mateur": {"lat": 37.0333, "lon": 9.6667, "governorate": "Bizerte"},
    "menzel bourguiba": {"lat": 37.1167, "lon": 9.8333, "governorate": "Bizerte"},
    "tinja": {"lat": 37.1333, "lon": 9.7833, "governorate": "Bizerte"},
    "ghar al milh": {"lat": 37.1500, "lon": 9.7167, "governorate": "Bizerte"},
    "aousja": {"lat": 37.1833, "lon": 9.6667, "governorate": "Bizerte"},
    "menzel jemil": {"lat": 37.0833, "lon": 9.5833, "governorate": "Bizerte"},
    "menzel abderrahmane": {"lat": 37.0500, "lon": 9.8000, "governorate": "Bizerte"},
    "el alia": {"lat": 37.0333, "lon": 9.9500, "governorate": "Bizerte"},
    "ras jebel": {"lat": 37.1667, "lon": 9.8833, "governorate": "Bizerte"},
    "metline": {"lat": 37.1000, "lon": 9.8167, "governorate": "Bizerte"},
    "raf raf": {"lat": 37.0833, "lon": 9.9333, "governorate": "Bizerte"},
    "joumine": {"lat": 37.1833, "lon": 9.7333, "governorate": "Bizerte"},
    "utique": {"lat": 37.0500, "lon": 9.5167, "governorate": "Bizerte"},
    "ghezala": {"lat": 37.1167, "lon": 9.6500, "governorate": "Bizerte"},
    # =============================================================================
    # MAJOR CITIES - Zaghouan Governorate
    # =============================================================================
    "zriba": {"lat": 36.5000, "lon": 10.0833, "governorate": "Zaghouan"},
    "bir mcherga": {"lat": 36.5833, "lon": 9.9500, "governorate": "Zaghouan"},
    "djebel oust": {"lat": 36.5500, "lon": 10.0333, "governorate": "Zaghouan"},
    "el fahs": {"lat": 36.4833, "lon": 10.0833, "governorate": "Zaghouan"},
    "nadhour": {"lat": 36.3667, "lon": 10.0833, "governorate": "Zaghouan"},
    "saouaf": {"lat": 36.3333, "lon": 10.1833, "governorate": "Zaghouan"},
    # =============================================================================
    # MAJOR CITIES - Beja Governorate
    # =============================================================================
    "el maagoula": {"lat": 36.7500, "lon": 9.1667, "governorate": "Beja"},
    "zahret medien": {"lat": 36.6833, "lon": 9.2667, "governorate": "Beja"},
    "nefza": {"lat": 36.9333, "lon": 9.4000, "governorate": "Beja"},
    "teboursouk": {"lat": 36.5833, "lon": 9.3833, "governorate": "Beja"},
    "testour": {"lat": 36.6167, "lon": 9.1167, "governorate": "Beja"},
    "goubellat": {"lat": 36.5833, "lon": 9.7667, "governorate": "Beja"},
    "medjez el bab": {"lat": 36.6167, "lon": 9.6167, "governorate": "Beja"},
    # =============================================================================
    # MAJOR CITIES - Jendouba Governorate
    # =============================================================================
    "bou salem": {"lat": 36.6000, "lon": 8.9667, "governorate": "Jendouba"},
    "tabarka": {"lat": 37.0333, "lon": 8.9333, "governorate": "Jendouba"},
    "ain draham": {"lat": 37.1000, "lon": 8.7333, "governorate": "Jendouba"},
    "fernana": {"lat": 37.0500, "lon": 8.5667, "governorate": "Jendouba"},
    "beni m'tir": {"lat": 37.0833, "lon": 8.8667, "governorate": "Jendouba"},
    "ghardimaou": {"lat": 36.9667, "lon": 8.5667, "governorate": "Jendouba"},
    "oued melliz": {"lat": 36.8833, "lon": 9.1333, "governorate": "Jendouba"},
    "souk sebt": {"lat": 37.0667, "lon": 8.6833, "governorate": "Jendouba"},
    # =============================================================================
    # MAJOR CITIES - Manouba Governorate
    # =============================================================================
    "den den": {"lat": 36.7667, "lon": 10.0333, "governorate": "Manouba"},
    "douar hicher": {"lat": 36.8167, "lon": 10.0667, "governorate": "Manouba"},
    "oued ellil": {"lat": 36.8833, "lon": 10.0333, "governorate": "Manouba"},
    "mornaguia": {"lat": 36.9500, "lon": 9.9833, "governorate": "Manouba"},
    "borj el amri": {"lat": 36.9333, "lon": 9.9167, "governorate": "Manouba"},
    "djedeida": {"lat": 36.8333, "lon": 9.9167, "governorate": "Manouba"},
    "tebourba": {"lat": 36.8000, "lon": 9.8333, "governorate": "Manouba"},
    "el battan": {"lat": 36.7333, "lon": 9.9500, "governorate": "Manouba"},
    # =============================================================================
    # MAJOR CITIES - Kairouan Governorate
    # =============================================================================
    "chebika": {"lat": 35.6167, "lon": 9.9500, "governorate": "Kairouan"},
    "sbikha": {"lat": 35.7333, "lon": 10.0167, "governorate": "Kairouan"},
    "oueslatia": {"lat": 35.9333, "lon": 10.0833, "governorate": "Kairouan"},
    "ain djeloula": {"lat": 35.8500, "lon": 9.5667, "governorate": "Kairouan"},
    "haffouz": {"lat": 35.4500, "lon": 9.8000, "governorate": "Kairouan"},
    "el ala": {"lat": 35.2000, "lon": 9.7833, "governorate": "Kairouan"},
    "hajeb el ayoun": {"lat": 35.5333, "lon": 9.5667, "governorate": "Kairouan"},
    "nasrallah": {"lat": 35.6667, "lon": 10.2167, "governorate": "Kairouan"},
    "menzel mehiri": {"lat": 35.5167, "lon": 10.3167, "governorate": "Kairouan"},
    "echrarda": {"lat": 35.5167, "lon": 10.1167, "governorate": "Kairouan"},
    "bou hajla": {"lat": 35.4167, "lon": 9.9500, "governorate": "Kairouan"},
    "raqqada": {"lat": 35.3667, "lon": 10.0667, "governorate": "Kairouan"},
    # =============================================================================
    # MAJOR CITIES - Kasserine Governorate
    # =============================================================================
    "sbeitla": {"lat": 35.6833, "lon": 8.9167, "governorate": "Kasserine"},
    "sbiba": {"lat": 35.5500, "lon": 9.1833, "governorate": "Kasserine"},
    "jedelienne": {"lat": 35.3000, "lon": 8.5500, "governorate": "Kasserine"},
    "thala": {"lat": 35.5833, "lon": 9.0667, "governorate": "Kasserine"},
    "haidra": {"lat": 35.2833, "lon": 8.7000, "governorate": "Kasserine"},
    "foussana": {"lat": 35.1500, "lon": 8.7833, "governorate": "Kasserine"},
    "feriana": {"lat": 35.0333, "lon": 8.5833, "governorate": "Kasserine"},
    "thelepte": {"lat": 35.1167, "lon": 8.5167, "governorate": "Kasserine"},
    # =============================================================================
    # MAJOR CITIES - Gabes Governorate
    # =============================================================================
    "chenini nahal": {"lat": 33.7500, "lon": 10.1000, "governorate": "Gabes"},
    "ghannouch": {"lat": 33.9667, "lon": 10.0667, "governorate": "Gabes"},
    "metouia": {"lat": 33.8000, "lon": 9.9667, "governorate": "Gabes"},
    "oudhref": {"lat": 33.7167, "lon": 10.2833, "governorate": "Gabes"},
    "el hamma": {"lat": 33.4500, "lon": 9.9000, "governorate": "Gabes"},
    "matmata": {"lat": 33.5500, "lon": 9.9333, "governorate": "Gabes"},
    "nouvelle matmata": {"lat": 33.5833, "lon": 9.8333, "governorate": "Gabes"},
    "mareth": {"lat": 33.5833, "lon": 10.1833, "governorate": "Gabes"},
    "zarat": {"lat": 33.4500, "lon": 9.9833, "governorate": "Gabes"},
    # =============================================================================
    # MAJOR CITIES - Medenine Governorate
    # =============================================================================
    "djerba": {"lat": 33.8750, "lon": 10.9833, "governorate": "Medenine"},
    "houmt souk": {"lat": 33.8750, "lon": 10.9833, "governorate": "Medenine"},
    "midoun": {"lat": 33.8333, "lon": 10.8500, "governorate": "Medenine"},
    "zarzis": {"lat": 33.5000, "lon": 11.0833, "governorate": "Medenine"},
    "ben gardane": {"lat": 33.1333, "lon": 11.2000, "governorate": "Medenine"},
    "medenine": {"lat": 33.3548, "lon": 10.5056, "governorate": "Medenine"},
    # =============================================================================
    # MAJOR CITIES - Tataouine Governorate
    # =============================================================================
    "ghomrassen": {"lat": 32.9167, "lon": 10.3167, "governorate": "Tataouine"},
    "ouzdine": {"lat": 32.8500, "lon": 10.2500, "governorate": "Tataouine"},
    "smar": {"lat": 32.7833, "lon": 10.4167, "governorate": "Tataouine"},
    # =============================================================================
    # MAJOR CITIES - Tozeur Governorate
    # =============================================================================
    "nefta": {"lat": 33.9333, "lon": 8.0500, "governorate": "Tozeur"},
    "douz": {"lat": 33.4500, "lon": 8.9833, "governorate": "Tozeur"},
    "el hamma du jerid": {"lat": 33.7500, "lon": 8.1667, "governorate": "Tozeur"},
    # =============================================================================
    # MAJOR CITIES - Kebili Governorate
    # =============================================================================
    "djerba": {"lat": 33.8750, "lon": 10.9833, "governorate": "Kebili"},
    "douz": {"lat": 33.4500, "lon": 8.9833, "governorate": "Kebili"},
    "kebili": {"lat": 33.2053, "lon": 9.5160, "governorate": "Kebili"},
    # =============================================================================
    # MAJOR CITIES - Gafsa Governorate
    # =============================================================================
    "metlaoui": {"lat": 34.3333, "lon": 8.4833, "governorate": "Gafsa"},
    "el ksar": {"lat": 34.5000, "lon": 8.9667, "governorate": "Gafsa"},
    "redeyef": {"lat": 34.3333, "lon": 8.8167, "governorate": "Gafsa"},
    "moulares": {"lat": 34.4167, "lon": 8.1667, "governorate": "Gafsa"},
    "oujif": {"lat": 34.1167, "lon": 8.4333, "governorate": "Gafsa"},
    "belkhir": {"lat": 34.4500, "lon": 9.1333, "governorate": "Gafsa"},
    # =============================================================================
    # MAJOR CITIES - Sidi Bou Zid Governorate
    # =============================================================================
    "jilma": {"lat": 35.1167, "lon": 9.3333, "governorate": "Sidi Bou Zid"},
    "cebala ouled asker": {"lat": 35.0667, "lon": 9.1167, "governorate": "Sidi Bou Zid"},
    "bir el Hafey": {"lat": 35.2000, "lon": 9.6500, "governorate": "Sidi Bou Zid"},
    "sidi ali ben aoun": {"lat": 35.3000, "lon": 9.8167, "governorate": "Sidi Bou Zid"},
    "menzel bouzaiane": {"lat": 35.5167, "lon": 9.4167, "governorate": "Sidi Bou Zid"},
    "meknassy": {"lat": 35.3333, "lon": 9.5833, "governorate": "Sidi Bou Zid"},
    "mezzouna": {"lat": 35.1000, "lon": 9.7500, "governorate": "Sidi Bou Zid"},
    "regueb": {"lat": 34.9333, "lon": 9.5000, "governorate": "Sidi Bou Zid"},
    # =============================================================================
    # MAJOR CITIES - Siliana Governorate
    # =============================================================================
    "bou arada": {"lat": 36.0167, "lon": 9.6833, "governorate": "Siliana"},
    "gaafour": {"lat": 35.9833, "lon": 9.3167, "governorate": "Siliana"},
    "el krib": {"lat": 35.9500, "lon": 9.4833, "governorate": "Siliana"},
    "sidi bou rouis": {"lat": 35.8833, "lon": 9.6167, "governorate": "Siliana"},
    "maktar": {"lat": 35.8500, "lon": 9.2667, "governorate": "Siliana"},
    "rouhia": {"lat": 35.6167, "lon": 9.3833, "governorate": "Siliana"},
    "kesra": {"lat": 35.5833, "lon": 9.1667, "governorate": "Siliana"},
    "bargou": {"lat": 35.5500, "lon": 9.6167, "governorate": "Siliana"},
    "el aroussa": {"lat": 35.7667, "lon": 9.8000, "governorate": "Siliana"},
    # =============================================================================
    # MAJOR CITIES - Le Kef Governorate
    # =============================================================================
    "nebour": {"lat": 35.9167, "lon": 8.6667, "governorate": "Le Kef"},
    "touiref": {"lat": 36.0167, "lon": 8.2833, "governorate": "Le Kef"},
    "sakiet sidi youssef": {"lat": 35.8333, "lon": 8.3833, "governorate": "Le Kef"},
    "tajerouine": {"lat": 35.7167, "lon": 8.5500, "governorate": "Le Kef"},
    "kalaat senan": {"lat": 35.5333, "lon": 8.6000, "governorate": "Le Kef"},
    "kalaat khasba": {"lat": 35.8500, "lon": 8.2000, "governorate": "Le Kef"},
    "jerissa": {"lat": 35.9833, "lon": 8.1667, "governorate": "Le Kef"},
    "el ksour": {"lat": 35.8000, "lon": 8.0167, "governorate": "Le Kef"},
    "dahmani": {"lat": 35.7000, "lon": 8.7667, "governorate": "Le Kef"},
    "sers": {"lat": 35.6000, "lon": 9.1333, "governorate": "Le Kef"},
    # =============================================================================
    # OTHER NOTABLE CITIES
    # =============================================================================
    "el kef": {"lat": 36.1738, "lon": 8.7040, "governorate": "Le Kef"},
    "bardo": {"lat": 36.6474, "lon": 10.2188, "governorate": "Ben Arous"},
    "cote d'azur": {"lat": 36.8065, "lon": 10.1815, "governorate": "Tunis"},
    "gammarth": {"lat": 36.8893, "lon": 10.1969, "governorate": "Tunis"},
    "mornex": {"lat": 36.8893, "lon": 10.1969, "governorate": "Tunis"},
    # ARABIC NAMES
    "تونس": {"lat": 36.8065, "lon": 10.1815, "governorate": "Tunis"},
    "صفاقس": {"lat": 34.7395, "lon": 10.5888, "governorate": "Sfax"},
    "سوسة": {"lat": 35.8254, "lon": 10.6090, "governorate": "Sousse"},
    "كلبية": {"lat": 36.1667, "lon": 10.4833, "governorate": "Nabeul"},
    "نابل": {"lat": 36.4514, "lon": 10.7883, "governorate": "Nabeul"},
    "قيروان": {"lat": 35.6781, "lon": 10.0966, "governorate": "Kairouan"},
    "بنزرت": {"lat": 37.2744, "lon": 9.8742, "governorate": "Bizerte"},
    "أريانة": {"lat": 36.8624, "lon": 10.1953, "governorate": "Ariana"},
    "قابس": {"lat": 33.8817, "lon": 10.0982, "governorate": "Gabes"},
    "قفصة": {"lat": 34.4154, "lon": 9.4695, "governorate": "Gafsa"},
    "الكاف": {"lat": 36.1738, "lon": 8.7040, "governorate": "Le Kef"},
    "سيدي بوزيد": {"lat": 35.0379, "lon": 9.5103, "governorate": "Sidi Bou Zid"},
    "بن عروس": {"lat": 36.6474, "lon": 10.2188, "governorate": "Ben Arous"},
    "المهدية": {"lat": 35.5037, "lon": 11.0623, "governorate": "Mahdia"},
    "مدنين": {"lat": 33.3548, "lon": 10.5056, "governorate": "Medenine"},
    "تطاوين": {"lat": 32.9297, "lon": 10.4478, "governorate": "Tataouine"},
    "زغوان": {"lat": 36.4141, "lon": 10.1421, "governorate": "Zaghouan"},
    "باجة": {"lat": 36.6906, "lon": 9.2294, "governorate": "Beja"},
    "جندوبة": {"lat": 36.5012, "lon": 8.7543, "governorate": "Jendouba"},
    "سليانة": {"lat": 36.0838, "lon": 9.4249, "governorate": "Siliana"},
    "منوبة": {"lat": 36.8389, "lon": 10.0929, "governorate": "Manouba"},
    "المنستير": {"lat": 35.7780, "lon": 10.8267, "governorate": "Monastir"},
    "توزر": {"lat": 33.9297, "lon": 8.1337, "governorate": "Tozeur"},
    "قبلي": {"lat": 33.2053, "lon": 9.5160, "governorate": "Kebili"},
    "القصرين": {"lat": 35.1706, "lon": 8.8366, "governorate": "Kasserine"},
    "جلجاس": {"lat": 36.5012, "lon": 8.7543, "governorate": "Jendouba"},
}

TUNISIA_GOVERNORATES = TUNISIA_LOCATIONS


# =============================================================================
# CLIMATE ZONES - Tunisia coastal/interior/desert classification
# =============================================================================
CLIMATE_ZONES = {
    # Coastal zones (Mediterranean - moderate humidity, salt air, wind)
    "coastal": {
        "description": "Zone côtière - humidité modérée, air salé, vent",
        "description_ar": "منطقة ساحلية - رطوبة متوسطة، هواء مالح، رياح",
        "characteristics": [
            "Humidité élevée",
            "Salpêtre (dépôt blanc sur feuilles)",
            "Vent fort surtout en hiver",
            "Sols sableux predominants",
            "Hivers doux (8-15°C)",
            "Etés chaude avec brise marine",
        ],
        "characteristics_ar": [
            "رطوبة عالية",
            "ملوحة بحرية (ترسبات بيضاء على الورق)",
            "رياح قوية خاصة في الشتاء",
            "تربة رملية في الغالب",
            "شتاء معتدل (8-15°)",
            "صيف حار مع نسمة بحرية",
        ],
        "advice": [
            "Protéger contre le sel marin",
            "Fréquence d'arrosage plus élevée",
            "Privilégier les plantes tolérantes au sel",
            "Eviter les plantes nécessitant ombrage",
        ],
        "advice_ar": [
            "احمي النباتات من الملوحة البحرية",
            "زيد في عدد مرات السقي",
            "اختار النباتات اللي تتحمل الملح",
            "تجنب النباتات اللي تحب الظل",
        ],
    },
    # Interior zones (continental - bigger temperature swings)
    "interior": {
        "description": "Zone intérieure - amplitudes thermiques élevées",
        "description_ar": "منطقة داخلية - فروقات كبيرة في الحرارة",
        "characteristics": [
            "Humidité plus basse",
            "Pas de salpêtre",
            "Décarts de température importants",
            "Sols argileux ou limoneux",
            "Hivers plus froids (3-10°C)",
            "Etés chaude et sèche",
        ],
        "characteristics_ar": [
            "رطوبة أقل",
            "ما فيش ملوحة بحرية",
            "فروقات كبيرة في الحرارة",
            "تربة طينية أو طميّة",
            "شتاء أبرد (3-10°)",
            "صيف حار وجاف",
        ],
        "advice": [
            "Protection antigel importante",
            "Arrosage moins fréquent",
            "Privilégier les plantes résistantes à la sécheresse",
            "Mulching recommandé",
        ],
        "advice_ar": [
            "احمي من الصقيع ضروري",
            "قلل في السقي",
            "اختار النباتات اللي تتحمل الجفاف",
            "غطي التربة (mulching) أحسن",
        ],
    },
    # Desert zones (Saharan - extreme heat and drought)
    "desert": {
        "description": "Zone désertique - chaleur et aridité extrêmes",
        "description_ar": "منطقة صحراوية - حر وجفاف شديدين",
        "characteristics": [
            "Aridité très élevée",
            "Pas de salpêtre",
            "Pluie très rare",
            "Sables ou sols rocheux",
            "Hivers doux mais nuits froides",
            "Etés extrêmement chaude",
        ],
        "characteristics_ar": [
            "جفاف شديد",
            "ما فيش ملوحة بحرية",
            "مطر نادر جداً",
            "تربة رملية أو حجرية",
            "شتاء معتدل ولكن الليالي باردة",
            "صيف حار جداً",
        ],
        "advice": [
            "Irrigation abondante indispensable",
            "Système drip recommandé",
            "Cultures résistantes adaptées",
            "Ombrage indispensable",
        ],
        "advice_ar": [
            "السقي بكثرة ضروري",
            "استعمل نظام التنقيط أحسن",
            "اختار الزراعات اللي تتحمل الجفاف",
            "الظل ضروري جداً",
        ],
    },
}

# Determine climate zone based on location
def get_climate_zone(location_data: dict) -> str:
    """Determine climate zone from location coordinates"""
    lat = location_data.get("lat", 36.8)
    lon = location_data.get("lon", 10.1)
    governorate = location_data.get("governorate", "").lower()
    
    # Coastal: latitude between 32-38 AND longitude between 9.5-11.5
    # Specifically: Cap Bon, Tunis coast, Sousse coast, Mahdia, Sfax coast
    coastal_governorates = ["tunis", "nabeul", "ben arous", "sousse", "monastir", "mahdia", "sfax", "gabes", "medenine", "bizerte"]
    
    # Desert: southernmost governorates
    desert_governorates = ["tataouine", "tozeur", "kebili", "gafsa"]
    
    if governorate in coastal_governorates:
        return "coastal"
    elif governorate in desert_governorates or lat < 34:
        return "desert"
    else:
        return "interior"


# =============================================================================
# SOIL TYPES - Regional soil characteristics
# =============================================================================
SOIL_TYPES = {
    "sandy": {
        "description": "Sableux - légère, drainante, peu fertile",
        "description_ar": "رملية - خفيفة، تصريف ماء سريع، قليلة الغذاء",
        "french": "sableux",
        "arabizi": "ramli, rimal",
        "characteristics": [
            "Drainage rapide",
            "Mauvaise rétention d'eau",
            "Arrosage fréquent nécessaire",
            "Fertilisation régulière indispensable",
            "Bon pour plantes résistantes",
        ],
        "characteristics_ar": [
            "تصريف ماء سريع",
            "ما تحبش الماء بزاف",
            "السقي متكرر لازم",
            "التسميد دوري ضروري",
            "مناسبة للنباتات المقاومة",
        ],
    },
    "clay": {
        "description": "Argileux - lourde, retenue d'eau, fertile",
        "description_ar": "طينية - تقيلة، تحبس الماء، مخصبة",
        "french": "argileux",
        "arabizi": "tbibi, tiksabi",
        "characteristics": [
            "Drainage lent",
            "Bonne rétention d'eau",
            "Fertile",
            "Drainage à améliorer",
            "Bon pour légumes",
        ],
        "characteristics_ar": [
            "تصريف ماء بطيء",
            "تحبس الماء مليح",
            "مخصبة",
            "لازم تحسن التصريف",
            "مناسبة للخضرة",
        ],
    },
    "loam": {
        "description": "Limoneux - idéal, équilibrée",
        "description_ar": "طميّة - مثالية، متوازنة",
        "french": "limoneux",
        "arabizi": "touri, twil",
        "characteristics": [
            "Drainage équilibrée",
            "Bonne rétention d'eau",
            "Très fertile",
            "Pas d'amélioration nécessaire",
            "Excellent pour presque tout",
        ],
        "characteristics_ar": [
            "تصريف ماء متوازن",
            "تحبس الماء مليح",
            "مخصبة بزاف",
            "ما تحتاجش تحسين",
            "مناسبة للكل تقريباً",
        ],
    },
    "coastal_sandy": {
        "description": "Sableux côtier - salé, drainante, pauvre",
        "description_ar": "رملية ساحلية - مالحة، تصريف سريع، فقيرة",
        "french": "sablo-limoneux côtier",
        "arabizi": "ramli bahri",
        "characteristics": [
            "Peut contenir du sel",
            "Drainage très rapide",
            "Fertilisation importante",
            "Variétés tolérantes au sel",
            "Fréquence d'arrosage importante",
        ],
        "characteristics_ar": [
            "تحتوي على ملح",
            "تصريف ماء سريع جداً",
            "تسميد مكثف لازم",
            "الأصناف اللي تتحمل الملح",
            "السقي متكرر ضروري",
        ],
    },
}

# Default soil types by governorate
GOVERNORATE_SOIL_TYPES = {
    "tunis": "coastal_sandy",
    "nabeul": "coastal_sandy",
    "ben arous": "coastal_sandy",
    "sousse": "loam",
    "monastir": "loam",
    "mahdia": "sandy",
    "sfax": "sandy",
    "gabes": "sandy",
    "medenine": "sandy",
    "bizerte": "clay",
    "ariana": "loam",
    "zaghouan": "clay",
    "beja": "clay",
    "jendouba": "clay",
    "manouba": "loam",
    "kairouan": "sandy",
    "kasserine": "sandy",
    "sidi bouzid": "sandy",
    "siliana": "clay",
    "le kef": "clay",
    "gafsa": "sandy",
    "tozeur": "sandy",
    "kebili": "sandy",
    "tataouine": "sandy",
}


# =============================================================================
# PLANT NAMES - Arabic (Tunisian) + Tunisian Arabizi + French + English
# Proper Tunisian Arabizi transliteration: 3=ع, 5=خ, 7=ح, 8=غ, 9=ق, ch=ش, sh=ش, kh=خ
# =============================================================================
PLANT_NAMES = {
    # =============================================================================
    # VEGETABLES - 5odhra (خضرة)
    # =============================================================================
    "potato": {"ar": "بطاطا", "arabizi": "batata, batatis, btata, btatis", "fr": "Pomme de terre", "en": "Potato", "category": "vegetable"},
    "tomato": {"ar": "طماطم", "arabizi": "tmatem, tamtouma, tmoutm", "fr": "Tomate", "en": "Tomato", "category": "vegetable"},
    "pepper": {"ar": "فلفل", "arabizi": "felfel, felefl, flifl, felef", "fr": "Poivron", "en": "Pepper", "category": "vegetable"},
    "sweet pepper": {"ar": "فلفل حلو", "arabizi": "felfel 7lou, flifl loulou", "fr": "Poivron doux", "en": "Sweet pepper", "category": "vegetable"},
    "hot pepper": {"ar": "فلفل حار", "arabizi": "felfel 7ar, flifl 7ar", "fr": "Piment", "en": "Hot pepper", "category": "vegetable"},
    "cucumber": {"ar": "فقوس", "arabizi": "fa9ous, faqous, fgous, fa9ous", "fr": "Concombre", "en": "Cucumber", "category": "vegetable"},
    "zucchini": {"ar": "قرعة", "arabizi": "9ra3a, 9raa, qra3a, qra, 9ra3, fa9ous, faqous", "fr": "Courgette", "en": "Zucchini", "category": "vegetable"},
    "eggplant": {"ar": "بتنجان", "arabizi": "betnjan, bedhenjen, benjen, bnjin, dnjn", "fr": "Aubergine", "en": "Eggplant", "category": "vegetable"},
    "onion": {"ar": "بصل", "arabizi": "basl, bsal, bsoul, bsl", "fr": "Oignon", "en": "Onion", "category": "vegetable"},
    "garlic": {"ar": "ثوم", "arabizi": "thoum, soum, stoum, t8om", "fr": "Ail", "en": "Garlic", "category": "vegetable"},
    "carrot": {"ar": "سفنارية", "arabizi": "sfennarya, sfenerya, sfenarya, sfnarya", "fr": "Carotte", "en": "Carrot", "category": "vegetable"},
    "lettuce": {"ar": "خس", "arabizi": "5ass, khas, ks, 5s", "fr": "Laitue", "en": "Lettuce", "category": "vegetable"},
    "cabbage": {"ar": "كرمب", "arabizi": "kromb, karmb, kramb, karnoub", "fr": "Chou", "en": "Cabbage", "category": "vegetable"},
    "broccoli": {"ar": "بروكلي", "arabizi": "broukli, broucoli, broukly", "fr": "Brocoli", "en": "Broccoli", "category": "vegetable"},
    "spinach": {"ar": "سبناخ", "arabizi": "sebnakh, sbenakh, sbnakh, sfenakh", "fr": "Epinard", "en": "Spinach", "category": "vegetable"},
    "celery": {"ar": "كرفس", "arabizi": "kraffas, karaffas, kraffes, krafes", "fr": "Céleri", "en": "Celery", "category": "vegetable"},
    "radish": {"ar": "فجل", "arabizi": "fjal, fijel, fjel, fjal", "fr": "Radis", "en": "Radish", "category": "vegetable"},
    "turnip": {"ar": "شلغم", "arabizi": "chalgham, shalgham, shlghm, silghm", "fr": "Navet", "en": "Turnip", "category": "vegetable"},
    "beetroot": {"ar": "بطراف", "arabizi": "batrav, batraaf, btraaf, batraf, biner", "fr": "Betterave", "en": "Beetroot", "category": "vegetable"},
    "artichoke": {"ar": "قنارية", "arabizi": "gnariya, gnarya, gnriya, guenariya, ganaria", "fr": "Artichaut", "en": "Artichoke", "category": "vegetable"},
    "cauliflower": {"ar": "بروكلو", "arabizi": "brouklo, broklo, brouklou, qarnabit", "fr": "Chou-fleur", "en": "Cauliflower", "category": "vegetable"},
    "fennel": {"ar": "شمرة", "arabizi": "chamera, shamera, shemra, shamra", "fr": "Fenouil", "en": "Fennel", "category": "vegetable"},
    "pumpkin": {"ar": "يقطين", "arabizi": "yaqtin, iqtin, yqtin, eqtin", "fr": "Potiron", "en": "Pumpkin", "category": "vegetable"},
    "okra": {"ar": "قناوية", "arabizi": "gnawiya, gnaouya, ganawiya, gnawia, gombo", "fr": "Gombo", "en": "Okra", "category": "vegetable"},
    "leek": {"ar": "كراث", "arabizi": "krat, kirat, krat, kerat", "fr": "Poireau", "en": "Leek", "category": "vegetable"},
    "asparagus": {"ar": "هليون", "arabizi": "helioun, heliyou, hilion", "fr": "Asperge", "en": "Asparagus", "category": "vegetable"},
    "marrow": {"ar": "قرع", "arabizi": "9ra3, qara3, qra", "fr": "Courge", "en": "Marrow", "category": "vegetable"},
    "squash": {"ar": "قرع", "arabizi": "9ra3, qaar3, qra", "fr": "Courge", "en": "Squash", "category": "vegetable"},
    "chard": {"ar": "سلق", "arabizi": "seleq, sla9, slq, silqi", "fr": "Bette", "en": "Chard", "category": "vegetable"},
    "kale": {"ar": "كرنب", "arabizi": "karnab, kronob, kramb", "fr": "Chou frisé", "en": "Kale", "category": "vegetable"},
    "watercress": {"ar": "جرجير", "arabizi": "jarjir, jrjir, jirjir, jerjer", "fr": "Cresson", "en": "Watercress", "category": "vegetable"},
    "arugula": {"ar": "جرجير", "arabizi": "jarjir, riquette, arika", "fr": "Roquette", "en": "Arugula", "category": "vegetable"},
    "mushroom": {"ar": "فطر", "arabizi": "foutar, foutour, futr", "fr": "Champignon", "en": "Mushroom", "category": "vegetable"},
    
    # =============================================================================
    # LEGUMES - Loubia (لوبياء)
    # =============================================================================
    "bean": {"ar": "لوبياء", "arabizi": "loubia, loubiya, loubye, lubia, loubya", "fr": "Haricot", "en": "Bean", "category": "legume"},
    "green bean": {"ar": "لوبياء خضراء", "arabizi": "loubia kdhra, lubia akhdhar", "fr": "Haricot vert", "en": "Green bean", "category": "legume"},
    "pea": {"ar": "جلبانة", "arabizi": "jlubana, jlubna, jlban", "fr": "Pois", "en": "Pea", "category": "legume"},
    "fava bean": {"ar": "فول", "arabizi": "foul, fool, faloul", "fr": "Fève", "en": "Fava bean", "category": "legume"},
    "chickpea": {"ar": "حمص", "arabizi": "homs, homsi, hms, homs", "fr": "Pois chiche", "en": "Chickpea", "category": "legume"},
    "lentil": {"ar": "عدس", "arabizi": "adas, adès, adis, 3adas", "fr": "Lentille", "en": "Lentil", "category": "legume"},
    "broad bean": {"ar": "فول مصري", "arabizi": "foul masri, foula masriya", "fr": "Fève égyptienne", "en": "Broad bean", "category": "legume"},
    
    # =============================================================================
    # FRUITS - Fekiha (فاكهة)
    # =============================================================================
    "orange": {"ar": "برقدان", "arabizi": "bordgan, bordgann, bortogin, bortokal", "fr": "Orange", "en": "Orange", "category": "fruit"},
    "lemon": {"ar": "قارص", "arabizi": "9ares, qares, qarss, lim, limoun", "fr": "Citron", "en": "Lemon", "category": "fruit"},
    "grape": {"ar": "عنب", "arabizi": "3enab, 3inab, aanaab", "fr": "Raisin", "en": "Grape", "category": "fruit"},
    "peach": {"ar": "خوخة", "arabizi": "5ou5a, khokha, khokh", "fr": "Pêche", "en": "Peach", "category": "fruit"},
    "apple": {"ar": "تفاحة", "arabizi": "tiffa7a, tafa7a, tfah", "fr": "Pomme", "en": "Apple", "category": "fruit"},
    "pear": {"ar": "أنجاص", "arabizi": "anzass, anzass, anzès", "fr": "Poire", "en": "Pear", "category": "fruit"},
    "pomegranate": {"ar": "رمان", "arabizi": "romman, romena, rmana", "fr": "Grenade", "en": "Pomegranate", "category": "fruit"},
    "fig": {"ar": "كرموس", "arabizi": "karmos, karmous, kermous, tin", "fr": "Figue", "en": "Fig", "category": "fruit"},
    "date": {"ar": "تم", "arabizi": "tam, tim, tame", "fr": "Datte", "en": "Date", "category": "fruit"},
    "almond": {"ar": "لوز", "arabizi": "louz, luz, louze", "fr": "Amande", "en": "Almond", "category": "fruit"},
    "apricot": {"ar": "مشماش", "arabizi": "meshmesh, meshmash, mishmish, mèshmèsha", "fr": "Abricot", "en": "Apricot", "category": "fruit"},
    "watermelon": {"ar": "دلاع", "arabizi": "della3, dla3, dla", "fr": "Pastèque", "en": "Watermelon", "category": "fruit"},
    "melon": {"ar": "بطيخ", "arabizi": "batti5, batikh, bati5", "fr": "Melon", "en": "Melon", "category": "fruit"},
    "prickly pear": {"ar": "صبار", "arabizi": "sabar, sabour, sbar", "fr": "Figue de barbarie", "en": "Prickly pear", "category": "fruit"},
    "citrus": {"ar": "حمضية", "arabizi": "7amchia, hamchia, hmyia", "fr": "Agrume", "en": "Citrus", "category": "fruit"},
    "grapefruit": {"ar": "زبيلع", "arabizi": "zembè3, zembel3, zbel3", "fr": "Pamplemousse", "en": "Grapefruit", "category": "fruit"},
    "mandarin": {"ar": "مدلينة", "arabizi": "medlina, madanina, mdlina, mandarina", "fr": "Mandarine", "en": "Mandarin", "category": "fruit"},
    "tangerine": {"ar": "تنجير", "arabizi": "tanjrin, tangrin", "fr": "Tangerine", "en": "Tangerine", "category": "fruit"},
    "banana": {"ar": "موز", "arabizi": "mouza, miza, muz", "fr": "Banane", "en": "Banana", "category": "fruit"},
    "pineapple": {"ar": "أناناس", "arabizi": "ananas, anènès, ninès", "fr": "Ananas", "en": "Pineapple", "category": "fruit"},
    "strawberry": {"ar": "فريز", "arabizi": "friz, frizè, froula, frawla, farawla", "fr": "Fraise", "en": "Strawberry", "category": "fruit"},
    "cherry": {"ar": "حب الملوك", "arabizi": "7ab el mlouk, 7eb mlou2", "fr": "Cerise", "en": "Cherry", "category": "fruit"},
    "plum": {"ar": "عوينة", "arabizi": "3wina, 3ouina, aouina, ouna", "fr": "Prune", "en": "Plum", "category": "fruit"},
    "quince": {"ar": "سفرجل", "arabizi": "safrjal, sifirijl, safril", "fr": "Coing", "en": "Quince", "category": "fruit"},
    
    # =============================================================================
    # AROMATICS/HERBS - Nah3a (نعناع)
    # =============================================================================
    "mint": {"ar": "نعنع", "arabizi": "na3na3, na3ne3, nanèa3, nana", "fr": "Menthe", "en": "Mint", "category": "aromatic"},
    "spearmint": {"ar": "نعنع فلفل", "arabizi": "na3na3 felfel, na3ne3 felfel", "fr": "Menthe verte", "en": "Spearmint", "category": "aromatic"},
    "peppermint": {"ar": "نعنع", "arabizi": "na3na3, na3ne3, nana", "fr": "Menthe poivrée", "en": "Peppermint", "category": "aromatic"},
    "basil": {"ar": "حبق", "arabizi": "7ba9, hba9, 7baq, hbaq, ri7ban", "fr": "Basilic", "en": "Basil", "category": "aromatic"},
    "rosemary": {"ar": "اكليل", "arabizi": "aklil, klil, iklil, eklil", "fr": "Romarin", "en": "Rosemary", "category": "aromatic"},
    "thyme": {"ar": "زعتر", "arabizi": "za3tar, zatar, zatra, zatr", "fr": "Thym", "en": "Thyme", "category": "aromatic"},
    "parsley": {"ar": "معدنوس", "arabizi": "ma3dnous, maadnous, madnouss, baqdounes", "fr": "Persil", "en": "Parsley", "category": "aromatic"},
    "coriander": {"ar": "قُصبر", "arabizi": "9osbor, qosbor, kosbara, kosbor, kazbra", "fr": "Coriandre", "en": "Coriander", "category": "aromatic"},
    "dill": {"ar": "شبت", "arabizi": "shebt, shibt, shabt, shibt", "fr": "Aneth", "en": "Dill", "category": "aromatic"},
    "oregano": {"ar": "مردقوش", "arabizi": "merdoukich, mardakouche", "fr": "Origan", "en": "Oregano", "category": "aromatic"},
    "sage": {"ar": "شيح", "arabizi": "chi7, shi7, shih, chir", "fr": "Sauge", "en": "Sage", "category": "aromatic"},
    "lavender": {"ar": "الخزامى", "arabizi": "lkhazama, lazanda", "fr": "Lavande", "en": "Lavender", "category": "aromatic"},
    "jasmine": {"ar": "ياسمين", "arabizi": "yasmin, yasamin, yesmin", "fr": "Jasmin", "en": "Jasmine", "category": "aromatic"},
    "rose": {"ar": "وردة", "arabizi": "warda, ouarda, werda", "fr": "Rose", "en": "Rose", "category": "aromatic"},
    "saffron": {"ar": "زعفران", "arabizi": "za3faran, zafarane", "fr": "Safran", "en": "Saffron", "category": "aromatic"},
    "tarragon": {"ar": "طرخون", "arabizi": "tarkhoun, tarkhoune", "fr": "Estragon", "en": "Tarragon", "category": "aromatic"},
    "bay leaf": {"ar": "ورق الغار", "arabizi": "ouara9 el ghar, war el gharr", "fr": "Feuille de laurier", "en": "Bay leaf", "category": "aromatic"},
    
    # =============================================================================
    # TREES - Chadjra (شجرة)
    # =============================================================================
    "olive": {"ar": "زيتون", "arabizi": "zitoun, zitouna, zitun, zitoun", "fr": "Olivier", "en": "Olive", "category": "tree"},
    "olive tree": {"ar": "شجرة الزيتون", "arabizi": "chajara zitoun", "fr": "Olivier", "en": "Olive tree", "category": "tree"},
    "date palm": {"ar": "نخلة", "arabizi": "nkhala, nakhl, nakla", "fr": "Dattier", "en": "Date palm", "category": "tree"},
    "carob": {"ar": "خروب", "arabizi": "khroub, khoroub, krub", "fr": "Caroubier", "en": "Carob", "category": "tree"},
    "pistachio": {"ar": "فستق", "arabizi": "fisteq, fistaq, fisti", "fr": "Pistachier", "en": "Pistachio", "category": "tree"},
    "fig tree": {"ar": "شجرة التين", "arabizi": "chajar tein", "fr": "Figuier", "en": "Fig tree", "category": "tree"},
    "almond tree": {"ar": "شجرة اللوز", "arabizi": "chajar louz", "fr": "Amandier", "en": "Almond tree", "category": "tree"},
    "pomegranate tree": {"ar": "شجرة الرمان", "arabizi": "chajar romman", "fr": "Grenadier", "en": "Pomegranate tree", "category": "tree"},
    "lemon tree": {"ar": "شجرة الليم", "arabizi": "chajar lim", "fr": "Citronnier", "en": "Lemon tree", "category": "tree"},
    "orange tree": {"ar": "شجرة البرتقال", "arabizi": "chajar bortokal", "fr": "Oranger", "en": "Orange tree", "category": "tree"},
    
    # =============================================================================
    # CEREALS - Doura/Zara3 (ذرة/زرع)
    # =============================================================================
    "wheat": {"ar": "قمح", "arabizi": "9am7, qam7, qam", "fr": "Blé", "en": "Wheat", "category": "cereal"},
    "barley": {"ar": "شعير", "arabizi": "shair, shér, she3r", "fr": "Orge", "en": "Barley", "category": "cereal"},
    "corn": {"ar": "قطانية", "arabizi": "9tanya, 9taniya, qatanya", "fr": "Maïs", "en": "Corn", "category": "cereal"},
    "oats": {"ar": "شوفان", "arabizi": "choufan, shoufan, chf", "fr": "Avoine", "en": "Oats", "category": "cereal"},
    "rice": {"ar": "رز", "arabizi": "rouz, riz, rez", "fr": "Riz", "en": "Rice", "category": "cereal"},
    "millet": {"ar": "دخن", "arabizi": "dkhen, dekhin, dkh", "fr": "Millet", "en": "Millet", "category": "cereal"},
    
    # =============================================================================
    # FODDER - Mech/Mash (ماش)
    # =============================================================================
    "alfalfa": {"ar": "فصة", "arabizi": "fasa, fassa, fasa", "fr": "Luzerne", "en": "Alfalfa", "category": "fodder"},
    "fodder": {"ar": "علف", "arabizi": "3elif, alif, alef", "fr": "Fourrage", "en": "Fodder", "category": "fodder"},
    "vetch": {"ar": "جلبان", "arabizi": "jelban, jilban, jlban", "fr": "Vesce", "en": "Vetch", "category": "fodder"},
    
    # =============================================================================
    # RESOURCES - Mokhaddarat (مخدرات)
    # =============================================================================
    "water": {"ar": "ماء", "arabizi": "ma, may, ma3, maya", "fr": "Eau", "en": "Water", "category": "resource"},
    "rain water": {"ar": "ماء المطر", "arabizi": "ma el mtar, may el metr", "fr": "Eau de pluie", "en": "Rain water", "category": "resource"},
    "irrigation": {"ar": "سقي", "arabizi": "sqi, segui, siqi", "fr": "Irrigation", "en": "Irrigation", "category": "resource"},
    "sun": {"ar": "شمس", "arabizi": "chems, shems, shams, chams", "fr": "Soleil", "en": "Sun", "category": "resource"},
    "sunny": {"ar": "مشمس", "arabizi": "michems, michams, mchams", "fr": "Ensoleillé", "en": "Sunny", "category": "condition"},
    "shadow": {"ar": "ظل", "arabizi": "dhil, dhoual, dil", "fr": "Ombre", "en": "Shadow", "category": "resource"},
    "shade": {"ar": "ظل", "arabizi": "dhil, zel, dhal", "fr": "Ombrage", "en": "Shade", "category": "resource"},
    "soil": {"ar": "تربة", "arabizi": "turba, torba, türkba", "fr": "Sol", "en": "Soil", "category": "resource"},
    "earth": {"ar": "أرض", "arabizi": "ard, ardh, ard", "fr": "Terre", "en": "Earth", "category": "resource"},
    "sand": {"ar": "رمل", "arabizi": "raml, ramal, rmal", "fr": "Sable", "en": "Sand", "category": "resource"},
    "clay": {"ar": "طين", "arabizi": "tin, tine, teen", "fr": "Argile", "en": "Clay", "category": "resource"},
    "compost": {"ar": "سماد", "arabizi": "smad, samad, smad", "fr": "Compost", "en": "Compost", "category": "resource"},
    "fertilizer": {"ar": "سماد", "arabizi": "smad, tedbir, zad", "fr": "Engrais", "en": "Fertilizer", "category": "resource"},
    "dung": {"ar": "زبل", "arabizi": "zbel, zbil, zbal", "fr": "Fumier", "en": "Dung", "category": "resource"},
    
    # =============================================================================
    # CONDITIONS - 7wal (أحوال)
    # =============================================================================
    "drought": {"ar": "جفاف", "arabizi": "jfaf, jifaf, jfif", "fr": "Sécheresse", "en": "Drought", "category": "condition"},
    "heat": {"ar": "حرارة", "arabizi": "7ara, harara, 7ra", "fr": "Chaleur", "en": "Heat", "category": "condition"},
    "cold": {"ar": "برد", "arabizi": "bard, bered, bard", "fr": "Froid", "en": "Cold", "category": "condition"},
    "humid": {"ar": "رطب", "arabizi": "ratab, ratb, rutub", "fr": "Humide", "en": "Humid", "category": "condition"},
    "dry": {"ar": "يابس", "arabizi": "yabes, yabs, yepse", "fr": "Sec", "en": "Dry", "category": "condition"},
    "fresh": {"ar": "طازج", "arabizi": "taz, tazij, taje", "fr": "Frais", "en": "Fresh", "category": "condition"},
    "ripe": {"ar": "ناضج", "arabizi": "nadj, nadj, naj", "fr": "Mûr", "en": "Ripe", "category": "condition"},
    "green": {"ar": "أخضر", "arabizi": "akhdhar, akhdar, ukhtor", "fr": "Vert", "en": "Green", "category": "condition"},
    "organic": {"ar": "عضوي", "arabizi": "3dawi, odoui, adai", "fr": "Bio/Organique", "en": "Organic", "category": "condition"},
    
    # =============================================================================
    # ACTIONS/TASKS - af3al (أفعال)
    # =============================================================================
    "plant": {"ar": "يزرع", "arabizi": "yzerre3, izra3, zarr", "fr": "Planter", "en": "Plant", "category": "action"},
    "sow": {"ar": "يزرع", "arabizi": "yzarr, izra, zr", "fr": "Semer", "en": "Sow", "category": "action"},
    "harvest": {"ar": "يحصد", "arabizi": "y7sid, i7sad, sid", "fr": "Récolter", "en": "Harvest", "category": "action"},
    "water": {"ar": "يسقي", "arabizi": "yesqi, isqi, siq", "fr": "Arroser", "en": "Water", "category": "action"},
    "prune": {"ar": "يقلم", "arabizi": "yaqloum, iqlim, qlim", "fr": "Tailler", "en": "Prune", "category": "action"},
    "fertilize": {"ar": "يسمد", "arabizi": "yesmad, ismad, smad", "fr": "Fertiliser", "en": "Fertilize", "category": "action"},
    "spray": {"ar": "يروش", "arabizi": "yerich, irich, resh", "fr": "Pulvériser", "en": "Spray", "category": "action"},
    "transplant": {"ar": "ينقل", "arabizi": "yenaqel, inqel, naql", "fr": "Transplanter", "en": "Transplant", "category": "action"},
    "weed": {"ar": "ينت", "arabizi": "yenhel, inhal, nha", "fr": "Désherber", "en": "Weed", "category": "action"},
    "mulch": {"ar": "تغطية التربة", "arabizi": "yesqat, isqat, sqat", "fr": "Pailler", "en": "Mulch", "category": "action"},
    
    # =============================================================================
    # PROBLEMS/ISSUES - mshakel (مشكل)
    # =============================================================================
    "sick": {"ar": "مريض", "arabizi": "mirid, mrid, mard", "fr": "Malade", "en": "Sick", "category": "problem"},
    "yellow leaves": {"ar": "أوراق صفراء", "arabizi": "awraq sahra, ouer sfar", "fr": "Feuilles jaunes", "en": "Yellow leaves", "category": "problem"},
    "wilted": {"ar": "ذبل", "arabizi": "dhbel, dhibel, dhibl", "fr": "Flétri", "en": "Wilted", "category": "problem"},
    "pest": {"ar": "حشرة", "arabizi": "7ashara, hashara, 7shr", "fr": "Insecte/Nuisible", "en": "Pest", "category": "problem"},
    "disease": {"ar": "مرض", "arabizi": "marad, mrad, mrd", "fr": "Maladie", "en": "Disease", "category": "problem"},
    "fungus": {"ar": "فطر", "arabizi": "foutar, foutour, ftr", "fr": "Champignon/Fongique", "en": "Fungus", "category": "problem"},
    "rot": {"ar": "عفن", "arabizi": "3fn, afn, ifn", "fr": "Pourriture", "en": "Rot", "category": "problem"},
    "insect": {"ar": "حشرة", "arabizi": "7ashara, hashara", "fr": "Insecte", "en": "Insect", "category": "problem"},
    "worm": {"ar": "دود", "arabizi": "doud, did, dwd", "fr": "Ver", "en": "Worm", "category": "problem"},
}


# =============================================================================
# TUNISIA PLANTING CALENDAR - Offline Fallback
# =============================================================================
PLANTING_CALENDAR = [
    # Cool Season (October - March)
    {
        "plant": "fava bean",
        "arabic": "فول",
        "months": [10, 11, 12, 1, 2],
        "region": "all",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 120,
        "tips": "Plant in October-November for spring harvest. Needs regular watering.",
    },
    {
        "plant": "pea",
        "arabic": "جلبانة",
        "months": [10, 11, 12, 1, 2, 3],
        "region": "all",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 75,
        "tips": "Early planting yields better. Provide support for climbing varieties.",
    },
    {
        "plant": "lettuce",
        "arabic": "سلطة",
        "months": [9, 10, 11, 12, 1, 2, 3, 4],
        "region": "all",
        "water": "high",
        "sun": "partial_shade",
        "drought_tolerant": False,
        "days_to_harvest": 45,
        "tips": "Avoid summer heat. Succession plant every 2 weeks.",
    },
    {
        "plant": "onion",
        "arabic": "بصل",
        "months": [9, 10, 11, 12, 1, 2],
        "region": "all",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 150,
        "tips": "Start from seeds or sets. Long growing season.",
    },
    {
        "plant": "garlic",
        "arabic": "ثوم",
        "months": [10, 11, 12, 1],
        "region": "all",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 180,
        "tips": "Plant cloves in fall. Harvest when leaves yellow.",
    },
    {
        "plant": "carrot",
        "arabic": "جزر",
        "months": [9, 10, 11, 12, 1, 2, 3],
        "region": "all",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 90,
        "tips": "Loose soil needed. Thin seedlings early.",
    },
    {
        "plant": "spinach",
        "arabic": "سبانخ",
        "months": [9, 10, 11, 12, 1, 2, 3],
        "region": "north",
        "water": "high",
        "sun": "partial_shade",
        "drought_tolerant": False,
        "days_to_harvest": 45,
        "tips": "Cool weather crop. Best in fall and spring.",
    },
    {
        "plant": "cabbage",
        "arabic": "كرنب",
        "months": [9, 10, 11, 12, 1, 2],
        "region": "all",
        "water": "high",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 90,
        "tips": "Start seedlings in protected area. Watch for caterpillars.",
    },
    {
        "plant": "broccoli",
        "arabic": "بروكلي",
        "months": [9, 10, 11, 12, 1, 2],
        "region": "north",
        "water": "high",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 80,
        "tips": "Harvest before flowers open. Side shoots continue.",
    },
    {
        "plant": "wheat",
        "arabic": "قمح",
        "months": [10, 11, 12],
        "region": "all",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 210,
        "tips": "Main cereal crop. Plant after first rains.",
    },
    {
        "plant": "barley",
        "arabic": "شعير",
        "months": [10, 11, 12],
        "region": "all",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 180,
        "tips": "More drought tolerant than wheat. Animal feed.",
    },
    # Warm Season (April - September)
    {
        "plant": "tomato",
        "arabic": "طماطم",
        "months": [2, 3, 4, 5, 6, 7],
        "region": "all",
        "water": "high",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 90,
        "tips": "Start seedlings early. Needs staking. Protect from birds.",
    },
    {
        "plant": "pepper",
        "arabic": "فلفل",
        "months": [3, 4, 5, 6],
        "region": "all",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 75,
        "tips": "Needs warm soil. Hot peppers more tolerant.",
    },
    {
        "plant": "cucumber",
        "arabic": "خيار",
        "months": [4, 5, 6, 7, 8],
        "region": "all",
        "water": "high",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 60,
        "tips": "Climbing or ground varieties. Harvest often.",
    },
    {
        "plant": "zucchini",
        "arabic": "فقوس",
        "months": [3, 4, 5, 6, 7, 8],
        "region": "all",
        "water": "high",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 50,
        "tips": "Very productive. Harvest young for best taste.",
    },
    {
        "plant": "eggplant",
        "arabic": "باذنجان",
        "months": [3, 4, 5, 6, 7],
        "region": "all",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 80,
        "tips": "Needs warm temperatures. Watch for beetles.",
    },
    {
        "plant": "watermelon",
        "arabic": "دلاع",
        "months": [4, 5, 6, 7],
        "region": "all",
        "water": "high",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 100,
        "tips": "Needs space. Stop watering before harvest for sweeter fruit.",
    },
    {
        "plant": "melon",
        "arabic": "شمام",
        "months": [4, 5, 6, 7],
        "region": "all",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 90,
        "tips": "Needs warmth. Reduce watering near harvest.",
    },
    {
        "plant": "okra",
        "arabic": "بقلة",
        "months": [5, 6, 7, 8],
        "region": "all",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 60,
        "tips": "Harvest frequently when pods small. Beautiful flowers.",
    },
    {
        "plant": "bean",
        "arabic": "لوبياء",
        "months": [4, 5, 6, 7, 8],
        "region": "all",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 55,
        "tips": "Direct sow after last frost. Pole or bush varieties.",
    },
    {
        "plant": "corn",
        "arabic": "قطانية",
        "months": [4, 5, 6, 7],
        "region": "all",
        "water": "high",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 90,
        "tips": "Plant in blocks for pollination. succession plant.",
    },
    # Year-round / Multiple seasons
    {
        "plant": "mint",
        "arabic": "جنيبة",
        "months": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        "region": "all",
        "water": "high",
        "sun": "partial_shade",
        "drought_tolerant": False,
        "days_to_harvest": 30,
        "tips": "Invasive - contain in pots. Great for tea.",
    },
    {
        "plant": "parsley",
        "arabic": "بقدونس",
        "months": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        "region": "all",
        "water": "medium",
        "sun": "partial_shade",
        "drought_tolerant": False,
        "days_to_harvest": 75,
        "tips": "Cut-and-come-again. Slow to germinate.",
    },
    {
        "plant": "coriander",
        "arabic": "كزبرة",
        "months": [3, 4, 5, 6, 7, 8, 9, 10],
        "region": "all",
        "water": "medium",
        "sun": "partial_shade",
        "drought_tolerant": False,
        "days_to_harvest": 45,
        "tips": "Bolts in heat. Succession plant for continuous harvest.",
    },
    {
        "plant": "basil",
        "arabic": "ريحان",
        "months": [4, 5, 6, 7, 8, 9],
        "region": "all",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 30,
        "tips": "Pinch flowers for more leaves. Essential for tabbouleh.",
    },
    {
        "plant": "rosemary",
        "arabic": "إكليل الجبل",
        "months": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        "region": "all",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 90,
        "tips": "Perennial. Great for olive oil bread.",
    },
    {
        "plant": "thyme",
        "arabic": "زعتر",
        "months": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
        "region": "all",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 75,
        "tips": "Ground cover. Essential for Tunisian cuisine.",
    },
    # Trees (plant once, harvests for years)
    {
        "plant": "olive",
        "arabic": "زيتون",
        "months": [10, 11, 12, 1, 2, 3],
        "region": "all",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 1095,
        "tips": "Prune yearly. Alternate bearing - heavy then light yields.",
        "notes": "Most important crop in Tunisia. Trees live 100+ years.",
    },
    {
        "plant": "date palm",
        "arabic": "نخلة",
        "months": [3, 4, 5],
        "region": "south",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 1825,
        "tips": "Needs male/pollinator tree. Date production in oases.",
        "notes": "Key to desert agriculture in southern Tunisia.",
    },
    {
        "plant": "fig",
        "arabic": "تين",
        "months": [2, 3, 4],
        "region": "all",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 730,
        "tips": "Two crops per year in some varieties. Dried or fresh.",
    },
    {
        "plant": "almond",
        "arabic": "لوز",
        "months": [10, 11, 12],
        "region": "north",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 1095,
        "tips": "Flowers early - protect from frost. Self-fertile varieties.",
    },
    {
        "plant": "pomegranate",
        "arabic": "رمان",
        "months": [2, 3, 4],
        "region": "all",
        "water": "low",
        "sun": "full_sun",
        "drought_tolerant": True,
        "days_to_harvest": 730,
        "tips": "Beautiful tree. Many seeds = many blessings!",
    },
    {
        "plant": "citrus",
        "arabic": "حمضية",
        "months": [3, 4, 5],
        "region": "coast",
        "water": "medium",
        "sun": "full_sun",
        "drought_tolerant": False,
        "days_to_harvest": 1095,
        "tips": "Lemons, oranges, mandarins. Protect from cold.",
    },
]


# =============================================================================
# WEATHER CACHE
# =============================================================================
class WeatherCache:
    def __init__(self, cache_dir: str = "/tmp"):
        self.cache_dir = cache_dir
        self.cache_file = os.path.join(cache_dir, "maghreb_weather_cache.json")
        self.cache: dict = {}
        self._load_cache()

    def _load_cache(self):
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r") as f:
                    self.cache = json.load(f)
            except Exception:
                self.cache = {}

    def _save_cache(self):
        try:
            with open(self.cache_file, "w") as f:
                json.dump(self.cache, f)
        except Exception:
            pass

    def get(self, key: str, ttl_minutes: int = 10) -> dict | None:
        if key not in self.cache:
            return None
        cached_time = self.cache[key].get("timestamp", 0)
        if time.time() - cached_time > ttl_minutes * 60:
            del self.cache[key]
            self._save_cache()
            return None
        return self.cache[key].get("data")

    def set(self, key: str, data: dict):
        self.cache[key] = {"timestamp": time.time(), "data": data}
        self._save_cache()


# Global cache instance
weather_cache = WeatherCache()


# =============================================================================
# VALVES - Configuration
# =============================================================================
class Valves(BaseModel):
    trefle_api_key: str = Field(default="", description="Trefle plant API key (get from trefle.io)")
    openweather_api_key: str = Field(default="", description="OpenWeatherMap API key (optional)")
    use_open_meteo: bool = Field(default=True, description="Use Open-Meteo instead of OpenWeatherMap")
    cache_ttl_minutes: int = Field(default=10, description="Weather cache TTL (minutes)")
    default_location: str = Field(default="", description="Default location for weather queries")
    locale: str = Field(default="tun_ar", description="Response locale: tun_ar (Tunisian Arabic), fr (French), en (English)")

    def load_from_env(self):
        env_loc = os.environ.get("DEFAULT_LOCATION", "").strip()
        if env_loc:
            self.default_location = env_loc
        env_key = os.environ.get("TREFLE_API_KEY", "").strip()
        if env_key:
            self.trefle_api_key = env_key


# =============================================================================
# TOOLS - Main functionality
# =============================================================================
class Tools:
    def __init__(self):
        self.valves = Valves()
        self.valves.load_from_env()

    def _normalize_location(self, location: str) -> dict:
        """
        Normalize location name - Arabic/Arabizi to governorate key.
        Uses Nominatim API if city not found locally.
        Returns dict with 'name', 'region', 'lat', 'lon'
        """
        location_lower = location.lower().strip()
        
        # Direct lookup in known cities
        if location_lower in TUNISIA_GOVERNORATES:
            data = TUNISIA_GOVERNORATES[location_lower]
            return {
                "name": location_lower.title(),
                "region": data.get("governorate", location_lower.title()),
                "lat": data.get("lat"),
                "lon": data.get("lon"),
            }
        
        # Partial match (substring matching for user input vs dict keys)
        if len(location_lower) >= 4:
            for city, data in TUNISIA_GOVERNORATES.items():
                # Match substrings in both directions
                if location_lower in city or city in location_lower:
                    return {
                        "name": city.title(),
                        "region": data.get("governorate", city.title()),
                        "lat": data.get("lat"),
                        "lon": data.get("lon"),
                    }
        
        # Try Nominatim API for unknown cities
        return self._geocode_nominatim(location)

    def _geocode_nominatim(self, location: str) -> dict:
        """Use Nominatim API to find location in Tunisia"""
        try:
            url = "https://nominatim.openstreetmap.org/search"
            params = {
                "q": f"{location}, Tunisia",
                "format": "json",
                "addressdetails": 1,
                "limit": 1,
                "countrycodes": "tn",
            }
            headers = {"User-Agent": "MaghrebGardener/1.0"}
            
            response = requests.get(url, params=params, headers=headers, timeout=5)
            if response.status_code == 200:
                data = response.json()
                if data:
                    addr = data[0].get("address", {})
                    # Get governorate from address
                    region = addr.get("state") or addr.get("county") or addr.get("region") or location.title()
                    return {
                        "name": data[0].get("display_name", "").split(",")[0],
                        "region": region,
                        "lat": float(data[0].get("lat", 36.8)),
                        "lon": float(data[0].get("lon", 10.1)),
                    }
        except Exception:
            pass
        
        # Default to Tunis if everything fails
        return {
            "name": location.title(),
            "region": "Unknown",
            "lat": 36.8065,
            "lon": 10.1815,
        }

    def _detect_location(self) -> dict:
        """
        Auto-detect user location via IP geolocation (ip-api.com, free, no key).
        Resolves IP coordinates to nearest known Tunisian city.
        Falls back to default_location valve or Tunis.
        """
        if self.valves.default_location:
            return self._normalize_location(self.valves.default_location)

        try:
            resp = requests.get("http://ip-api.com/json/?fields=status,lat,lon,city,country", timeout=3)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("status") == "success" and data.get("country") == "Tunisia":
                    ip_lat = float(data.get("lat", 0))
                    ip_lon = float(data.get("lon", 0))
                    nearest = min(
                        TUNISIA_GOVERNORATES.items(),
                        key=lambda item: (item[1]["lat"] - ip_lat) ** 2 + (item[1]["lon"] - ip_lon) ** 2,
                    )
                    city_name, city_data = nearest
                    return {
                        "name": city_name.title(),
                        "region": city_data.get("governorate", city_name.title()),
                        "lat": city_data.get("lat"),
                        "lon": city_data.get("lon"),
                    }
        except Exception:
            pass

        return self._normalize_location("tunis")

    def get_weather(self, location: str = "") -> dict:
        """
        Get current weather and forecast for a Tunisia city/location.
        Uses Open-Meteo by default (free, no API key needed).
        Optionally uses OpenWeatherMap if API key provided.

        Args:
            location: City name in Tunisia (e.g., "Tunis", "Sfax", "Nabeul", "تونس").
                      If empty, auto-detects location via IP geolocation.

        Returns:
            dict: Weather data with temperature, humidity, conditions, forecast
        """
        # Auto-detect location if not provided
        if not location or not location.strip():
            loc_data = self._detect_location()
            location = loc_data.get("name", "Tunis")
        
        location_lower = location.lower().strip()

        # Get coordinates
        coords = None
        for gov_name, gov_data in TUNISIA_GOVERNORATES.items():
            if gov_name in location_lower or location_lower in gov_name:
                coords = gov_data
                break

        if not coords:
            coords = TUNISIA_GOVERNORATES["tunis"]
            location = "Tunis"

        cache_key = f"weather_{location}"

        # Check cache first
        cached_data = weather_cache.get(cache_key, self.valves.cache_ttl_minutes)
        if cached_data:
            cached_data["from_cache"] = True
            return cached_data

        use_open_meteo = getattr(self.valves, 'use_open_meteo', True)
        
        # Try Open-Meteo first (free, no key needed)
        if use_open_meteo:
            result = self._get_weather_open_meteo(location, coords)
            if result:
                weather_cache.set(cache_key, result)
                return result

        # Fall back to OpenWeatherMap if API key provided
        api_key = self.valves.openweather_api_key
        if api_key:
            result = self._get_weather_openweathermap(location, coords, api_key)
            if result:
                weather_cache.set(cache_key, result)
                return result

        # Return seasonal defaults if no API
        return {
            "location": location,
            "season": self._get_season(),
            "temperature": 20,
            "humidity": 50,
            "description": "Données météo temporairement indisponibles / البيانات الجوية مش متوفرة حاليا",
            "source": "seasonal_defaults",
            "note": "Service météo temporairement indisponible. Veuillez réessayer plus tard. / خدمة الطقس مش شغالة حاليا، عاود جرب بعدين",
        }

    def _get_weather_open_meteo(self, location: str, coords: dict) -> dict | None:
        """Get weather from Open-Meteo API (free, no API key)"""
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": coords["lat"],
            "longitude": coords["lon"],
            "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
            "timezone": "Africa/Tunis",
            "forecast_days": 3,
        }

        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(url, params=params)
                if response.status_code != 200:
                    return None

                data = response.json()
                current = data.get("current", {})
                daily = data.get("daily", {})

                # Map weather code to description
                weather_code = current.get("weather_code", 0)
                locale = getattr(self.valves, 'locale', 'tun_ar')
                description = self._weather_code_to_desc(weather_code, locale)

                forecast_data = []
                for i, code in enumerate(daily.get("weather_code", [])[:3]):
                    forecast_data.append({
                        "day": i + 1,
                        "temp_max": daily.get("temperature_2m_max", [None])[i],
                        "temp_min": daily.get("temperature_2m_min", [None])[i],
                        "weather_code": code,
                        "description": self._weather_code_to_desc(code, locale),
                    })

                return {
                    "location": location,
                    "temperature": current.get("temperature_2m", 20),
                    "humidity": current.get("relative_humidity_2m", 50),
                    "weather_code": weather_code,
                    "description": description,
                    "wind_speed": current.get("wind_speed_10m", 0),
                    "forecast": forecast_data,
                    "source": "open-meteo",
                    "from_cache": False,
                }

        except Exception:
            return None

    def _weather_code_to_desc(self, code: int, locale: str = "tun_ar") -> str:
        """Convert Open-Meteo weather code to description (locale: tun_ar, fr, en)"""
        codes_fr = {
            0: "Ciel dégagé",
            1: "Majoritairement dégagé",
            2: "Partiellement nuageux",
            3: "Couvert",
            45: "Brouillard",
            48: "Brouillard dépôt",
            51: "Bruine légère",
            53: "Bruine modérée",
            55: "Bruine dense",
            56: "Bruine verglaçante légère",
            57: "Bruine verglaçante dense",
            61: "Pluie légère",
            63: "Pluie modérée",
            65: "Pluie forte",
            66: "Pluie verglaçante légère",
            67: "Pluie verglaçante forte",
            71: "Chute de neige légère",
            73: "Chute de neige modérée",
            75: "Chute de neige forte",
            77: "Grains de neige",
            80: "Averses de pluie légères",
            81: "Averses de pluie modérées",
            82: "Averses de pluie fortes",
            85: "Averses de neige légères",
            86: "Averses de neige fortes",
            95: "Orage",
            96: "Orage avec grêle légère",
            99: "Orage avec grêle forte",
        }
        codes_tun = {
            0: "السماء صافية",
            1: "السماء صافية شوية",
            2: "شوية سحاب",
            3: "السماء مغيمة",
            45: "ضباب",
            48: "ضباب كثيف",
            51: "رذاذ خفيف",
            53: "رذاذ متوسط",
            55: "رذاذ كثيف",
            56: "رذاذ متجمد خفيف",
            57: "رذاذ متجمد كثيف",
            61: "مطر خفيف",
            63: "مطر متوسط",
            65: "مطر كثيف",
            66: "مطر متجمد خفيف",
            67: "مطر متجمد كثيف",
            71: "ثلج خفيف",
            73: "ثلج متوسط",
            75: "ثلج كثيف",
            77: "حبات ثلج",
            80: "زخات مطر خفيفة",
            81: "زخات مطر متوسطة",
            82: "زخات مطر كثيفة",
            85: "زخات ثلج خفيفة",
            86: "زخات ثلج كثيفة",
            95: "رعد",
            96: "رعد مع برد خفيف",
            99: "رعد مع برد كثيف",
        }
        if locale == "fr":
            return codes_fr.get(code, f"Code météo: {code}")
        return codes_tun.get(code, f"Weather code: {code}")

    def _get_season(self) -> str:
        """Get current season for Tunisia"""
        month = datetime.now().month
        if month in [4, 5, 6, 7, 8, 9]:
            return "warm"
        return "cool"

    def _get_weather_openweathermap(self, location: str, coords: dict, api_key: str) -> dict | None:
        """Get weather from OpenWeatherMap API"""
        url = f"https://api.openweathermap.org/data/2.5/weather"
        params = {
            "lat": coords["lat"],
            "lon": coords["lon"],
            "appid": api_key,
            "units": "metric",
            "lang": self.valves.locale[:2] if hasattr(self, 'valves') else "fr",
        }

        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(url, params=params)
                if response.status_code != 200:
                    return None

                data = response.json()

                return {
                    "location": location,
                    "temperature": data["main"]["temp"],
                    "humidity": data["main"]["humidity"],
                    "description": data["weather"][0]["description"],
                    "icon": data["weather"][0]["icon"],
                    "wind_speed": data["wind"]["speed"],
                    "pressure": data["main"]["pressure"],
                    "source": "openweathermap",
                    "from_cache": False,
                }
        except Exception:
            return None

    def search_plants(self, query: str) -> dict:
        """
        Search plant database for vegetables, fruits, herbs, and other plants.
        Automatically normalizes Arabic/Arabizi input to proper Arabic before searching.

        Args:
            query: Plant search term (e.g., "tomato", "basil", "olive", "tmatem", "zitoun")

        Returns:
            dict: Search results with plant info
        """
        # Normalize Arabic/Arabizi input first
        normalized = self._normalize_arabizi(query)
        if normalized != query.lower():
            # Add original and normalized variations to search
            search_terms = [query.lower(), normalized]
        else:
            search_terms = [query.lower()]
        
        # Try each term until we find results
        for term in search_terms:
            result = self._search_single(term)
            if "results" in result and len(result.get("results", [])) > 0:
                result["normalized_from"] = query
                return result
        
        # Fallback to offline search
        return self._search_offline_plants(query)

    def _normalize_arabizi(self, query: str) -> str:
        """
        Normalize Arabic/Arabizi/French input to proper English plant name using PLANT_NAMES database.
        
        Returns:
            str: Proper English plant name or original query if not found
        """
        query_lower = query.lower().strip()
        if not query_lower:
            return query_lower
        
        if len(query_lower) <= 2:
            return query_lower
        
        if query_lower in PLANT_NAMES:
            return query_lower
        
        for plant_key, plant_data in PLANT_NAMES.items():
            arizi_variants = plant_data.get("arabizi", "").lower()
            if re.search(rf'\b{re.escape(query_lower)}\b', arizi_variants):
                return plant_key
        
        for plant_key, plant_data in PLANT_NAMES.items():
            arabic_name = plant_data.get("ar", "").lower()
            if query_lower in arabic_name:
                return plant_key
        
        for plant_key, plant_data in PLANT_NAMES.items():
            french_name = plant_data.get("fr", "").lower()
            if query_lower == french_name or query_lower in french_name.split(","):
                return plant_key
        
        return query_lower
    
    def _search_single(self, query: str) -> dict:
        """Single search term to Trefle API"""
        api_key = self.valves.trefle_api_key
        if not api_key:
            return {"results": [], "source": "offline"}

        url = "https://trefle.io/api/v1/plants/search"
        params = {
            "token": api_key,
            "q": query,
        }

        try:
            with httpx.Client(timeout=15.0, headers={"Accept": "application/json"}) as client:
                response = client.get(url, params=params)
                if response.status_code == 401:
                    return {"error": "Invalid API key", "message": "Check your Trefle API key"}
                if response.status_code == 403:
                    return {"error": "API access denied", "message": "Token may be invalid or expired"}
                if response.status_code != 200:
                    return {"error": "API error", "message": f"Status: {response.status_code}"}

                data = response.json()

                if "data" not in data or not data["data"]:
                    return self._search_offline_plants(query)

                results = []
                for item in data["data"][:10]:
                    # Get Arabic/French name if available
                    name_lower = item.get("common_name", "").lower() if item.get("common_name") else ""
                    local_names = PLANT_NAMES.get(name_lower, {})

                    results.append({
                        "id": item.get("id"),
                        "common_name": item.get("common_name"),
                        "scientific_name": item.get("scientific_name"),
                        "cycle": item.get("cycle"),
                        "watering": item.get("watering"),
                        "sunlight": item.get("sunlight"),
                        "arabic": replace_exact_words(local_names.get("ar", "ـ")),
                        "french": local_names.get("fr", item.get("common_name")),
                        "category": local_names.get("category", "unknown"),
                    })

                return {"results": results, "total": len(results)}

        except Exception as e:
            return self._search_offline_plants(query)

    def _search_offline_plants(self, query: str) -> dict:
        """Search local plant database"""
        query_lower = query.lower().strip()
        results = []

        for plant_key, plant_data in PLANT_NAMES.items():
            if query_lower in plant_key or query_lower in plant_data.get("ar", "").lower() or query_lower in plant_data.get("fr", "").lower():
                results.append({
                    "common_name": plant_key,
                    "arabic": replace_exact_words(plant_data.get("ar") or "ـ"),
                    "french": plant_data.get("fr"),
                    "category": plant_data.get("category"),
                    "source": "offline",
                })

        # Also search by category
        for plant in PLANTING_CALENDAR:
            if query_lower in plant["plant"].lower():
                results.append({
                    "common_name": plant["plant"],
                    "arabic": replace_exact_words(plant["arabic"]),
                    "french": PLANT_NAMES.get(plant["plant"], {}).get("fr", plant["plant"]),
                    "category": PLANT_NAMES.get(plant["plant"], {}).get("category", "vegetable"),
                    "source": "offline",
                })

        # Remove duplicates
        unique = {}
        for r in results:
            unique[r["common_name"]] = r
        results = list(unique.values())[:10]

        return {"results": results, "total": len(results), "source": "offline"}

    def get_plant_info(self, plant_id: int = None, plant_name: str = None) -> dict:
        """
        Get detailed plant care information.

        Args:
            plant_id: Trefle plant ID
            plant_name: Plant name (alternative to plant_id)

        Returns:
            dict: Detailed plant information
        """
        # Try offline first
        if plant_name:
            for plant in PLANTING_CALENDAR:
                if plant["plant"].lower() == plant_name.lower():
                    return self._format_plant_info(plant, False)

        if plant_id:
            api_key = self.valves.trefle_api_key
            if not api_key:
                return {"error": "No API key", "message": "Configure trefle_api_key for full details"}

            url = f"https://trefle.io/api/v1/plants/{plant_id}"
            params = {"token": api_key}

            try:
                with httpx.Client(timeout=15.0, headers={"Accept": "application/json"}) as client:
                    response = client.get(url, params=params)
                    if response.status_code == 200:
                        data = response.json()
                        return self._format_plant_info(data.get("data", data), True)
            except Exception as e:
                return {"error": str(e)}

        return {"error": "No plant specified", "message": "Provide plant_id or plant_name"}

    def _format_plant_info(self, plant: dict, from_api: bool) -> dict:
        """Format plant info for response"""
        if from_api:
            name = plant.get("common_name", "")
            name_lower = name.lower() if name else ""
            local = PLANT_NAMES.get(name_lower, {})
            return {
                "name": name,
                "scientific_name": plant.get("scientific_name"),
                "arabic": replace_exact_words(local.get("ar", "ـ")),
                "french": local.get("fr", name),
                "cycle": plant.get("cycle"),
                "watering": plant.get("watering"),
                "sunlight": plant.get("sunlight"),
                "hardiness_zone": plant.get("hardiness_zone"),
                "description": plant.get("care_guides"),
                "source": "api",
            }
        else:
            return {
                "name": plant.get("plant"),
                "arabic": replace_exact_words(plant.get("arabic") or "ـ"),
                "french": PLANT_NAMES.get(plant["plant"], {}).get("fr", plant["plant"]),
                "watering": plant.get("water"),
                "sunlight": plant.get("sun"),
                "drought_tolerant": plant.get("drought_tolerant"),
                "days_to_harvest": plant.get("days_to_harvest"),
                "tips": plant.get("tips"),
                "source": "offline",
            }

    def get_gardening_advice(
        self,
        location: str = "",
        goal: str = "harvest",
    ) -> dict:
        """
        Get gardening advice based on weather and season.
        
        IMPORTANT: This function returns RAW DATA. The LLM MUST use this data
        to construct a natural response in the user's language.
        DO NOT repeat the function - BUILD your answer FROM the returned data.
        
        When a function returns data:
        1. Read and analyze the returned data first
        2. Extract relevant information from it
        3. Build your response FROM that data
        4. Respond in the same language the user used
        
        Args:
            location: Tunisia city/governorate (e.g., "Haouaria", "Nabeul", "كلبية").
                      If empty, auto-detects location via IP geolocation.
            goal: "harvest" (vegetables), "aromatic" (herbs), "both"

        Returns:
            dict: Personalized gardening advice with climate and soil data
        """
        # Auto-detect location if not provided
        if not location or not location.strip():
            loc_data = self._detect_location()
            location = loc_data.get("name", "Tunis")
            
        # Normalize location to get coordinates and governorate
        location_normalized = self._normalize_location(location)
        loc_data = location_normalized if isinstance(location_normalized, dict) else {"name": location, "governorate": location.title(), "lat": 36.8, "lon": 10.1}
        
        # Get climate zone
        climate_zone = get_climate_zone(loc_data)
        climate_info = CLIMATE_ZONES.get(climate_zone, CLIMATE_ZONES["interior"])
        
        # Get soil type for governorate
        governorate = loc_data.get("governorate", "").lower()
        soil_key = GOVERNORATE_SOIL_TYPES.get(governorate, "sandy")
        soil_info = SOIL_TYPES.get(soil_key, SOIL_TYPES["sandy"])
        
        # Get current weather
        weather = self.get_weather(location)
        if "error" in weather:
            weather = {"location": location, "temperature": 20, "humidity": 50, "error": "Using seasonal defaults"}

        current_month = datetime.now().month
        temp = weather.get("temperature", 20)

        # Determine season
        if current_month in [4, 5, 6, 7, 8, 9]:
            season = "warm"
            suitable = [p for p in PLANTING_CALENDAR if current_month in p["months"]]
        else:
            season = "cool"
            suitable = [p for p in PLANTING_CALENDAR if current_month in p["months"]]

        # Filter by goal
        if goal == "aromatic":
            suitable = [p for p in suitable if PLANT_NAMES.get(p["plant"], {}).get("category") == "aromatic"]
        elif goal == "harvest":
            suitable = [p for p in suitable if PLANT_NAMES.get(p["plant"], {}).get("category") in ["vegetable", "legume", "fruit"]]

        # Sort by days_to_harvest
        suitable.sort(key=lambda x: x.get("days_to_harvest", 365))

        results = []
        for plant in suitable[:8]:
            name_data = PLANT_NAMES.get(plant["plant"], {})
            results.append({
                "name": plant["plant"],
                "arabic": replace_exact_words(plant["arabic"] or "ـ"),
                "french": name_data.get("fr", plant["plant"]),
                "category": name_data.get("category", "vegetable"),
                "water": plant.get("water"),
                "sun": plant.get("sun"),
                "drought_tolerant": plant.get("drought_tolerant"),
                "days_to_harvest": plant.get("days_to_harvest"),
                "tips": plant.get("tips"),
            })

        return {
            "location": loc_data.get("name", location),
            "governorate": loc_data.get("governorate", location.title()),
            "climate_zone": climate_zone,
            "climate_description": climate_info.get("description"),
            "climate_description_ar": climate_info.get("description_ar", climate_info.get("description")),
            "climate_characteristics": climate_info.get("characteristics", []),
            "climate_characteristics_ar": climate_info.get("characteristics_ar", []),
            "climate_advice": climate_info.get("advice", []),
            "climate_advice_ar": climate_info.get("advice_ar", []),
            "soil_type": soil_key,
            "soil_description": soil_info.get("description"),
            "soil_description_ar": soil_info.get("description_ar", soil_info.get("description")),
            "soil_characteristics": soil_info.get("characteristics", []),
            "soil_characteristics_ar": soil_info.get("characteristics_ar", []),
            "season": season,
            "temperature": temp,
            "current_month": current_month,
            "goal": goal,
            "locale": getattr(self.valves, 'locale', 'tun_ar'),
            "recommended_plants": results,
            "weather_source": "cached" if weather.get("from_cache") else "live",
        }