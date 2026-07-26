"""
title: Engineer
author: M3LLM Team
description: Engineering & patent exploration tool. Search open patents via EPO Open Patent Services (OPS), retrieve patent biblio/abstract/claims, fetch patent drawings (TIFF→PNG), browse the CPC classification hierarchy (section F = mechanical engineering), and generate Mermaid sequence/architecture schematics. 2D dimensioned CAD drawings (ezdxf) are deferred to v2.
requirements: curl-cffi, Pillow
version: 0.1.0
"""

import base64
import io
import json
import os
import threading
import time
from typing import List, Optional, Tuple, Union

from pydantic import BaseModel, Field
from curl_cffi.requests import AsyncSession, Session

# OpenWebUI HTMLResponse for rich embeds (Mermaid, patent drawings).
# Imported defensively so unit tests can import the module without fastapi.
try:
    from fastapi.responses import HTMLResponse
except Exception:  # pragma: no cover - fastapi absent in test contexts
    HTMLResponse = None  # type: ignore


# EPO OPS endpoints (production, v3.2).
# The REST service base MUST include the "-services" suffix: the OPS v3.2
# API is served at /3.2/rest-services/... — the shorter /3.2/rest/ path
# returns HTTP 404 for every endpoint (see issue #179).
OPS_BASE = "https://ops.epo.org/3.2/rest-services"
OPS_TOKEN_URL = "https://ops.epo.org/3.2/auth/accesstoken"
OPS_SEARCH = OPS_BASE + "/published-data/search"
OPS_PUBLICATION = OPS_BASE + "/published-data/publication/epodoc"
OPS_IMAGES = OPS_BASE + "/published-data/images"
OPS_CPC = OPS_BASE + "/classification/cpc"

# CPC top-level sections (A-H + Y). F = mechanical engineering is the primary
# interest for the engineer tool, but all sections are browsable.
CPC_SECTIONS = {
    "A": "Human Necessities (agriculture, food, clothing, health, sport)",
    "B": "Performing Operations; Transporting (separation, machine tools, printing, vehicles)",
    "C": "Chemistry; Metallurgy",
    "D": "Textiles; Paper",
    "E": "Fixed Constructions (building, mining)",
    "F": "Mechanical Engineering; Lighting; Heating; Weapons; Blasting",
    "G": "Physics (instruments, computing, nuclear)",
    "H": "Electricity (basic electric elements, power generation, communication)",
    "Y": "Cross-Sectional Tagging (emerging tech, hybrid systems)",
}

# Bearer token cache: {key: (token, expiry_ts)}. Module-level so concurrent
# Tools() instances in the same process share a token (EPO quota is per-key).
_token_cache: dict = {}
# Guards token refresh so concurrent coroutines/threads don't double-issue a
# token (EPO rate-limits token issuance). The token call is sync, so a
# threading.Lock is the correct primitive here.
_token_lock = threading.Lock()


class Tools:
    """Engineering & patent exploration tool (EPO OPS + Mermaid schematics).

    v1 scope (this version):
      - search_patents: full-text + CPC search via EPO OPS CQL.
      - get_patent: biblio + abstract + (optional) claims for a patent number.
      - get_patent_drawing: fetch a patent drawing page (TIFF→PNG), embed inline.
      - browse_cpc: navigate the Cooperative Patent Classification hierarchy.
      - generate_schematic: render a Mermaid diagram (sequence/architecture).

    Deferred to v2 (see issue #146):
      - 2D dimensioned engineering drawings via ezdxf (rendering pipeline blocked).
    """

    def __init__(self):
        self.valves = self.Valves()
        # Populate valves from environment variables (EPO_OPS_KEY /
        # EPO_OPS_SECRET) so production deploys work without manual valve
        # configuration. Mirrors the gardener tool's load_from_env() pattern.
        # EPO OPS has NO anonymous quota on the search endpoint — without a
        # valid OAuth2 bearer token every search returns HTTP 403 (issue #210).
        self.valves.load_from_env()
        # Sync session for the OAuth2 token exchange (small, blocking request).
        self.session = Session(impersonate="chrome120")
        self.session.headers.update({"User-Agent": "M3LLM-Engineer/0.1"})
        # Async session for all patent API calls (lazily created).
        self.async_session: Optional[AsyncSession] = None

    class Valves(BaseModel):
        epo_consumer_key: str = Field(
            default="",
            description="EPO OPS consumer key (OAuth2 client id). Register at developers.epo.org. Falls back to EPO_OPS_KEY env var. A valid key+secret is REQUIRED — EPO OPS has no anonymous quota on the search endpoint.",
        )
        epo_consumer_secret: str = Field(
            default="",
            description="EPO OPS consumer secret (OAuth2 client secret). Falls back to EPO_OPS_SECRET env var. Pair with epo_consumer_key.",
        )
        default_max_results: int = Field(
            default=10,
            description="Default max number of patents returned by search_patents.",
        )
        drawing_format: str = Field(
            default="png",
            description="Output format for patent drawings: png or tiff. PNG is rendered inline in chat.",
        )
        allow_external_cdn: bool = Field(
            default=True,
            description="Allow loading the Mermaid CDN script for embedded schematics. If false, schematics fall back to a markdown code block.",
        )
        request_timeout: int = Field(
            default=20,
            description="HTTP timeout (seconds) for EPO OPS calls.",
        )

        def load_from_env(self) -> None:
            """Populate empty valves from environment variables.

            EPO_OPS_KEY / EPO_OPS_SECRET are the canonical env var names for
            the OAuth2 client_credentials flow. Existing non-empty valve
            values (set via the OpenWebUI admin panel) take precedence over
            the environment, so explicit per-instance configuration wins.
            """
            env_key = os.environ.get("EPO_OPS_KEY", "").strip()
            if env_key and not self.epo_consumer_key:
                self.epo_consumer_key = env_key
            env_secret = os.environ.get("EPO_OPS_SECRET", "").strip()
            if env_secret and not self.epo_consumer_secret:
                self.epo_consumer_secret = env_secret

    # ------------------------------------------------------------------
    # Session + OAuth2
    # ------------------------------------------------------------------

    def _get_async_session(self) -> AsyncSession:
        """Return a shared AsyncSession, creating it on first use."""
        if self.async_session is None:
            self.async_session = AsyncSession(impersonate="chrome120")
            self.async_session.headers.update({"User-Agent": "M3LLM-Engineer/0.1"})
        return self.async_session

    def _get_token(self) -> Optional[str]:
        """Obtain (and cache) an EPO OPS bearer token via client_credentials.

        Returns the cached/refreshed bearer token, or None when no
        credentials are configured. EPO OPS has NO anonymous quota on the
        search endpoint — without a valid token every search returns HTTP
        403 (issue #210).

        The refresh path is guarded by a module-level lock so concurrent
        coroutines/threads don't each POST to the token endpoint and burn EPO
        token-issuance quota when a single cached token is still valid.

        Token-exchange failures are recorded in ``self._token_error`` so the
        caller can surface a clear auth error instead of silently falling
        back to anonymous mode (which would mask the real cause behind a
        confusing 403 on the subsequent search call).
        """
        self._token_error: Optional[str] = None
        key = self.valves.epo_consumer_key
        secret = self.valves.epo_consumer_secret
        if not key or not secret:
            self._token_error = (
                "EPO OPS credentials missing (EPO_OPS_KEY / EPO_OPS_SECRET). "
                "EPO OPS requires OAuth2 — the search endpoint has no anonymous quota."
            )
            return None

        cache_key = key
        now = time.time()
        # Fast path: read cache without holding the lock.
        cached = _token_cache.get(cache_key)
        # Refresh 60s before expiry to avoid race on the wire.
        if cached and cached[1] - 60 > now:
            return cached[0]

        # Slow path: hold the lock, re-check the cache (another caller may have
        # just refreshed it), then refresh if still stale.
        with _token_lock:
            cached = _token_cache.get(cache_key)
            now = time.time()
            if cached and cached[1] - 60 > now:
                return cached[0]
            try:
                # EPO OPS requires Content-Type: application/x-www-form-urlencoded
                # for the token exchange — without it the endpoint returns 400
                # "Content type or grant_type payload improperly formed".
                resp = self.session.post(
                    OPS_TOKEN_URL,
                    data={"grant_type": "client_credentials"},
                    auth=(key, secret),
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                    timeout=self.valves.request_timeout,
                )
                resp.raise_for_status()
                data = resp.json()
                token = data.get("access_token")
                if not token:
                    self._token_error = "EPO OPS token response missing access_token."
                    return None
                expires_in = int(data.get("expires_in", 1200))
                _token_cache[cache_key] = (token, now + expires_in)
                return token
            except Exception as e:
                # Record the real auth failure so the caller can report it
                # instead of silently degrading to anonymous (which produces a
                # confusing 403 on the subsequent search call).
                self._token_error = f"EPO OPS token exchange failed: {e}"
                return None

    def _auth_headers(self) -> dict:
        """Build the Authorization header dict (empty if anonymous)."""
        token = self._get_token()
        if token:
            return {"Authorization": f"Bearer {token}"}
        return {}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _err(msg: str) -> str:
        """Format an error as a JSON string (error_handler filter translates it)."""
        return json.dumps({"error": msg}, ensure_ascii=False)

    @staticmethod
    def _normalize_patent_number(number: str) -> str:
        """Strip whitespace and common separators from a patent number.

        EPO OPS epodoc format: CC + number + kind, e.g. EP1234567A1, US20180123456A1.
        We accept spaces/dashes and collapse them.
        """
        return number.strip().replace(" ", "").replace("-", "")

    @staticmethod
    def _split_patent_number(number: str) -> Tuple[str, str, str]:
        """Split a normalized epodoc number into (country, doc-number, kind).

        epodoc numbers look like ``CC`` + digits + kind code, where the kind
        code is a leading alphabetic run optionally followed by digits
        (e.g. ``A``, ``A1``, ``B2``, ``A2``). The country code is the leading
        two characters.

        Examples:
            ``EP1234567A1``      -> ``("EP", "1234567", "A1")``
            ``US20180123456A1``  -> ``("US", "20180123456", "A1")``
            ``WO2020123456A1``   -> ``("WO", "2020123456", "A1")``
            ``EP1234567A``       -> ``("EP", "1234567", "A")``
            ``EP1234567``         -> ``("EP", "1234567", "")``

        The kind code is found by scanning forward to the first alphabetic
        character after the leading numeric run; everything from that alpha
        onward (alpha + any trailing digits) is the kind code. This correctly
        captures digit-bearing kind codes (A1/B1/B2/A2) which are the vast
        majority of real patent numbers.
        """
        cc = number[:2]
        rest = number[2:]
        kind = ""
        num = rest
        for idx in range(len(rest)):
            if rest[idx].isalpha():
                kind = rest[idx:]
                num = rest[:idx]
                break
        return cc, num, kind

    @staticmethod
    def _extract_text(node) -> str:
        """Recursively concatenate text from an EPO XML/JSON-ish node."""
        if node is None:
            return ""
        if isinstance(node, str):
            return node
        if isinstance(node, list):
            return " ".join(Tools._extract_text(n) for n in node if n is not None)
        if isinstance(node, dict):
            # Prefer common text-bearing keys, then recurse into children.
            for k in ("$", "value", "text", "__text"):
                if k in node:
                    return str(node[k])
            return " ".join(
                Tools._extract_text(v) for v in node.values() if v is not None
            )
        return str(node)

    # ------------------------------------------------------------------
    # Tool: search_patents
    # ------------------------------------------------------------------

    async def search_patents(
        self,
        query: str,
        max_results: Optional[int] = None,
        cpc_class: Optional[str] = None,
        applicant: Optional[str] = None,
        year_from: Optional[int] = None,
        year_to: Optional[int] = None,
    ) -> str:
        """Search published patents via EPO OPS using CQL.

        Args:
            query: Full-text search query (English terms work best). e.g. "lego brick stud".
            max_results: Max patents to return (default: valve default_max_results, capped 100).
            cpc_class: Optional CPC symbol filter, e.g. "F16" or "A63H9/00".
            applicant: Optional applicant/assignee name filter.
            year_from: Earliest priority year (inclusive), e.g. 2020.
            year_to: Latest priority year (inclusive), e.g. 2024.

        Returns:
            JSON string: {"count": N, "patents": [{number, title, applicant, date, cpc}, ...]}.
            On error: {"error": "..."}.
        """
        limit = max_results or self.valves.default_max_results
        limit = max(1, min(int(limit), 100))

        # Build CQL query. EPO OPS CQL supports field qualifiers.
        clauses: List[str] = []
        if query:
            # Default full-text search across title, abstract, claims.
            clauses.append(f'ta=({query})')
        if cpc_class:
            clauses.append(f'cpc={cpc_class}')
        if applicant:
            clauses.append(f'pa="{applicant}"')
        if year_from or year_to:
            y1 = year_from or 1900
            y2 = year_to or 2099
            clauses.append(f'pd within "{y1}0101 {y2}1231"')
        if not clauses:
            return self._err("search_patents: provide at least a query, cpc_class, or applicant.")
        cql = " AND ".join(clauses)

        params = {"q": cql, "Range": f"1-{limit}"}
        headers = self._auth_headers()
        headers["Accept"] = "application/json"

        # If credentials were configured but the token exchange failed, surface
        # the real auth error instead of letting the search 403 with an empty
        # reason (issue #210). _get_token() sets _token_error on failure.
        token_err = getattr(self, "_token_error", None)
        if token_err and "Authorization" not in headers:
            return self._err(f"search_patents: {token_err}")

        try:
            session = self._get_async_session()
            resp = await session.get(
                OPS_SEARCH, params=params, headers=headers,
                timeout=self.valves.request_timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            return self._err(f"EPO OPS search failed: {e}")

        return self._parse_search_results(data, limit)

    @staticmethod
    def _parse_search_results(data: dict, limit: int) -> str:
        """Extract a flat patent list from the OPS search JSON response."""
        patents: List[dict] = []
        try:
            results = (
                data.get("ops:world-patent-data", {})
                .get("ops:biblio-search", {})
                .get("ops:search-result", [])
            )
            if isinstance(results, dict):
                results = [results]
            for r in results:
                bib = r.get("exchange-document") or r.get("ops:publication-reference", {})
                if isinstance(bib, list):
                    bib = bib[0] if bib else {}
                num_node = (
                    bib.get("@country", "") + bib.get("@doc-number", "")
                    + bib.get("@kind", "")
                )
                # Try to pull a title + applicant from the bibliographic data.
                title = ""
                applicant = ""
                date = ""
                # EPO JSON nests bibliographic fields; be defensive.
                desc = bib.get("bibliographic-data") or {}
                if desc:
                    t = desc.get("invention-title") or {}
                    title = Tools._extract_text(t)
                    parties = desc.get("parties") or {}
                    applicants = parties.get("applicants") or {}
                    app_list = applicants.get("applicant") or []
                    if isinstance(app_list, list) and app_list:
                        applicant = Tools._extract_text(
                            app_list[0].get("applicant-name", {})
                        )
                    dates = desc.get("dates-of-publication") or {}
                    known = dates.get("date-of-publication", {})
                    date = Tools._extract_text(known)
                cpc_list = []
                classes = (bib.get("bibliographic-data", {}) or {}).get(
                    "classification-cpc") or {}
                cpc_items = classes.get("classification-cpc") or []
                if isinstance(cpc_items, dict):
                    cpc_items = [cpc_items]
                for c in cpc_items[:5]:
                    sym = c.get("classification-symbol") or c
                    cpc_list.append(Tools._extract_text(sym))
                patents.append({
                    "number": num_node,
                    "title": title.strip(),
                    "applicant": applicant.strip(),
                    "date": date.strip(),
                    "cpc": cpc_list,
                })
                if len(patents) >= limit:
                    break
        except Exception:
            # Malformed response — return what we have.
            pass
        return json.dumps({"count": len(patents), "patents": patents}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Tool: get_patent
    # ------------------------------------------------------------------

    async def get_patent(
        self,
        patent_number: str,
        include_claims: bool = False,
    ) -> str:
        """Retrieve bibliographic data + abstract (+ optional claims) for a patent.

        Args:
            patent_number: Patent number in epodoc format, e.g. "EP1234567A1" or "US20180123456A1".
            include_claims: If true, also fetch the claims text (separate OPS call).

        Returns:
            JSON string: {number, title, abstract, applicant, inventors, date, cpc, claims?}.
            On error: {"error": "..."}.
        """
        number = self._normalize_patent_number(patent_number)
        if not number:
            return self._err("get_patent: patent_number is required.")

        headers = self._auth_headers()
        headers["Accept"] = "application/json"
        out: dict = {"number": number}

        # 1. Biblio + abstract.
        try:
            session = self._get_async_session()
            resp = await session.get(
                f"{OPS_PUBLICATION}/{number}/biblio",
                headers=headers, timeout=self.valves.request_timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            self._fill_biblio(out, data)
        except Exception as e:
            return self._err(f"EPO OPS biblio failed for {number}: {e}")

        # 2. Abstract (separate endpoint for reliability).
        try:
            resp = await session.get(
                f"{OPS_PUBLICATION}/{number}/abstract",
                headers=headers, timeout=self.valves.request_timeout,
            )
            if resp.status_code == 200:
                self._fill_abstract(out, resp.json())
        except Exception:
            pass  # abstract is optional

        # 3. Claims (optional, separate call).
        if include_claims:
            try:
                resp = await session.get(
                    f"{OPS_PUBLICATION}/{number}/claims",
                    headers=headers, timeout=self.valves.request_timeout,
                )
                if resp.status_code == 200:
                    self._fill_claims(out, resp.json())
            except Exception:
                pass  # claims optional

        return json.dumps(out, ensure_ascii=False)

    @staticmethod
    def _fill_biblio(out: dict, data: dict) -> None:
        """Populate title/applicant/inventors/date/cpc from a biblio response."""
        try:
            doc = (
                data.get("ops:world-patent-data", {})
                .get("exchange-documents", {})
                .get("exchange-document", {})
            )
            if isinstance(doc, list):
                doc = doc[0] if doc else {}
            bib = doc.get("bibliographic-data") or {}
            out["title"] = Tools._extract_text(bib.get("invention-title")).strip()
            parties = bib.get("parties") or {}
            applicants = (parties.get("applicants") or {}).get("applicant") or []
            if isinstance(applicants, list) and applicants:
                out["applicant"] = Tools._extract_text(
                    applicants[0].get("applicant-name", {})
                ).strip()
            inventors = (parties.get("inventors") or {}).get("inventor") or []
            if isinstance(inventors, list):
                out["inventors"] = [
                    Tools._extract_text(i.get("inventor-name", {})).strip()
                    for i in inventors
                ]
            dates = bib.get("dates-of-publication") or {}
            out["date"] = Tools._extract_text(
                dates.get("date-of-publication", {})
            ).strip()
            cpc = []
            cpc_node = bib.get("classification-cpc") or {}
            cpc_items = cpc_node.get("classification-cpc") or []
            if isinstance(cpc_items, dict):
                cpc_items = [cpc_items]
            for c in cpc_items:
                cpc.append(Tools._extract_text(c.get("classification-symbol", {})).strip())
            out["cpc"] = cpc
        except Exception:
            pass

    @staticmethod
    def _fill_abstract(out: dict, data: dict) -> None:
        try:
            doc = (
                data.get("ops:world-patent-data", {})
                .get("exchange-documents", {})
                .get("exchange-document", {})
            )
            if isinstance(doc, list):
                doc = doc[0] if doc else {}
            ab = doc.get("abstract") or {}
            out["abstract"] = Tools._extract_text(ab).strip()
        except Exception:
            pass

    @staticmethod
    def _fill_claims(out: dict, data: dict) -> None:
        try:
            doc = (
                data.get("ops:world-patent-data", {})
                .get("exchange-documents", {})
                .get("exchange-document", {})
            )
            if isinstance(doc, list):
                doc = doc[0] if doc else {}
            claims = doc.get("claims") or {}
            out["claims"] = Tools._extract_text(claims).strip()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Tool: get_patent_drawing
    # ------------------------------------------------------------------

    async def get_patent_drawing(
        self,
        patent_number: str,
        page: int = 1,
    ) -> Union[str, HTMLResponse]:
        """Fetch a patent drawing page and render it inline in chat.

        EPO OPS drawings are served as TIFF. This method:
          1. Calls the images endpoint to get the drawing manifest (page count).
          2. Fetches the requested page as TIFF.
          3. Converts TIFF → PNG with Pillow.
          4. Returns an HTMLResponse embedding the PNG as a data URI.

        Args:
            patent_number: Patent number in epodoc format, e.g. "EP1234567A1".
            page: 1-indexed drawing page number.

        Returns:
            HTMLResponse (inline image) on success, or {"error": "..."} JSON on failure.
        """
        number = self._normalize_patent_number(patent_number)
        if not number:
            return self._err("get_patent_drawing: patent_number is required.")
        if page < 1:
            return self._err("get_patent_drawing: page must be >= 1.")

        # EPO image path expects country code, number, kind code split out.
        # epodoc numbers look like EP1234567A1 — split into CC / NUM / KC.
        # The kind code is the trailing alphabetic + optional digit suffix
        # (e.g. A1, B2); _split_patent_number handles digit-bearing kind codes.
        cc, num, kind = self._split_patent_number(number)

        headers = self._auth_headers()
        headers["Accept"] = "application/json"
        session = self._get_async_session()

        # 1. Drawing manifest (page count + section map).
        try:
            resp = await session.get(
                f"{OPS_IMAGES}/{cc}/{num}/{kind}/fullimage",
                headers=headers, timeout=self.valves.request_timeout,
            )
            if resp.status_code != 200:
                return self._err(
                    f"EPO OPS drawings unavailable for {number} (HTTP {resp.status_code})."
                )
            manifest = resp.json()
            total = self._drawing_page_count(manifest)
            if total and page > total:
                return self._err(
                    f"get_patent_drawing: page {page} out of range (1-{total})."
                )
        except Exception as e:
            return self._err(f"EPO OPS drawing manifest failed for {number}: {e}")

        # 2. Fetch the requested page as TIFF.
        fmt = self.valves.drawing_format.lower()
        ext = "tiff" if fmt == "tiff" else "png"
        range_param = f"{page}"
        try:
            resp = await session.get(
                f"{OPS_IMAGES}/{cc}/{num}/{kind}/fullimage.{ext}",
                params={"Range": range_param},
                headers={**headers, "Accept": "image/tiff"},
                timeout=self.valves.request_timeout,
            )
            if resp.status_code != 200:
                return self._err(
                    f"EPO OPS drawing page {page} unavailable (HTTP {resp.status_code})."
                )
            img_bytes = resp.content
        except Exception as e:
            return self._err(f"EPO OPS drawing fetch failed for {number} page {page}: {e}")

        # 3. Convert TIFF → PNG via Pillow (always normalize to PNG for inline display).
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(img_bytes))
            # Normalize mode for clean PNG output.
            if img.mode not in ("RGB", "RGBA", "L"):
                img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            png_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        except Exception as e:
            return self._err(f"TIFF→PNG conversion failed: {e}")

        # 4. Return an HTMLResponse embedding the image inline.
        if HTMLResponse is None:
            # Test context without fastapi: return JSON with the base64 payload.
            return json.dumps(
                {"number": number, "page": page, "format": "png", "data_base64": png_b64},
                ensure_ascii=False,
            )

        total_label = f" of {total}" if total else ""
        html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  body {{ margin:0; padding:16px; background:#fff; font-family:system-ui,sans-serif; color:#222; }}
  .caption {{ font-size:13px; color:#666; margin-bottom:8px; }}
  img {{ max-width:100%; height:auto; border:1px solid #eee; }}
</style></head>
<body>
  <div class="caption">Patent drawing — {number} — page {page}{total_label}</div>
  <img alt="Patent drawing {number} page {page}" src="data:image/png;base64,{png_b64}">
</body></html>"""
        return HTMLResponse(
            content=html,
            headers={"Content-Disposition": "inline"},
        )

    @staticmethod
    def _drawing_page_count(manifest: dict) -> int:
        """Best-effort extraction of the total page count from the image manifest."""
        try:
            # The manifest structure varies; look for a page-count attribute.
            meta = manifest.get("ops:world-patent-data", {})
            doc = meta.get("document-inquiry") or meta.get("documents") or {}
            inquiry = doc.get("document-inquiry") or doc
            items = inquiry.get("inquiry-result") or inquiry.get("document-instance") or []
            if isinstance(items, dict):
                items = [items]
            for it in items:
                n = it.get("@number-of-pages") or it.get("number-of-pages")
                if n:
                    try:
                        return int(n)
                    except (TypeError, ValueError):
                        pass
        except Exception:
            pass
        return 0

    # ------------------------------------------------------------------
    # Tool: browse_cpc
    # ------------------------------------------------------------------

    async def browse_cpc(self, cpc_code: str = "", depth: int = 2) -> str:
        """Browse the Cooperative Patent Classification hierarchy.

        With no cpc_code, returns the 9 top-level CPC sections (A-H + Y).
        With a cpc_code (e.g. "F", "F16", "F16B"), returns the subclasses/groups
        under it from the live EPO OPS classification endpoint.

        Args:
            cpc_code: CPC symbol to expand (e.g. "F", "F16", "A63H"). Empty = top level.
            depth: Hierarchy depth to return (1-4). Higher = more granular children.

        Returns:
            JSON string: {code, title, children: [{code, title}, ...]}.
            On error: {"error": "..."}.
        """
        code = cpc_code.strip().upper()
        depth = max(1, min(int(depth), 4))

        # Top-level: return the 9 sections from the static map.
        if not code:
            children = [
                {"code": k, "title": v} for k, v in sorted(CPC_SECTIONS.items())
            ]
            return json.dumps(
                {"code": "", "title": "CPC top-level sections", "children": children},
                ensure_ascii=False,
            )

        # Validate the section prefix is known.
        if code[0] not in CPC_SECTIONS:
            return self._err(
                f"browse_cpc: unknown CPC section '{code[0]}'. Valid: {', '.join(sorted(CPC_SECTIONS))}."
            )

        headers = self._auth_headers()
        headers["Accept"] = "application/json"
        try:
            session = self._get_async_session()
            resp = await session.get(
                f"{OPS_CPC}/{code}",
                params={"navigation": "true", "depth": depth},
                headers=headers, timeout=self.valves.request_timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            return self._err(f"EPO OPS CPC browse failed for {code}: {e}")

        return self._parse_cpc(data, code)

    @staticmethod
    def _parse_cpc(data: dict, code: str) -> str:
        """Extract the CPC class title + children from the OPS response."""
        title = ""
        children: List[dict] = []
        try:
            cls = (
                data.get("ops:world-patent-data", {})
                .get("classification-cpc", {})
                .get("classification-cpc", {})
            )
            if isinstance(cls, list):
                cls = cls[0] if cls else {}
            title = Tools._extract_text(cls.get("classification-symbol", {})).strip() or code
            # Children may be nested under 'classification-cpc' siblings.
            kids = cls.get("classification-cpc") or []
            if isinstance(kids, dict):
                kids = [kids]
            for k in kids:
                sym = Tools._extract_text(k.get("classification-symbol", {})).strip()
                if sym:
                    children.append({"code": sym, "title": ""})
        except Exception:
            pass
        return json.dumps(
            {"code": code, "title": title, "children": children},
            ensure_ascii=False,
        )

    # ------------------------------------------------------------------
    # Tool: generate_schematic
    # ------------------------------------------------------------------

    async def generate_schematic(
        self,
        mermaid_code: str,
        title: str = "Schematic",
        mode: str = "auto",
    ) -> Union[str, HTMLResponse]:
        """Render a Mermaid diagram (sequence, flowchart, class, state, etc.).

        OpenWebUI renders fenced ```mermaid blocks natively, so the text mode
        just returns the code in a markdown block for the chat to display.
        Embed mode wraps the code in an HTML page with the Mermaid CDN script
        and returns an HTMLResponse (rendered as a sandboxed iframe).

        Args:
            mermaid_code: Mermaid diagram source, e.g. "sequenceDiagram\\n  A->>B: request".
            title: Diagram title (shown as a caption).
            mode: "embed" (HTML+CDN), "text" (markdown code block), or "auto"
                  (embed if allow_external_cdn, else text).

        Returns:
            HTMLResponse (embed) or str (text/markdown).
        """
        if not mermaid_code or not mermaid_code.strip():
            return self._err("generate_schematic: mermaid_code is required.")
        mode = (mode or "auto").lower()
        if mode not in ("embed", "text", "auto"):
            mode = "auto"
        use_embed = mode == "embed" or (mode == "auto" and self.valves.allow_external_cdn)

        if not use_embed or HTMLResponse is None:
            # Text fallback: fenced markdown block (OpenWebUI renders it natively).
            return f"**{title}**\n\n```mermaid\n{mermaid_code.strip()}\n```\n"

        # Embed: HTML page with Mermaid CDN + the diagram source.
        # Escape backticks/</script> in the code to avoid breaking the page.
        safe = mermaid_code.replace("</", "<\\/")
        html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  body {{ margin:0; padding:16px; background:#fff; font-family:system-ui,sans-serif; color:#222; }}
  .caption {{ font-size:13px; color:#666; margin-bottom:8px; }}
  .mermaid {{ background:#fff; }}
</style></head>
<body>
  <div class="caption">{title}</div>
  <div class="mermaid">{safe}</div>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <script>
    mermaid.initialize({{ startOnLoad: true, theme: 'neutral', securityLevel: 'strict' }});
  </script>
</body></html>"""
        return HTMLResponse(
            content=html,
            headers={"Content-Disposition": "inline"},
        )