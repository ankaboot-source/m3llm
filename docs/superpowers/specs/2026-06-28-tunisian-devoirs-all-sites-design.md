# Design: Activate all 7 homework sites in `tunisian_devoirs`

## Context

The `tunisian_devoirs` OpenWebUI tool currently returns real results for 4 sources (`devoirat.net`, `devoir.tn`, `tunisiecollege.net`, `reviserbac.tn`) and stubs for 3 others (`devoirplus.com`, `bacweb.tn`, `tunitests.tn`).

Goal: make **all 7 sites** usable, and make **every DOCX/PDF document** reachable on demand.

## Objective

- Activate the 3 stub sources.
- Keep the 4 existing sources working.
- Provide a direct download link when a user selects a document.
- Run a one-time end-to-end functional test across all classes / subjects / document types on all sites to validate scraping and build a static navigation map.

## Sites

| Site | Status |
|---|---|
| devoirat.net | active |
| devoir.tn | active |
| tunisiecollege.net | active |
| reviserbac.tn | active |
| devoirplus.com | stub → active |
| bacweb.tn | stub → active |
| tunitests.tn | stub → active |

## Architecture

```
plugins/tools/tunisian_devoirs/
├── tunisian_devoirs.py          # existing tool, updated
├── site_maps.py                 # NEW: discovery helpers + map loader
├── maps/                        # NEW: generated JSON maps
│   ├── devoirat_map.json
│   ├── devoir_tn_map.json
│   ├── tunisiecollege_map.json
│   ├── reviserbac_map.json
│   ├── devoirplus_map.json
│   ├── bacweb_map.json
│   └── tunitests_map.json
├── test_unit.py                 # updated
└── test_integration.py          # updated
```

### Components

1. **`site_maps.py`**
   - One discovery function per site: `_discover_<site>(session)`.
   - Each function scrapes the site once, top-down:
     - levels → classes → subjects → document types → `category_id` + page count.
   - Writes the result to `maps/<site>_map.json`.
   - Exposes `load_site_map(site)` used by the tool.

2. **`maps/<site>_map.json`**
   - Static navigation map.
   - Allows the tool to build listing URLs directly without re-crawling navigation pages.

3. **`tunisian_devoirs.py`**
   - On `Tools.__init__`, load all maps.
   - `search_devoirs()` uses the map to pick the right source and build the listing URL.
   - `_extract_download_link(session, document_page_url)` scrapes a document detail page and returns the direct PDF/DOCX URL.

## Map JSON structure

```json
{
  "primaire": {
    "6ème-année-primaire": {
      "الرياضيات": {
        "تقييمات": {"category_id": 22, "pages": 3},
        "فرض": {"category_id": 23, "pages": 5}
      }
    }
  },
  "base": { ... },
  "secondaire": { ... },
  "bac": { ... }
}
```

Keys are normalized to lower-case Arabic/French slugs used by each site. Values keep the original site identifiers needed to build URLs.

## Discovery process (one-time)

For each site:

1. Fetch the level landing page (e.g. `/Niveaux/primaire/1` for tunitests).
2. Extract class cards/links.
3. For each class, fetch the class page and extract subject links.
4. For each subject, extract document-type links and `category_id`.
5. For each `category_id`, walk pagination until no "Suivant" link to record `pages`.
6. Save map.

The discovery script is run once during this task and committed with the maps.

## Search flow at runtime

1. User provides level, class, subject, document type.
2. Tool normalizes inputs and looks up the matching entry in the site map.
3. If found, build the listing URL and fetch page 1 (and further pages if needed).
4. Parse document cards: title, thumbnail, document page URL.
5. Return a list of results.
6. When the user asks for a specific document, call `_extract_download_link()` on the document page and return the direct PDF/DOCX URL.

## Download link extraction

Each document detail page contains one or more anchors pointing to a `.pdf`, `.docx`, `.doc`, or `.zip` file. `_extract_download_link()`:

1. Fetches the document page.
2. Looks for `a[href$=".pdf"]` first, then `.docx`, `.doc`, `.zip`.
3. Resolves relative URLs to absolute.
4. Returns the first match, or an error routed through `error_handler`.

## Error handling

All user-facing errors route through `plugins/functions/error_handler/error_handler.py`. Internal errors during discovery are logged but do not block the whole process; a partial map is saved and missing entries are reported.

## Testing

### One-time functional test

A script `scripts/test_all_devoirs_sources.py` (temporary, not committed) will:

1. For every site, for every level/class/subject/type in the generated map:
   - Fetch the first page of the listing.
   - Assert that at least one document card is found.
   - For the first document card, fetch its detail page and assert a download link exists.
2. Run with delays and retries to avoid rate-limiting.
3. Produce a report of failures per site/class/subject/type.

### Unit / integration tests

- `test_unit.py`: update stub assertions to real behavior for the 3 newly activated sites.
- `test_integration.py`: add end-to-end tests for at least one class/subject/type per newly activated site.

## Risks & evolutivity

- Site structure changes break the map. Mitigation: discovery functions are kept in `site_maps.py`; re-running them regenerates the maps.
- Rate-limiting during discovery. Mitigation: delays, retries, and optional session throttling.
- Large map files. Mitigation: maps are JSON, compact, and only navigation metadata (no document list).

## Open questions resolved

- Scope: all 7 existing sites.
- Availability: provide direct download link on demand, do not host files.
- Test: one-time exhaustive functional test to validate scraping and build maps.
