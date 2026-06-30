# Activate all 7 homework sites in `tunisian_devoirs` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the three stubs (`devoirplus`, `bacweb`, `tunitests`) with real scrapers/API clients, provide on-demand direct download links, and validate everything with a one-time exhaustive functional test that also builds static navigation maps.

**Architecture:** A new `site_maps.py` module hosts one discovery function per site. Each discovery function crawls the site once (levels → classes → subjects → document types → category IDs/page counts) and writes a compact JSON map under `maps/`. At runtime `tunisian_devoirs.py` loads these maps and uses them to build listing URLs directly. A shared `_extract_download_link()` helper resolves document detail pages into direct `.pdf`/`.docx`/`.doc`/`.zip` URLs on demand.

**Tech Stack:** Python 3.9+, `requests`, `beautifulsoup4`, `pydantic`, `pytest`, `pytest-asyncio`.

---

## File structure

| File | Responsibility |
|---|---|
| `plugins/tools/tunisian_devoirs/site_maps.py` | NEW. One discovery function per site + `load_site_map()` helper. |
| `plugins/tools/tunisian_devoirs/maps/*.json` | NEW. Generated static navigation maps (committed). |
| `plugins/tools/tunisian_devoirs/tunisian_devoirs.py` | MODIFIED. Load maps, implement real `_search_*` for the 3 stubs, add `_extract_download_link()`, update `SITE_CAPABILITIES` and `Valves`. |
| `plugins/tools/tunisian_devoirs/test_unit.py` | MODIFIED. Replace stub assertions with real behavior tests; add map-loading tests. |
| `plugins/tools/tunisian_devoirs/test_integration.py` | MODIFIED. Add integration tests for the 3 newly active sites and download-link extraction. |
| `scripts/test_all_devoirs_sources.py` | NEW (temporary). One-time exhaustive end-to-end functional test. Not committed. |

---

## Task 1: Create `site_maps.py` scaffold

**Files:**
- Create: `plugins/tools/tunisian_devoirs/site_maps.py`

- [ ] **Step 1: Write the module skeleton**

```python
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
```

- [ ] **Step 2: Commit the scaffold**

```bash
git add plugins/tools/tunisian_devoirs/site_maps.py
git commit -m "feat(devoirs): add site_maps.py scaffold"
```

---

## Task 2: Implement TuniTests discovery

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/site_maps.py`

TuniTests structure (verified live):
- Level landing pages:
  - `https://tunitests.tn/Niveaux/primaire/1`
  - `https://tunitests.tn/Niveaux/base/2`
  - `https://tunitests.tn/Niveaux/Secondaire/`
  - `https://tunitests.tn/Niveaux/bac/4`
- Each landing page lists class cards linking to `/Classe/{niveau}/{slug}/{id}`.
- Each class page lists subject/type cards linking to listing URLs of the form:
  `/{niveau}/{matière-arabe}/{classe-slug}/{type}/{category_id}/{page}`.
- Document cards use `div.card.bg-light`:
  - title in `div.card-body h4`,
  - thumbnail in `img.card-img-top`,
  - document page link in `div.card-header a[href*="/Document/..."]`.
- Pagination uses `ul.pagination` with `li.page-item` links labeled "Précédent" / "Suivant".

- [ ] **Step 1: Add the tunitests discovery function**

Append to `site_maps.py`:

```python
def discover_tunitests(session: Optional[requests.Session] = None) -> str:
    """Crawl tunitests.tn and write maps/tunitests_map.json.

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

    level_pages = {
        "primaire": "/Niveaux/primaire/1",
        "base": "/Niveaux/base/2",
        "secondaire": "/Niveaux/Secondaire/",
        "bac": "/Niveaux/bac/4",
    }

    site_map: Dict[str, Dict] = {}

    for level_key, level_path in level_pages.items():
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
            if len(parts) >= 5 and parts[-3].lower() == level_key:
                slug = parts[-2]
                class_id = parts[-1]
                class_links.append({"slug": slug, "id": class_id, "url": full})

        # Deduplicate by slug
        seen_slugs = set()
        unique_classes = []
        for cl in class_links:
            if cl["slug"] in seen_slugs:
                continue
            seen_slugs.add(cl["slug"])
            unique_classes.append(cl)

        level_map: Dict[str, Dict] = {}
        for cl in unique_classes:
            try:
                time.sleep(0.5)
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
                # Listing URLs: /{niveau}/{matiere}/{classe-slug}/{type}/{category_id}/{page}
                m = re.search(
                    rf"/{level_key}/([^/]+)/{re.escape(cl['slug'])}/([^/]+)/(\d+)/(\d+)",
                    href,
                )
                if not m:
                    continue
                subject = unquote(m.group(1))
                doc_type = unquote(m.group(2))
                category_id = int(m.group(3))
                subject_map.setdefault(subject, {})
                if doc_type not in subject_map[subject]:
                    subject_map[subject][doc_type] = {
                        "category_id": category_id,
                        "pages": 1,
                    }

            # Walk pagination for each (subject, type) to count pages
            for subject, types in subject_map.items():
                for doc_type, info in types.items():
                    cat_id = info["category_id"]
                    page = 1
                    while True:
                        listing_url = (
                            f"{base}/{level_key}/{subject}/{cl['slug']}/{doc_type}/{cat_id}/{page}"
                        )
                        try:
                            time.sleep(0.3)
                            r = s.get(listing_url, timeout=30)
                            r.raise_for_status()
                        except Exception as exc:
                            print(f"[tunitests] listing {listing_url} failed: {exc}")
                            break

                        soup = BeautifulSoup(r.content, "html.parser")
                        has_cards = bool(soup.select("div.card.bg-light"))
                        if not has_cards:
                            info["pages"] = max(1, page - 1)
                            break

                        next_link = soup.find("a", string=re.compile(r"Suivant", re.I))
                        if not next_link:
                            info["pages"] = page
                            break
                        page += 1

            if subject_map:
                level_map[cl["slug"]] = subject_map

        if level_map:
            site_map[level_key] = level_map

    return _save_map("tunitests", site_map)
```

- [ ] **Step 2: Run a quick manual discovery smoke test**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
python - <<'PY'
from plugins.tools.tunisian_devoirs.site_maps import discover_tunitests
print(discover_tunitests())
PY
```

Expected: path to `plugins/tools/tunisian_devoirs/maps/tunitests_map.json` and a non-empty JSON file.

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/tunisian_devoirs/site_maps.py
git commit -m "feat(devoirs): add tunitests discovery"
```

---

## Task 3: Implement BacWeb discovery

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/site_maps.py`

BacWeb structure (verified live):
- DataTables server-side endpoint: `http://bacweb.tn/get_subjects.php`
- Parameters: `annee`, `section`, `matiere`, `type` plus DataTables params (`draw`, `start`, `length`).
- Response JSON has a `data` array; each row contains `sujet` and `corrige` direct PDF URLs.
- Archives 1994-2008 are static `.htm` pages (e.g. `mma.htm`).

For the static map we only need the available years/sections/subjects/types so the runtime scraper can query `get_subjects.php`. We will discover those dimensions by probing the endpoint.

- [ ] **Step 1: Add the bacweb discovery function**

Append to `site_maps.py`:

```python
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
```

- [ ] **Step 2: Run a quick manual discovery smoke test**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
python - <<'PY'
from plugins.tools.tunisian_devoirs.site_maps import discover_bacweb
print(discover_bacweb())
PY
```

Expected: path to `plugins/tools/tunisian_devoirs/maps/bacweb_map.json` with non-empty `years`, `sections`, `subjects`.

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/tunisian_devoirs/site_maps.py
git commit -m "feat(devoirs): add bacweb discovery"
```

---

## Task 4: Implement DevoirPlus discovery

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/site_maps.py`

DevoirPlus is a Supabase-backed SPA. The public anon key and REST endpoints were provided by the user:
- Documents: `https://bfioijvbyiowrrkbtvcs.supabase.co/rest/v1/documents?select=id,title,subject,level,type,year,trimester,section,system,pdf_url,corrected_pdf_url,thumbnail_url,status,views,downloads,created_at&status=in.(published,approved,available)&order=created_at.desc&limit=500`
- Lessons: `https://bfioijvbyiowrrkbtvcs.supabase.co/rest/v1/lessons_reference?select=id,title_fr,level,subject,trimester,status,views,html_url,created_at&status=eq.available`

The map will store the distinct `(level, subject, type)` combinations and the count of documents per combination so the runtime can query the API with filters.

- [ ] **Step 1: Add the devoirplus discovery function**

Append to `site_maps.py`:

```python
_DEVOIRPLUS_SUPABASE_URL = "https://bfioijvbyiowrrkbtvcs.supabase.co"
_DEVOIRPLUS_ANON_KEY = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImJmaW9panZieWlvd3Jya2J0dmNzIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODgzMDQ2NSwiZXhwIjoyMDk0NDA2NDY1fQ.JRTisG_0CvjPZn_TP40pKmu8xt2mevTYwPFBTbbBfN4"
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
```

- [ ] **Step 2: Run a quick manual discovery smoke test**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
python - <<'PY'
from plugins.tools.tunisian_devoirs.site_maps import discover_devoirplus
print(discover_devoirplus())
PY
```

Expected: path to `plugins/tools/tunisian_devoirs/maps/devoirplus_map.json` with non-empty `documents`.

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/tunisian_devoirs/site_maps.py
git commit -m "feat(devoirs): add devoirplus discovery"
```

---

## Task 5: Generate all static maps

**Files:**
- Create: `plugins/tools/tunisian_devoirs/maps/tunitests_map.json`
- Create: `plugins/tools/tunisian_devoirs/maps/bacweb_map.json`
- Create: `plugins/tools/tunisian_devoirs/maps/devoirplus_map.json`

- [ ] **Step 1: Run the discovery script for all three sites**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
python - <<'PY'
from plugins.tools.tunisian_devoirs import site_maps
site_maps.discover_tunitests()
site_maps.discover_bacweb()
site_maps.discover_devoirplus()
print("Discovery complete")
PY
```

- [ ] **Step 2: Verify the JSON files are non-empty**

```bash
ls -lh plugins/tools/tunisian_devoirs/maps/
python - <<'PY'
import json, os
for name in ["tunitests", "bacweb", "devoirplus"]:
    path = f"plugins/tools/tunisian_devoirs/maps/{name}_map.json"
    with open(path) as f:
        data = json.load(f)
    print(name, "top-level keys:", list(data.keys()))
PY
```

- [ ] **Step 3: Commit the generated maps**

```bash
git add plugins/tools/tunisian_devoirs/maps/
git commit -m "feat(devoirs): generate static navigation maps for tunitests, bacweb, devoirplus"
```

---

## Task 6: Load maps in `tunisian_devoirs.py`

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/tunisian_devoirs.py`

Because OpenWebUI loads tool plugins as standalone modules, `site_maps.py` must be imported dynamically from the same directory rather than via a relative import.

- [ ] **Step 1: Add a dynamic loader helper**

Insert near the top of `tunisian_devoirs.py`, after the existing imports:

```python
import importlib.util
import os


def _load_site_maps_module():
    """Dynamically load site_maps.py from the same directory.

    OpenWebUI loads tools as standalone modules, so a plain
    `import site_maps` is unreliable. We load it by path.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location(
        "site_maps", os.path.join(here, "site_maps.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_site_maps = _load_site_maps_module()
load_site_map = _site_maps.load_site_map
_DEVOIRPLUS_SUPABASE_URL = _site_maps._DEVOIRPLUS_SUPABASE_URL
_DEVOIRPLUS_ANON_KEY = _site_maps._DEVOIRPLUS_ANON_KEY
```

- [ ] **Step 2: Load maps in `Tools.__init__`**

Update `Tools.__init__`:

```python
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
```

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/tunisian_devoirs/tunisian_devoirs.py
git commit -m "feat(devoirs): load static maps at tool init"
```

---

## Task 7: Implement `_search_tunitests`

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/tunisian_devoirs.py`

- [ ] **Step 1: Replace the `_search_tunitests` stub**

Replace lines 1672-1674 with:

```python
    def _search_tunitests(self, level: str = "", subject: str = "",
                          doc_type: str = "", keyword: str = "") -> tuple:
        results = []
        errors = []
        base = "https://tunitests.tn"
        site_map = self.site_maps.get("tunitests", {})

        norm_level = self._norm_level(level) if level else ""
        norm_subject = self._norm_subject(subject) if subject else ""
        norm_doc_type = self._norm_doc_type(doc_type) if doc_type else ""

        # Resolve concrete levels
        concrete_levels = self._resolve_levels(level=level)
        if not concrete_levels and norm_level in ("primaire", "base", "secondaire", "bac"):
            concrete_levels = [norm_level]

        for lv in concrete_levels:
            if lv not in site_map:
                continue
            level_data = site_map[lv]
            for class_slug, subjects in level_data.items():
                for subj_key, types in subjects.items():
                    if norm_subject and subj_key != norm_subject:
                        continue
                    for type_key, info in types.items():
                        if norm_doc_type and type_key != norm_doc_type:
                            continue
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
```

- [ ] **Step 2: Commit**

```bash
git add plugins/tools/tunisian_devoirs/tunisian_devoirs.py
git commit -m "feat(devoirs): implement real tunitests search"
```

---

## Task 8: Implement `_search_bacweb`

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/tunisian_devoirs.py`

- [ ] **Step 1: Replace the `_search_bacweb` stub**

Replace lines 1668-1670 with:

```python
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
```

- [ ] **Step 2: Commit**

```bash
git add plugins/tools/tunisian_devoirs/tunisian_devoirs.py
git commit -m "feat(devoirs): implement real bacweb search"
```

---

## Task 9: Implement `_search_devoirplus`

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/tunisian_devoirs.py`

- [ ] **Step 1: Replace the `_search_devoirplus` stub**

Replace lines 1664-1666 with:

```python
    def _search_devoirplus(self, level: str = "", subject: str = "",
                           doc_type: str = "", trimester: str = "",
                           section: str = "", keyword: str = "") -> tuple:
        results = []
        errors = []
        site_map = self.site_maps.get("devoirplus", {})

        norm_level = self._norm_level(level) if level else ""
        norm_subject = self._norm_subject(subject) if subject else ""
        norm_doc_type = self._norm_doc_type(doc_type) if doc_type else ""

        # Map canonical subject to DevoirPlus subject values
        subject_api_map = {
            "maths": "maths",
            "physique": "physique",
            "svt": "svt",
            "informatique": "informatique",
            "technologie": "technologie",
            "histoire-geo": "histoire-geo",
            "anglais": "anglais",
            "francais": "francais",
            "arabe": "arabe",
            "economie-gestion": "economie-gestion",
            "philosophie": "philosophie",
            "pensee-islamique": "pensee-islamique",
            "allemand": "allemand",
            "italien": "italien",
            "espagnol": "espagnol",
        }

        # Map canonical doc_type to DevoirPlus type values
        type_api_map = {
            "devoir": "devoir",
            "série": "serie",
            "serie": "serie",
            "cours": "cours",
            "bac": "bac",
        }

        headers = {
            "apikey": _DEVOIRPLUS_ANON_KEY,
            "Authorization": f"Bearer {_DEVOIRPLUS_ANON_KEY}",
            "accept-profile": "public",
            "Origin": "https://devoirplus.tn",
            "Referer": "https://devoirplus.tn/",
            "Accept": "application/json",
        }

        # Determine which levels to query
        levels_to_try = []
        if norm_level:
            concrete = self._resolve_levels(level=level)
            levels_to_try = concrete
        else:
            levels_to_try = list(site_map.get("documents", {}).keys())

        # Determine subjects to query
        subjects_to_try = []
        if norm_subject:
            subjects_to_try = [subject_api_map.get(norm_subject, norm_subject)]
        else:
            subjects_to_try = list(subject_api_map.values())

        # Determine types to query
        types_to_try = []
        if norm_doc_type:
            types_to_try = [type_api_map.get(norm_doc_type, norm_doc_type)]
        else:
            types_to_try = ["devoir", "serie", "cours", "bac"]

        for lv in levels_to_try:
            for subj in subjects_to_try:
                for dtype in types_to_try:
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
```

- [ ] **Step 2: Commit**

```bash
git add plugins/tools/tunisian_devoirs/tunisian_devoirs.py
git commit -m "feat(devoirs): implement real devoirplus search via Supabase"
```

---

## Task 9.5: Wire the new search methods into `search_devoirs`

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/tunisian_devoirs.py`

The current `search_devoirs` calls the three stubs without arguments. Update those calls to pass the normalized parameters so the new implementations actually receive the user's query.

- [ ] **Step 1: Replace the three stub calls**

Find this block in `search_devoirs`:

```python
        if "devoirplus" in enabled:
            r, e = self._search_devoirplus()
            all_errors.extend(e)

        if "bacweb" in enabled:
            r, e = self._search_bacweb()
            all_errors.extend(e)

        if "tunitests" in enabled:
            r, e = self._search_tunitests()
            all_errors.extend(e)
```

Replace with:

```python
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
```

- [ ] **Step 2: Commit**

```bash
git add plugins/tools/tunisian_devoirs/tunisian_devoirs.py
git commit -m "feat(devoirs): wire devoirplus/bacweb/tunitests into search_devoirs"
```

---

## Task 10: Implement `_extract_download_link`

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/tunisian_devoirs.py`

- [ ] **Step 1: Add the helper method**

Insert after `_make_absolute_url` (around line 593):

```python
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
```

- [ ] **Step 2: Add a public tool method to expose download links**

Insert before the `class Meta:` block (around line 1854):

```python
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
```

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/tunisian_devoirs/tunisian_devoirs.py
git commit -m "feat(devoirs): add download link extraction helper"
```

---

## Task 11: Update `SITE_CAPABILITIES` notes

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/tunisian_devoirs.py`

- [ ] **Step 1: Update the notes for the three activated sites**

Change:
- `bacweb` notes from `"Bac uniquement. HTTP-only (SSL expiré). Stub actuel."` to `"Bac uniquement. API DataTables get_subjects.php."`
- `tunitests` notes from `"Tests interactifs + archives PDF. Stub actuel."` to `"Tests interactifs + archives PDF. Static navigation map."`
- `devoirplus` notes from `"SPA — scraping non supporté. Stub informatif."` to `"Supabase-backed SPA. Public REST API."`

- [ ] **Step 2: Commit**

```bash
git add plugins/tools/tunisian_devoirs/tunisian_devoirs.py
git commit -m "docs(devoirs): update SITE_CAPABILITIES notes for activated sites"
```

---

## Task 12: Update `Valves.enabled_sites` default

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/tunisian_devoirs.py`

- [ ] **Step 1: Enable the three new sites by default**

Change the `enabled_sites` default from:

```python
default=["devoirat", "devoir_tn", "tunisiecollege", "reviserbac"],
```

to:

```python
default=["devoirat", "devoir_tn", "tunisiecollege", "reviserbac", "devoirplus", "bacweb", "tunitests"],
```

Also update the `description` field to remove the "stubs" mention.

- [ ] **Step 2: Commit**

```bash
git add plugins/tools/tunisian_devoirs/tunisian_devoirs.py
git commit -m "feat(devoirs): enable devoirplus, bacweb, tunitests by default"
```

---

## Task 13: Update `test_unit.py`

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/test_unit.py`

- [ ] **Step 1: Replace the `TestStubs` class**

Replace the entire `TestStubs` class (lines 235-255) with:

```python
# ── Map loading ─────────────────────────────────────────────────────

class TestSiteMapLoading:
    def test_maps_loaded_for_new_sites(self, tools):
        assert "tunitests" in tools.site_maps
        assert "bacweb" in tools.site_maps
        assert "devoirplus" in tools.site_maps

    def test_load_site_map_returns_dict(self):
        from site_maps import load_site_map
        assert isinstance(load_site_map("tunitests"), dict)


# ── Download link extraction (mocked) ───────────────────────────────

class TestDownloadLinkExtraction:
    def test_extract_download_link_finds_pdf(self, tools, monkeypatch):
        from unittest.mock import MagicMock

        html = b'<html><body><a href="/files/doc.pdf">Télécharger</a></body></html>'

        def mock_get(url, **kwargs):
            resp = MagicMock()
            resp.raise_for_status = lambda: None
            resp.content = html
            return resp

        monkeypatch.setattr(tools.session, "get", mock_get)
        url = tools._extract_download_link("https://example.com/doc/123")
        assert url == "https://example.com/files/doc.pdf"

    def test_extract_download_link_prefers_pdf_over_docx(self, tools, monkeypatch):
        from unittest.mock import MagicMock

        html = b'<html><body><a href="/files/doc.docx">DOCX</a><a href="/files/doc.pdf">PDF</a></body></html>'

        def mock_get(url, **kwargs):
            resp = MagicMock()
            resp.raise_for_status = lambda: None
            resp.content = html
            return resp

        monkeypatch.setattr(tools.session, "get", mock_get)
        url = tools._extract_download_link("https://example.com/doc/123")
        assert url.endswith(".pdf")

    def test_extract_download_link_empty_url(self, tools):
        assert tools._extract_download_link("") == ""


# ── Activated sites return lists (no stub errors) ──────────────────

class TestActivatedSites:
    def test_devoirplus_returns_list(self, tools):
        # Without network/maps the result may be empty but must be a list
        results, errors = tools._search_devoirplus()
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_bacweb_returns_list(self, tools):
        results, errors = tools._search_bacweb()
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_tunitests_returns_list(self, tools):
        results, errors = tools._search_tunitests()
        assert isinstance(results, list)
        assert isinstance(errors, list)
```

- [ ] **Step 2: Update `TestValves` to expect all 7 sites**

Change the `test_default_valves` assertions from:

```python
assert "devoirat" in tools.valves.enabled_sites
assert "devoir_tn" in tools.valves.enabled_sites
assert "tunisiecollege" in tools.valves.enabled_sites
assert "reviserbac" in tools.valves.enabled_sites
```

to:

```python
for site in ["devoirat", "devoir_tn", "tunisiecollege", "reviserbac", "devoirplus", "bacweb", "tunitests"]:
    assert site in tools.valves.enabled_sites
```

- [ ] **Step 3: Update `TestSearchResponseStructure`**

Update the monkeypatch blocks in `test_search_devoirs_returns_json` and `test_search_devoirs_includes_errors` to also mock the three new methods:

```python
monkeypatch.setattr(tools, "_search_devoirplus", lambda **kw: ([], []))
monkeypatch.setattr(tools, "_search_bacweb", lambda **kw: ([], []))
monkeypatch.setattr(tools, "_search_tunitests", lambda **kw: ([], []))
```

- [ ] **Step 4: Commit**

```bash
git add plugins/tools/tunisian_devoirs/test_unit.py
git commit -m "test(devoirs): update unit tests for activated sites"
```

---

## Task 14: Update `test_integration.py`

**Files:**
- Modify: `plugins/tools/tunisian_devoirs/test_integration.py`

- [ ] **Step 1: Replace `TestStubsBehavior` with real integration tests**

Replace the `TestStubsBehavior` class (lines 313-338) with:

```python
# ── Tests des sites activés (devoirplus, bacweb, tunitests) ──────────

@pytest.mark.integration
class TestActivatedSitesContent:
    """Les sites précédemment stubs doivent maintenant retourner du contenu."""

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_tunitests_returns_content(self, tools):
        """tunitests.tn doit retourner au moins un résultat pour une combinaison valide."""
        caps = SITE_CAPABILITIES["tunitests"]
        found_any = False
        errors = []
        for level in caps["levels"]:
            for subject in caps["subjects"][:5]:
                r, e = tools._search_tunitests(level=level, subject=subject, doc_type="devoir")
                if r:
                    found_any = True
                    for item in r:
                        _assert_valid_result_structure(item, "TuniTests")
                    break
                errors.extend(e)
            if found_any:
                break
        assert found_any, f"tunitests.tn n'a retourné aucun résultat. Erreurs: {errors[:3]}"

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_bacweb_returns_content(self, tools):
        """bacweb.tn doit retourner au moins un sujet Bac."""
        r, e = tools._search_bacweb(level="bac", subject="maths")
        if not r:
            # Try a few subjects/sections before giving up
            for subject in ["physique", "svt", "francais"]:
                r, e = tools._search_bacweb(level="bac", subject=subject)
                if r:
                    break
        assert r, f"bacweb.tn n'a retourné aucun résultat. Erreurs: {e[:3]}"
        for item in r:
            _assert_valid_result_structure(item, "BacWeb")

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_devoirplus_returns_content(self, tools):
        """devoirplus.tn doit retourner au moins un document."""
        caps = SITE_CAPABILITIES["devoirplus"]
        found_any = False
        errors = []
        for level in caps["levels"]:
            for subject in caps["subjects"][:5]:
                r, e = tools._search_devoirplus(level=level, subject=subject, doc_type="devoir")
                if r:
                    found_any = True
                    for item in r:
                        _assert_valid_result_structure(item, "DevoirPlus")
                    break
                errors.extend(e)
            if found_any:
                break
        assert found_any, f"devoirplus.tn n'a retourné aucun résultat. Erreurs: {errors[:3]}"


@pytest.mark.integration
class TestDownloadLinkExtraction:
    """Extraction du lien de téléchargement direct."""

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_extract_download_link_from_tunitests(self, tools):
        """Le premier résultat tunitests doit avoir une page détail extractable."""
        r, _ = tools._search_tunitests(level="6eme-annee-primaire", subject="maths", doc_type="تقييمات")
        assert r, "Aucun résultat tunitests pour le test d'extraction"
        detail_url = r[0]["url"]
        direct = tools._extract_download_link(detail_url)
        assert direct, f"Aucun lien direct trouvé pour {detail_url}"
        assert direct.startswith(("http://", "https://"))
```

- [ ] **Step 2: Add the new sites to `TestPublicAPI.test_search_devoirs_site_filter`**

No change needed unless you want to test `sites=["tunitests"]`; optional.

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/tunisian_devoirs/test_integration.py
git commit -m "test(devoirs): add integration tests for activated sites"
```

---

## Task 15: Create the one-time end-to-end functional test script

**Files:**
- Create: `scripts/test_all_devoirs_sources.py`

This script is temporary and should NOT be committed.

- [ ] **Step 1: Write the script**

```python
#!/usr/bin/env python3
"""One-time exhaustive functional test for all tunisian_devoirs sources.

For every site, for every level/class/subject/type in the static map:
  - fetch the first page of the listing,
  - assert at least one document card is found,
  - for the first document card, fetch its detail page and assert a download link exists.

Run manually; do not commit.
"""

import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "plugins" / "tools" / "tunisian_devoirs"))

from tunisian_devoirs import Tools
from site_maps import load_site_map


REPORT: dict = {}


def record(site: str, key: str, status: str, detail: str = "") -> None:
    REPORT.setdefault(site, []).append({"key": key, "status": status, "detail": detail})


async def test_tunitests(tools: Tools) -> None:
    site_map = load_site_map("tunitests")
    for level, classes in site_map.items():
        for class_slug, subjects in classes.items():
            for subject, types in subjects.items():
                for doc_type, info in types.items():
                    key = f"{level}/{class_slug}/{subject}/{doc_type}"
                    try:
                        r, e = tools._search_tunitests(
                            level=level, subject=subject, doc_type=doc_type
                        )
                        if not r:
                            record("tunitests", key, "FAIL", f"no results; errors={e[:2]}")
                            continue
                        direct = tools._extract_download_link(r[0]["url"])
                        if direct:
                            record("tunitests", key, "OK", f"{len(r)} results; direct={direct}")
                        else:
                            record("tunitests", key, "PARTIAL", f"{len(r)} results; no direct link")
                    except Exception as exc:
                        record("tunitests", key, "ERROR", str(exc))
                    time.sleep(0.3)


async def test_bacweb(tools: Tools) -> None:
    site_map = load_site_map("bacweb")
    years = site_map.get("years", [])[:5]
    sections = list(site_map.get("sections", {}).keys()) or ["m", "s", "e", "t", "l", "p", "i"]
    subjects = list(site_map.get("subjects", {}).keys()) or ["maths", "physique", "svt"]
    for year in years:
        for section in sections:
            for subject in subjects:
                key = f"{year}/{section}/{subject}"
                try:
                    r, e = tools._search_bacweb(level="bac", subject=subject, section=section, year=year)
                    if r:
                        record("bacweb", key, "OK", f"{len(r)} results")
                    else:
                        record("bacweb", key, "FAIL", f"no results; errors={e[:2]}")
                except Exception as exc:
                    record("bacweb", key, "ERROR", str(exc))
                time.sleep(0.3)


async def test_devoirplus(tools: Tools) -> None:
    site_map = load_site_map("devoirplus")
    docs = site_map.get("documents", {})
    for level, subjects in docs.items():
        for subject, types in subjects.items():
            for doc_type in types.keys():
                key = f"{level}/{subject}/{doc_type}"
                try:
                    r, e = tools._search_devoirplus(level=level, subject=subject, doc_type=doc_type)
                    if r:
                        record("devoirplus", key, "OK", f"{len(r)} results")
                    else:
                        record("devoirplus", key, "FAIL", f"no results; errors={e[:2]}")
                except Exception as exc:
                    record("devoirplus", key, "ERROR", str(exc))
                time.sleep(0.2)


async def main() -> None:
    tools = Tools()
    tools.valves.timeout_seconds = 45
    tools.valves.max_results_per_site = 5

    await test_tunitests(tools)
    await test_bacweb(tools)
    await test_devoirplus(tools)

    # Summary
    for site, entries in REPORT.items():
        ok = sum(1 for e in entries if e["status"] == "OK")
        partial = sum(1 for e in entries if e["status"] == "PARTIAL")
        fail = sum(1 for e in entries if e["status"] in ("FAIL", "ERROR"))
        print(f"{site}: OK={ok} PARTIAL={partial} FAIL={fail}")

    with open("/tmp/devoirs_e2e_report.json", "w", encoding="utf-8") as f:
        json.dump(REPORT, f, ensure_ascii=False, indent=2)
    print("Report written to /tmp/devoirs_e2e_report.json")


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: Run the script**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
python scripts/test_all_devoirs_sources.py
```

- [ ] **Step 3: Inspect the report and fix any failures**

```bash
python - <<'PY'
import json
with open("/tmp/devoirs_e2e_report.json") as f:
    report = json.load(f)
for site, entries in report.items():
    failures = [e for e in entries if e["status"] not in ("OK", "PARTIAL")]
    if failures:
        print(f"\n=== {site} failures ({len(failures)}) ===")
        for e in failures[:10]:
            print(e)
PY
```

- [ ] **Step 4: Do NOT commit the script**

Keep `scripts/test_all_devoirs_sources.py` untracked (it is in `doc/` territory; the repo already gitignores `doc/` but `scripts/` is tracked, so do not `git add` it).

---

## Task 16: Run unit and integration tests

**Files:**
- Modify: any failing files

- [ ] **Step 1: Run unit tests**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
pytest plugins/tools/tunisian_devoirs/test_unit.py -v
```

Expected: all unit tests pass.

- [ ] **Step 2: Run integration tests (requires network)**

```bash
pytest plugins/tools/tunisian_devoirs/test_integration.py -v -m integration
```

Expected: all integration tests pass or skip cleanly if no network.

- [ ] **Step 3: Fix any failures and commit**

```bash
git add -A
git commit -m "fix(devoirs): address test failures after activating all sites"
```

---

## Task 17: Final verification

- [ ] **Step 1: Run the full test suite for the plugin**

```bash
cd /home/badreddine/Projects/ankaboot-source/m3llm
pytest plugins/tools/tunisian_devoirs/ -v
```

- [ ] **Step 2: Smoke-test the public API manually**

```bash
python - <<'PY'
import asyncio
import json
from plugins.tools.tunisian_devoirs.tunisian_devoirs import Tools

async def main():
    t = Tools()
    out = await t.search_devoirs(level="6eme-annee-primaire", subject="maths", sites=["tunitests"])
    data = json.loads(out)
    print("total", data["total_results"])
    for r in data["results"][:3]:
        print(r["site"], r["title"], r["url"])

asyncio.run(main())
PY
```

Expected: at least one TuniTests result for 6ème année primaire maths.

- [ ] **Step 3: Commit any final fixes**

```bash
git add -A
git commit -m "test(devoirs): final verification and smoke tests"
```

---

## Self-review checklist

- [ ] **Spec coverage:** Every design requirement has at least one task.
  - Activate 3 stubs → Tasks 7, 8, 9.
  - Static maps → Tasks 2, 3, 4, 5.
  - Direct download links → Task 10.
  - One-time exhaustive test → Task 15.
  - Test updates → Tasks 13, 14.
- [ ] **Placeholder scan:** No "TBD", "TODO", "implement later", or vague steps.
- [ ] **Type consistency:** `_search_*` signatures match their callers in `search_devoirs`.
- [ ] **File paths:** All paths are exact and relative to repo root.

---

## Execution handoff

**Plan complete and saved to `docs/superpowers/plans/2026-06-29-tunisian-devoirs-all-sites.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - Dispatch a fresh subagent per task, review between tasks, fast iteration.

**2. Inline Execution** - Execute tasks in this session using `executing-plans`, batch execution with checkpoints.

**Which approach?**
