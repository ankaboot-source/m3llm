# Illustration Tool Plugin — Design Spec

**Date:** 2026-07-06
**Status:** Approved
**Plugin path:** `plugins/tools/illustration/`

## Purpose

A tool plugin that lets the m3llm model search free online illustration/photo databases by keywords. Used by the pedagogue to encourage learners, illustrate concepts, enrich worksheets, and by m3llm generally to humanize exchanges. Returns direct image URLs (no downloads), with description, collection, content type, license, and author.

## Public API

One async method on `class Tools`:

```python
async def search_illustrations(self, keywords: str, content_type: str = "all") -> str:
    """Search free online illustration/photo databases by keywords.
    Returns JSON array of results with direct image URLs, description, collection,
    content_type, license, and author. Use to illustrate concepts, encourage learners,
    or humanize exchanges.
    content_type: "all" | "illustration" | "sticker" | "photo"
    """
```

### Return shape

Success — JSON array string:
```json
[{
  "url": "https://cdn.undraw.co/illustration/working.svg",
  "thumbnail": "https://cdn.undraw.co/illustration/working.svg",
  "description": "Person working at a desk",
  "collection": "undraw",
  "content_type": "illustration",
  "license": "free, no attribution",
  "author": "unDraw"
}]
```

Failure — JSON string: `{"error": "..."}` (the global `error_handler` filter auto-translates to bilingual FR/AR).

## Valves

| Valve | Type | Default | Purpose |
|---|---|---|---|
| `max_results_per_provider` | int | 5 | Cap results per source |
| `timeout` | int | 15 | HTTP timeout (seconds) |
| `brand_color` | str | `#4a3a30` | Deep Mocha — reserved for future URL-color providers |

## Providers (v1 — no API key required)

### content_type="illustration"

**undraw.co**
- API: `GET https://undraw.co/api/illustrations?page=N` → `{"illustrations":[{title,slug,image,tags}], "nextPage":N}`
- Paginate pages 1..N until `nextPage` is null or max_results reached.
- Filter by keywords against `title` + `tags` (case-insensitive substring).
- Direct SVG URL: `https://cdn.undraw.co/illustration/<slug>.svg` (hotlinkable, no recolor — direct link only per user decision).
- License: free commercial, no attribution.
- Collection label: `undraw`. Author: `unDraw`. content_type: `illustration`.

**inkscape.org/gallery**
- API: `GET https://inkscape.org/gallery/=artwork/json/?q=<query>` → `{"items":[{id, name, author, type, license, summary, tags, links:{file,html,json}, icon}]}`
- Filter: `license != "(C)"` to exclude copyrighted.
- Direct asset URL: `links.file` (hotlinkable SVG/PNG/JPEG).
- License: from `license` field. Collection: `inkscape`. Author: from `author`. content_type: `illustration`.

### content_type="sticker"

**illlustrations.co**
- No API. Scrape homepage HTML for item slugs/links.
- Per-item page `/<id>/` contains SVG/PNG download links (hotlinkable).
- ~120 items, small curated catalog. Filter by keywords against item titles.
- License: free. Collection: `illlustrations`. content_type: `sticker`.

**libreclipart.org**
- No API. Scrape paginated browse `GET /?cd=1&page=N` (CC0 filter `cd=1`).
- Extract `<img>` src + permalink from result cards.
- Small catalog. Filter by keywords against titles.
- License: CC0. Collection: `libreclipart`. content_type: `sticker`.

### content_type="photo"

**openverse.org**
- API: `GET https://api.openverse.org/v1/images/?q=<query>&page_size=20&page=1` → `{results:[{id, title, url, thumbnail, creator, creator_url, license, license_version, license_url, provider, source, tags, attribution, foreign_landing_url}]}`
- No key, no login. Rate limit: 20 req/min burst, 200/day sustained.
- `url` = direct hotlinkable image URL; `thumbnail` = thumb URL.
- License: from `license` + `license_version`. Collection: `openverse`. Author: `creator`. content_type: `photo`.
- Pre-built `attribution` field included when present.

**isorepublic.com**
- No API. Scrape `GET https://isorepublic.com/?s=<query>&post_type=photo_post`.
- 2-step: scrape search results for `<img class="lazyload" data-src="...">` thumbnail → follow post permalink → extract full-size image URL.
- ~7,000 CC0 photos. Filter by keywords via search query.
- License: CC0. Collection: `isorepublic`. content_type: `photo`.

### content_type="all"

Query all six providers in sequence (illustration + sticker + photo), merge results, cap at `max_results_per_provider` each.

## Error handling

- Per-provider failures are non-fatal: catch `requests.RequestException`, log to stderr, skip that provider, continue with others.
- If ALL providers fail, return `{"error": "No illustration sources available. Check network connectivity."}`.
- HTTP 429 (rate limit) on openverse: skip gracefully, do not retry.
- Malformed JSON/HTML from a provider: skip that provider.

## Dependencies

`requests`, `beautifulsoup4`, `pydantic` — all already in project deps.

## Files

| File | Purpose |
|---|---|
| `plugins/tools/illustration/illustration.py` | `Tools` class + `search_illustrations` |
| `plugins/tools/illustration/__init__.py` | `from .illustration import Tools` + `__all__` |
| `plugins/tools/illustration/test_unit.py` | Mocked HTTP tests (unit) |
| `plugins/tools/illustration/test_integration.py` | Real API calls (integration, auto-marked) |
| `plugins/tools/illustration/conftest.py` | Copy from scisearch (auto-mark integration) |
| `scripts/sync_plugins.py` | Add `"illustration"` to `M3LLM_REQUIRED_TOOL_IDS` |

## Out of scope (v1.1+)

- icons8 illustrations (needs `icons8_api_key` valve)
- Flickr (needs `flickr_api_key` + commercial approval)
- lummi.ai (needs `lummi_api_key` valve)
- storyset, blush.design, pixels.market, magnific.com (no free API / paid only)
- pdimagearchive.org (needs headless browser)
- On-the-fly SVG recoloring for undraw (user chose direct links only)