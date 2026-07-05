"""
title: Tunisian Devoirs
author: Badreddine
description: Recherche de devoirs, séries, cours et sujets Bac sur les sites tunisiens (devoirat.net, devoir.tn, tunisiecollege.net, reviserbac.tn)
requirements: requests, beautifulsoup4
version: 1.0.0
"""

import base64
import gzip
import json
import os
import re
from typing import Optional, List, Dict
from pydantic import BaseModel, Field
import requests
from bs4 import BeautifulSoup


# ── Inlined site maps (from site_maps.py) ────────────────────────────
# OpenWebUI loads each tool as a standalone single file from the
# database, so we cannot load site_maps.py or maps/*.json from disk
# in production. The map data is embedded as gzip-compressed base64
# constants and decompressed at first access.

_DEVOIRPLUS_SUPABASE_URL = "https://bfioijvbyiowrrkbtvcs.supabase.co"
_DEVOIRPLUS_ANON_KEY = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImJmaW9panZieWlvd3Jya2J0dmNzIiwicm9sZSI6ImFub24iLCJpYXQiOjE3Nzg4MzA0NjUsImV4cCI6MjA5NDQwNjQ2NX0.JRTisG_0CvjPZn_TP40pKmu8xt2mevTYwPFBTbbBfN4"
)

_SITE_MAPS_B64 = {
    "tunitests": (
        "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"
        "XLwW37Wv/g/aQ4NfTS4BAA=="
    ),
    "bacweb": (
        "H4sIAAAAAAAC/81VS27CMBTcc4rIayo5lG9vUKldtTuEkHEfYBTi1HZQEeIAPQrn4GKNA0mGqmbbrDLz"
        "5iUzz0nsQyeK2J6EsewpmhakoD3e67NujR8B9wDHgHmD4wngMeAR4CHgAWDwjcE3Bt8YfGPw5eDL"
        "wZeDLwdfDr4cfDn4cvDl4Mtr33gymQAeAx4BHgIeAO6zAs48Z5akUzr17+Fw0bcFZK/Crc+nrXDq"
        "Mydb3eq72JtUlEqyEX1l55NRW0qdSJom8k3nb6lTvVX0sCLrDSrVefWd5Dr1T66qia++kHOmeU5W"
        "mmXauKqifOU5XWpzDebHOF7GyBebYhIco5igoUVBZGq+E0le5ruo3UqDVZhea+VKdBtikRAShyRB"
        "kiFR7Ipn5fVYjbne23KWUNS6oQ1p7c4Fg3qtDRkVfiGhsDdNbUi9VtZpZfwPo4Opb5rakHppRCqF"
        "Cv9odUMb0gojFuFP4qK2Ime6Su4taqW3Y/9Siba6uNzbwpqeNmSm34dTKDj9fYr9U/r6tPvQcu72"
        "GcFxtxAyvDHnG3LsZgWkNkatwm+s0hvjzvEHunMH5LUJAAA="
    ),
    "devoirplus": (
        "H4sIAAAAAAAC/81YzY7TMBC+9yminLMSTbLJlhtwQByQkLZwQQh53YFaSuwlThGrVR+AN9k+R14MB7rF"
        "STaO/wK9VMkk9Xzz981M7hdBEG4Y3pVAax4+D+6FQIiS5qGE060QvEX1tjmUqCbfdsClJ+3/u/dC"
        "gtmO1kK4jGTpHaCqffWjJBTi+FmcX4ifq1CSfzpd749X+8ezwtfAa8KobxBJCyLVBfFue8dbX1y8"
        "2pKSwH/xyEKCFMbnHDK1t/AYmNQMTNR/sMyGsjgZAf33zZBD1QNpASprQeXTytxjcdlqykySZdk8"
        "VPrJgv99Nr9EslJ1/mBGBaCKf75Bo0gzM1cOsyZtH1xqRHO2ZB6NsKRd4QHdWMW6Nf2iKKBEdGMe"
        "DK95fcJzjQlQDDyoAW/pLKRnBugN/cKqY0l1kZj7RqVHVbsKTemkpsiBA6YKfNW2qwBR2hw6RHT9"
        "Yd21QMnFsYNye62WJieSyQEHUSkbRLo0bDlVxCahnMO095R8h4qTujlom6PEsTKxCKNbGPdN7Er9"
        "2gWvKkQlxtS86NctybGCfR10Q5Ui3TaoT7r9wlGqX+mop4DEy24zWpyYe/TJtcImbMbeHM7xDiyh"
        "nl1zR8haLSH3GOaNcy4f97qn6tp+zIMfUGGCwXWi0PDz73HKvQFqsZRNb/Aw7ecjw4B9ol/ldo0s"
        "708Gfvd8rb3szEcEo5M8JW9/N8SoQLuqOaBads05DNxK1/nqSipzLOyZa/qNNNd38xQx28y0v+wk"
        "JqntlFORt88rqj46CETzU1AKMwuBJZWtoSoJRYUnQjflisURSVgA54xK37ZH6WMqS//gmGVoU58u"
        "t8fglhSsNj95OX3yDeK+ECee/JHN0iXVPll58HY8TMbF/hfLokyObRkAAA=="
    ),
}

_SITE_MAPS_CACHE: Dict[str, dict] = {}


def load_site_map(site: str) -> dict:
    """Load a site map from inlined compressed data.

    Returns {} if the site is unknown or decompression fails.
    """
    if site in _SITE_MAPS_CACHE:
        return _SITE_MAPS_CACHE[site]
    b64 = _SITE_MAPS_B64.get(site)
    if not b64:
        return {}
    try:
        raw = gzip.decompress(base64.b64decode(b64))
        data = json.loads(raw)
    except Exception:
        data = {}
    _SITE_MAPS_CACHE[site] = data
    return data


# ── Level normalisation ─────────────────────────────────────────────
LEVEL_MAP = {
    # français → clé normalisée
    # ── Groupes (fan-out vers plusieurs sous-niveaux) ──
    "primaire": "primaire",
    "preparatoire": "primaire",
    "التحضيري": "primaire",
    "ابتدائي": "primaire",
    "base": "base",  # groupe collège (7ème-9ème) — terme tunisien
    "collège": "base",
    "college": "base",
    "secondaire": "secondaire",  # groupe lycée (1ère-4ème + Bac)
    "lycée": "secondaire",
    "lycee": "secondaire",
    # ── Primaire — années explicites (1-6) ──
    "1ère année primaire": "1ere-annee-primaire",
    "1ere année primaire": "1ere-annee-primaire",
    "1ère année ابتدائي": "1ere-annee-primaire",
    "السنة الأولى ابتدائي": "1ere-annee-primaire",
    "2ème année primaire": "2eme-annee-primaire",
    "2eme année primaire": "2eme-annee-primaire",
    "السنة الثانية ابتدائي": "2eme-annee-primaire",
    "3ème année primaire": "3eme-annee-primaire",
    "3eme année primaire": "3eme-annee-primaire",
    "السنة الثالثة ابتدائي": "3eme-annee-primaire",
    "4ème année primaire": "4eme-annee-primaire",
    "4eme année primaire": "4eme-annee-primaire",
    "السنة الرابعة ابتدائي": "4eme-annee-primaire",
    "5ème année primaire": "5eme-annee-primaire",
    "5eme année primaire": "5eme-annee-primaire",
    "السنة الخامسة ابتدائي": "5eme-annee-primaire",
    "6ème année primaire": "6eme-annee-primaire",
    "6eme année primaire": "6eme-annee-primaire",
    "السنة السادسة ابتدائي": "6eme-annee-primaire",
    # ── Slug forms (clés canoniques internes LEVEL_TO_DTN_URL_MAP / LEVEL_GROUP_MEMBERS) ──
    # Sans ces entrées directes, _norm_level partial-match retombe sur un groupe (primaire/secondaire)
    # ou sur le mauvais sous-niveau. Important: ajouter Lycée ET Primaire pour que le slug exact
    # gagne contre toute forme plus longue (le trie longest-first favorise sinon le primaire).
    "1ere-annee": "1ere-annee",
    "2eme-annee": "2eme-annee",
    "3eme-annee": "3eme-annee",
    "4eme-annee": "4eme-annee",
    "1ere-annee-primaire": "1ere-annee-primaire",
    "2eme-annee-primaire": "2eme-annee-primaire",
    "3eme-annee-primaire": "3eme-annee-primaire",
    "4eme-annee-primaire": "4eme-annee-primaire",
    "5eme-annee-primaire": "5eme-annee-primaire",
    "6eme-annee-primaire": "6eme-annee-primaire",
    # ── Lycée — sous-niveaux ──
    "1ère année": "1ere-annee",
    "1ère année secondaire": "1ere-annee",
    "1ere année": "1ere-annee",
    "1ere année secondaire": "1ere-annee",
    "1ere annee": "1ere-annee",
    "1ère": "1ere-annee",
    "1ere": "1ere-annee",
    "السنة الأولى": "1ere-annee",
    "2ème année": "2eme-annee",
    "2ème année secondaire": "2eme-annee",
    "2eme année": "2eme-annee",
    "2eme annee": "2eme-annee",
    "2ème": "2eme-annee",
    "2eme": "2eme-annee",
    "السنة الثانية": "2eme-annee",
    "3ème année": "3eme-annee",
    "3ème année secondaire": "3eme-annee",
    "3eme année": "3eme-annee",
    "3eme annee": "3eme-annee",
    "3ème": "3eme-annee",
    "3eme": "3eme-annee",
    "السنة الثالثة": "3eme-annee",
    "4ème année": "4eme-annee",
    "4ème année secondaire": "4eme-annee",
    "4eme année": "4eme-annee",
    "4eme annee": "4eme-annee",
    "4ème": "4eme-annee",
    "4eme": "4eme-annee",
    "السنة الرابعة": "4eme-annee",
    "bac": "bac",
    "بكالوريا": "bac",
    "baccalauréat": "bac",
    "baccalaureat": "bac",
    # ── Collège — sous-niveaux ──
    "7ème": "7eme",
    "7eme": "7eme",
    "السابعة": "7eme",
    "7ème année": "7eme",
    "8ème": "8eme",
    "8eme": "8eme",
    "الثامنة": "8eme",
    "8ème année": "8eme",
    "9ème": "9eme",
    "9eme": "9eme",
    "التاسعة": "9eme",
    "9ème année": "9eme",
}

# Mapping d'un niveau-groupe vers les sous-niveaux concrets.
# Utilisé pour le fan-out quand l'utilisateur passe level=primaire|base|secondaire.
LEVEL_GROUP_MEMBERS = {
    "primaire": [
        "1ere-annee-primaire", "2eme-annee-primaire", "3eme-annee-primaire",
        "4eme-annee-primaire", "5eme-annee-primaire", "6eme-annee-primaire",
    ],
    "base": ["7eme", "8eme", "9eme"],
    "secondaire": ["1ere-annee", "2eme-annee", "3eme-annee", "4eme-annee", "bac"],
}

# `classe` (paramètre API explicite) → niveau concret
# Permet de cibler une année sans passer par level.
CLASSE_TO_LEVEL = {
    "1": "1ere-annee-primaire",
    "2": "2eme-annee-primaire",
    "3": "3eme-annee-primaire",
    "4": "4eme-annee-primaire",
    "5": "5eme-annee-primaire",
    "6": "6eme-annee-primaire",
    "7": "7eme",
    "8": "8eme",
    "9": "9eme",
    "10": "1ere-annee",  # 1ère année secondaire = classe 10 du système
    "11": "2eme-annee",
    "12": "3eme-annee",
    "13": "4eme-annee",
}

LEVEL_TO_DEV_MAP = {
    "1ere-annee": "1ère-année",
    "2eme-annee": "2ème-année",
    "3eme-annee": "3ème-année",
    "4eme-annee": "4ème-année",
    "bac": "4ème-année",
}

LEVEL_TO_DTN_MAP = {
    "primaire": "primaire",
    "1ere-annee-primaire": "1ère année primaire",
    "2eme-annee-primaire": "2ème année primaire",
    "3eme-annee-primaire": "3ème année primaire",
    "4eme-annee-primaire": "4ème année primaire",
    "5eme-annee-primaire": "5ème année primaire",
    "6eme-annee-primaire": "6ème année primaire",
    "1ere-annee": "1ère-année",
    "2eme-annee": "2ème-année",
    "3eme-annee": "3ème-année",
    "4eme-annee": "4ème-année",
    "bac": "bac",
    "7eme": "7ème",
    "8eme": "8ème",
    "9eme": "9ème",
}

LEVEL_TO_DTN_URL_MAP = {
    "1ere-annee": "1-ère-année",
    "2eme-annee": "2-ème-années",
    "3eme-annee": "3-ème-années",
    "4eme-annee": "4-ème-années",
    "7eme": "الســـ7ــنة",
    "8eme": "الســـ8ــنة",
    "9eme": "الســـ9ــنة",
    # Pages année primaire (URL-encoded Arabic: السـ{1-6}ـنة)
    "1ere-annee-primaire": "السـ1ـنة",
    "2eme-annee-primaire": "السـ2ـنة",
    "3eme-annee-primaire": "السـ3ـنة",
    "4eme-annee-primaire": "السـ4ـنة",
    "5eme-annee-primaire": "السـ5ـنة",
    "6eme-annee-primaire": "السـ6ـنة",
}

LEVEL_TO_TC_MAP = {
    "7eme": "7ème",
    "8eme": "8ème",
    "9eme": "9ème",
}

# ── TunisieCollege-specific slugs ────────────────────────────────
TC_SUBJECT_SLUGS = {
    "maths": "maths",
    "physique": "physique",
    "svt": "sciences-svt",
    "informatique": "informatique",
    "technologie": "technologie",
    "histoire-geo": "histoire-geographie",
    "anglais": "anglais",
    "francais": "francais",
    "arabe": "arabe",
    "pensee-islamique": "education-islamique",
}

TC_DEVOIRS_PATH = {
    "maths": "devoirs-math",
    "physique": "devoirs-physique",
    "svt": "devoirs-sciences",
    "informatique": "devoirs-informatique",
    "technologie": "devoirs-technologie",
    "histoire-geo": "devoirs-histoire-geographie",
    "anglais": "devoirs-anglais",
    "francais": "devoirs-francais",
    "arabe": "devoirs-arabe",
    "pensee-islamique": "devoirs-education-islamique",
}

# ── Subject normalisation ──────────────────────────────────────────
SUBJECT_MAP = {
    "maths": "maths",
    "mathématiques": "maths",
    "mathematiques": "maths",
    "رياضيات": "maths",
    "physique": "physique",
    "فيزياء": "physique",
    "svt": "svt",
    "sciences": "svt",
    "sciences de la vie et de la terre": "svt",
    "علوم": "svt",
    "informatique": "informatique",
    "الإعلامية": "informatique",
    "technologie": "technologie",
    "تكنولوجيا": "technologie",
    "histoire": "histoire-geo",
    "géographie": "histoire-geo",
    "geographie": "histoire-geo",
    "histoire-géo": "histoire-geo",
    "histoire-geographie": "histoire-geo",
    "تاريخ جغرافيا": "histoire-geo",
    "anglais": "anglais",
    "english": "anglais",
    "إنجليزية": "anglais",
    "français": "francais",
    "francais": "francais",
    "french": "francais",
    "فرنسية": "francais",
    "economie": "economie-gestion",
    "gestion": "economie-gestion",
    "économie": "economie-gestion",
    "economie-gestion": "economie-gestion",
    "économie-gestion": "economie-gestion",
    "اقتصاد": "economie-gestion",
    "philosophie": "philosophie",
    "فلسفة": "philosophie",
    "pensée islamique": "pensee-islamique",
    "pensee islamique": "pensee-islamique",
    "pensee-islamique": "pensee-islamique",
    "islamique": "pensee-islamique",
    "تربية إسلامية": "pensee-islamique",
    "espagnol": "espagnol",
    "spanish": "espagnol",
    "إسبانية": "espagnol",
    "arabe": "arabe",
    "arabic": "arabe",
    "عربية": "arabe",
    "allemand": "allemand",
    "german": "allemand",
    "ألمانية": "allemand",
    "italien": "italien",
    "italian": "italien",
    "إيطالية": "italien",
}

SUBJECT_TO_DEV_SLUG = {
    "maths": "maths",
    "physique": "physique",
    "svt": "svt",
    "informatique": "informatique",
    "technologie": "technologie",
    "histoire-geo": "histoire-geo",
    "anglais": "anglais",
    "francais": "francais",
    "economie-gestion": "economie-gestion",
    "philosophie": "philosophie",
    "pensee-islamique": "pensee-islamique",
    "espagnol": "espagnol",
    "arabe": "arabe",
    "allemand": "allemand",
    "italien": "italien",
}

RB_SECTION_MAP = {
    "maths": "mathematiques",
    "mathématiques": "mathematiques",
    "mathematiques": "mathematiques",
    "رياضيات": "mathematiques",
    "economie": "economie-gestion",
    "gestion": "economie-gestion",
    "economie-gestion": "economie-gestion",
    "économie": "economie-gestion",
    "économie-gestion": "economie-gestion",
    "اقتصاد": "economie-gestion",
    "informatique": "informatique",
    "الإعلامية": "informatique",
    "technique": "technique",
    "sti": "technique",
    "sciences": "sciences-experimentales",
    "sciences exp": "sciences-experimentales",
    "sciences expérimentales": "sciences-experimentales",
    "sciences-experimentales": "sciences-experimentales",
    "علوم تجريبية": "sciences-experimentales",
    "lettres": "lettre",
    "lettre": "lettre",
    "lettres": "lettre",
    "آداب": "lettre",
    "sport": "sport",
    "رياضة": "sport",
}

# ── Sites metadata ─────────────────────────────────────────────────
SITES = {
    "devoirat": {
        "name": "Devoirat",
        "base_url": "https://www.devoirat.net",
        "search_url": "https://www.devoirat.net/rechercher/?q={keyword}",
    },
    "devoir_tn": {
        "name": "Devoir.tn",
        "base_url": "https://www.devoir.tn",
        "search_url": "https://www.devoir.tn/search/?q={keyword}",
    },
    "tunisiecollege": {
        "name": "TunisieCollege",
        "base_url": "https://www.tunisiecollege.net",
        "search_url": "https://www.tunisiecollege.net/rechercher-sur-le-site/?q={keyword}",
    },
    "reviserbac": {
        "name": "ReviserBac",
        "base_url": "https://www.reviserbac.tn",
    },
}


# ── Site capabilities ──────────────────────────────────────────────
# Déclare la disponibilité effective de chaque site par dimension.
# Les tests fonctionnels s'appuient sur cette table pour ne tester que
# ce qui est réellement offert par chaque plateforme.
SITE_CAPABILITIES = {
    "devoirat": {
        "levels": ["1ere-annee", "2eme-annee", "3eme-annee", "4eme-annee", "bac"],
        "subjects": [
            "maths", "physique", "svt", "informatique", "technologie",
            "histoire-geo", "anglais", "francais", "economie-gestion",
            "philosophie", "pensee-islamique", "espagnol", "arabe",
            "allemand", "italien",
        ],
        "doc_types": ["devoir", "série", "cours"],
        "sections": ["sciences", "maths", "technique", "informatique", "lettres", "economie-gestion"],
        "trimesters": ["1er", "2ème", "3ème"],
        "years": [],  # pas de filtre par année
        "notes": "Secondaire uniquement (1ère-4ème + Bac). Pas de primaire/college.",
    },
    "devoir_tn": {
        "levels": ["primaire", "7eme", "8eme", "9eme",
                   "1ere-annee", "2eme-annee", "3eme-annee", "4eme-annee", "bac"],
        "subjects": [
            "maths", "physique", "svt", "informatique", "technologie",
            "histoire-geo", "anglais", "francais", "arabe",
            "economie-gestion", "philosophie", "pensee-islamique",
        ],
        "doc_types": ["devoir", "série", "cours", "bac"],
        "sections": ["sciences", "maths", "technique", "informatique", "lettres", "economie-gestion"],
        "trimesters": ["1er", "2ème", "3ème"],
        "years": [],
        "notes": "Tous niveaux (primaire→supérieur). Bilingue AR/FR.",
    },
    "tunisiecollege": {
        "levels": ["7eme", "8eme", "9eme"],
        "subjects": [
            "informatique", "svt", "maths", "technologie", "physique",
            "francais", "anglais", "arabe", "histoire-geo",
        ],
        "doc_types": ["devoir", "série", "cours"],
        "sections": [],  # college — pas de sections
        "trimesters": ["1er", "2ème", "3ème"],
        "years": [],
        "notes": "College uniquement (7ème-9ème). Pas de secondaire.",
    },
    "reviserbac": {
        "levels": ["bac"],
        "subjects": [
            "anglais", "arabe", "economie-gestion", "gestion",
            "histoire-geo", "informatique", "maths", "philosophie",
            "physique", "svt", "francais",
        ],
        "doc_types": ["bac"],
        "sections": ["mathematiques", "economie-gestion", "informatique",
                     "technique", "sciences-experimentales", "lettre", "sport"],
        "trimesters": [],
        "years": [],  # SPA — seule l'année courante est SSR (non prédictible)
        "notes": "Bac uniquement. SPA Next.js — seule l'année courante est rendue côté serveur sur /sujets (~20 PDFs). Archives historiques (1994-2025) nécessitent JS client-side (inaccessible via requests).",
    },
    "bacweb": {
        "levels": ["bac"],
        "subjects": ["maths", "physique", "svt", "informatique", "histoire-geo",
                     "francais", "arabe", "anglais", "philosophie", "economie-gestion"],
        "doc_types": ["bac"],
        "sections": ["m", "s", "e", "t", "l", "p", "i"],  # codes internes
        "trimesters": [],
        "years": [],
        "notes": "Bac uniquement. API DataTables get_subjects.php.",
    },
    "tunitests": {
        "levels": ["primaire", "7eme", "8eme", "9eme",
                   "1ere-annee", "2eme-annee", "3eme-annee", "4eme-annee", "bac"],
        "subjects": ["maths", "physique", "svt", "informatique", "francais",
                     "arabe", "anglais", "histoire-geo", "technologie"],
        "doc_types": ["devoir", "série", "cours"],
        "sections": [],
        "trimesters": [],
        "years": [],
        "notes": "Tests interactifs + archives PDF. Static navigation map.",
    },
    "devoirplus": {
        "levels": ["7eme", "8eme", "9eme", "1ere-annee", "2eme-annee",
                   "3eme-annee", "bac"],
        "subjects": [
            "physique", "maths", "svt", "francais", "arabe", "anglais",
            "allemand", "histoire-geo", "informatique", "philosophie",
            "technologie", "economie-gestion", "pensee-islamique",
        ],
        "doc_types": ["devoir", "série", "bac", "cours"],
        "sections": ["sciences", "maths", "informatique", "lettres", "economie-gestion"],
        "trimesters": ["1er", "2ème", "3ème"],
        "years": [],
        "notes": "Supabase-backed SPA. Public REST API.",
    },
}


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"
        })
        self.site_maps = {
            "tunitests": load_site_map("tunitests"),
            "bacweb": load_site_map("bacweb"),
            "devoirplus": load_site_map("devoirplus"),
        }

    class Valves(BaseModel):
        max_results_per_site: int = Field(default=10, description="Max results per site")
        timeout_seconds: int = Field(default=15, description="Request timeout")
        enabled_sites: List[str] = Field(
            default=["devoirat", "devoir_tn", "tunisiecollege", "reviserbac", "devoirplus", "bacweb", "tunitests"],
            description="Sites to search"
        )

    # ── Helpers ──────────────────────────────────────────────────

    def _norm_level(self, level: str) -> str:
        """Normalise un niveau d'étude vers une clé interne.

        Retourne une clé de LEVEL_MAP (sous-niveau concret) OU un groupe
        (primaire|base|secondaire) si l'utilisateur a fourni un nom de groupe.
        Pour résoudre un groupe en sous-niveaux concrets, utiliser
        `_resolve_levels(level, classe)`.
        """
        if not level:
            return ""
        key = level.strip().lower()
        # Try direct match
        if key in LEVEL_MAP:
            return LEVEL_MAP[key]
        # Try partial match — sorted longest-first to prefer precise matches
        # ("1ère année secondaire" before "secondaire")
        for k in sorted(LEVEL_MAP.keys(), key=len, reverse=True):
            if k in key or key in k:
                return LEVEL_MAP[k]
        return level

    def _resolve_levels(self, level: str = "", classe: str = "") -> List[str]:
        """Résout (level, classe) → liste de sous-niveaux concrets.

        - classe="9" + level="base"            → ["9eme"]                (précis)
        - classe="9"                           → ["9eme"]                (sans level)
        - classe="9eme"                        → ["9eme"]                (slug direct)
        - classe="6eme-annee-primaire"         → ["6eme-annee-primaire"] (slug primaire)
        - classe="base"                        → ["7eme","8eme","9eme"]  (slug groupe → fan-out)
        - level="base"                         → ["7eme","8eme","9eme"]  (fan-out)
        - level="primaire"                     → 6 années primaire
        - level="secondaire"                   → 1ère→Bac
        - level="9eme"                         → ["9eme"]                (sous-niveau direct)
        - ""                                   → []                      (aucun filtre)
        """
        # classe seule → niveau concret (3 formes acceptées)
        if classe:
            ck = str(classe).strip()
            # 1. Numérique ("1".."13") via CLASSE_TO_LEVEL
            if ck in CLASSE_TO_LEVEL:
                return [CLASSE_TO_LEVEL[ck]]
            # 2. Slug concret (membre d'un groupe, ex. "9eme", "6eme-annee-primaire", "1ere-annee")
            _concrete_slugs = {m for members in LEVEL_GROUP_MEMBERS.values() for m in members}
            if ck in _concrete_slugs:
                return [ck]
            # 3. Slug de groupe (ex. "primaire", "base", "secondaire") → fan-out
            if ck in LEVEL_GROUP_MEMBERS:
                return list(LEVEL_GROUP_MEMBERS[ck])

        # level (ou classe invalide ignorée)
        norm = self._norm_level(level) if level else ""
        if not norm:
            return []

        # Groupe → fan-out
        if norm in LEVEL_GROUP_MEMBERS:
            return list(LEVEL_GROUP_MEMBERS[norm])

        # Sous-niveau concret
        return [norm]

    def _site_supports_level(self, site_key: str, norm_level: str) -> bool:
        """Vérifie si un site supporte un niveau (ou un groupe) donné.

        Si SITE_CAPABILITIES[site]["levels"] contient une clé de groupe
        (primaire|base|secondaire), tous les sous-niveaux du groupe sont
        implicitement supportés. Niveau vide = wildcard (toujours autorisé).
        """
        if not norm_level:
            return True
        site_levels = SITE_CAPABILITIES.get(site_key, {}).get("levels", [])
        if not site_levels:
            return False
        # Match direct (groupe ou sous-niveau)
        if norm_level in site_levels:
            return True
        # Le site déclare un groupe dont norm_level est sous-niveau
        for grp_key, members in LEVEL_GROUP_MEMBERS.items():
            if grp_key in site_levels and norm_level in members:
                return True
        # norm_level est un groupe dont au moins un membre est sous-niveau supporté par le site
        if norm_level in LEVEL_GROUP_MEMBERS:
            return any(m in site_levels for m in LEVEL_GROUP_MEMBERS[norm_level])
        return False

    def _norm_subject(self, subject: str) -> str:
        """Normalise une matière vers une clé interne."""
        if not subject:
            return ""
        key = subject.strip().lower()
        if key in SUBJECT_MAP:
            return SUBJECT_MAP[key]
        for k, v in SUBJECT_MAP.items():
            if k in key or key in k:
                return v
        return subject

    def _norm_doc_type(self, doc_type: str) -> str:
        """Normalise le type de document."""
        if not doc_type:
            return ""
        t = doc_type.strip().lower()
        mapping = {
            "devoir": "devoir",
            "devoirs": "devoir",
            "ds": "devoir",
            "dc": "devoir",
            "composition": "devoir",
            "série": "série",
            "serie": "série",
            "series": "série",
            "séries": "série",
            "cours": "cours",
            "bac": "bac",
            "baccalauréat": "bac",
            "baccalaureat": "bac",
            "examen": "bac",
            "sujet": "bac",
            "sujets": "bac",
        }
        return mapping.get(t, doc_type)

    def _make_absolute_url(self, url: str, base: str) -> str:
        if not url:
            return ""
        url = url.strip()
        if url.startswith("http://") or url.startswith("https://"):
            return url
        # Use urljoin to correctly resolve "../" segments (Bug A: devoir.tn
        # uses "../../primaire/<file>.html" relative links from year pages).
        from urllib.parse import urljoin
        return urljoin(base.rstrip("/") + "/", url)

    def _extract_download_link(self, document_page_url: str) -> str:
        """Fetch a document detail page and return the direct PDF/DOCX/DOC/ZIP URL.

        Looks for anchors ending with common document extensions, resolves
        relative URLs, and returns the first match. Returns an empty string
        if none is found.
        """
        if not document_page_url:
            return ""
        try:
            resp = self.session.get(
                document_page_url, timeout=self.valves.timeout_seconds
            )
            resp.raise_for_status()
        except requests.RequestException:
            return ""

        soup = BeautifulSoup(resp.content, "html.parser")

        # Embedded document viewers (iframe/embed/object) often contain the
        # direct file URL in their src/data attribute — notably TuniTests.
        for tag, attr in (("iframe", "src"), ("embed", "src"), ("object", "data")):
            for el in soup.find_all(tag):
                href = str(el.get(attr, "")).strip()
                if href and self._is_pdf_url(href):
                    return self._make_absolute_url(href, document_page_url)

        for ext in (".pdf", ".docx", ".doc", ".zip"):
            for a in soup.select(f"a[href$='{ext}'], a[href*='{ext}']"):
                href = str(a.get("href", "")).strip()
                if href:
                    return self._make_absolute_url(href, document_page_url)
        return ""

    def _filter_by_keyword(self, title: str, keyword: str) -> bool:
        if not keyword:
            return True
        return keyword.lower() in title.lower()

    def _is_pdf_url(self, url: str) -> bool:
        """Return True if *url* points directly to a PDF file.

        Strips query strings, URL-decodes the path, normalises trailing
        slashes, and checks ``.pdf`` extension.
        """
        if not url:
            return False
        from urllib.parse import urlparse, unquote
        parsed = urlparse(url)
        path = unquote(parsed.path)
        return path.rstrip("/").lower().endswith(".pdf")

    def _is_direct_download_url(self, url: str) -> bool:
        """Return True if *url* points to a directly downloadable file.

        Accepts the document formats used across the supported sites
        (PDF, DOCX, DOC, ZIP) plus image formats because TuniTests serves
        documents as page images rather than bundled files.
        """
        if not url:
            return False
        from urllib.parse import urlparse, unquote
        parsed = urlparse(url)
        path = unquote(parsed.path).rstrip("/").lower()
        return path.endswith((".pdf", ".docx", ".doc", ".zip",
                              ".jpg", ".jpeg", ".png", ".gif"))

    def _scrape_jimdo_search_pdfs(self, search_url: str, site_name: str,
                                   keyword: str, errors: list) -> tuple:
        """Scrape une page de recherche Jimdo et ne retourne que les PDFs directs.

        Parcourt les blocs ``.j-downloadDocument`` et les ancres ``.pdf``
        directs sur la page, applique ``_is_pdf_url`` et ``_filter_by_keyword``.
        Retourne ``(results, errors)``.
        """
        results = []
        try:
            resp = self.session.get(search_url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
        except requests.RequestException as e:
            errors.append({"site": site_name, "error": f"Erreur HTTP {search_url}: {e}"})
            return results, errors

        try:
            soup = BeautifulSoup(resp.content, "html.parser")
            seen = set()

            for dl in soup.select(".j-downloadDocument"):
                try:
                    title_el = dl.select_one(".cc-m-download-title")
                    desc_el = dl.select_one(".cc-m-download-description")
                    link_el = dl.select_one(".cc-m-download-link")
                    title = title_el.get_text(strip=True) if title_el else ""
                    desc = desc_el.get_text(strip=True) if desc_el else ""
                    if not title:
                        title = desc

                    link = ""
                    if link_el:
                        link = str(link_el.get("href", ""))
                    if not link:
                        for a2 in dl.select("a[href]"):
                            href2 = str(a2.get("href", ""))
                            if self._is_pdf_url(href2) or ".pdf" in href2.lower():
                                link = href2
                                break
                    if not link:
                        continue

                    link = self._make_absolute_url(link, search_url)
                    if not self._is_pdf_url(link):
                        continue
                    if link in seen:
                        continue
                    seen.add(link)

                    full_title = title or desc or "Document PDF"
                    if self._filter_by_keyword(full_title, keyword):
                        results.append({
                            "site": site_name,
                            "title": full_title,
                            "level": "-", "subject": "-",
                            "type": "PDF", "trimester": "-",
                            "year": "-", "url": link,
                        })
                except Exception:
                    continue

            # Fallback: ancres PDF directes
            if len(results) < self.valves.max_results_per_site:
                for a in soup.select("a[href]"):
                    try:
                        href = str(a.get("href", ""))
                        if not href:
                            continue
                        full = self._make_absolute_url(href, search_url)
                        if not self._is_pdf_url(full):
                            continue
                        if full in seen:
                            continue
                        seen.add(full)
                        title = a.get_text(strip=True) or "Document PDF"
                        if self._filter_by_keyword(title, keyword):
                            results.append({
                                "site": site_name,
                                "title": title,
                                "level": "-", "subject": "-",
                                "type": "PDF", "trimester": "-",
                                "year": "-", "url": full,
                            })
                    except Exception:
                        continue
        except Exception as e:
            errors.append({"site": site_name, "error": f"Erreur parsing {search_url}: {e}"})

        return results[:self.valves.max_results_per_site], errors

    def _build_markdown_table(self, results: List[Dict]) -> str:
        if not results:
            return "Aucun devoir trouvé pour les critères spécifiés."

        header = "| Site | Titre | Niveau | Matière | Type | Trimestre | Année | Lien |\n"
        separator = "|------|-------|--------|---------|------|-----------|-------|------|\n"
        rows = []

        for item in results:
            site = item.get("site", "")
            title = item.get("title", "")[:60]
            level = item.get("level", "-")
            subject = item.get("subject", "-")
            doc_type = item.get("type", "-")
            trimester = item.get("trimester", "-")
            year = item.get("year", "-")
            url = item.get("url", "")
            link = f"[Voir]({url})"

            rows.append(f"| {site} | {title} | {level} | {subject} | {doc_type} | {trimester} | {year} | {link} |")

        return header + separator + "\n".join(rows)

    # ── Devoirat.net (Jimdo CMS) ────────────────────────────────

    def _search_devoirat(self, level: str = "", subject: str = "",
                         doc_type: str = "", trimester: str = "",
                         keyword: str = "") -> tuple:
        """Recherche des PDFs sur devoirat.net en construisant directement
        les URLs des pages trimestre (Jimdo CMS, secondaire uniquement).

        Les PDFs sont sur des sous-pages trimestre de la forme::

          /{subject}/devoirs-{subject}/{level_slug}-{tri_slug}-contrôle-{n}/

        On n'utilise plus les pages listing (sans PDF directs).
        """
        results = []
        errors = []

        norm_level = self._norm_level(level) if level else ""

        # Bug 1+3 fix: devoirat.net est secondaire uniquement.
        if norm_level and not self._site_supports_level("devoirat", norm_level):
            return results, errors
        norm_subject = self._norm_subject(subject) if subject else ""
        dev_subject = SUBJECT_TO_DEV_SLUG.get(norm_subject, "") if norm_subject else ""
        dev_level = LEVEL_TO_DEV_MAP.get(norm_level, "") if norm_level else ""

        # Si on n'a ni niveau ni matière, on tombe sur la recherche par mot-clé
        if not dev_subject or not dev_level:
            if keyword:
                # Essayer la page de recherche et ne garder que les PDFs directs
                search_url = f"{SITES['devoirat']['base_url']}/rechercher/?q={keyword}"
                return self._scrape_jimdo_search_pdfs(
                    search_url, "Devoirat", keyword, errors
                )
            return results, errors

        base = SITES["devoirat"]["base_url"]
        tri_map = {"1er": "1er-trimestre", "2ème": "2ème-trimestre", "3ème": "3ème-trimestre"}
        tri_slugs = list(tri_map.values())  # ["1er-trimestre", "2ème-trimestre", "3ème-trimestre"]
        ctrl_slugs = ["contrôle-1", "contrôle-2"]

        # Construire les URLs de pages trimestre
        urls_to_try = []
        for tri in tri_slugs:
            for ctrl in ctrl_slugs:
                urls_to_try.append(
                    f"{base}/{dev_subject}/devoirs-{dev_subject}/{dev_level}-{tri}-{ctrl}/"
                )

        # Filtrer par trimestre si spécifié
        if trimester:
            tri_filter = tri_map.get(trimester.strip(), "")
            if tri_filter:
                urls_to_try = [u for u in urls_to_try if tri_filter in u]

        remaining = self.valves.max_results_per_site
        fetched = set()

        for url in urls_to_try:
            if remaining <= 0:
                break
            if url in fetched:
                continue
            fetched.add(url)

            try:
                resp = self.session.get(url, timeout=self.valves.timeout_seconds)
                if resp.status_code >= 400:
                    continue  # 404 silencieux — la combinaison n'existe pas
                resp.raise_for_status()
            except requests.RequestException:
                continue  # 404/timout — passer à la combinaison suivante

            try:
                soup = BeautifulSoup(resp.content, "html.parser")

                # Extraire le trimestre depuis l'URL pour l'étiqueter dans les résultats
                url_tri = "-"
                for tri_key, tri_val in tri_map.items():
                    if tri_val in url:
                        url_tri = tri_key
                        break

                for dl in soup.select(".j-downloadDocument"):
                    if remaining <= 0:
                        break
                    try:
                        title_el = dl.select_one(".cc-m-download-title")
                        desc_el = dl.select_one(".cc-m-download-description")
                        link_el = dl.select_one(".cc-m-download-link")

                        title = title_el.get_text(strip=True) if title_el else ""
                        desc = desc_el.get_text(strip=True) if desc_el else ""
                        if not title:
                            title = desc

                        link = ""
                        if link_el:
                            link = str(link_el.get("href", ""))
                        if not link:
                            for a2 in dl.select("a[href]"):
                                href2 = str(a2.get("href", ""))
                                if self._is_pdf_url(href2):
                                    link = href2
                                    break
                        if not link:
                            continue

                        link = self._make_absolute_url(link, base)
                        if not self._is_pdf_url(link):
                            continue
                        if link in fetched:
                            continue
                        fetched.add(link)

                        full_title = title or desc or "Document PDF"
                        if self._filter_by_keyword(full_title, keyword):
                            results.append({
                                "site": "Devoirat",
                                "title": full_title,
                                "level": norm_level if norm_level else "-",
                                "subject": norm_subject or "-",
                                "type": self._norm_doc_type(doc_type) if doc_type else "Devoir",
                                "trimester": url_tri,
                                "year": "-",
                                "url": link,
                            })
                            remaining -= 1
                    except Exception:
                        continue
            except Exception as e:
                errors.append({"site": "Devoirat", "error": f"Erreur parsing {url}: {e}"})

        return results, errors

    # ── Devoir.tn (Custom PHP, bilingual) ────────────────────────

    # Selectors that match real devoir navigation items (NOT sidebar/ads).
    # Devoir.tn uses Jimdo-style zippy containers on year pages:
    #   div.zippy-container > a.zippy (header) > div.zippy-overflow > div.zippy-content > a.list-group-item
    # Sub-pages (.html inside /primaire|base|secondaire/<année>/<matière>/)
    # then list actual document links inside .file-box / .doc-item / similar.
    _DTN_SUBPAGE_LINK_SEL = (
        "div.zippy-container a.list-group-item[href]"
    )
    _DTN_SUBPAGE_LINK_TITLE_SEL = (
        "div.zippy-container a.zippy h3"
    )
    # On a sub-page: real document links live inside div.file-box / .doc-item /
    # .preview / .item, NOT in sidebar .uk-card / .uk-alert / aside.
    _DTN_DOC_CANDIDATE_SEL = (
        "div.file-box, div.doc-item, div.files-item, "
        "div.preview, div.card, article"
    )
    # Hostnames we consider sidebar noise (must never appear as a result url).
    _DTN_SIDEBAR_HOST_PATTERNS = (
        "tadris.tn",
        "facebook.com",
        "twitter.com",
        "instagram.com",
        "youtube.com",
    )
    # Path patterns we consider sidebar / commercial (boutique) noise.
    _DTN_SIDEBAR_PATH_PATTERNS = (
        "/boutique/",
        "/annuaire/",
        "/filtre/",
    )

    def _is_sidebar_noise(self, url: str) -> bool:
        """True si l'URL pointe vers du bruit (sidebar pub, boutique, RS).

        Utilisé par les deux chemins de _search_devoir_tn (2-level crawl ET
        broad-selector fallback) — sans ce filtre, les pages lycée/collège
        (sans div.zippy-container) font remonter les widgets sidebar.
        """
        if not url:
            return False
        u = url.lower()
        if any(h in u for h in self._DTN_SIDEBAR_HOST_PATTERNS):
            return True
        if any(p in u for p in self._DTN_SIDEBAR_PATH_PATTERNS):
            return True
        return False

    def _extract_devoir_tn_subpages(self, soup: BeautifulSoup) -> List[Dict]:
        """Extrait les sous-pages de navigation d'une year page devoir.tn.

        Structure réelle (Bug A fix) :
          div.zippy-container > div.zippy-overflow > div.zippy-content >
            a.list-group-item[href="../../primaire/الس-N-نة/<matière>/<type>.html"]

        Filtre explicitement :
          - hosts sidebar (tadris.tn, facebook, etc.)
          - paths commerciaux (/boutique/, /annuaire/)
          - liens sans href ou href="#"
          - liens hors domaine devoir.tn

        Returns: [{"title": str, "url": str}, ...]
        """
        out: List[Dict] = []
        base = SITES["devoir_tn"]["base_url"]

        # Build zippy-title lookup: h3 inside a.zippy → title for its children
        zippy_titles: Dict[str, str] = {}
        for container in soup.select("div.zippy-container"):
            h3 = container.select_one("a.zippy h3")
            if h3:
                # Key by absolute position of the container (via its parent or index)
                zippy_titles[str(id(container))] = h3.get_text(strip=True)

        for container in soup.select("div.zippy-container"):
            category = zippy_titles.get(str(id(container)), "")
            for a in container.select("a.list-group-item[href]"):
                href = str(a.get("href", "")).strip()
                if not href or href.startswith("#") or href.startswith("javascript:"):
                    continue
                full_url = self._make_absolute_url(href, base)
                # Filter sidebar noise
                if any(h in full_url.lower() for h in self._DTN_SIDEBAR_HOST_PATTERNS):
                    continue
                if any(p in full_url.lower() for p in self._DTN_SIDEBAR_PATH_PATTERNS):
                    continue
                # Must be on devoir.tn (relative URLs from list-group-item always are)
                if "devoir.tn" not in full_url:
                    continue
                # Title: prefer link text (e.g. "Devoirs ( Production écrite )"),
                # fallback to category from parent zippy h3
                link_text = a.get_text(" ", strip=True)
                title = link_text or category or "Sous-page"
                # Strip "( ... )" parenthetical noise
                title = title.replace("(", " ").replace(")", " ").strip()
                title = " ".join(title.split())  # collapse whitespace
                if not title or title.lower() == "sans titre":
                    title = category or "Sous-page"
                out.append({"title": title, "url": full_url})

        # Deduplicate by URL while preserving order
        seen = set()
        deduped = []
        for sp in out:
            if sp["url"] in seen:
                continue
            seen.add(sp["url"])
            deduped.append(sp)
        return deduped

    def _extract_devoir_tn_documents(self, soup: BeautifulSoup) -> List[Dict]:
        """Extrait les liens de documents réels d'une sub-page devoir.tn.

        Sur une sub-page, les vrais liens PDF/doc sont dans .file-box, .doc-item,
        .files-item, .preview, .card, article. On filtre sidebar noise.
        """
        out: List[Dict] = []
        base = SITES["devoir_tn"]["base_url"]

        for item in soup.select(self._DTN_DOC_CANDIDATE_SEL):
            # Find first real link inside the card
            anchor = item.select_one("a[href]")
            if not anchor:
                continue
            href = str(anchor.get("href", "")).strip()
            if not href or href.startswith("#") or href.startswith("javascript:"):
                continue
            full_url = self._make_absolute_url(href, base)
            if any(h in full_url.lower() for h in self._DTN_SIDEBAR_HOST_PATTERNS):
                continue
            if any(p in full_url.lower() for p in self._DTN_SIDEBAR_PATH_PATTERNS):
                continue
            if "devoir.tn" not in full_url:
                continue
            # Skip if it's a navigation link to another sub-page (Bug A: avoid
            # recursing infinitely on a year page mistakenly classified as sub)
            if full_url.rstrip("/").endswith(
                ("/Cours.html", "/Devoirs.html", "/تقييمات.html",
                 "/تمارين.html", "/دروس.html", "/Résumés.html")
            ):
                continue
            title = item.get_text(" ", strip=True) or anchor.get_text(strip=True) or "Document"
            title = " ".join(title.split())[:120]
            if not title or title.lower() == "sans titre":
                title = anchor.get_text(strip=True) or "Document"
            out.append({"title": title, "url": full_url})

        # Deduplicate by URL
        seen = set()
        deduped = []
        for d in out:
            if d["url"] in seen:
                continue
            seen.add(d["url"])
            deduped.append(d)
        return deduped

    def _search_devoir_tn(self, level: str = "", subject: str = "",
                          doc_type: str = "", section: str = "",
                          keyword: str = "") -> tuple:
        results = []
        errors = []

        norm_level = self._norm_level(level) if level else ""
        norm_subject = self._norm_subject(subject) if subject else ""

        # ── Résoudre la liste d'URLs à scraper ──
        # Groupes (primaire|base|secondaire) → fan-out vers sous-niveaux
        # Sous-niveau direct → 1 URL
        # Sinon (level vide) → [] : on tombe sur la recherche par mot-clé
        urls_to_try: List[str] = []

        if norm_level in LEVEL_GROUP_MEMBERS:
            # Fan-out: scrape chaque sous-niveau du groupe
            for sub_lv in LEVEL_GROUP_MEMBERS[norm_level]:
                url = self._build_devoir_tn_url(sub_lv)
                if url:
                    urls_to_try.append(url)
        elif norm_level:
            url = self._build_devoir_tn_url(norm_level)
            if url:
                urls_to_try.append(url)

        if not urls_to_try and keyword:
            urls_to_try.append(
                f"{SITES['devoir_tn']['base_url']}/search/?q={keyword}"
            )

        if not urls_to_try:
            return results, errors

        fetched = set()
        for url in urls_to_try:
            if url in fetched:
                continue
            fetched.add(url)
            try:
                resp = self.session.get(url, timeout=self.valves.timeout_seconds)
                resp.raise_for_status()
            except requests.RequestException as e:
                errors.append({"site": "Devoir.tn", "error": f"Erreur HTTP sur {url}: {e}"})
                continue

            try:
                soup = BeautifulSoup(resp.content, "html.parser")
                seen = set()

                # ── 2-level crawl ──
                # Year pages list subject sub-pages inside zippy containers.
                # Real PDFs live on those sub-pages. We only keep direct PDF
                # links (verified via _is_pdf_url). No navigation fallback.
                if soup.select("div.zippy-container"):
                    sub_pages = self._extract_devoir_tn_subpages(soup)
                    max_sub = max(1, self.valves.max_results_per_site * 2)
                    for sp in sub_pages[:max_sub]:
                        if sp["url"] in fetched:
                            continue
                        fetched.add(sp["url"])
                        try:
                            sub_resp = self.session.get(
                                sp["url"], timeout=self.valves.timeout_seconds
                            )
                            sub_resp.raise_for_status()
                        except requests.RequestException as e:
                            errors.append({
                                "site": "Devoir.tn",
                                "error": f"Erreur HTTP sur {sp['url']}: {e}",
                            })
                            continue
                        try:
                            sub_soup = BeautifulSoup(sub_resp.content, "html.parser")
                            # Parcourt toutes les ancres de la sous-page et ne
                            # garde que les liens directs vers des PDF.
                            sub_pdf_count = 0
                            for sub_a in sub_soup.select("a[href]"):
                                sub_href = str(sub_a.get("href", "")).strip()
                                if not sub_href or sub_href.startswith("#"):
                                    continue
                                sub_full = self._make_absolute_url(
                                    sub_href, sp["url"]
                                )
                                if not self._is_pdf_url(sub_full):
                                    continue
                                if sub_full in seen:
                                    continue
                                seen.add(sub_full)
                                if self._is_sidebar_noise(sub_full):
                                    continue
                                sub_pdf_count += 1
                                sub_title = sub_a.get_text(" ", strip=True) or "Document PDF"
                                if not self._filter_by_keyword(sub_title, keyword):
                                    continue
                                results.append({
                                    "site": "Devoir.tn",
                                    "title": sub_title[:80],
                                    "level": (
                                        LEVEL_TO_DTN_MAP.get(norm_level, level)
                                        if level else "-"
                                    ),
                                    "subject": self._guess_subject(sub_title, norm_subject),
                                    "type": (
                                        self._norm_doc_type(doc_type)
                                        if doc_type else "Document"
                                    ),
                                    "trimester": "-",
                                    "year": "-",
                                    "url": sub_full,
                                })
                                if len(results) >= self.valves.max_results_per_site:
                                    break
                            # Skip sub-page if it had zero direct PDF anchors
                            if sub_pdf_count == 0:
                                continue
                        except Exception as e:
                            errors.append({
                                "site": "Devoir.tn",
                                "error": f"Erreur parsing {sp['url']}: {e}",
                            })
                        if len(results) >= self.valves.max_results_per_site:
                            break
                    # REMOVED: Navigation fallback — only PDFs, never nav pages
                else:
                    # Single-level page: only keep direct PDF links.
                    for a in soup.select("a[href]"):
                        href = str(a.get("href", ""))
                        if not href:
                            continue
                        href = self._make_absolute_url(
                            href, SITES["devoir_tn"]["base_url"]
                        )
                        if not self._is_pdf_url(href):
                            continue
                        if href in seen:
                            continue
                        seen.add(href)
                        if self._is_sidebar_noise(href):
                            continue
                        title = a.get_text(strip=True) or "Document PDF"
                        if not self._filter_by_keyword(title, keyword):
                            continue
                        results.append({
                            "site": "Devoir.tn",
                            "title": title[:80],
                            "level": (
                                LEVEL_TO_DTN_MAP.get(norm_level, level)
                                if level else "-"
                            ),
                            "subject": self._guess_subject(title, norm_subject),
                            "type": (
                                self._norm_doc_type(doc_type)
                                if doc_type else "Document"
                            ),
                            "trimester": "-",
                            "year": "-",
                            "url": href,
                        })
                        if len(results) >= self.valves.max_results_per_site:
                            break

            except Exception as e:
                errors.append({"site": "Devoir.tn", "error": str(e)})

        return results[:self.valves.max_results_per_site], errors

    def _guess_subject(self, title: str, fallback: str = "") -> str:
        """Devine la matière depuis le titre (mots-clés bilingues FR/AR).

        Returns ``fallback`` (or "-" if empty) when no keyword matches.
        """
        guessed = fallback or "-"
        if guessed != "-":
            return guessed
        for sbj_key, sbj_variants in [
            ("Maths", ["maths", "رياضيات"]),
            ("Physique", ["physique", "فيزياء"]),
            ("Français", ["français", "francais", "فرنسية"]),
            ("Anglais", ["anglais", "english", "إنجليزية"]),
            ("Arabe", ["arabe", "عربية"]),
            ("SVT", ["svt", "sciences", "علوم"]),
            ("Histoire-Géo", ["histoire", "géographie"]),
            ("Informatique", ["informatique", "الإعلامية"]),
            ("Technologie", ["technologie", "تكنولوجيا"]),
            ("Économie", ["economie", "économie", "gestion"]),
            ("Philosophie", ["philosophie", "فلسفة"]),
            ("Islamique", ["islamique", "pensée"]),
        ]:
            if any(v in title.lower() for v in sbj_variants):
                return sbj_key
        return guessed

    def _build_devoir_tn_url(self, norm_level: str) -> Optional[str]:
        """Construit l'URL devoir.tn pour un sous-niveau normalisé.

        - 7eme/8eme/9eme   → /base/{السـ{N}ـنة}.html
        - 1ere-4eme-annee  → /secondaire/{1-ème-année}.html
        - bac              → /secondaire/4-ème-مواضيع-البكالوريا.html
        - primaire 1-6     → /primaire/{السـ{N}ـنة}.html
        """
        dtn_key = LEVEL_TO_DTN_URL_MAP.get(norm_level, "")
        if not dtn_key:
            return None

        # Primaire (sous-niveaux 1-6)
        if norm_level.endswith("-annee-primaire"):
            return f"{SITES['devoir_tn']['base_url']}/primaire/{dtn_key}.html"

        # Collège (base)
        if norm_level in ("7eme", "8eme", "9eme"):
            return f"{SITES['devoir_tn']['base_url']}/base/{dtn_key}.html"

        # Secondaire (lycée)
        if norm_level == "bac":
            return f"{SITES['devoir_tn']['base_url']}/secondaire/4-ème-مواضيع-البكالوريا.html"
        if norm_level in ("1ere-annee", "2eme-annee", "3eme-annee", "4eme-annee"):
            return f"{SITES['devoir_tn']['base_url']}/secondaire/{dtn_key}.html"

        return None

    # ── TunisieCollege.net (Jimdo CMS — college only) ───────────

    def _search_tunisiecollege(self, level: str = "", subject: str = "",
                               doc_type: str = "", trimester: str = "",
                               keyword: str = "") -> tuple:
        """Recherche des PDFs sur tunisiecollege.net en construisant
        directement les URLs des pages trimestre (Jimdo CMS, college only).

        Les PDFs sont sur des sous-pages trimestre de la forme::

          /{subject_slug}/{devoirs_path}/{level_slug}-{tri_slug}/

        On n'utilise plus les pages listing (sans PDF directs).
        """
        results = []
        errors = []

        norm_level = self._norm_level(level) if level else ""
        norm_subject = self._norm_subject(subject) if subject else ""

        # tunisiecollege is college-only (7eme, 8eme, 9eme)
        if norm_level and norm_level not in ("7eme", "8eme", "9eme", ""):
            return results, errors

        tc_level = LEVEL_TO_TC_MAP.get(norm_level, "") if norm_level else ""
        tc_subject_slug = TC_SUBJECT_SLUGS.get(norm_subject, "") if norm_subject else ""
        tc_devoirs_path = TC_DEVOIRS_PATH.get(norm_subject, "") if norm_subject else ""

        # Si on n'a ni niveau ni matière, essayer la recherche par mot-clé
        if not tc_subject_slug or not tc_devoirs_path or not tc_level:
            if keyword:
                search_url = (
                    f"{SITES['tunisiecollege']['base_url']}/"
                    f"rechercher-sur-le-site/?q={keyword}"
                )
                return self._scrape_jimdo_search_pdfs(
                    search_url, "TunisieCollege", keyword, errors
                )
            return results, errors

        base = SITES["tunisiecollege"]["base_url"]
        tri_map = {"1er": "1er-trimestre", "2ème": "2ème-trimestre", "3ème": "3ème-trimestre"}
        tri_slugs = list(tri_map.values())

        # Construire les URLs de pages trimestre (format: 7ème-année-1er-trimestre/)
        urls_to_try = []
        for tri in tri_slugs:
            urls_to_try.append(
                f"{base}/{tc_subject_slug}/{tc_devoirs_path}/{tc_level}-année-{tri}/"
            )

        # Filtrer par trimestre si spécifié
        if trimester:
            tri_filter = tri_map.get(trimester.strip(), "")
            if tri_filter:
                urls_to_try = [u for u in urls_to_try if tri_filter in u]

        remaining = self.valves.max_results_per_site
        fetched = set()

        for url in urls_to_try:
            if remaining <= 0:
                break
            if url in fetched:
                continue
            fetched.add(url)

            try:
                resp = self.session.get(url, timeout=self.valves.timeout_seconds)
                if resp.status_code >= 400:
                    continue  # 404 silencieux
                resp.raise_for_status()
            except requests.RequestException:
                continue

            try:
                soup = BeautifulSoup(resp.content, "html.parser")

                # Extraire le trimestre depuis l'URL
                url_tri = "-"
                for tri_key, tri_val in tri_map.items():
                    if tri_val in url:
                        url_tri = tri_key
                        break

                for dl in soup.select(".j-downloadDocument"):
                    if remaining <= 0:
                        break
                    try:
                        title_el = dl.select_one(".cc-m-download-title")
                        desc_el = dl.select_one(".cc-m-download-description")
                        link_el = dl.select_one(".cc-m-download-link")

                        title = title_el.get_text(strip=True) if title_el else ""
                        desc = desc_el.get_text(strip=True) if desc_el else ""
                        if not title:
                            title = desc

                        link = ""
                        if link_el:
                            link = str(link_el.get("href", ""))
                        if not link:
                            for a2 in dl.select("a[href]"):
                                href2 = str(a2.get("href", ""))
                                if self._is_pdf_url(href2):
                                    link = href2
                                    break
                        if not link:
                            continue

                        link = self._make_absolute_url(link, base)
                        if not self._is_pdf_url(link):
                            continue
                        if link in fetched:
                            continue
                        fetched.add(link)

                        full_title = title or desc or "Document PDF"
                        if self._filter_by_keyword(full_title, keyword):
                            results.append({
                                "site": "TunisieCollege",
                                "title": full_title,
                                "level": norm_level if norm_level else "-",
                                "subject": norm_subject or "-",
                                "type": self._norm_doc_type(doc_type) if doc_type else "Devoir",
                                "trimester": url_tri,
                                "year": "-",
                                "url": link,
                            })
                            remaining -= 1
                    except Exception:
                        continue
            except Exception as e:
                errors.append({"site": "TunisieCollege", "error": f"Erreur parsing {url}: {e}"})

        return results, errors

    # ── ReviserBac.tn (Bac only, SPA Next.js — PDFs in RSC payload) ──

    # Map canonical subject → reviserbac PDF slug
    RB_PDF_SUBJECT = {
        "anglais": "anglais", "arabe": "arabe", "economie-gestion": "economie",
        "gestion": "gestion", "histoire-geo": "his_geo", "informatique": "info",
        "maths": "math", "philosophie": "philo", "physique": "physique",
        "svt": "svt", "francais": "francais", "informatique-algo": "algorithme",
        "technique": "sti",
    }
    # Map canonical section → reviserbac PDF section slug
    RB_PDF_SECTION = {
        "mathematiques": "mathematiques", "economie-gestion": "economie_gestion",
        "informatique": "informatique", "technique": "technique",
        "sciences-experimentales": "sciences", "lettre": "lettre", "sport": "sport",
    }

    def _search_reviserbac(self, level: str = "", subject: str = "",
                           section: str = "", year: str = "",
                           keyword: str = "") -> tuple:
        results = []
        errors = []

        norm_level = self._norm_level(level) if level else ""
        # Only bac content on reviserbac
        if norm_level and norm_level not in ("bac", "4eme-annee", ""):
            return results, errors

        norm_subject = self._norm_subject(subject) if subject else ""

        # /sujets is the only SSR page with PDFs (current year only).
        # Query params (?annee=) don't change SSR data — filtering is client-side.
        sujets_url = f"{SITES['reviserbac']['base_url']}/sujets"
        try:
            resp = self.session.get(sujets_url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
        except requests.RequestException as e:
            errors.append({"site": "ReviserBac", "error": f"Erreur HTTP sur {sujets_url}: {e}"})
            return results, errors

        try:
            # PDFs are embedded in Next.js RSC payload chunks, not in <table> rows.
            # Pattern: files.reviserbac.tn/archives/bac/{year}/{session}/{section}/{subject}.pdf
            html = resp.text
            pdf_pattern = re.compile(
                r'(?:https?:)?//files\.reviserbac\.tn/archives/bac/'
                r'(\d{4})/([a-z]+)/([a-z_]+)/([a-z_]+)\.pdf',
                re.IGNORECASE,
            )

            seen_urls = set()
            for match in pdf_pattern.finditer(html):
                pdf_year, session, section_slug, subject_slug = match.groups()
                pdf_url = f"https://files.reviserbac.tn/archives/bac/{pdf_year}/{session}/{section_slug}/{subject_slug}.pdf"

                if pdf_url in seen_urls:
                    continue
                seen_urls.add(pdf_url)

                # Filter by year if requested (client-side filter emulation)
                if year and pdf_year != str(year):
                    continue

                # Filter by subject if requested
                if norm_subject:
                    rb_subj = self.RB_PDF_SUBJECT.get(norm_subject, "")
                    if rb_subj and subject_slug.lower() != rb_subj.lower():
                        continue

                # Filter by section if requested
                if section:
                    rb_sec = self.RB_PDF_SECTION.get(section, section)
                    if rb_sec and section_slug.lower() != rb_sec.lower():
                        continue

                # Build a readable title
                title = f"Sujet Bac {pdf_year} — {subject_slug} ({section_slug}, {session})"

                if not self._filter_by_keyword(title, keyword):
                    continue

                results.append({
                    "site": "ReviserBac",
                    "title": title,
                    "level": "Bac",
                    "subject": norm_subject or subject_slug,
                    "type": "Bac",
                    "trimester": session,
                    "year": pdf_year,
                    "url": pdf_url,
                })

                if len(results) >= self.valves.max_results_per_site:
                    break

        except Exception as e:
            errors.append({"site": "ReviserBac", "error": str(e)})

        return results[:self.valves.max_results_per_site], errors

    # ── DevoirPlus (Supabase-backed SPA) ─────────────────────────

    def _search_devoirplus(self, level: str = "", subject: str = "",
                            doc_type: str = "", trimester: str = "",
                            section: str = "", keyword: str = "") -> tuple:
        results = []
        errors = []
        site_map = self.site_maps.get("devoirplus", {})
        docs_map = site_map.get("documents", {})

        norm_level = self._norm_level(level) if level else ""
        norm_subject = self._norm_subject(subject) if subject else ""
        norm_doc_type = self._norm_doc_type(doc_type) if doc_type else ""

        # Build dynamic mappings from the static map so we query the exact API values.
        def _normalize_api_value(value: str) -> str:
            return (
                value.lower()
                .replace("é", "e")
                .replace("è", "e")
                .replace("ê", "e")
                .replace("à", "a")
                .replace("ù", "u")
                .replace("ç", "c")
                .replace(" ", "-")
                .replace("\u00e8", "e")
                .replace("\u00e9", "e")
                .strip("-")
            )

        def _map_level(canonical: str) -> List[str]:
            if not canonical:
                return []
            norm = _normalize_api_value(canonical)
            # Group patterns
            group_patterns = {
                "primaire": ["primaire", "7eme", "8eme", "9eme"],
                "base": ["base", "7eme", "8eme", "9eme"],
                "secondaire": ["2eme", "1ere", "3eme", "bac", "baccalaureat", "terminale", "secondaire"],
                "bac": ["bac", "baccalaureat", "terminale"],
            }
            patterns = group_patterns.get(norm, [norm])
            matches: List[str] = []
            for api_level in docs_map.keys():
                norm_api = _normalize_api_value(api_level)
                if any(p in norm_api for p in patterns):
                    matches.append(api_level)
            return list(dict.fromkeys(matches))

        def _map_subject(canonical: str) -> List[str]:
            if not canonical:
                return []
            # Expand canonical key to known French/Arabic aliases from SUBJECT_MAP
            aliases = {canonical}
            for k, v in SUBJECT_MAP.items():
                if v == canonical:
                    aliases.add(k)
                    aliases.add(_normalize_api_value(k))
            aliases.add(_normalize_api_value(canonical))

            matches: List[str] = []
            for lv_data in docs_map.values():
                for api_subject in lv_data.keys():
                    norm_api = _normalize_api_value(api_subject)
                    if api_subject in aliases or norm_api in aliases:
                        matches.append(api_subject)
                        continue
                    # Fuzzy prefix/suffix match
                    for alias in aliases:
                        if len(alias) >= 4 and (
                            norm_api.startswith(alias)
                            or alias.startswith(norm_api)
                            or alias in norm_api
                            or norm_api in alias
                        ):
                            matches.append(api_subject)
                            break
            return list(dict.fromkeys(matches))

        def _map_doc_type(canonical: str) -> List[str]:
            if not canonical:
                return []
            # API type values observed in the map
            type_map = {
                "devoir": ["ds", "dc", "devoir"],
                "série": ["serie"],
                "serie": ["serie"],
                "cours": ["cours"],
                "bac": ["bac"],
            }
            return type_map.get(canonical, [canonical])

        headers = {
            "apikey": _DEVOIRPLUS_ANON_KEY,
            "Authorization": f"Bearer {_DEVOIRPLUS_ANON_KEY}",
            "accept-profile": "public",
            "Origin": "https://devoirplus.tn",
            "Referer": "https://devoirplus.tn/",
            "Accept": "application/json",
        }

        # Determine which levels to query
        levels_to_try: List[str] = []
        if norm_level:
            levels_to_try = _map_level(norm_level)
        else:
            levels_to_try = list(docs_map.keys())

        # Determine subjects to query
        subjects_to_try: List[str] = []
        if norm_subject:
            subjects_to_try = _map_subject(norm_subject)
        else:
            # Collect all subjects across levels
            seen: set = set()
            for lv_data in docs_map.values():
                for subj in lv_data.keys():
                    if subj not in seen:
                        seen.add(subj)
                        subjects_to_try.append(subj)

        # Determine types to query
        types_to_try: List[str] = []
        if norm_doc_type:
            types_to_try = _map_doc_type(norm_doc_type)
        else:
            types_to_try = ["ds", "dc", "serie", "cours", "bac", "devoir"]

        for lv in levels_to_try:
            for subj in subjects_to_try:
                # Skip subject/level combinations not present in the map to avoid useless API calls
                if subj not in docs_map.get(lv, {}):
                    continue
                available_types = set(docs_map[lv][subj].keys())
                for dtype in types_to_try:
                    if dtype not in available_types:
                        continue
                    filters = [
                        "status=in.(published,approved,available)",
                        f"level=eq.{lv}",
                        f"subject=eq.{subj}",
                        f"type=eq.{dtype}",
                    ]
                    if trimester:
                        filters.append(f"trimester=eq.{trimester.strip()}")
                    if section:
                        filters.append(f"section=eq.{section.strip()}")

                    url = (
                        f"{_DEVOIRPLUS_SUPABASE_URL}/rest/v1/documents"
                        f"?select=id,title,subject,level,type,year,trimester,section,system,pdf_url,corrected_pdf_url,thumbnail_url,status,views,downloads,created_at"
                        f"&{'&'.join(filters)}"
                        f"&order=created_at.desc"
                        f"&limit={self.valves.max_results_per_site}"
                    )
                    try:
                        resp = self.session.get(url, headers=headers, timeout=30)
                        resp.raise_for_status()
                        rows = resp.json() or []
                    except requests.RequestException as e:
                        errors.append({
                            "site": "DevoirPlus",
                            "error": f"Erreur HTTP DevoirPlus {lv}/{subj}/{dtype}: {e}",
                        })
                        continue
                    except Exception as e:
                        errors.append({
                            "site": "DevoirPlus",
                            "error": f"Erreur JSON DevoirPlus {lv}/{subj}/{dtype}: {e}",
                        })
                        continue

                    for row in rows[:self.valves.max_results_per_site]:
                        title = row.get("title") or "Document"
                        if not self._filter_by_keyword(title, keyword):
                            continue
                        pdf_url = row.get("pdf_url") or ""
                        results.append({
                            "site": "DevoirPlus",
                            "title": title[:120],
                            "level": row.get("level", lv),
                            "subject": row.get("subject", subj),
                            "type": row.get("type", dtype),
                            "trimester": row.get("trimester") or "-",
                            "year": row.get("year") or "-",
                            "url": pdf_url,
                            "thumbnail": row.get("thumbnail_url") or "",
                            "corrected_url": row.get("corrected_pdf_url") or "",
                        })
                        if len(results) >= self.valves.max_results_per_site:
                            break
                if len(results) >= self.valves.max_results_per_site:
                    break
            if len(results) >= self.valves.max_results_per_site:
                break

        return results[:self.valves.max_results_per_site], errors

    def _search_bacweb(self, level: str = "", subject: str = "",
                       section: str = "", year: str = "",
                       keyword: str = "") -> tuple:
        results = []
        errors = []
        base = "http://bacweb.tn"

        norm_level = self._norm_level(level) if level else ""
        norm_subject = self._norm_subject(subject) if subject else ""
        norm_section = section.strip().lower() if section else ""

        # BacWeb only contains Baccalauréat content. If the user explicitly
        # asks for a non-Bac level, return empty results immediately.
        if norm_level and norm_level != "bac" and not norm_level.startswith("bac"):
            return results, errors

        # API values accepted by get_subjects.php <select> filters.
        _SECTION_CODE_TO_API = {
            "m": "math",
            "s": "sciences_ex",
            "e": "economie_gestion",
            "t": "technique",
            "l": "lettre",
            "i": "informatique",
        }
        _SECTION_API_TO_CODE = {v: k for k, v in _SECTION_CODE_TO_API.items()}

        # Map canonical subject ↔ API matiere value.
        # The BacWeb DataTables filter expects short/legacy values, while rows
        # return the same value in the `matiere` column.
        _SUBJECT_TO_API = {
            "maths": "math",
            "physique": "physique",
            "svt": "svt",
            "informatique": "info",
            "histoire-geo": "his_geo",
            "histoire": "histoire",
            "geographie": "geo",
            "francais": "francais",
            "arabe": "arabe",
            "anglais": "anglais",
            "philosophie": "philo",
            "economie-gestion": "economie",
            "allemand": "allemand",
            "italien": "italien",
            "espagnol": "espagnol",
            "pensee-islamique": "pensee",
            "education-musicale": "musicale",
            "sport": "sport",
            "theatre": "theatre",
            "russe": "russe",
            "chinois": "chinois",
            "turque": "turque",
            "portugais": "portugais",
            "algorithme": "algorithme",
            "bases-de-donnees": "bd",
        }
        # Aliases that resolve to the same API value but must not pollute the
        # reverse map so that API rows normalise back to the preferred canonical key.
        _SUBJECT_ALIASES = {
            "sciences-physiques": "physique",
            "sciences-de-la-vie-et-de-la-terre": "svt",
            "sciences-experimentales": "svt",
            "economie-et-gestion": "economie-gestion",
            "sciences-economiques": "economie-gestion",
            "gestion": "economie-gestion",
            "economie": "economie-gestion",
        }
        _API_TO_SUBJECT = {v: k for k, v in _SUBJECT_TO_API.items()}

        # Translate requested filters to API values.
        api_section = _SECTION_CODE_TO_API.get(norm_section, norm_section)
        api_subject = _SUBJECT_TO_API.get(
            norm_subject,
            _SUBJECT_ALIASES.get(norm_subject, norm_subject),
        )

        # The endpoint only honors filters on GET; POST ignores them.
        try:
            params = {
                "draw": "1",
                "start": "0",
                "length": str(self.valves.max_results_per_site * 3),
            }
            if api_section:
                params["section"] = api_section
            if api_subject:
                params["matiere"] = api_subject
            if year:
                params["annee"] = str(year)
            else:
                # Default to current Tunisian Bac year when no filter requested.
                params["annee"] = "2026"

            resp = self.session.get(
                f"{base}/get_subjects.php",
                params=params,
                timeout=self.valves.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
            rows = data.get("data", [])
        except requests.RequestException as e:
            errors.append({
                "site": "BacWeb",
                "error": f"Erreur HTTP BacWeb: {e}",
            })
            return results, errors
        except Exception as e:
            errors.append({
                "site": "BacWeb",
                "error": f"Erreur JSON BacWeb: {e}",
            })
            return results, errors

        # ── Client-side filtering using row fields ──
        for row in rows:
            pdf_url = row.get("sujet") or ""
            corrige_url = row.get("corrige") or ""

            abs_pdf_url = self._make_absolute_url(pdf_url, base)

            # Only emit direct PDFs
            if not pdf_url or not self._is_pdf_url(abs_pdf_url):
                continue

            # Extract metadata from API row fields
            row_year = str(row.get("annee") or "")
            row_section_api = (row.get("section") or "").strip().lower()
            row_matiere_api = (row.get("matiere") or "").strip().lower()
            row_canonical_subject = _API_TO_SUBJECT.get(row_matiere_api, _SUBJECT_TO_API.get(row_matiere_api, row_matiere_api))
            row_section_code = _SECTION_API_TO_CODE.get(row_section_api, row_section_api)

            # ── Year matching ──
            if year and str(year) != row_year:
                continue

            # ── Subject matching ──
            if norm_subject and row_canonical_subject != norm_subject:
                continue

            # ── Section matching ──
            if norm_section and row_section_code != norm_section:
                continue

            title = row.get("titre") or f"Sujet Bac {row_year} — {row_matiere_api}"
            if not self._filter_by_keyword(title, keyword):
                continue

            results.append({
                "site": "BacWeb",
                "title": title[:120],
                "level": "bac",
                "subject": row_canonical_subject,
                "type": "Bac",
                "trimester": "-",
                "year": row_year,
                "url": abs_pdf_url,
                "corrige_url": self._make_absolute_url(corrige_url, base) if corrige_url else "",
            })
            if len(results) >= self.valves.max_results_per_site:
                break

        return results[:self.valves.max_results_per_site], errors

    def _search_tunitests(self, level: str = "", subject: str = "",
                          doc_type: str = "", keyword: str = "") -> tuple:
        results = []
        errors = []
        base = "https://tunitests.tn"
        site_map = self.site_maps.get("tunitests", {})

        norm_level = self._norm_level(level) if level else ""
        norm_subject = self._norm_subject(subject) if subject else ""
        norm_doc_type = self._norm_doc_type(doc_type) if doc_type else ""

        # ── Map requested level to TuniTests (group_key, class_slug) paths ──
        def _level_to_tunitests_paths(target: str) -> List[tuple]:
            """Return (group_key, class_slug) tuples for a group or concrete level."""
            if not target:
                # No level requested: scan every group/class.
                paths: List[tuple] = []
                for gk, classes in site_map.items():
                    for cs in classes.keys():
                        paths.append((gk, cs))
                return paths

            # Group level already matches the site-map top-level keys.
            if target in site_map:
                return [(target, cs) for cs in site_map[target].keys()]

            # Resolve a group keyword to its concrete members.
            if target in LEVEL_GROUP_MEMBERS:
                paths = []
                for sub in LEVEL_GROUP_MEMBERS[target]:
                    paths.extend(_level_to_tunitests_paths(sub))
                return paths

            # Concrete level → regex prefix for class_slug.
            concrete_patterns = {
                "1ere-annee-primaire": r"1[èeé]re-ann[ée]e-primaire",
                "2eme-annee-primaire": r"2[èeé]me-ann[ée]e-primaire",
                "3eme-annee-primaire": r"3[èeé]me-ann[ée]e-primaire",
                "4eme-annee-primaire": r"4[èeé]me-ann[ée]e-primaire",
                "5eme-annee-primaire": r"5[èeé]me-ann[ée]e-primaire",
                "6eme-annee-primaire": r"6[èeé]me-ann[ée]e-primaire",
                "7eme": r"7[èeé]me-ann[ée]e-de-base",
                "8eme": r"8[èeé]me-ann[ée]e-de-base",
                "9eme": r"9[èeé]me-ann[ée]e-de-base",
                "1ere-annee": r"1[èeé]re-ann[ée]e-secondaire",
                "2eme-annee": r"2[èeé]me-ann[ée]e-secondaire",
                "3eme-annee": r"3[èeé]me-ann[ée]e-secondaire",
                "4eme-annee": r"4[èeé]me-ann[ée]e-secondaire",
                "bac": r"Bac-",
            }
            pat = concrete_patterns.get(target)
            if not pat:
                return []
            paths = []
            for gk, classes in site_map.items():
                for cs in classes.keys():
                    if re.search(pat, cs, re.IGNORECASE):
                        paths.append((gk, cs))
            return paths

        paths = _level_to_tunitests_paths(norm_level)

        # ── Subject mapping (Arabic + French keys) ──
        TUNITESTS_SUBJECT_PATTERNS = {
            "maths": [r"[Mm]ath", r"الرياضيات"],
            "physique": [r"[Pp]hysique"],
            "svt": [r"[Ss]ciences?\s*[Ss][Vv][Tt]", r"[Ss]ciences?\s*de\s*la\s*vie", r"[ÉEéè]veil\s*scientifique", r"الإيقاظ\s*العلمي"],
            "informatique": [r"[Aa]lgorithme", r"[Ii]nformatique", r"info", r"الإعلامية"],
            "technologie": [r"[Tt]echnologie", r"[ÉE]lectrique", r"[Ee]lectrique", r"الإيقاظ\s*التكنولوجي"],
            "histoire-geo": [r"[Hh]istoire\s*[Gg][ée]o", r"التاريخ", r"الجغرافيا"],
            "anglais": [r"^[Aa]nglais$", r"^[Ww]riting$"],
            "francais": [r"^[Ff]ran[çc]ais$", r"^[Ll]angue$", r"^[Ll]ecture$", r"^[Pp]roduction\s*[ée]crite$", r"قواعد\s*اللغة"],
            "arabe": [r"^[Aa]rabe$", r"العربية", r"القراءة", r"قواعد\s*اللغة", r"إملاء", r"الإملاء", r"التعبير", r"النص", r"الشعر", r"النحو", r"الصرف", r"البلاغة", r"الخط", r"الإنتاج\s*الكتابي"],
            "economie-gestion": [r"[Ee]conomie\s*et\s*[Gg]estion"],
            "allemand": [r"^[Aa]llemand$"],
            "espagnol": [r"^[Ee]spagnol$"],
            "pensee-islamique": [r"[Pp]ens[ée]e\s*islamique", r"تربية\s*إسلامية", r"[ÉEé]ducation\s*islamique"],
            "education-civique": [r"[ÉEé]ducation\s*civique", r"التربية\s*المدنية"],
        }

        def _map_subject_to_tunitests_keys(canonical: str) -> List[str]:
            if not canonical:
                return []
            matches: List[str] = []
            patterns = TUNITESTS_SUBJECT_PATTERNS.get(canonical)
            if patterns:
                for lv_data in site_map.values():
                    for subjects in lv_data.values():
                        for subj_key in subjects.keys():
                            if subj_key in matches:
                                continue
                            # Arabic/normalised match
                            if self._norm_subject(subj_key) == canonical:
                                matches.append(subj_key)
                                continue
                            for pat in patterns:
                                if re.search(pat, subj_key):
                                    matches.append(subj_key)
                                    break
            else:
                # Fallback: exact normalised Arabic match only.
                for lv_data in site_map.values():
                    for subjects in lv_data.values():
                        for subj_key in subjects.keys():
                            if self._norm_subject(subj_key) == canonical and subj_key not in matches:
                                matches.append(subj_key)
            return matches

        # ── Doc-type mapping (Arabic + French keys) ──
        TUNITESTS_TYPE_PATTERNS = {
            "devoir": [r"^[Dd]evoirs$", r"التقييمات", r"الاختبارات", r"فرض", r"اختبارات", r"امتحان", r"تقييم"],
            "série": [r"^[Ss][ée]ries$", r"سلسلة", r"سلاسل", r"تسلسل"],
            "cours": [r"^[Cc]ours$", r"درس", r"دروس", r"ملخص", r"ملخصات"],
            "bac": [r"[Bb]ac", r"بكالوريا"],
        }

        def _map_doc_type_to_tunitests_keys(canonical: str) -> List[str]:
            if not canonical:
                return []
            patterns = TUNITESTS_TYPE_PATTERNS.get(canonical)
            if not patterns:
                return [canonical]
            matches: List[str] = []
            for lv_data in site_map.values():
                for subjects in lv_data.values():
                    for types in subjects.values():
                        for type_key in types.keys():
                            if type_key in matches:
                                continue
                            for pat in patterns:
                                if re.search(pat, type_key):
                                    matches.append(type_key)
                                    break
            return matches

        # Global counter to limit _extract_download_link calls across
        # all listing pages (prevents explosion of follow-up requests).
        _followup_calls = 0
        _max_followup = self.valves.max_results_per_site * 3

        for group_key, class_slug in paths:
            subjects = site_map[group_key][class_slug]

            # Determine subject keys to scan
            if norm_subject:
                subject_keys = _map_subject_to_tunitests_keys(norm_subject)
                subject_keys = [k for k in subject_keys if k in subjects]
                if not subject_keys:
                    continue
            else:
                subject_keys = list(subjects.keys())

            for subj_key in subject_keys:
                types = subjects[subj_key]

                # Determine type keys to scan
                if norm_doc_type:
                    type_keys = _map_doc_type_to_tunitests_keys(norm_doc_type)
                    type_keys = [k for k in type_keys if k in types]
                    if not type_keys:
                        continue
                else:
                    type_keys = list(types.keys())

                for type_key in type_keys:
                    info = types[type_key]
                    cat_id = info.get("category_id")
                    try:
                        pages = int(info.get("pages", 1) or 1)
                    except (TypeError, ValueError):
                        pages = 1
                    for page in range(1, min(pages, 3) + 1):
                        url = f"{base}/{group_key}/{subj_key}/{class_slug}/{type_key}/{cat_id}/{page}"
                        try:
                            resp = self.session.get(
                                url, timeout=self.valves.timeout_seconds
                            )
                            resp.raise_for_status()
                        except requests.RequestException as e:
                            errors.append({
                                "site": "TuniTests",
                                "error": f"Erreur HTTP sur {url}: {e}",
                            })
                            continue

                        try:
                            soup = BeautifulSoup(resp.content, "html.parser")
                            cards = soup.select("div.card.bg-light")

                            # Phase 1 — collect detail-URL entries from cards
                            detail_entries = []
                            for card in cards[:self.valves.max_results_per_site]:
                                title_el = card.select_one("div.card-body h4")
                                thumb_el = card.select_one("img.card-img-top")
                                link_el = card.select_one(
                                    "div.card-header a[href*='/Document/']"
                                )
                                title = title_el.get_text(strip=True) if title_el else "Document"
                                detail_url = ""
                                if link_el:
                                    detail_url = self._make_absolute_url(
                                        str(link_el.get("href", "")), base
                                    )
                                thumb = ""
                                if thumb_el:
                                    thumb = self._make_absolute_url(
                                        str(thumb_el.get("src", "")), base
                                    )

                                if not self._filter_by_keyword(title, keyword):
                                    continue

                                detail_entries.append({
                                    "title": title,
                                    "detail_url": detail_url or url,
                                    "thumb": thumb,
                                })

                            # Phase 2 — resolve detail URLs to direct PDFs only.
                            for entry in detail_entries:
                                if _followup_calls >= _max_followup:
                                    break
                                if len(results) >= self.valves.max_results_per_site:
                                    break
                                _followup_calls += 1
                                pdf_url = self._extract_download_link(entry["detail_url"])
                                if not pdf_url or not self._is_pdf_url(pdf_url):
                                    continue
                                results.append({
                                    "site": "TuniTests",
                                    "title": entry["title"][:120],
                                    "level": group_key,
                                    "subject": subj_key,
                                    "type": type_key,
                                    "trimester": "-",
                                    "year": "-",
                                    "url": pdf_url,
                                    "thumbnail": entry["thumb"],
                                })
                        except Exception as e:
                            errors.append({
                                "site": "TuniTests",
                                "error": f"Erreur parsing {url}: {e}",
                            })
                        if len(results) >= self.valves.max_results_per_site:
                            break
                    if len(results) >= self.valves.max_results_per_site:
                        break
                if len(results) >= self.valves.max_results_per_site:
                    break
            if len(results) >= self.valves.max_results_per_site:
                break

        return results[:self.valves.max_results_per_site], errors

    # ── Main search method ───────────────────────────────────────

    async def search_devoirs(
        self,
        level: str = "",
        subject: str = "",
        doc_type: str = "",
        trimester: str = "",
        section: str = "",
        year: str = "",
        sites: Optional[List[str]] = None,
        keyword: str = "",
        classe: str = "",
    ) -> str:
        enabled = sites or self.valves.enabled_sites
        all_results = []
        all_errors = []

        # Résoudre (level, classe) → liste de sous-niveaux concrets.
        norm_level = self._norm_level(level) if level else ""
        concrete_levels = self._resolve_levels(level=level, classe=classe)

        # ── Validation : trimestre ambigu si plusieurs classes résolues ──
        # Le trimestre est par-classe. Si l'utilisateur demande un trimestre
        # mais que le level est un groupe (primaire/base/secondaire) sans
        # classe précisée, on ne sait pas à quelle classe l'appliquer.
        if trimester and len(concrete_levels) > 1:
            query_echo = {
                "level": level,
                "classe": classe,
                "concrete_levels": concrete_levels,
                "subject": subject,
                "doc_type": doc_type,
                "trimester": trimester,
                "section": section,
                "year": year,
                "keyword": keyword,
                "sites": enabled,
            }
            return json.dumps({
                "query": query_echo,
                "error": (
                    f"Le trimestre nécessite une classe précise. "
                    f"Le niveau « {level or '?'} » correspond à "
                    f"{len(concrete_levels)} classes "
                    f"({', '.join(concrete_levels)}). "
                    f"Utilisez classe=1..6 (primaire), classe=7..9 (base), "
                    f"classe=10..13 (lycée), ou un level concret comme "
                    f"« 4eme-annee-primaire »."
                ),
                "total_results": 0,
                "results": [],
                "markdown_table": (
                    "Trimestre ambigu : préciser la classe "
                    "(ex. classe=4 pour 4ème année primaire)."
                ),
            }, indent=2, ensure_ascii=False)

        # ── Helper: itère sur chaque sous-niveau concret et agrège ──
        async def _run_site(site_key: str, method_name: str, **method_kwargs) -> None:
            """Appelle la méthode de site pour chaque sous-niveau concret.

            Skip le site entier si AUCUN sous-niveau n'est supporté (Bug 1+3 fix).
            Skip un sous-niveau spécifique si non supporté par le site.
            """
            method = getattr(self, method_name, None)
            if not method:
                return
            # Pas de filtre niveau → une seule itération avec level=""
            if not concrete_levels:
                r, e = method(**method_kwargs)
                all_results.extend(r)
                all_errors.extend(e)
                return
            # Filtrer les sous-niveaux supportés par le site
            supported = [
                lv for lv in concrete_levels
                if self._site_supports_level(site_key, lv)
            ]
            if not supported:
                # Le site ne supporte aucun des sous-niveaux → skip silencieux
                return
            # Si l'utilisateur a demandé un groupe (primaire/base/secondaire),
            # on garde level=level original pour que le méthode fasse son fan-out.
            # Sinon on itère concrètement.
            if norm_level in LEVEL_GROUP_MEMBERS:
                r, e = method(level=norm_level, **method_kwargs)
                all_results.extend(r)
                all_errors.extend(e)
            else:
                for sub_lv in supported:
                    r, e = method(level=sub_lv, **method_kwargs)
                    all_results.extend(r)
                    all_errors.extend(e)

        if "devoirat" in enabled:
            await _run_site(
                "devoirat", "_search_devoirat",
                subject=subject, doc_type=doc_type,
                trimester=trimester, keyword=keyword,
            )

        if "devoir_tn" in enabled:
            await _run_site(
                "devoir_tn", "_search_devoir_tn",
                subject=subject, doc_type=doc_type,
                section=section, keyword=keyword,
            )

        if "tunisiecollege" in enabled:
            await _run_site(
                "tunisiecollege", "_search_tunisiecollege",
                subject=subject, doc_type=doc_type,
                trimester=trimester, keyword=keyword,
            )

        if "reviserbac" in enabled:
            await _run_site(
                "reviserbac", "_search_reviserbac",
                subject=subject, section=section,
                year=year, keyword=keyword,
            )

        if "devoirplus" in enabled:
            await _run_site(
                "devoirplus", "_search_devoirplus",
                subject=subject, doc_type=doc_type,
                trimester=trimester, section=section, keyword=keyword,
            )

        if "bacweb" in enabled:
            await _run_site(
                "bacweb", "_search_bacweb",
                subject=subject, section=section,
                year=year, keyword=keyword,
            )

        if "tunitests" in enabled:
            await _run_site(
                "tunitests", "_search_tunitests",
                subject=subject, doc_type=doc_type, keyword=keyword,
            )

        table = self._build_markdown_table(all_results)

        response = {
            "query": {
                "level": level,
                "classe": classe,
                "concrete_levels": concrete_levels,
                "subject": subject,
                "doc_type": doc_type,
                "trimester": trimester,
                "section": section,
                "year": year,
                "keyword": keyword,
                "sites": enabled,
            },
            "total_results": len(all_results),
            "results": all_results,
            "markdown_table": table,
        }
        if all_errors:
            response["errors"] = all_errors

        return json.dumps(response, indent=2, ensure_ascii=False)

    # ── Shortcut methods ─────────────────────────────────────────

    async def search_by_level(self, level: str, subject: str = "", classe: str = "") -> str:
        return await self.search_devoirs(level=level, subject=subject, classe=classe)

    async def search_bac(self, subject: str = "", year: str = "") -> str:
        return await self.search_devoirs(level="bac", subject=subject, year=year)

    async def search_college(self, level: str, subject: str = "", classe: str = "") -> str:
        return await self.search_devoirs(level=level, subject=subject, classe=classe)

    async def search_secondaire(self, level: str, subject: str = "") -> str:
        return await self.search_devoirs(level=level, subject=subject)

    async def search_by_classe(self, classe: str, subject: str = "") -> str:
        """Recherche par classe (1-13) — niveau dérivé automatiquement."""
        return await self.search_devoirs(classe=classe, subject=subject)

    async def get_download_link(self, document_url: str) -> str:
        """Return the direct download URL for a document detail page."""
        if not document_url:
            return json.dumps({
                "error": "URL du document manquante.",
                "download_url": "",
            }, ensure_ascii=False)
        direct_url = self._extract_download_link(document_url)
        if not direct_url:
            return json.dumps({
                "error": "Aucun lien de téléchargement trouvé sur cette page.",
                "download_url": "",
            }, ensure_ascii=False)
        return json.dumps({
            "download_url": direct_url,
        }, ensure_ascii=False)


class Meta:
    name = "Tunisian Devoirs"
    description = "Recherche de devoirs, séries, cours et sujets Bac sur les sites tunisiens (devoirat, devoir.tn, tunisiecollege, reviserbac)"
    icon_url = "https://favicon.shopeer.com/https://www.devoirat.net"
    category = "education"

    class Valves:
        pass
