"""One-time site discovery + static map loader for tunisian_devoirs.

Discovery functions crawl each site top-down and write compact JSON maps
under maps/<site>_map.json.  The runtime tool only reads these maps.
"""

import json
import os
import re
import time
from typing import Dict, List, Optional
from urllib.parse import urljoin, unquote

import requests
from bs4 import BeautifulSoup


MAPS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "maps")


def _ensure_maps_dir() -> None:
    os.makedirs(MAPS_DIR, exist_ok=True)


def _save_map(site: str, data: dict) -> str:
    _ensure_maps_dir()
    path = os.path.join(MAPS_DIR, f"{site}_map.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


def load_site_map(site: str) -> dict:
    """Load a generated site map. Returns {} if missing."""
    path = os.path.join(MAPS_DIR, f"{site}_map.json")
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    })
    return s


def _abs(base: str, href: str) -> str:
    if not href:
        return ""
    return urljoin(base.rstrip("/") + "/", href)


# ── TuniTests discovery ──────────────────────────────────────────────


def discover_tunitests(session: Optional[requests.Session] = None) -> str:
    """Crawl tunitests.tn and write maps/tunitests_map.json.

    Actual URL structure (verified live 2026-06-30):
      /{niveau}/{classe-slug}/{matiere}/{type}/{category_id}/{page}

    Examples:
      /primaire/6eme-annee-primaire/Anglais/free%20books/1/1
      /secondaire/Bac-Math%C3%A9matiques/Maths/Cours/576/1

    Bac-level class pages use "secondaire" as their niveau segment
    (e.g. /Classe/secondaire/Bac-Mathématiques/18).

    Map shape:
        {
          "primaire": {
            "6eme-annee-primaire": {
              "الرياضيات": {
                "تقييمات": {"category_id": 22, "pages": 3}
              }
            }
          },
          ...
        }
    """
    s = session or _session()
    base = "https://tunitests.tn"

    # Map level keys to their URL segment used in listing URLs.
    # Bac classes use "secondaire" as the niveau segment internally.
    level_pages = {
        "primaire": ("primaire", "/Niveaux/primaire/1"),
        "base": ("base", "/Niveaux/base/2"),
        "secondaire": ("secondaire", "/Niveaux/Secondaire/"),
        "bac": ("secondaire", "/Niveaux/bac/4"),  # listing niveau = secondaire
    }

    # Global dedup across all levels (e.g. Bac classes appear on both
    # "secondaire" and "bac" level pages)
    all_seen_slugs: set = set()
    site_map: Dict[str, Dict] = {}

    for level_key, (niveau_segment, level_path) in level_pages.items():
        level_url = f"{base}{level_path}"
        try:
            resp = s.get(level_url, timeout=30)
            resp.raise_for_status()
        except Exception as exc:
            print(f"[tunitests] level {level_key} failed: {exc}")
            continue

        soup = BeautifulSoup(resp.content, "html.parser")
        class_links = []
        for a in soup.select("a[href*='/Classe/']"):
            href = a.get("href", "")
            if not href:
                continue
            full = _abs(base, href)
            # /Classe/{niveau}/{slug}/{id}
            parts = full.rstrip("/").split("/")
            if len(parts) < 5:
                continue
            slug = unquote(parts[-2])  # percent-decoded
            class_id = parts[-1]
            class_links.append({"slug": slug, "id": class_id, "url": full})

        level_map: Dict[str, Dict] = {}
        for cl in class_links:
            # Global dedup
            if cl["slug"] in all_seen_slugs:
                continue
            all_seen_slugs.add(cl["slug"])

            try:
                time.sleep(0.3)
                resp = s.get(cl["url"], timeout=30)
                resp.raise_for_status()
            except Exception as exc:
                print(f"[tunitests] class {cl['slug']} failed: {exc}")
                continue

            soup = BeautifulSoup(resp.content, "html.parser")
            subject_map: Dict[str, Dict] = {}

            for a in soup.select("a[href]"):
                href = a.get("href", "")
                if not href:
                    continue
                # Actual URL order: /{niveau}/{classe-slug}/{matiere}/{type}/{category_id}/{page}
                m = re.search(
                    r"/(primaire|base|secondaire|bac)/([^/]+)/([^/]+)/([^/]+)/(\d+)/(\d+)",
                    href,
                )
                if not m:
                    continue
                cls_slug = unquote(m.group(2))
                subject = unquote(m.group(3))
                doc_type = unquote(m.group(4))
                category_id = int(m.group(5))
                # Only include links for this class
                if cls_slug != cl["slug"]:
                    continue
                subject_map.setdefault(subject, {})
                if doc_type not in subject_map[subject]:
                    subject_map[subject][doc_type] = {
                        "category_id": category_id,
                        "pages": 1,
                    }

            if subject_map:
                level_map[cl["slug"]] = subject_map

        if level_map:
            site_map[level_key] = level_map

    return _save_map("tunitests", site_map)


# ── BacWeb discovery ─────────────────────────────────────────────────


def discover_bacweb(session: Optional[requests.Session] = None) -> str:
    """Probe bacweb.tn API dimensions and write maps/bacweb_map.json.

    Map shape:
        {
          "years": ["2024", "2023", ...],
          "sections": {
            "m": {"label": "Mathématiques"},
            "s": {"label": "Sciences expérimentales"},
            ...
          },
          "subjects": {
            "maths": {"api_value": "maths", "sections": ["m", ...]},
            ...
          },
          "doc_types": {
            "bac": {"api_value": "sujet"},
            "corrige": {"api_value": "corrige"}
          }
        }

    The API accepts `type=sujet` (subject exam) or `type=corrige` (answer key).
    """
    s = session or _session()
    base = "http://bacweb.tn"

    # Known section codes observed on the site
    section_candidates = {
        "m": "Mathématiques",
        "s": "Sciences expérimentales",
        "e": "Économie-gestion",
        "t": "Technique",
        "l": "Lettres",
        "p": "Sport",
        "i": "Informatique",
    }

    subject_candidates = {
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

    years = list(range(2024, 1993, -1))  # 2024 down to 1994
    confirmed_years: List[str] = []
    confirmed_sections: Dict[str, str] = {}
    confirmed_subjects: Dict[str, Dict] = {}

    for year in years:
        year_str = str(year)
        any_hit = False
        for sec_code, sec_label in section_candidates.items():
            for sub_key, sub_api in subject_candidates.items():
                payload = {
                    "annee": year_str,
                    "section": sec_code,
                    "matiere": sub_api,
                    "type": "sujet",
                    "draw": "1",
                    "start": "0",
                    "length": "10",
                }
                try:
                    r = s.post(
                        f"{base}/get_subjects.php",
                        data=payload,
                        timeout=30,
                    )
                    r.raise_for_status()
                    data = r.json()
                    rows = data.get("data", [])
                except Exception:
                    rows = []

                if rows:
                    any_hit = True
                    confirmed_sections[sec_code] = sec_label
                    confirmed_subjects.setdefault(sub_key, {"api_value": sub_api, "sections": []})
                    if sec_code not in confirmed_subjects[sub_key]["sections"]:
                        confirmed_subjects[sub_key]["sections"].append(sec_code)
        if any_hit:
            confirmed_years.append(year_str)

    site_map = {
        "years": confirmed_years,
        "sections": confirmed_sections,
        "subjects": confirmed_subjects,
        "doc_types": {
            "bac": {"api_value": "sujet"},
            "corrige": {"api_value": "corrige"},
        },
    }
    return _save_map("bacweb", site_map)


# ── DevoirPlus discovery ─────────────────────────────────────────────


_DEVOIRPLUS_SUPABASE_URL = "https://bfioijvbyiowrrkbtvcs.supabase.co"
_DEVOIRPLUS_ANON_KEY = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImJmaW9panZieWlvd3Jya2J0dmNzIiwicm9sZSI6ImFub24iLCJpYXQiOjE3Nzg4MzA0NjUsImV4cCI6MjA5NDQwNjQ2NX0.JRTisG_0CvjPZn_TP40pKmu8xt2mevTYwPFBTbbBfN4"
)


def _devoirplus_headers() -> dict:
    return {
        "apikey": _DEVOIRPLUS_ANON_KEY,
        "Authorization": f"Bearer {_DEVOIRPLUS_ANON_KEY}",
        "accept-profile": "public",
        "Origin": "https://devoirplus.tn",
        "Referer": "https://devoirplus.tn/",
        "Accept": "application/json",
    }


def discover_devoirplus(session: Optional[requests.Session] = None) -> str:
    """Query DevoirPlus Supabase API and write maps/devoirplus_map.json.

    Map shape:
        {
          "documents": {
            "7eme": {
              "maths": {
                "devoir": {"count": 42, "years": ["2024", "2023"]},
                ...
              }
            }
          },
          "lessons": {
            "7eme": {
              "maths": {"count": 12}
            }
          }
        }
    """
    s = session or _session()
    headers = _devoirplus_headers()

    # Fetch all published documents
    docs_url = (
        f"{_DEVOIRPLUS_SUPABASE_URL}/rest/v1/documents"
        "?select=id,title,subject,level,type,year,trimester,section,system,pdf_url,corrected_pdf_url,thumbnail_url,status,views,downloads,created_at"
        "&status=in.(published,approved,available)"
        "&order=created_at.desc"
        "&limit=500"
    )
    docs: List[dict] = []
    try:
        r = s.get(docs_url, headers=headers, timeout=60)
        r.raise_for_status()
        docs = r.json() or []
    except Exception as exc:
        print(f"[devoirplus] documents fetch failed: {exc}")

    # Fetch all available lessons
    lessons_url = (
        f"{_DEVOIRPLUS_SUPABASE_URL}/rest/v1/lessons_reference"
        "?select=id,title_fr,level,subject,trimester,status,views,html_url,created_at"
        "&status=eq.available"
    )
    lessons: List[dict] = []
    try:
        r = s.get(lessons_url, headers=headers, timeout=60)
        r.raise_for_status()
        lessons = r.json() or []
    except Exception as exc:
        print(f"[devoirplus] lessons fetch failed: {exc}")

    docs_map: Dict[str, Dict] = {}
    for doc in docs:
        level = str(doc.get("level") or "").strip().lower()
        subject = str(doc.get("subject") or "").strip().lower()
        doc_type = str(doc.get("type") or "").strip().lower()
        year = str(doc.get("year") or "").strip()
        if not level or not subject or not doc_type:
            continue
        docs_map.setdefault(level, {}).setdefault(subject, {}).setdefault(
            doc_type, {"count": 0, "years": []}
        )
        entry = docs_map[level][subject][doc_type]
        entry["count"] += 1
        if year and year not in entry["years"]:
            entry["years"].append(year)

    lessons_map: Dict[str, Dict] = {}
    for lesson in lessons:
        level = str(lesson.get("level") or "").strip().lower()
        subject = str(lesson.get("subject") or "").strip().lower()
        if not level or not subject:
            continue
        lessons_map.setdefault(level, {}).setdefault(subject, {"count": 0})
        lessons_map[level][subject]["count"] += 1

    site_map = {"documents": docs_map, "lessons": lessons_map}
    return _save_map("devoirplus", site_map)
