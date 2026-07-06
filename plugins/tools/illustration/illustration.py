"""
title: Illustration
author: Badreddine
description: Search free online illustration/photo databases by keywords (undraw, inkscape gallery, illlustrations.co, libreclipart, openverse, isorepublic). Returns direct image URLs with description, collection, content type, license, and author. Used by the pedagogue to encourage learners, illustrate concepts, enrich worksheets, or by m3llm to humanize exchanges. No downloads — direct hotlinks only.
requirements: curl_cffi, beautifulsoup4
version: 1.0.0
"""

import asyncio
import json
import re
import sys
from typing import List, Dict, Any, Optional

from curl_cffi import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field


# Provider endpoints
UNDRAW_API = "https://undraw.co/api/search"
UNDRAW_CDN = "https://cdn.undraw.co/illustration"
INKSCAPE_GALLERY_API = "https://inkscape.org/gallery/=artwork/json/"
OPENVERSE_API = "https://api.openverse.org/v1/images/"
ISOREPUBLIC_API = "https://isorepublic.com/wp-json/wp/v2"
ILLLUSTRACTIONS_HOME = "https://illlustrations.co/"
LIBRECLIPART_BROWSE = "https://libreclipart.org/"

# Brand color (Deep Mocha) — reserved for future URL-color providers
BRAND_COLOR = "#4a3a30"

# Content type groups
ILLUSTRATION_PROVIDERS = ["undraw", "inkscape"]
STICKER_PROVIDERS = ["illlustrations", "libreclipart"]
PHOTO_PROVIDERS = ["openverse", "isorepublic"]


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

    # ------------------------------------------------------------------
    # Public tool method
    # ------------------------------------------------------------------
    async def search_illustrations(self, keywords: str, content_type: str = "all") -> str:
        """Search free online illustration/photo databases by keywords.
        Returns a JSON array of results, each with a direct image URL, description,
        collection, content_type, license, and author. Use this to illustrate
        concepts, encourage a learner, enrich a worksheet, or humanize an exchange.
        content_type: "all" (default) | "illustration" | "sticker" | "photo".
        """
        keywords = (keywords or "").strip()
        if not keywords:
            return json.dumps({"error": "keywords are required"}, ensure_ascii=False)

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
        completed = await asyncio.gather(*futures)
        for name, items, err in completed:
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

        return json.dumps(results, ensure_ascii=False, indent=2)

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
                "url": url,
                "thumbnail": url,
                "description": title,
                "collection": "undraw",
                "content_type": "illustration",
                "license": "free commercial no attribution",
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
            # Exclude copyrighted items
            if lic == "(C)" or "(C)" in lic:
                continue
            links = item.get("links") or {}
            file_url = links.get("file")
            if not file_url:
                continue
            name = (item.get("name") or "").strip()
            out.append({
                "url": file_url,
                "thumbnail": item.get("icon") or file_url,
                "description": name,
                "collection": "inkscape",
                "content_type": "illustration",
                "license": lic or "free",
                "author": (item.get("author") or "").strip() or "Inkscape community",
            })
            if len(out) >= self.valves.max_results_per_provider:
                break

        return out

    # ------------------------------------------------------------------
    # Provider: illlustrations.co (stickers)
    # ------------------------------------------------------------------
    def _search_illlustrations(self, keywords: str) -> List[Dict[str, Any]]:
        kw_lower = keywords.lower()
        terms = [t for t in re.split(r"[\s,]+", kw_lower) if t]
        resp = self.session.get(ILLLUSTRACTIONS_HOME, timeout=self.valves.timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        out: List[Dict[str, Any]] = []

        # Look for illustration links/cards on the homepage
        for a in soup.find_all("a", href=True):
            href = a["href"]
            # Item pages look like /<slug>/ or /category/<slug>/
            if not re.match(r"^/[a-z0-9-]+/?$", href):
                continue
            title = a.get_text(strip=True) or href.strip("/")
            haystack = title.lower()
            if terms and not any(t in haystack for t in terms):
                continue
            item_url = href if href.startswith("http") else f"https://illlustrations.co{href}"
            # Try to find an image inside the link
            img = a.find("img")
            thumb = ""
            if img and img.get("src"):
                thumb = img["src"]
                if thumb.startswith("/"):
                    thumb = f"https://illlustrations.co{thumb}"
            elif img and img.get("data-src"):
                thumb = img["data-src"]
                if thumb.startswith("/"):
                    thumb = f"https://illlustrations.co{thumb}"
            out.append({
                "url": item_url,
                "thumbnail": thumb or item_url,
                "description": title,
                "collection": "illlustrations",
                "content_type": "sticker",
                "license": "free",
                "author": "illlustrations.co",
            })
            if len(out) >= self.valves.max_results_per_provider:
                break

        return out

    # ------------------------------------------------------------------
    # Provider: libreclipart.org (stickers)
    # ------------------------------------------------------------------
    def _search_libreclipart(self, keywords: str) -> List[Dict[str, Any]]:
        kw_lower = keywords.lower()
        terms = [t for t in re.split(r"[\s,]+", kw_lower) if t]
        out: List[Dict[str, Any]] = []
        page = 1
        max_pages = 5

        while len(out) < self.valves.max_results_per_provider and page <= max_pages:
            resp = self.session.get(
                LIBRECLIPART_BROWSE,
                params={"cd": 1, "page": page, "q": keywords},
                timeout=self.valves.timeout,
            )
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.select(".clipart-item, .item, .card, article")
            if not cards:
                # Fallback: any img with a parent link
                cards = [img.parent for img in soup.find_all("img") if img.parent and img.parent.name == "a"]

            if not cards:
                break

            for card in cards:
                title = card.get_text(strip=True)
                haystack = title.lower()
                if terms and not any(t in haystack for t in terms):
                    continue
                link = card if card.name == "a" else card.find("a", href=True)
                img = card.find("img") if card.name != "img" else card
                if not link or not img:
                    continue
                href = link["href"]
                if href.startswith("/"):
                    href = f"https://libreclipart.org{href}"
                src = img.get("src") or img.get("data-src") or ""
                if src.startswith("/"):
                    src = f"https://libreclipart.org{src}"
                out.append({
                    "url": href,
                    "thumbnail": src or href,
                    "description": title or "Clipart",
                    "collection": "libreclipart",
                    "content_type": "sticker",
                    "license": "CC0",
                    "author": "libreclipart.org community",
                })
                if len(out) >= self.valves.max_results_per_provider:
                    break

            # Check for next page
            next_link = soup.select_one("a.next, .pagination a[rel=next]")
            if not next_link:
                break
            page += 1

        return out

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
            license_str = f"{lic} {lic_ver}".strip() or "free"
            out.append({
                "url": url,
                "thumbnail": item.get("thumbnail") or url,
                "description": (item.get("title") or "").strip() or keywords,
                "collection": "openverse",
                "content_type": "photo",
                "license": license_str,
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
        """Lazily load and cache all IsoRepublic media_tags (≈4543 across 46 pages)."""
        if hasattr(self, "_isorepublic_tags_cache") and self._isorepublic_tags_cache:
            return self._isorepublic_tags_cache
        self._isorepublic_tags_cache: List[Dict[str, Any]] = []
        if not hasattr(self, "_isorepublic_media_cache"):
            self._isorepublic_media_cache: Dict[int, Dict[str, Any]] = {}
        for page in range(1, 47):  # 46 pages × 100 per page = 4543 tags
            try:
                resp = self.session.get(
                    f"{ISOREPUBLIC_API}/media_tags",
                    params={"per_page": 100, "page": page},
                    timeout=self.valves.timeout,
                )
                resp.raise_for_status()
                batch = resp.json()
            except requests.RequestsError as exc:
                print(
                    f"[illustration] isorepublic tags fetch failed on page {page}: {exc}",
                    file=sys.stderr,
                )
                break
            if not batch:
                break
            self._isorepublic_tags_cache.extend(batch)
        return self._isorepublic_tags_cache

    def _isorepublic_resolve_media(self, media_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a single media object and cache it. Returns None on error."""
        if not hasattr(self, "_isorepublic_media_cache"):
            self._isorepublic_media_cache = {}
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

        # 1. Load tags cache (lazy) and match keywords to tag names/slugs.
        try:
            tags = self._isorepublic_tags()
        except requests.RequestsError as exc:
            print(f"[illustration] isorepublic tags cache failed: {exc}", file=sys.stderr)
            tags = []
        if not hasattr(self, "_isorepublic_media_cache"):
            self._isorepublic_media_cache = {}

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

        # 4. Resolve each photo to a full-size image URL.
        for photo in photos:
            if len(out) >= cap:
                break
            featured = photo.get("featured_media")
            if not featured:
                continue
            media = self._isorepublic_resolve_media(int(featured))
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
                "thumbnail": thumb,
                "description": title_clean or alt_text or caption or keywords,
                "collection": "isorepublic",
                "content_type": "photo",
                "license": "CC0",
                "author": "IsoRepublic",
            })

        return out