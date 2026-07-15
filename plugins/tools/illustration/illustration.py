"""
title: Illustration
author: Badreddine
description: Search online illustration/photo databases by keywords (undraw, inkscape gallery, illlustrations.co, libreclipart, iconify, wikimedia, openverse, isorepublic, searxng). Returns direct image URLs with description, collection, content type, license, and author. Used by the pedagogue to encourage learners, illustrate concepts, enrich worksheets, or by m3llm to humanize exchanges. No downloads — direct hotlinks only.
requirements: curl_cffi, beautifulsoup4
version: 1.0.0
"""

import asyncio
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Any, Optional
from urllib.parse import quote

from curl_cffi import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field


# Dedicated thread pool for parallel HTTP fan-out (IsoRepublic tag/media fetches).
# Bounded to avoid overwhelming the event loop's default executor on large fan-outs.
_ISO_POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="isorepublic")


# Provider endpoints
UNDRAW_API = "https://undraw.co/api/search"
UNDRAW_CDN = "https://cdn.undraw.co/illustration"
INKSCAPE_GALLERY_API = "https://inkscape.org/gallery/=artwork/json/"
OPENVERSE_API = "https://api.openverse.org/v1/images/"
ISOREPUBLIC_API = "https://isorepublic.com/wp-json/wp/v2"
ILLLUSTRACTIONS_HOME = "https://illlustrations.co/"
LIBRECLIPART_BROWSE = "https://libreclipart.org/"
ICONIFY_API = "https://api.iconify.design/search"
ICONIFY_CDN = "https://api.iconify.design"
WIKIMEDIA_API = "https://commons.wikimedia.org/w/api.php"
SEARXNG_API = "http://searxng:8080/search"

# Brand color (Deep Mocha) — reserved for future URL-color providers
BRAND_COLOR = "#4a3a30"

# Presentation instruction attached to every successful response so the model
# actually uses the returned image URLs instead of silently discarding them.
# Mirrors the _instruction / PRESENTATION_INSTRUCTION pattern used by
# tunisian_news, chitranj, and tunisian_ads.
PRESENTATION_INSTRUCTION = (
    "Les images retournées dans 'results' DOIVENT être affichées dans ta réponse. "
    "Pour CHAQUE image pertinente (3-5 max), insère-la en Markdown : "
    "`![description](url)` si url est disponible, sinon `![description](vector)`. "
    "JAMAIS d'URL sans l'afficher en image Markdown. JAMAIS ignorer les résultats. "
    "Crédite l'auteur et la licence quand disponibles : `© Auteur — licence`. "
    "Si les résultats ne sont pas pertinents, dis-le explicitement au lieu de les cacher."
)

# Content type groups
ILLUSTRATION_PROVIDERS = ["undraw", "inkscape"]
STICKER_PROVIDERS = ["illlustrations", "libreclipart", "iconify", "wikimedia"]
PHOTO_PROVIDERS = ["openverse", "isorepublic", "searxng"]


def _short_license(raw: str) -> str:
    """Normalize a license string to an ultra-short tag.
    Returns one of: cc0, cc-by, cc-by-sa, cc-by-nc, mit, apache, "" (public domain → empty), ©.
    Unknown / empty / copyrighted → © (the dedicated copyright character U+00A9).
    Public domain → "" (no tag — redundant to display).
    """
    if not raw:
        return "©"
    s = raw.strip().lower()
    if not s or s in ("unknown", "varies", "varies (web)"):
        return "©"
    if "public domain" in s or s == "pd":
        return ""
    if "cc0" in s or "cc-0" in s:
        return "cc0"
    if "cc-by-nc" in s or "cc by nc" in s or "by-nc" in s:
        return "cc-by-nc"
    if "cc-by-sa" in s or "cc by sa" in s or "by-sa" in s:
        return "cc-by-sa"
    if "cc-by" in s or "cc by" in s or "by-" in s or s.startswith("cc"):
        return "cc-by"
    if "mit" in s:
        return "mit"
    if "apache" in s:
        return "apache"
    if "free commercial no attribution" in s or "free (cc0-like)" in s:
        return "cc0"
    if "free" in s and "commercial" not in s:
        # ambiguous "free" → conservative default
        return "©"
    return "©"


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        # curl_cffi Session accepts `impersonate` to send real browser TLS fingerprint
        # + headers, bypassing Cloudflare / anti-bot on providers like isorepublic.
        # We still set a User-Agent in session.headers for visibility and to satisfy
        # the test contract; curl_cffi will use its own Chrome UA on the wire when
        # impersonate is set.
        self.session = requests.Session(impersonate="chrome120")
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/html, */*",
        })

    class Valves(BaseModel):
        max_results_per_provider: int = Field(
            default=5,
            description="Maximum number of results to return per provider"
        )
        timeout: int = Field(
            default=15,
            description="HTTP request timeout in seconds"
        )
        brand_color: str = Field(
            default="#4a3a30",
            description="Brand color hex (Deep Mocha) for future URL-color providers"
        )
        searxng_url: str = Field(
            default="http://searxng:8080",
            description="Base URL of the self-hosted SearXNG instance"
        )
        searxng_engines: str = Field(
            default="bing images,duckduckgo images,brave.images",
            description="Comma-separated SearXNG image engine names"
        )

    # ------------------------------------------------------------------
    # Public tool method
    # ------------------------------------------------------------------
    async def search_illustrations(self, keywords: str, content_type: str = "all") -> str:
        """Search online illustration/photo databases by keywords.
        Returns a JSON object: {"results": [{url, vector, thumbnail, description,
        collection, content_type, license, author}], "_instruction": "..."}.
        The `_instruction` field tells you HOW to present the images — you MUST
        display them in your answer as Markdown images, never discard them.
        On error returns {"error": "..."}. On too many keywords (>3), a
        `_keyword_warning` field is added (shorter keywords return more results).
        content_type: "all" (default) | "illustration" | "sticker" | "photo".
        """
        keywords = (keywords or "").strip()
        if not keywords:
            return json.dumps({"error": "keywords are required"}, ensure_ascii=False)

        # Keyword precision rule (from the illustration skill): 1-3 words max.
        # Warn (don't block) when the caller exceeds this — the model often
        # over-specifies, which yields zero results from the providers.
        word_count = len(keywords.split())
        keyword_warning = None
        if word_count > 3:
            keyword_warning = (
                f"keywords has {word_count} words — recommended max is 3. "
                "Shorter, more precise keywords (1-2 words in English) return "
                "far more results. Consider retrying with fewer words."
            )
            print(f"[illustration] {keyword_warning}", file=sys.stderr)

        ct = (content_type or "all").strip().lower()
        valid_types = {"all", "illustration", "sticker", "photo"}
        if ct not in valid_types:
            return json.dumps(
                {"error": f"content_type must be one of {sorted(valid_types)}"},
                ensure_ascii=False,
            )

        providers: List[str] = []
        if ct in ("all", "illustration"):
            providers.extend(ILLUSTRATION_PROVIDERS)
        if ct in ("all", "sticker"):
            providers.extend(STICKER_PROVIDERS)
        if ct in ("all", "photo"):
            providers.extend(PHOTO_PROVIDERS)

        results: List[Dict[str, Any]] = []
        errors: List[str] = []

        # Run each provider in parallel via the default executor. The provider
        # methods themselves stay synchronous (they use blocking HTTP), so we
        # offload them to threads. This turns the worst-case latency from
        # 6 × timeout into roughly max(timeout) (or skip-unreachable, in the
        # case of inkscape.org which has been offline).
        def _call_provider(name: str, kw: str):
            try:
                handler = getattr(self, f"_search_{name}")
                return name, handler(kw), None
            except requests.RequestsError as exc:
                return name, [], f"{name}: network error ({exc.__class__.__name__})"
            except Exception as exc:  # noqa: BLE001
                return name, [], f"{name}: {exc.__class__.__name__}: {exc}"

        loop = asyncio.get_event_loop()
        futures = [loop.run_in_executor(None, _call_provider, p, keywords) for p in providers]
        # Cap total wait time: return partial results from fast providers
        # without waiting for a hung provider to hit its own HTTP timeout.
        done, pending = await asyncio.wait(
            futures, timeout=self.valves.timeout, return_when=asyncio.ALL_COMPLETED
        )
        for f in pending:
            f.cancel()
        for f in done:
            if f.cancelled():
                continue
            try:
                name, items, err = f.result()
            except Exception:
                continue
            if err:
                errors.append(err)
                print(f"[illustration] {err}", file=sys.stderr)
            else:
                results.extend(items)

        if not results:
            detail = "; ".join(errors) if errors else "no matches"
            return json.dumps(
                {"error": f"No illustrations found. {detail}"},
                ensure_ascii=False,
            )

        response: Dict[str, Any] = {
            "results": results,
            "_instruction": PRESENTATION_INSTRUCTION,
        }
        if keyword_warning:
            response["_keyword_warning"] = keyword_warning
        return json.dumps(response, ensure_ascii=False, indent=2)

    # ------------------------------------------------------------------
    # Provider: undraw.co (illustrations)
    # ------------------------------------------------------------------
    def _search_undraw(self, keywords: str) -> List[Dict[str, Any]]:
        """Search unDraw via the /api/search endpoint.

        Endpoint: GET https://undraw.co/api/search?q=<keywords>
        Response shape: {"results": [{"_id", "title", "newSlug", "media": "<cdn svg url>"}]}
        Note: query param is `q` (not `query` — using `query` returns 400).
        """
        try:
            resp = self.session.get(
                UNDRAW_API,
                params={"q": keywords},
                timeout=self.valves.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestsError:
            return []

        results: List[Dict[str, Any]] = []
        for r in (data.get("results") or [])[: self.valves.max_results_per_provider]:
            url = (r.get("media") or "").strip()
            title = (r.get("title") or "").strip()
            # `newSlug` is kept in case future code needs the slug itself.
            _slug = (r.get("newSlug") or "").strip()
            if not url:
                continue
            results.append({
                "url": None,
                "vector": url,
                "thumbnail": url,
                "description": title,
                "collection": "undraw",
                "content_type": "illustration",
                "license": "cc0",
                "author": "undraw",
            })
        return results

    # ------------------------------------------------------------------
    # Provider: inkscape.org/gallery (illustrations)
    # ------------------------------------------------------------------
    def _search_inkscape(self, keywords: str) -> List[Dict[str, Any]]:
        resp = self.session.get(
            INKSCAPE_GALLERY_API,
            params={"q": keywords},
            timeout=self.valves.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        items = data.get("items", [])
        out: List[Dict[str, Any]] = []

        for item in items:
            lic = (item.get("license") or "").strip()
            links = item.get("links") or {}
            file_url = links.get("file")
            if not file_url:
                continue
            name = (item.get("name") or "").strip()
            is_svg = file_url.lower().endswith(".svg")
            out.append({
                "url": None if is_svg else file_url,
                "vector": file_url if is_svg else None,
                "thumbnail": item.get("icon") or file_url,
                "description": name,
                "collection": "inkscape",
                "content_type": "illustration",
                "license": _short_license(lic),
                "author": (item.get("author") or "").strip() or "Inkscape community",
            })
            if len(out) >= self.valves.max_results_per_provider:
                break

        return out

    # ------------------------------------------------------------------
    # Provider: illlustrations.co (stickers)
    # ------------------------------------------------------------------
    # All ~314 illustrations are listed on the homepage. Each item is exposed
    # as an <a href="/static/<hash>/<NNN>-<slug>.svg"> link; the slug encodes
    # the title (e.g. `130-covid-virus.svg` → "Covid Virus"). The PNG variant
    # sits at the same path with a .png extension.
    _ILLLUSTRATIONS_SVG_RE = re.compile(
        r"^/static/[a-f0-9]+/\d+-[a-z0-9-]+\.svg$"
    )

    def _search_illlustrations(self, keywords: str) -> List[Dict[str, Any]]:
        kw_lower = keywords.lower()
        terms = [t for t in re.split(r"[\s,]+", kw_lower) if t]
        try:
            resp = self.session.get(
                ILLLUSTRACTIONS_HOME, timeout=self.valves.timeout
            )
            resp.raise_for_status()
        except requests.RequestsError:
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        out: List[Dict[str, Any]] = []
        seen: set[str] = set()

        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            if not isinstance(href, str):
                continue
            if not self._ILLLUSTRATIONS_SVG_RE.match(href):
                continue
            if href in seen:
                continue
            seen.add(href)
            # Filename: "<NNN>-<slug>.svg" → title = title-cased slug
            filename = href.rsplit("/", 1)[-1]  # e.g. "130-covid-virus.svg"
            stem = filename[:-4]  # strip ".svg"
            slug = re.sub(r"^\d+-", "", stem)  # strip leading "NNN-"
            title = slug.replace("-", " ").strip().title()

            haystack = title.lower()
            if terms and not any(t in haystack for t in terms):
                continue

            svg_url = f"https://illlustrations.co{href}"
            png_url = svg_url[:-4] + ".png"  # PNG variant at same path
            out.append({
                "url": png_url,
                "vector": svg_url,
                "thumbnail": png_url,
                "description": title,
                "collection": "illlustrations.co",
                "content_type": "sticker",
                "license": "cc0",
                "author": "illlustrations.co",
            })
            if len(out) >= self.valves.max_results_per_provider:
                break

        return out

    # ------------------------------------------------------------------
    # Provider: libreclipart.org (stickers)
    # ------------------------------------------------------------------
    # The browse endpoint ignores `?q=` and `?page=`, so we scrape page 1
    # of the gallery and filter by keyword against each image's alt text.
    # The CDN thumbnail at lt-next.sfo3.digitaloceanspaces.com is hotlinkable.
    def _search_libreclipart(self, keywords: str) -> List[Dict[str, Any]]:
        kw_lower = keywords.lower()
        terms = [t for t in re.split(r"[\s,]+", kw_lower) if t]
        out: List[Dict[str, Any]] = []
        cap = self.valves.max_results_per_provider
        seen: set[str] = set()

        try:
            resp = self.session.get(
                LIBRECLIPART_BROWSE, timeout=self.valves.timeout
            )
            resp.raise_for_status()
        except requests.RequestsError:
            return out
        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.find_all("div", class_="gallery-image-card")

        for card in cards:
            if len(out) >= cap:
                break
            img = card.find("img")
            if not img:
                continue
            alt_raw = img.get("alt") or ""
            alt = alt_raw.strip() if isinstance(alt_raw, str) else ""
            src = img.get("src") or img.get("data-src") or ""
            if not isinstance(src, str) or not src:
                continue
            haystack = alt.lower()
            if terms and not any(t in haystack for t in terms):
                continue
            if src in seen:
                continue
            seen.add(src)
            out.append({
                "url": src,
                "vector": None,
                "thumbnail": src,
                "description": alt,
                "collection": "libreclipart",
                "content_type": "sticker",
                "license": "cc0",
                "author": "libreclipart.org",
            })

        return out

    # ------------------------------------------------------------------
    # Provider: iconify.design (stickers) — 200k+ SVG icons
    # ------------------------------------------------------------------
    def _search_iconify(self, keywords: str) -> List[Dict[str, Any]]:
        """Iconify — 200k+ icons, SVG only, brand-color customizable.

        Endpoint: GET https://api.iconify.design/search?query=<kw>&limit=<n>
        Response: {"icons": ["<prefix>:<name>", ...], "total": int, "limit": int}
        Monochrome collections get the brand color via the `?color=` query param.
        Colored collections (e.g. "streamline-stickies-color") keep their original
        palette and skip the color override.
        """
        results: List[Dict[str, Any]] = []
        try:
            resp = self.session.get(
                ICONIFY_API,
                params={
                    "query": keywords,
                    "limit": self.valves.max_results_per_provider * 2,
                },
                timeout=self.valves.timeout,
                headers={"Accept": "application/json"},
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestsError:
            return results

        icons = data.get("icons", []) or []
        for icon_name in icons[: self.valves.max_results_per_provider]:
            # icon_name is like "mdi:star" or "streamline-stickies-color:reward"
            prefix = icon_name.split(":")[0] if ":" in icon_name else ""
            # Colored sticker collections don't support brand color override
            is_colored = "color" in prefix.lower() or "stickies" in prefix.lower()
            if is_colored:
                svg_url = f"{ICONIFY_CDN}/{icon_name}.svg"
            else:
                # Monochrome: apply brand color
                svg_url = f"{ICONIFY_CDN}/{icon_name}.svg?color=%234a3a30"
            # Build a readable description from the icon name
            desc = icon_name.split(":")[-1].replace("-", " ").title()
            results.append({
                "url": None,  # SVG only, no raster
                "vector": svg_url,
                "thumbnail": svg_url,  # SVG can be used as thumbnail in chat
                "description": desc,
                "collection": "iconify",
                "content_type": "sticker",
                "license": "mit",
                "author": f"Iconify ({prefix})",
            })
        return results

    # ------------------------------------------------------------------
    # Provider: wikimedia commons (stickers) — free media, SVG + PNG
    # ------------------------------------------------------------------
    def _search_wikimedia(self, keywords: str) -> List[Dict[str, Any]]:
        """Wikimedia Commons — free media, SVG + PNG, CC0/CC-BY/PD.

        Two-step search:
        1. action=query&list=search&srnamespace=6 (File namespace) — finds
           file titles matching "<keywords> icon" in title.
        2. action=query&prop=imageinfo&iiprop=url|extmetadata — resolves
           the actual file URL and license/author metadata.
        """
        results: List[Dict[str, Any]] = []
        try:
            # Step 1: search for files matching keywords + "icon"
            search_resp = self.session.get(
                WIKIMEDIA_API,
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": f"{keywords} icon",
                    "srnamespace": 6,  # File namespace
                    "format": "json",
                    "srlimit": self.valves.max_results_per_provider * 2,
                },
                timeout=self.valves.timeout,
                headers={"Accept": "application/json"},
            )
            search_resp.raise_for_status()
            search_data = search_resp.json()
            search_items = search_data.get("query", {}).get("search", [])

            # Filter to SVG/PNG files only
            image_titles: List[str] = []
            for item in search_items:
                title = item.get("title", "")
                if title.startswith("File:") and title.lower().endswith((".svg", ".png")):
                    image_titles.append(title)

            if not image_titles:
                return results

            # Step 2: batch fetch image URLs + metadata
            titles_param = "|".join(image_titles[: self.valves.max_results_per_provider])
            info_resp = self.session.get(
                WIKIMEDIA_API,
                params={
                    "action": "query",
                    "titles": titles_param,
                    "prop": "imageinfo",
                    "iiprop": "url|extmetadata",
                    "format": "json",
                },
                timeout=self.valves.timeout,
                headers={"Accept": "application/json"},
            )
            info_resp.raise_for_status()
            info_data = info_resp.json()
            pages = info_data.get("query", {}).get("pages", {})

            for page in pages.values():
                imageinfo = page.get("imageinfo", [])
                if not imageinfo:
                    continue
                info = imageinfo[0]
                url = info.get("url", "")
                if not url:
                    continue

                extmeta = info.get("extmetadata", {})
                license_name = extmeta.get("LicenseShortName", {}).get("value", "Unknown")
                artist_html = extmeta.get("Artist", {}).get("value", "")
                # Strip HTML from artist
                artist = re.sub(r"<[^>]+>", "", artist_html).strip() if artist_html else "Wikimedia"

                # Build description from file title (strip "File:" and extension)
                raw_title = page.get("title", "").replace("File:", "")
                desc = raw_title.rsplit(".", 1)[0].replace("-", " ").replace("_", " ").title()

                if url.lower().endswith(".svg"):
                    results.append({
                        "url": None,
                        "vector": url,
                        "thumbnail": url,
                        "description": desc,
                        "collection": "wikimedia",
                        "content_type": "sticker",
                        "license": _short_license(license_name),
                        "author": artist,
                    })
                else:
                    # PNG raster
                    results.append({
                        "url": url,
                        "vector": None,
                        "thumbnail": url,
                        "description": desc,
                        "collection": "wikimedia",
                        "content_type": "sticker",
                        "license": _short_license(license_name),
                        "author": artist,
                    })
        except requests.RequestsError:
            pass
        return results

    # ------------------------------------------------------------------
    # Provider: openverse.org (photos)
    # ------------------------------------------------------------------
    def _search_openverse(self, keywords: str) -> List[Dict[str, Any]]:
        resp = self.session.get(
            OPENVERSE_API,
            params={
                "q": keywords,
                "page_size": self.valves.max_results_per_provider,
                "page": 1,
            },
            headers={"Accept": "application/json"},
            timeout=self.valves.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results", [])
        out: List[Dict[str, Any]] = []

        for item in results:
            url = item.get("url")
            if not url:
                continue
            lic = item.get("license") or ""
            lic_ver = item.get("license_version") or ""
            license_str = f"{lic} {lic_ver}".strip()
            out.append({
                "url": url,
                "vector": None,
                "thumbnail": item.get("thumbnail") or url,
                "description": (item.get("title") or "").strip() or keywords,
                "collection": "openverse",
                "content_type": "photo",
                "license": _short_license(license_str),
                "author": (item.get("creator") or "").strip() or item.get("provider", "unknown"),
            })
            if len(out) >= self.valves.max_results_per_provider:
                break

        return out

    # ------------------------------------------------------------------
    # Provider: isorepublic.com (photos) — WordPress REST API
    # ------------------------------------------------------------------
    # Lazy caches initialised on first call
    def _isorepublic_tags(self) -> List[Dict[str, Any]]:
        """Lazily load and cache all IsoRepublic media_tags (≈4543 across 46 pages).

        Pages are fetched in parallel via a bounded thread pool to keep the
        first-call latency close to a single round-trip instead of 46 sequential
        requests. Subsequent calls return the cached list with no HTTP traffic.
        """
        if hasattr(self, "_isorepublic_tags_cache") and self._isorepublic_tags_cache:
            return self._isorepublic_tags_cache
        self._isorepublic_tags_cache: List[Dict[str, Any]] = []
        if not hasattr(self, "_isorepublic_media_cache"):
            self._isorepublic_media_cache: Dict[int, Dict[str, Any]] = {}

        def _fetch_page(page: int) -> List[Dict[str, Any]]:
            try:
                resp = self.session.get(
                    f"{ISOREPUBLIC_API}/media_tags",
                    params={"per_page": 100, "page": page},
                    timeout=self.valves.timeout,
                )
                resp.raise_for_status()
                return resp.json() or []
            except requests.RequestsError as exc:
                print(
                    f"[illustration] isorepublic tags fetch failed on page {page}: {exc}",
                    file=sys.stderr,
                )
                return []

        # Fan out all 46 pages in parallel; order doesn't matter (we only match
        # by name/slug later). Bounded by _ISO_POOL's max_workers.
        futures = [_ISO_POOL.submit(_fetch_page, p) for p in range(1, 47)]
        for fut in futures:
            batch = fut.result()
            if batch:
                self._isorepublic_tags_cache.extend(batch)
        return self._isorepublic_tags_cache

    def _isorepublic_resolve_media(self, media_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a single media object and cache it. Returns None on error."""
        if not hasattr(self, "_isorepublic_media_cache"):
            self._isorepublic_media_cache: Dict[int, Dict[str, Any]] = {}
        if media_id in self._isorepublic_media_cache:
            return self._isorepublic_media_cache[media_id]
        try:
            resp = self.session.get(
                f"{ISOREPUBLIC_API}/media/{media_id}",
                timeout=self.valves.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestsError as exc:
            print(
                f"[illustration] isorepublic media {media_id} fetch failed: {exc}",
                file=sys.stderr,
            )
            self._isorepublic_media_cache[media_id] = None  # type: ignore[assignment]
            return None
        self._isorepublic_media_cache[media_id] = data
        return data

    def _search_isorepublic(self, keywords: str) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        cap = self.valves.max_results_per_provider

        # 1. Load tags cache (lazy, parallel fan-out on first call) and match
        #    keywords to tag names/slugs.
        try:
            tags = self._isorepublic_tags()
        except requests.RequestsError as exc:
            print(f"[illustration] isorepublic tags cache failed: {exc}", file=sys.stderr)
            tags = []
        if not hasattr(self, "_isorepublic_media_cache"):
            self._isorepublic_media_cache: Dict[int, Dict[str, Any]] = {}

        words = [w for w in re.split(r"[\s,]+", (keywords or "").lower()) if w]
        matched_tag_ids: List[int] = []
        if words and tags:
            scored: List[tuple] = []
            for tag in tags:
                name = (tag.get("name") or "").lower()
                slug = (tag.get("slug") or "").lower()
                count = int(tag.get("count") or 0)
                if any(w in name or w in slug for w in words):
                    scored.append((count, tag.get("id")))
            scored.sort(key=lambda x: x[0], reverse=True)
            matched_tag_ids = [tid for _cnt, tid in scored[:5] if tid is not None]

        # 2. Fetch photo posts — by tag if we have matches, else recent.
        photos: List[Dict[str, Any]] = []
        try:
            if matched_tag_ids:
                resp = self.session.get(
                    f"{ISOREPUBLIC_API}/photo_post",
                    params={
                        "media_tags": ",".join(str(t) for t in matched_tag_ids),
                        "per_page": cap,
                    },
                    timeout=self.valves.timeout,
                )
                resp.raise_for_status()
                photos = resp.json() or []
        except requests.RequestsError as exc:
            print(
                f"[illustration] isorepublic photo_post (tagged) fetch failed: {exc}",
                file=sys.stderr,
            )
            photos = []

        # 3. Fallback: if no tag-based results (or no tags matched), fetch recent
        #    and filter by keyword match against title/slug.
        if not photos:
            try:
                resp = self.session.get(
                    f"{ISOREPUBLIC_API}/photo_post",
                    params={"per_page": cap, "page": 1},
                    timeout=self.valves.timeout,
                )
                resp.raise_for_status()
                recent = resp.json() or []
            except requests.RequestsError as exc:
                print(
                    f"[illustration] isorepublic photo_post (recent) fetch failed: {exc}",
                    file=sys.stderr,
                )
                recent = []
            if words:
                photos = [
                    p for p in recent
                    if any(
                        w in ((p.get("title") or {}).get("rendered", "").lower())
                        or w in (p.get("slug") or "").lower()
                        for w in words
                    )
                ]
            else:
                photos = recent
        photos = photos[:cap]

        # 4. Resolve each photo's featured media in parallel (bounded pool).
        #    Previously this was sequential and dominated latency when cap > 1.
        media_ids: List[int] = []
        for photo in photos:
            featured = photo.get("featured_media")
            if featured:
                media_ids.append(int(featured))

        media_map: Dict[int, Optional[Dict[str, Any]]] = {}
        if media_ids:
            futures = {
                mid: _ISO_POOL.submit(self._isorepublic_resolve_media, mid)
                for mid in media_ids
            }
            for mid, fut in futures.items():
                media_map[mid] = fut.result()

        # 5. Build output rows from resolved media.
        for photo in photos:
            if len(out) >= cap:
                break
            featured = photo.get("featured_media")
            if not featured:
                continue
            media = media_map.get(int(featured))
            if not media:
                continue
            source_url = media.get("source_url")
            if not source_url:
                continue
            thumb = source_url
            sizes = (media.get("media_details") or {}).get("sizes") or {}
            if "thumbnail" in sizes and sizes["thumbnail"].get("source_url"):
                thumb = sizes["thumbnail"]["source_url"]
            title_obj = photo.get("title") or {}
            title = (title_obj.get("rendered") or "").strip()
            # Strip HTML tags from title (WP renders as HTML)
            title_clean = re.sub(r"<[^>]+>", "", title).strip()
            alt_text = (media.get("alt_text") or "").strip()
            caption_obj = media.get("caption") or {}
            caption = re.sub(r"<[^>]+>", "", caption_obj.get("rendered", "") or "").strip()
            out.append({
                "url": source_url,
                "vector": None,
                "thumbnail": thumb,
                "description": title_clean or alt_text or caption or keywords,
                "collection": "isorepublic",
                "content_type": "photo",
                "license": "cc0",
                "author": "IsoRepublic",
            })

        return out

    # ------------------------------------------------------------------
    # Provider: searxng (photos) — self-hosted meta-search image backend
    # ------------------------------------------------------------------
    def _search_searxng(self, keywords: str) -> List[Dict[str, Any]]:
        """Search the self-hosted SearXNG meta-search image endpoint.

        Endpoint: GET {searxng_url}/search?q=<kw>&format=json&categories=images&engines=<list>
        Response: {"results": [{"url","title","img_src","thumbnail_src","content",
                                  "engine","engines","source",...}, ...]}

        `img_src` is the full-size image URL. With `image_proxy: true` in the
        SearXNG config, this is rewritten through `/image_proxy?url=` to bypass
        hotlink 403s on the original host. `source` is the real site hosting
        the image (e.g. "Wikipedia", "Flickr") — we surface that in `author`
        rather than the search engine name, so the user sees where the photo
        actually came from.
        """
        out: List[Dict[str, Any]] = []
        try:
            url = f"{self.valves.searxng_url.rstrip('/')}/search"
            resp = self.session.get(
                url,
                params={
                    "q": keywords,
                    "format": "json",
                    "categories": "images",
                    "engines": self.valves.searxng_engines,
                    "safesearch": 1,
                },
                headers={"Accept": "application/json"},
                timeout=self.valves.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestsError:
            return out

        for result in (data.get("results") or [])[: self.valves.max_results_per_provider]:
            img_src = result.get("img_src")
            if not img_src:
                continue
            # `source` is the real site hosting the photo (e.g. "Wikipedia",
            # "Flickr"). Fall back to `engine` only if missing.
            author = result.get("source") or result.get("engine") or "unknown"
            out.append({
                "url": img_src,
                "vector": None,
                "thumbnail": result.get("thumbnail_src") or img_src,
                "description": (result.get("title") or "").strip() or keywords,
                "collection": "searxng",
                "content_type": "photo",
                "license": "©",
                "author": author,
            })

        return out