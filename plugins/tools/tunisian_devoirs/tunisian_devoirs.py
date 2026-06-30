"""
title: Tunisian Devoirs
author: Badreddine
description: Recherche de devoirs, séries, cours et sujets Bac sur les sites tunisiens (devoirat.net, devoir.tn, tunisiecollege.net, reviserbac.tn)
requirements: requests, beautifulsoup4
version: 1.0.0
"""

import importlib.util
import json
import os
import re
from typing import Optional, List, Dict
from pydantic import BaseModel, Field
import requests
from bs4 import BeautifulSoup


def _load_site_maps_module():
    """Dynamically load site_maps.py from the same directory.

    OpenWebUI loads tools as standalone modules, so a plain
    `import site_maps` is unreliable. We load it by path.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    site_maps_path = os.path.join(here, "site_maps.py")
    spec = importlib.util.spec_from_file_location("site_maps", site_maps_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load site_maps module from {site_maps_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_site_maps = _load_site_maps_module()
load_site_map = _site_maps.load_site_map
_DEVOIRPLUS_SUPABASE_URL = _site_maps._DEVOIRPLUS_SUPABASE_URL
_DEVOIRPLUS_ANON_KEY = _site_maps._DEVOIRPLUS_ANON_KEY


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
        results = []
        errors = []

        norm_level = self._norm_level(level) if level else ""

        # Bug 1+3 fix: devoirat.net est secondaire uniquement.
        # Refuser primaire/college pour éviter de scraper la homepage et
        # retourner des PDFs d'autres niveaux étiquetés primaire (faux positifs).
        if norm_level and not self._site_supports_level("devoirat", norm_level):
            return results, errors
        norm_subject = self._norm_subject(subject) if subject else ""
        dev_subject = SUBJECT_TO_DEV_SLUG.get(norm_subject, "") if norm_subject else ""
        # Accented level keyword for link matching on listing page
        dev_level = LEVEL_TO_DEV_MAP.get(norm_level, "") if norm_level else ""

        # Accented trimester keywords
        tri_map = {"1er": "1er-trimestre", "2ème": "2ème-trimestre", "3ème": "3ème-trimestre"}
        tri_kw = tri_map.get(trimester.strip(), "") if trimester else ""

        # Build level keywords list (accented + non-accented fallback)
        level_kws = []
        if dev_level:
            level_kws.append(dev_level)  # e.g. "1ère-année"
            # Non-accented fallback for links without accents
            plain = dev_level.replace("è", "e").replace("é", "e").replace("ê", "e")
            if plain != dev_level:
                level_kws.append(plain)

        urls_to_try = []

        # Listing page: fetch subject index page
        if dev_subject:
            urls_to_try.append(
                f"{SITES['devoirat']['base_url']}/{dev_subject}/devoirs-{dev_subject}/"
            )

        if not urls_to_try and keyword:
            urls_to_try.append(
                f"{SITES['devoirat']['base_url']}/rechercher/?q={keyword}"
            )
        if not urls_to_try:
            urls_to_try.append(f"{SITES['devoirat']['base_url']}/")

        fetched = set()
        for url in urls_to_try:
            if url in fetched:
                continue
            fetched.add(url)
            try:
                resp = self.session.get(url, timeout=self.valves.timeout_seconds)
                resp.raise_for_status()
            except requests.RequestException as e:
                errors.append({"site": "Devoirat", "error": f"Erreur HTTP sur {url}: {e}"})
                continue

            try:
                soup = BeautifulSoup(resp.content, "html.parser")

                # ── Step 1: Find links to individual devoir pages ──
                devoir_page_urls = []
                for a in soup.select("a[href]"):
                    href = str(a.get("href", ""))
                    text = a.get_text(strip=True)
                    combined = f"{href} {text}".lower()

                    # Skip non-page links
                    if not href or href.startswith("#") or href.startswith("javascript:"):
                        continue
                    if href.rstrip("/") == url.rstrip("/"):
                        continue
                    if ".pdf" in href.lower():
                        continue

                    # Filter by level keyword (accented match)
                    if level_kws:
                        if not any(lk.lower() in combined for lk in level_kws):
                            continue

                    # Filter by trimester keyword
                    if tri_kw:
                        if tri_kw.lower() not in combined:
                            continue

                    full_url = self._make_absolute_url(href, SITES["devoirat"]["base_url"])
                    if full_url not in fetched:
                        devoir_page_urls.append(full_url)

                # ── Step 2: Follow matching links and scrape PDFs ──
                followed_count = 0
                for page_url in devoir_page_urls:
                    if page_url in fetched:
                        continue
                    fetched.add(page_url)
                    followed_count += 1
                    if followed_count > self.valves.max_results_per_site:
                        break

                    try:
                        page_resp = self.session.get(page_url, timeout=self.valves.timeout_seconds)
                        page_resp.raise_for_status()
                    except requests.RequestException as e:
                        errors.append({"site": "Devoirat", "error": f"Erreur HTTP sur {page_url}: {e}"})
                        continue

                    try:
                        page_soup = BeautifulSoup(page_resp.content, "html.parser")

                        for dl in page_soup.select(".j-downloadDocument")[:self.valves.max_results_per_site]:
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
                                        if ".pdf" in href2.lower() or "/devoir/" in href2:
                                            link = href2
                                            break
                                if not link:
                                    continue

                                link = self._make_absolute_url(link, SITES["devoirat"]["base_url"])
                                full_title = title or desc or "Sans titre"
                                if self._filter_by_keyword(full_title, keyword):
                                    results.append({
                                        "site": "Devoirat",
                                        "title": full_title,
                                        "level": norm_level if norm_level else "-",
                                        "subject": norm_subject or "-",
                                        "type": self._norm_doc_type(doc_type) if doc_type else "Devoir",
                                        "trimester": trimester if trimester else "-",
                                        "year": "-",
                                        "url": link,
                                    })
                            except Exception:
                                continue

                        # Fallback: PDF links on individual page
                        if len(results) < self.valves.max_results_per_site:
                            for a2 in page_soup.select("a[href$='.pdf'], a[href*='.pdf']"):
                                try:
                                    href2 = str(a2.get("href", ""))
                                    if not href2:
                                        continue
                                    href2 = self._make_absolute_url(href2, SITES["devoirat"]["base_url"])
                                    if href2 in fetched:
                                        continue
                                    fetched.add(href2)
                                    title2 = a2.get_text(strip=True) or "Document PDF"
                                    if self._filter_by_keyword(title2, keyword):
                                        results.append({
                                            "site": "Devoirat",
                                            "title": title2,
                                            "level": norm_level if norm_level else "-",
                                            "subject": norm_subject or "-",
                                            "type": "PDF",
                                            "trimester": trimester if trimester else "-",
                                            "year": "-",
                                            "url": href2,
                                        })
                                except Exception:
                                    continue

                    except Exception as e:
                        errors.append({"site": "Devoirat", "error": f"Erreur parsing {page_url}: {e}"})

                # ── Step 3: Fallback — direct scrape on listing page ──
                if not devoir_page_urls:
                    # Direct .j-downloadDocument scrape
                    for dl in soup.select(".j-downloadDocument")[:self.valves.max_results_per_site]:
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
                                    if ".pdf" in href2.lower() or "/devoir/" in href2:
                                        link = href2
                                        break
                            if not link:
                                continue

                            link = self._make_absolute_url(link, SITES["devoirat"]["base_url"])
                            full_title = title or desc or "Sans titre"
                            if self._filter_by_keyword(full_title, keyword):
                                results.append({
                                    "site": "Devoirat",
                                    "title": full_title,
                                    "level": norm_level if norm_level else "-",
                                    "subject": norm_subject or "-",
                                    "type": self._norm_doc_type(doc_type) if doc_type else "Devoir",
                                    "trimester": trimester if trimester else "-",
                                    "year": "-",
                                    "url": link,
                                })
                        except Exception:
                            continue

                    # PDF fallback on listing page
                    if len(results) < self.valves.max_results_per_site:
                        for a in soup.select("a[href$='.pdf'], a[href*='.pdf']"):
                            try:
                                href = str(a.get("href", ""))
                                if not href:
                                    continue
                                href = self._make_absolute_url(href, SITES["devoirat"]["base_url"])
                                if href in fetched:
                                    continue
                                fetched.add(href)
                                title = a.get_text(strip=True) or "Document PDF"
                                if self._filter_by_keyword(title, keyword):
                                    results.append({
                                        "site": "Devoirat",
                                        "title": title,
                                        "level": norm_level if norm_level else "-",
                                        "subject": norm_subject or "-",
                                        "type": "PDF",
                                        "trimester": trimester if trimester else "-",
                                        "year": "-",
                                        "url": href,
                                    })
                            except Exception:
                                continue

            except Exception as e:
                errors.append({"site": "Devoirat", "error": str(e)})

        return results[:self.valves.max_results_per_site], errors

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

                # ── 2-level crawl (Bug A fix) ──
                # Year pages (e.g. /primaire/الس-N-نة.html) list subject sub-pages
                # inside div.zippy-container > a.list-group-item. Real PDF links
                # live one level deeper on those sub-pages (.file-box / .doc-item).
                # Without this branch, the broad selectors below match sidebar
                # widgets (uk-card / uk-alert / Tadris.TN ad / boutique link).
                if soup.select("div.zippy-container"):
                    sub_pages = self._extract_devoir_tn_subpages(soup)
                    max_sub = max(1, self.valves.max_results_per_site // 2)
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
                            for doc in self._extract_devoir_tn_documents(sub_soup):
                                if doc["url"] in seen:
                                    continue
                                seen.add(doc["url"])
                                if not self._filter_by_keyword(doc["title"], keyword):
                                    continue
                                results.append({
                                    "site": "Devoir.tn",
                                    "title": doc["title"][:80],
                                    "level": (
                                        LEVEL_TO_DTN_MAP.get(norm_level, level)
                                        if level else "-"
                                    ),
                                    "subject": self._guess_subject(doc["title"], norm_subject),
                                    "type": (
                                        self._norm_doc_type(doc_type)
                                        if doc_type else "Document"
                                    ),
                                    "trimester": "-",
                                    "year": "-",
                                    "url": doc["url"],
                                })
                                if len(results) >= self.valves.max_results_per_site:
                                    break
                        except Exception as e:
                            errors.append({
                                "site": "Devoir.tn",
                                "error": f"Erreur parsing {sp['url']}: {e}",
                            })
                        if len(results) >= self.valves.max_results_per_site:
                            break
                    # ── Fallback navigation (no JS-rendered PDFs at level 2) ──
                    # devoir.tn primaire sub-pages contain more zippy/list-group
                    # navigation rather than direct PDF links (PDFs are JS-rendered).
                    # If level-2 crawl found zero documents, expose the sub-page
                    # URLs themselves — they're real navigation by subject/category
                    # and far more useful than 0 results or sidebar noise.
                    if not results and sub_pages:
                        for sp in sub_pages[: self.valves.max_results_per_site]:
                            if sp["url"] in seen:
                                continue
                            seen.add(sp["url"])
                            if not self._filter_by_keyword(sp["title"], keyword):
                                continue
                            results.append({
                                "site": "Devoir.tn",
                                "title": sp["title"][:80],
                                "level": (
                                    LEVEL_TO_DTN_MAP.get(norm_level, level)
                                    if level else "-"
                                ),
                                "subject": self._guess_subject(sp["title"], norm_subject),
                                "type": "Navigation",
                                "trimester": "-",
                                "year": "-",
                                "url": sp["url"],
                            })
                            if len(results) >= self.valves.max_results_per_site:
                                break
                else:
                    # Single-level page (e.g. /base/, /secondaire/, keyword
                    # search, boutique/annuaire). Keep broad-selector fallback
                    # for backward compatibility.
                    candidates = soup.select(
                        "div.preview, div.card, div.doc-item, article, "
                        "div.files-item, div.file-box, div.item, "
                        "div[class*=document], div[class*=doc-], "
                        "div[class*=file-], div[class*=preview]"
                    )[:self.valves.max_results_per_site * 2]

                    if not candidates:
                        candidates = soup.select(
                            "a[href$='.pdf'], a[href*='.pdf'], a[href*='.doc']"
                        )

                    for item in candidates:
                        try:
                            if isinstance(item, BeautifulSoup) or item.name == "a":
                                anchor = item
                                title = anchor.get_text(strip=True) or "Document"
                                href = str(anchor.get("href", ""))
                            else:
                                title_el = item.select_one(
                                    "h2, h3, h4, .title, .file-title, "
                                    ".doc-title, [class*=title], strong"
                                )
                                title = (
                                    title_el.get_text(strip=True) if title_el
                                    else "Sans titre"
                                )
                                anchor = item.select_one("a[href]")
                                href = str(anchor.get("href", "")) if anchor else ""
                                if not anchor or not href:
                                    for fallback_a in item.select("a[href]"):
                                        href = str(fallback_a.get("href", ""))
                                        if href:
                                            break

                            if not href:
                                continue

                            href = self._make_absolute_url(
                                href, SITES["devoir_tn"]["base_url"]
                            )
                            if href in seen:
                                continue
                            seen.add(href)

                            # Filter sidebar / commercial noise (Tadris.TN ad,
                            # boutique, RS widgets). Sans ce filtre, le
                            # broad-selector matche les widgets sidebar sur
                            # les pages lycée/collège (sans div.zippy-container).
                            if self._is_sidebar_noise(href):
                                continue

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

                        except Exception:
                            continue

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
        results = []
        errors = []

        norm_level = self._norm_level(level) if level else ""
        norm_subject = self._norm_subject(subject) if subject else ""

        # tunisiecollege is college-only (7eme, 8eme, 9eme)
        if norm_level and norm_level not in ("7eme", "8eme", "9eme", ""):
            return results, errors

        # Accented level keyword for link matching
        tc_level = LEVEL_TO_TC_MAP.get(norm_level, "") if norm_level else ""

        # Separate subject/ path maps for tunisiecollege (different from devoirat)
        tc_subject_slug = TC_SUBJECT_SLUGS.get(norm_subject, "") if norm_subject else ""
        tc_devoirs_path = TC_DEVOIRS_PATH.get(norm_subject, "") if norm_subject else ""

        # Accented trimester keywords
        tri_map = {"1er": "1er-trimestre", "2ème": "2ème-trimestre", "3ème": "3ème-trimestre"}
        tri_kw = tri_map.get(trimester.strip(), "") if trimester else ""

        # Build level keywords (accented + non-accented fallback)
        level_kws = []
        if tc_level:
            level_kws.append(tc_level)  # e.g. "7ème"
            plain = tc_level.replace("è", "e").replace("é", "e").replace("ê", "e")
            if plain != tc_level:
                level_kws.append(plain)

        urls_to_try = []

        # Listing page using tunisiecollege-specific slugs
        if tc_subject_slug and tc_devoirs_path:
            urls_to_try.append(
                f"{SITES['tunisiecollege']['base_url']}/{tc_subject_slug}/{tc_devoirs_path}/"
            )

        if not urls_to_try:
            if keyword:
                urls_to_try.append(
                    f"{SITES['tunisiecollege']['base_url']}/rechercher-sur-le-site/?q={keyword}"
                )
            else:
                urls_to_try.append(f"{SITES['tunisiecollege']['base_url']}/")

        fetched = set()
        for url in urls_to_try:
            if url in fetched:
                continue
            fetched.add(url)
            try:
                resp = self.session.get(url, timeout=self.valves.timeout_seconds)
                resp.raise_for_status()
            except requests.RequestException as e:
                errors.append({"site": "TunisieCollege", "error": f"Erreur HTTP sur {url}: {e}"})
                continue

            try:
                soup = BeautifulSoup(resp.content, "html.parser")

                # ── Step 1: Find links to individual devoir pages ──
                devoir_page_urls = []
                for a in soup.select("a[href]"):
                    href = str(a.get("href", ""))
                    text = a.get_text(strip=True)
                    combined = f"{href} {text}".lower()

                    if not href or href.startswith("#") or href.startswith("javascript:"):
                        continue
                    if href.rstrip("/") == url.rstrip("/"):
                        continue
                    if ".pdf" in href.lower():
                        continue

                    # Filter by level keyword
                    if level_kws:
                        if not any(lk.lower() in combined for lk in level_kws):
                            continue

                    # Filter by trimester
                    if tri_kw:
                        if tri_kw.lower() not in combined:
                            continue

                    full_url = self._make_absolute_url(href, SITES["tunisiecollege"]["base_url"])
                    if full_url not in fetched:
                        devoir_page_urls.append(full_url)

                # ── Step 2: Follow matching links and scrape PDFs ──
                followed_count = 0
                for page_url in devoir_page_urls:
                    if page_url in fetched:
                        continue
                    fetched.add(page_url)
                    followed_count += 1
                    if followed_count > self.valves.max_results_per_site:
                        break

                    try:
                        page_resp = self.session.get(page_url, timeout=self.valves.timeout_seconds)
                        page_resp.raise_for_status()
                    except requests.RequestException as e:
                        errors.append({"site": "TunisieCollege", "error": f"Erreur HTTP sur {page_url}: {e}"})
                        continue

                    try:
                        page_soup = BeautifulSoup(page_resp.content, "html.parser")

                        for dl in page_soup.select(".j-downloadDocument")[:self.valves.max_results_per_site]:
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
                                        if ".pdf" in href2.lower():
                                            link = href2
                                            break
                                if not link:
                                    continue

                                link = self._make_absolute_url(link, SITES["tunisiecollege"]["base_url"])
                                full_title = title or desc or "Sans titre"
                                if self._filter_by_keyword(full_title, keyword):
                                    results.append({
                                        "site": "TunisieCollege",
                                        "title": full_title,
                                        "level": norm_level if norm_level else "-",
                                        "subject": norm_subject or "-",
                                        "type": self._norm_doc_type(doc_type) if doc_type else "Devoir",
                                        "trimester": trimester if trimester else "-",
                                        "year": "-",
                                        "url": link,
                                    })
                            except Exception:
                                continue

                        # Fallback: PDF links on individual page
                        if len(results) < self.valves.max_results_per_site:
                            for a2 in page_soup.select("a[href$='.pdf'], a[href*='.pdf']"):
                                try:
                                    href2 = str(a2.get("href", ""))
                                    if not href2:
                                        continue
                                    href2 = self._make_absolute_url(href2, SITES["tunisiecollege"]["base_url"])
                                    if href2 in fetched:
                                        continue
                                    fetched.add(href2)
                                    title2 = a2.get_text(strip=True) or "Document PDF"
                                    if self._filter_by_keyword(title2, keyword):
                                        results.append({
                                            "site": "TunisieCollege",
                                            "title": title2,
                                            "level": norm_level if norm_level else "-",
                                            "subject": norm_subject or "-",
                                            "type": "PDF",
                                            "trimester": trimester if trimester else "-",
                                            "year": "-",
                                            "url": href2,
                                        })
                                except Exception:
                                    continue

                    except Exception as e:
                        errors.append({"site": "TunisieCollege", "error": f"Erreur parsing {page_url}: {e}"})

                # ── Step 3: Fallback — direct scrape on listing page ──
                if not devoir_page_urls:
                    for dl in soup.select(".j-downloadDocument")[:self.valves.max_results_per_site]:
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
                                    if ".pdf" in href2.lower():
                                        link = href2
                                        break
                            if not link:
                                continue

                            link = self._make_absolute_url(link, SITES["tunisiecollege"]["base_url"])
                            full_title = title or desc or "Sans titre"
                            if self._filter_by_keyword(full_title, keyword):
                                results.append({
                                    "site": "TunisieCollege",
                                    "title": full_title,
                                    "level": norm_level if norm_level else "-",
                                    "subject": norm_subject or "-",
                                    "type": self._norm_doc_type(doc_type) if doc_type else "Devoir",
                                    "trimester": trimester if trimester else "-",
                                    "year": "-",
                                    "url": link,
                                })
                        except Exception:
                            continue

                    if len(results) < self.valves.max_results_per_site:
                        for a in soup.select("a[href$='.pdf'], a[href*='.pdf']"):
                            try:
                                href = str(a.get("href", ""))
                                if not href:
                                    continue
                                href = self._make_absolute_url(href, SITES["tunisiecollege"]["base_url"])
                                if href in fetched:
                                    continue
                                fetched.add(href)
                                title = a.get_text(strip=True) or "Document PDF"
                                if self._filter_by_keyword(title, keyword):
                                    results.append({
                                        "site": "TunisieCollege",
                                        "title": title,
                                        "level": norm_level if norm_level else "-",
                                        "subject": norm_subject or "-",
                                        "type": "PDF",
                                        "trimester": trimester if trimester else "-",
                                        "year": "-",
                                        "url": href,
                                    })
                            except Exception:
                                continue

            except Exception as e:
                errors.append({"site": "TunisieCollege", "error": str(e)})

        return results[:self.valves.max_results_per_site], errors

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
        site_map = self.site_maps.get("bacweb", {})

        norm_subject = self._norm_subject(subject) if subject else ""
        norm_section = section.strip().lower() if section else ""

        # Subject mapping to API values
        subject_api_map = {
            "maths": "maths",
            "physique": "physique",
            "svt": "svt",
            "informatique": "informatique",
            "histoire-geo": "histoire-geo",
            "francais": "francais",
            "arabe": "arabe",
            "anglais": "anglais",
            "philosophie": "philosophie",
            "economie-gestion": "economie-gestion",
        }

        subjects_to_try = []
        if norm_subject:
            if norm_subject in subject_api_map:
                subjects_to_try.append(subject_api_map[norm_subject])
        else:
            subjects_to_try = list(subject_api_map.values())

        sections_to_try = []
        if norm_section:
            sections_to_try = [norm_section]
        else:
            sections_to_try = list(site_map.get("sections", {}).keys()) or [
                "m", "s", "e", "t", "l", "p", "i"
            ]

        years_to_try = []
        if year:
            years_to_try = [str(year)]
        else:
            years_to_try = site_map.get("years", []) or [str(y) for y in range(2024, 1993, -1)]

        for yr in years_to_try[:10]:
            for sec in sections_to_try:
                for subj_api in subjects_to_try:
                    payload = {
                        "annee": yr,
                        "section": sec,
                        "matiere": subj_api,
                        "type": "sujet",
                        "draw": "1",
                        "start": "0",
                        "length": str(self.valves.max_results_per_site),
                    }
                    try:
                        resp = self.session.post(
                            f"{base}/get_subjects.php",
                            data=payload,
                            timeout=self.valves.timeout_seconds,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        rows = data.get("data", [])
                    except requests.RequestException as e:
                        errors.append({
                            "site": "BacWeb",
                            "error": f"Erreur HTTP BacWeb {yr}/{sec}/{subj_api}: {e}",
                        })
                        continue
                    except Exception as e:
                        errors.append({
                            "site": "BacWeb",
                            "error": f"Erreur JSON BacWeb {yr}/{sec}/{subj_api}: {e}",
                        })
                        continue

                    for row in rows[:self.valves.max_results_per_site]:
                        title = row.get("titre") or f"Sujet Bac {yr} — {subj_api} ({sec})"
                        pdf_url = row.get("sujet") or ""
                        corrige_url = row.get("corrige") or ""
                        if not pdf_url:
                            continue
                        if not self._filter_by_keyword(title, keyword):
                            continue
                        results.append({
                            "site": "BacWeb",
                            "title": title[:120],
                            "level": "bac",
                            "subject": subj_api,
                            "type": "Bac",
                            "trimester": "-",
                            "year": yr,
                            "url": self._make_absolute_url(pdf_url, base),
                            "corrige_url": self._make_absolute_url(corrige_url, base) if corrige_url else "",
                        })
                        if len(results) >= self.valves.max_results_per_site:
                            break
                if len(results) >= self.valves.max_results_per_site:
                    break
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

        # Resolve concrete levels. TuniTests map is indexed by group keys
        # (primaire/base/secondaire/bac), so prefer the normalized group key.
        concrete_levels: List[str] = []
        if norm_level in ("primaire", "base", "secondaire", "bac"):
            concrete_levels = [norm_level]
        else:
            concrete_levels = self._resolve_levels(level=level)
            if not concrete_levels and norm_level:
                concrete_levels = [norm_level]

        # Build dynamic subject mapping from the static map: canonical -> Arabic keys present
        def _map_subject_to_arabic(canonical: str) -> List[str]:
            if not canonical:
                return []
            matches: List[str] = []
            for lv_data in site_map.values():
                for subjects in lv_data.values():
                    for arabic_subj in subjects.keys():
                        norm_arabic = self._norm_subject(arabic_subj)
                        if norm_arabic == canonical:
                            matches.append(arabic_subj)
            return list(dict.fromkeys(matches))

        # Common Arabic doc-type keywords mapped to canonical forms
        TYPE_KEYWORDS = {
            "devoir": ["تقييمات", "فرض", "اختبارات", "امتحان", "تقييم"],
            "série": ["سلسلة", "سلاسل", "تسلسل"],
            "cours": ["درس", "دروس", "ملخص", "ملخصات"],
            "bac": ["بكالوريا", "bac"],
        }

        def _map_doc_type_to_arabic(canonical: str) -> List[str]:
            if not canonical:
                return []
            return TYPE_KEYWORDS.get(canonical, [canonical])

        for lv in concrete_levels:
            if lv not in site_map:
                continue
            level_data = site_map[lv]
            for class_slug, subjects in level_data.items():
                # Determine Arabic subject keys to scan
                if norm_subject:
                    arabic_subjects = _map_subject_to_arabic(norm_subject)
                    if not arabic_subjects:
                        continue
                else:
                    arabic_subjects = list(subjects.keys())

                for subj_key in arabic_subjects:
                    if subj_key not in subjects:
                        continue
                    types = subjects[subj_key]

                    # Determine Arabic type keys to scan
                    if norm_doc_type:
                        arabic_types = _map_doc_type_to_arabic(norm_doc_type)
                        # Keep only types that exist in the map for this subject
                        arabic_types = [t for t in arabic_types if t in types]
                        if not arabic_types:
                            continue
                    else:
                        arabic_types = list(types.keys())

                    for type_key in arabic_types:
                        info = types[type_key]
                        cat_id = info.get("category_id")
                        pages = info.get("pages", 1)
                        for page in range(1, min(pages, 3) + 1):
                            url = f"{base}/{lv}/{subj_key}/{class_slug}/{type_key}/{cat_id}/{page}"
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

                                    results.append({
                                        "site": "TuniTests",
                                        "title": title[:120],
                                        "level": lv,
                                        "subject": subj_key,
                                        "type": type_key,
                                        "trimester": "-",
                                        "year": "-",
                                        "url": detail_url or url,
                                        "thumbnail": thumb,
                                    })
                                    if len(results) >= self.valves.max_results_per_site:
                                        break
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
