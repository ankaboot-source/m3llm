# Source URLs for Tunisian News Tool Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ensure every article returned by the `tunisian_news` tool carries a direct, relevant URL to the original publication site, and update the system prompt skill instructions so the assistant always includes the source URL when citing news.

**Architecture:** The plugin already stores `url` per article from RSS/scrapers, but the scraper sometimes builds relative URLs and the system prompt does not explicitly instruct the model to surface source links. We will make URLs absolute and prominent in the JSON output, add a dedicated `source_url` top-level field for the publisher's homepage, and update `SYSTEM_PROMPT.md` so the assistant is required to cite the original source URL for each news item.

**Tech Stack:** Python 3.9+, `feedparser`, `requests`, `beautifulsoup4`, pydantic, pytest.

---

## File Structure

- **Modify:** `plugins/tools/tunisian_news/tunisian_news.py`
  - `_parse_rss`, `_parse_rss_manual`, `_parse_scraper`, `_parse_instagram`: ensure every article `url` is absolute and valid-looking.
  - `_fetch_source`: add `source_url` (publisher homepage) and `source_favicon` to each article.
  - `get_news` / `get_news_by_source` / `search_news`: keep the fields in returned JSON.
- **Modify:** `plugins/tools/tunisian_news/tests/test_unit.py`
  - Add assertions that every returned article has a non-empty `url` and a `source_url`.
  - Add a unit test for `_resolve_url` helper covering relative links and malformed input.
- **Modify:** `config/SYSTEM_PROMPT.md`
  - In the **news** section, add an explicit rule: every news item in the response must include the original article URL (`url`) and the source name; never present news without attribution.

---

## Task 1: Add URL resolution helper and ensure absolute article URLs

**Files:**
- Modify: `plugins/tools/tunisian_news/tunisian_news.py:25-45` (add helper near existing helpers)
- Modify: `plugins/tools/tunisian_news/tunisian_news.py:539-670` (`_parse_rss` / `_parse_rss_manual`)
- Modify: `plugins/tools/tunisian_news/tunisian_news.py:671-720` (`_parse_scraper`)
- Modify: `plugins/tools/tunisian_news/tunisian_news.py:725-757` (`_parse_instagram`)
- Test: `plugins/tools/tunisian_news/tests/test_unit.py`

- [ ] **Step 1: Write the failing test for URL resolution**

```python
def test_resolve_url_makes_relative_absolute():
    tools = Tools()
    assert tools._resolve_url("/article/1", "https://example.com/") == "https://example.com/article/1"
    assert tools._resolve_url("article/1", "https://example.com/news") == "https://example.com/news/article/1"
    assert tools._resolve_url("https://other.com/1", "https://example.com/") == "https://other.com/1"
    assert tools._resolve_url("", "https://example.com/") == ""
    assert tools._resolve_url("mailto:x@y.com", "https://example.com/") == ""
```

Run: `pytest plugins/tools/tunisian_news/tests/test_unit.py::test_resolve_url_makes_relative_absolute -v`
Expected: FAIL with `AttributeError: 'Tools' object has no attribute '_resolve_url'`

- [ ] **Step 2: Implement `_resolve_url` helper**

Insert after `clean_html_entities` in `plugins/tools/tunisian_news/tunisian_news.py`:

```python
from urllib.parse import urljoin, urlparse

def _resolve_url(self, link: str, base_url: str) -> str:
    if not link:
        return ""
    link = link.strip()
    # Reject non-http schemes
    if urlparse(link).scheme not in ("", "http", "https"):
        return ""
    absolute = urljoin(base_url, link)
    parsed = urlparse(absolute)
    if parsed.scheme not in ("http", "https"):
        return ""
    return absolute
```

- [ ] **Step 3: Apply helper in `_parse_rss` and `_parse_rss_manual`**

In `_parse_rss`, change:
```python
"url": entry.get("link", ""),
```
to:
```python
"url": self._resolve_url(entry.get("link", ""), url),
```

In `_parse_rss_manual`, change:
```python
"url": link_text,
```
to:
```python
"url": self._resolve_url(link_text, url),
```

- [ ] **Step 4: Apply helper in `_parse_scraper`**

Change:
```python
"url": link if link.startswith("http") else url + link,
```
to:
```python
"url": self._resolve_url(link, url),
```

- [ ] **Step 5: Apply helper in `_parse_instagram`**

Change:
```python
"url": url,
```
to:
```python
"url": self._resolve_url("/", url),
```

- [ ] **Step 6: Run tests**

Run: `pytest plugins/tools/tunisian_news/tests/test_unit.py::test_resolve_url_makes_relative_absolute -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add plugins/tools/tunisian_news/tunisian_news.py plugins/tools/tunisian_news/tests/test_unit.py
git commit -m "feat(news): resolve article URLs to absolute source links"
```

---

## Task 2: Add publisher homepage (`source_url`) to each article

**Files:**
- Modify: `plugins/tools/tunisian_news/tunisian_news.py:758-800` (`_fetch_source`)
- Test: `plugins/tools/tunisian_news/tests/test_unit.py`

- [ ] **Step 1: Write the failing test for source_url presence**

Add after `test_get_news_by_source_valid_source`:

```python
def test_get_news_by_source_includes_source_url(self):
    import asyncio, json
    result = asyncio.run(self.tools.get_news_by_source("tekiano"))
    data = json.loads(result)
    assert "articles" in data
    for article in data["articles"]:
        assert article.get("source_url"), "Each article must have a source_url"
        assert article.get("url"), "Each article must have a url"
```

Run: `pytest plugins/tools/tunisian_news/tests/test_unit.py::test_get_news_by_source_includes_source_url -v`
Expected: FAIL with `KeyError: 'source_url'`

- [ ] **Step 2: Add source_url to articles in `_fetch_source`**

In `_fetch_source`, after the loop that adds `scope` and `language`:

```python
        homepage = source_config.get("url", "")
        for a in articles:
            a['scope'] = scope
            a['language'] = language
            a['source_url'] = homepage
            a['source_favicon'] = f"https://favicon.shopeer.com/{homepage.rstrip('/')}" if homepage else ""
            # Force sport category for kawarji (dedicated sports site)
            if 'kawarji' in source_key.lower():
                a['category'] = 'sport'
```

- [ ] **Step 3: Run tests**

Run: `pytest plugins/tools/tunisian_news/tests/test_unit.py::test_get_news_by_source_includes_source_url -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add plugins/tools/tunisian_news/tunisian_news.py plugins/tools/tunisian_news/tests/test_unit.py
git commit -m "feat(news): add publisher homepage and favicon to each article"
```

---

## Task 3: Update system prompt to require source attribution

**Files:**
- Modify: `config/SYSTEM_PROMPT.md:32-38`

- [ ] **Step 1: Update the news section**

Replace the existing news section:

```markdown
**news — Actualités tunisiennes et internationales**
- TOUJOURS utiliser cet outil pour les news, jamais search_web.
- `search_news(query, scope, ...)` : recherche par mot-clé (méthode à privilégier pour un sujet précis).
- `get_news(scope, max_articles, include_categories, exclude_categories, older_than)` : actualités générales. scope = "tunisie"|"international"|"both". Catégories : "politique", "economie", "sport", "culture", "societe", "technologie", "international", "autres". older_than = "today"|"yesterday"|"week"|"month"|"lastNdays".
- `get_tunisia_news(...)` / `get_international_news(...)` : raccourcis scope.
- `get_news_by_source(source_name, ...)` : par source (ex: "Tekiano", "La Presse", "Shems FM").
- Filtre directement avec les paramètres — ne récupère jamais tout pour filtrer après.
```

With:

```markdown
**news — Actualités tunisiennes et internationales**
- TOUJOURS utiliser cet outil pour les news, jamais search_web.
- `search_news(query, scope, ...)` : recherche par mot-clé (méthode à privilégier pour un sujet précis).
- `get_news(scope, max_articles, include_categories, exclude_categories, older_than)` : actualités générales. scope = "tunisie"|"international"|"both". Catégories : "politique", "economie", "sport", "culture", "societe", "technologie", "international", "autres". older_than = "today"|"yesterday"|"week"|"month"|"lastNdays".
- `get_tunisia_news(...)` / `get_international_news(...)` : raccourcis scope.
- `get_news_by_source(source_name, ...)` : par source (ex: "Tekiano", "La Presse", "Shems FM").
- Filtre directement avec les paramètres — ne récupère jamais tout pour filtrer après.
- **Attribution obligatoire :** pour chaque article cité, indique la source (nom du site) et le lien original (`url`). Ne présente jamais une information journalistique sans sa source. Respecte le travail journalistique.
```

- [ ] **Step 2: Commit**

```bash
git add config/SYSTEM_PROMPT.md
git commit -m "docs(prompt): require source attribution for every news item"
```

---

## Task 4: Add integration-level assertion that all endpoints return attributed articles

**Files:**
- Modify: `plugins/tools/tunisian_news/tests/test_unit.py`

- [ ] **Step 1: Write a test covering all news endpoints**

Add:

```python
@pytest.mark.parametrize("method", [
    "get_tunisia_news",
    "get_international_news",
    "get_all_news",
])
def test_all_news_endpoints_return_attributed_articles(method):
    import asyncio, json
    tools = Tools()
    result = asyncio.run(getattr(tools, method)())
    data = json.loads(result)
    for article in data.get("articles", []):
        assert article.get("url"), f"Missing url in {method}"
        assert article.get("source_url"), f"Missing source_url in {method}"
        assert article.get("source"), f"Missing source in {method}"
```

- [ ] **Step 2: Run tests**

Run: `pytest plugins/tools/tunisian_news/tests/test_unit.py -v`
Expected: All tests PASS (network-dependent tests may fail in offline environments; verify with live sources or mark flaky tests).

- [ ] **Step 3: Commit**

```bash
git add plugins/tools/tunisian_news/tests/test_unit.py
git commit -m "test(news): assert all endpoints return attributed articles"
```

---

## Self-Review

1. **Spec coverage:**
   - Absolute article URLs → Task 1.
   - Publisher homepage / source URL → Task 2.
   - System prompt instructs assistant to cite source URL → Task 3.
   - Tests verify attribution → Task 4.
2. **Placeholder scan:** No TODO/TBD; all code shown.
3. **Type consistency:** `_resolve_url(self, link: str, base_url: str) -> str` used consistently.

