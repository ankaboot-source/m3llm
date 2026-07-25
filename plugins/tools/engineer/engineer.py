"""
title: engineer
author: M3LLM Team
description: Engineering & patent exploration tool. Search open patents via EPO OPS (Open Patent Services), retrieve patent drawings (TIFF→PNG), browse the CPC classification tree, and generate Mermaid schematics (sequence/flow diagrams) of machine architectures. v1 scope: patent search + drawings + CPC + Mermaid schematics. 2D dimensioned CAD drawings (ezdxf) are deferred to v2.
requirements: curl-cffi, Pillow
version: 0.1.0
"""

from __future__ import annotations

import base64
import io
import json
import time
from typing import Any, Dict, List, Optional

from curl_cffi.requests import AsyncSession, Session
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EPO_OPS_BASE = "https://ops.epo.org/3.2"
EPO_TOKEN_URL = f"{EPO_OPS_BASE}/auth/accesstoken"
EPO_SEARCH_URL = f"{EPO_OPS_BASE}/rest-services/published-data/search"
EPO_PUBLICATION_URL = f"{EPO_OPS_BASE}/rest-services/published-data/publication/epodoc"
EPO_CPC_URL = f"{EPO_OPS_BASE}/rest-services/classification/cpc"

# Token refresh buffer (seconds before declared expiry).
_TOKEN_REFRESH_BUFFER = 60

# Module-level response cache: key -> (value, expires_at).
# EPO OPS has a 4 GB/week quota, so caching is mandatory.
_response_cache: Dict[str, tuple] = {}

# Allowed Mermaid sequence-diagram arrows (structure-controlling tokens).
# Anything else is rejected to prevent injecting diagram syntax via `arrow`.
_MERMAID_SEQ_ARROWS = {
    "->>", "-->", "-->>", "->", "-)", "--)", "--", "-x", "--x",
}
# Allowed Mermaid flowchart arrows. Flowchart arrows can carry labels
# (`|label|`), so we keep the common structural forms and fall back to a
# safe default rather than accepting arbitrary strings.
_MERMAID_FLOW_ARROWS = {
    "-->", "-.->", "==>", "==.->", "---", "-.-", "-.-.-", "===", "--x", "--o",
}


def _mermaid_clean(value: str) -> str:
    """Strip newlines/CR and escape double quotes for safe Mermaid interpolation.

    Mermaid source is line-oriented; a newline in an interpolated field would
    inject a new diagram line. Double quotes inside `"...""` labels break the
    label, so Mermaid's `#quot;` entity is used instead.
    """
    if value is None:
        return ""
    s = str(value).replace("\r", " ").replace("\n", " ")
    s = s.replace('"', "#quot;")
    return s


def _mermaid_clean_id(value: str) -> str:
    """Sanitize a participant/node id — no quotes, no whitespace-only ids."""
    s = _mermaid_clean(value)
    # ids must not contain spaces (Mermaid treats them as label separators).
    return s.replace(" ", "_")


def _mermaid_arrow(arrow: str, allowed: set, default: str) -> str:
    """Return `arrow` if it is in the allowlist, else `default`.

    `arrow` controls diagram structure (who points at whom), so arbitrary
    strings are rejected rather than escaped — a bad arrow is almost always
    a model mistake, not user content.
    """
    a = (arrow or "").strip()
    return a if a in allowed else default


def _cache_get(key: str):
    """Sync cache lookup — safe to call from async code. Returns None on miss/expiry."""
    entry = _response_cache.get(key)
    if entry is None:
        return None
    value, expires_at = entry
    if time.time() > expires_at:
        _response_cache.pop(key, None)
        return None
    return value


def _cache_set(key: str, value, ttl: int) -> None:
    """Sync cache insert — safe to call from async code."""
    _response_cache[key] = (value, time.time() + ttl)


# ---------------------------------------------------------------------------
# Tool class
# ---------------------------------------------------------------------------


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        self.session = Session(impersonate="chrome120")
        self.session.headers.update({"User-Agent": "m3llm-engineer/0.1"})
        self.async_session: Optional[AsyncSession] = None
        # OAuth2 token state (instance-level, refreshed lazily).
        self._token: Optional[str] = None
        self._token_expires_at: float = 0.0

    class Valves(BaseModel):
        epo_consumer_key: str = Field(
            default="",
            description="EPO OPS consumer key (register at developers.epo.org). Required for patent search/drawings.",
        )
        epo_consumer_secret: str = Field(
            default="",
            description="EPO OPS consumer secret paired with the consumer key.",
        )
        max_results: int = Field(
            default=10,
            description="Default maximum number of patents returned by search_patents.",
        )
        cache_ttl: int = Field(
            default=3600,
            description="Response cache TTL in seconds (EPO OPS has a 4 GB/week quota — keep high).",
        )
        request_timeout: int = Field(
            default=30,
            description="HTTP timeout in seconds for each EPO OPS call.",
        )

    # -- session helpers ---------------------------------------------------

    def _get_async_session(self) -> AsyncSession:
        """Return a shared AsyncSession, creating it on first use."""
        if self.async_session is None:
            self.async_session = AsyncSession(impersonate="chrome120")
            self.async_session.headers.update({"User-Agent": "m3llm-engineer/0.1"})
        return self.async_session

    # -- OAuth2 ------------------------------------------------------------

    async def _get_token(self) -> str:
        """Return a valid EPO OPS bearer token, refreshing it lazily on expiry.

        Raises RuntimeError if credentials are not configured.
        """
        if self._token and time.time() < self._token_expires_at - _TOKEN_REFRESH_BUFFER:
            return self._token
        if not self.valves.epo_consumer_key or not self.valves.epo_consumer_secret:
            return json.dumps(
                {
                    "error": "EPO OPS credentials not configured. Set epo_consumer_key and epo_consumer_secret in the engineer tool valves (register at developers.epo.org)."
                },
                ensure_ascii=False,
            )
        session = self._get_async_session()
        basic = base64.b64encode(
            f"{self.valves.epo_consumer_key}:{self.valves.epo_consumer_secret}".encode()
        ).decode()
        resp = await session.post(
            EPO_TOKEN_URL,
            headers={
                "Authorization": f"Basic {basic}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data="grant_type=client_credentials",
            timeout=self.valves.request_timeout,
        )
        if resp.status_code != 200:
            return json.dumps(
                {"error": f"EPO OPS auth failed (HTTP {resp.status_code}): {resp.text[:200]}"},
                ensure_ascii=False,
            )
        body = resp.json()
        self._token = body.get("access_token")
        expires_in = int(body.get("expires_in", 1200))
        self._token_expires_at = time.time() + expires_in
        if not self._token:
            return json.dumps({"error": "EPO OPS auth response missing access_token"}, ensure_ascii=False)
        return self._token

    async def _epo_get(self, url: str, params: Optional[Dict[str, Any]] = None, accept: str = "application/json") -> Any:
        """Authenticated GET to EPO OPS with token handling + caching.

        Returns parsed JSON (dict/list) on success, or a JSON error string on failure.
        """
        token = await self._get_token()
        if isinstance(token, str) and token.startswith("{"):
            # _get_token returned an error envelope.
            return token
        cache_key = f"{url}|{params}|{accept}"
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached
        session = self._get_async_session()
        resp = await session.get(
            url,
            params=params,
            headers={"Authorization": f"Bearer {token}", "Accept": accept},
            timeout=self.valves.request_timeout,
        )
        if resp.status_code == 403:
            reason = resp.headers.get("X-Rejection-Reason", "quota exceeded")
            return json.dumps(
                {"error": f"EPO OPS quota exceeded ({reason}). Try again later or narrow the query."},
                ensure_ascii=False,
            )
        if resp.status_code == 404:
            return json.dumps({"error": "Not found on EPO OPS", "url": url}, ensure_ascii=False)
        if resp.status_code != 200:
            return json.dumps(
                {"error": f"EPO OPS request failed (HTTP {resp.status_code}): {resp.text[:200]}"},
                ensure_ascii=False,
            )
        try:
            data = resp.json()
        except Exception:
            return json.dumps(
                {"error": "EPO OPS returned non-JSON response", "url": url},
                ensure_ascii=False,
            )
        _cache_set(cache_key, data, self.valves.cache_ttl)
        return data

    # -- parsing helpers ---------------------------------------------------

    @staticmethod
    def _extract_biblio(pub: dict) -> dict:
        """Extract a compact biblio record from an EPO OPS search/biblio JSON node."""
        out: Dict[str, Any] = {
            "id": "",
            "title": "",
            "applicants": [],
            "inventors": [],
            "cpc": [],
            "ipc": [],
            "publication_date": "",
            "application_date": "",
            "abstract": "",
        }
        # The OPS JSON shape wraps fields under @attributes / bibliographic-data.
        try:
            attrs = pub.get("@attributes", {})
            out["id"] = attrs.get("country", "") + attrs.get("doc-number", "") + attrs.get("kind", "")
        except Exception:
            pass
        bib = pub.get("bibliographic-data", pub)
        # Title
        title_obj = bib.get("invention-title", {})
        if isinstance(title_obj, dict):
            out["title"] = title_obj.get("$", title_obj.get("text", ""))
        elif isinstance(title_obj, list) and title_obj:
            first = title_obj[0]
            out["title"] = first.get("$", first.get("text", "")) if isinstance(first, dict) else str(first)
        # Parties
        parties = bib.get("parties", {})
        applicants = parties.get("applicants", {})
        if isinstance(applicants, dict):
            applicants = applicants.get("applicant", [])
        out["applicants"] = [
            (a.get("applicant-name", {}).get("$", "") if isinstance(a, dict) else str(a))
            for a in (applicants or [])
        ]
        inventors = parties.get("inventors", {})
        if isinstance(inventors, dict):
            inventors = inventors.get("inventor", [])
        out["inventors"] = [
            (i.get("inventor-name", {}).get("$", "") if isinstance(i, dict) else str(i))
            for i in (inventors or [])
        ]
        # Classifications
        cpc_list = bib.get("classifications-cpc", {})
        if isinstance(cpc_list, dict):
            cpc_list = cpc_list.get("classification-cpc", [])
        out["cpc"] = [
            (c.get("text", "") if isinstance(c, dict) else str(c)) for c in (cpc_list or [])
        ]
        ipc_list = bib.get("classifications-ipcr", {})
        if isinstance(ipc_list, dict):
            ipc_list = ipc_list.get("classification-ipcr", [])
        out["ipc"] = [
            (c.get("text", "") if isinstance(c, dict) else str(c)) for c in (ipc_list or [])
        ]
        # Dates
        dates = bib.get("dates-of-publication", {})
        if isinstance(dates, dict):
            pub_dates = dates.get("date-of-publication", [])
            if isinstance(pub_dates, dict):
                pub_dates = [pub_dates]
            if pub_dates:
                out["publication_date"] = pub_dates[0].get("$", "") if isinstance(pub_dates[0], dict) else str(pub_dates[0])
        app_ref = bib.get("application-reference", {})
        if isinstance(app_ref, dict):
            out["application_date"] = app_ref.get("date", "")
        # Abstract
        abstract_obj = bib.get("abstract", {})
        if isinstance(abstract_obj, dict):
            p = abstract_obj.get("p", "")
            if isinstance(p, list):
                out["abstract"] = " ".join(
                    (x.get("$", "") if isinstance(x, dict) else str(x)) for x in p
                )
            elif isinstance(p, dict):
                out["abstract"] = p.get("$", "")
            else:
                out["abstract"] = str(p)
        return out

    # -- public tool methods ----------------------------------------------

    async def search_patents(
        self,
        query: str,
        max_results: Optional[int] = None,
        cpc_prefix: Optional[str] = None,
    ) -> str:
        """Search open patents via the EPO Open Patent Services (OPS) API.

        MANDATORY for any patent / invention / brevet search — NEVER use search_web
        for patents. Always use this tool instead. Covers EP, WO, US, JP, KR, CN and
        90+ patent offices via the EPO OPS aggregation.

        The query should be KEYWORDS describing the technology, not a full sentence.
        Examples: "centrifugal clutch", "hydrogen fuel cell", "variable valve timing".
        Use cpc_prefix to narrow to a CPC section (e.g. "F16" for fastenings,
        "F02" for combustion engines). Do NOT put CPC codes inside the query string.

        Args:
            query: Technology keywords (e.g. "centrifugal clutch").
            max_results: Maximum number of patents to return (default 10, max 100).
            cpc_prefix: Optional CPC classification prefix to filter by (e.g. "F16").

        Returns:
            JSON list of patents with id, title, applicants, inventors, cpc, ipc,
            publication_date, application_date. On error: {"error": "..."}.
        """
        if not query or not query.strip():
            return json.dumps({"error": "query is required (technology keywords)"}, ensure_ascii=False)
        limit = max_results or self.valves.max_results
        limit = max(1, min(int(limit), 100))
        cql = f'ta="{query.strip()}"'
        if cpc_prefix:
            cpc_prefix = cpc_prefix.strip().upper()
            cql = f'cpc="{cpc_prefix}" AND {cql}'
        data = await self._epo_get(
            EPO_SEARCH_URL,
            params={"q": cql, "Range": f"1-{limit}"},
            accept="application/json",
        )
        if isinstance(data, str):
            return data  # error envelope
        # OPS search results are nested under ops:world-patent-data / search-result.
        results: List[dict] = []
        try:
            world = data.get("ops:world-patent-data", {})
            search = world.get("ops:search", {})
            exchange = search.get("exchange-documents", [])
            if isinstance(exchange, dict):
                exchange = [exchange]
            for ex in exchange:
                docs = ex.get("document", [])
                if isinstance(docs, dict):
                    docs = [docs]
                for doc in docs:
                    bib = self._extract_biblio(doc)
                    if bib["id"]:
                        results.append(bib)
        except Exception as exc:
            return json.dumps({"error": f"Failed to parse EPO OPS search response: {exc}"}, ensure_ascii=False)
        if not results:
            return json.dumps(
                {"results": [], "query": query, "cpc_prefix": cpc_prefix, "note": "No patents matched."},
                ensure_ascii=False,
            )
        return json.dumps({"results": results[:limit], "count": len(results[:limit])}, ensure_ascii=False)

    async def get_patent(self, patent_id: str) -> str:
        """Fetch the full bibliographic record of a single patent from EPO OPS.

        Use after search_patents to get the complete record (abstract, applicants,
        inventors, CPC/IPC classifications, dates) for a specific patent.

        Args:
            patent_id: Patent publication number in epodoc format, e.g. "EP3221665A1",
                "US11234567B2", "WO2020123456A1". Country code + number + kind code,
                no spaces or separators.

        Returns:
            JSON object with id, title, applicants, inventors, cpc, ipc,
            publication_date, application_date, abstract. On error: {"error": "..."}.
        """
        pid = (patent_id or "").strip().upper()
        if not pid:
            return json.dumps({"error": "patent_id is required (e.g. EP3221665A1)"}, ensure_ascii=False)
        data = await self._epo_get(
            f"{EPO_PUBLICATION_URL}/{pid}/biblio",
            params={"constituents": "abstract"},
            accept="application/json",
        )
        if isinstance(data, str):
            return data  # error envelope
        try:
            world = data.get("ops:world-patent-data", {})
            exchange = world.get("exchange-documents", {})
            if isinstance(exchange, dict):
                exchange = [exchange]
            docs = []
            for ex in exchange:
                d = ex.get("document", ex)
                if isinstance(d, list):
                    docs.extend(d)
                else:
                    docs.append(d)
            if not docs:
                return json.dumps({"error": f"Patent {pid} not found"}, ensure_ascii=False)
            bib = self._extract_biblio(docs[0])
            return json.dumps(bib, ensure_ascii=False)
        except Exception as exc:
            return json.dumps({"error": f"Failed to parse EPO OPS biblio response: {exc}"}, ensure_ascii=False)

    async def get_patent_drawing(self, patent_id: str, drawing_number: int = 1) -> str:
        """Retrieve a patent drawing from EPO OPS and convert it to PNG for in-chat display.

        EPO OPS serves patent drawings as TIFF. This method fetches the requested
        drawing page, converts TIFF → PNG via Pillow, and returns the PNG as a
        base64 data URL the model can embed as a Markdown image.

        Args:
            patent_id: Patent publication number in epodoc format (e.g. "EP3221665A1").
            drawing_number: 1-indexed page number of the drawing to retrieve (default 1).

        Returns:
            JSON object {"image": "data:image/png;base64,...", "patent_id": "...",
            "drawing_number": N} on success, or {"error": "..."} on failure.
        """
        pid = (patent_id or "").strip().upper()
        if not pid:
            return json.dumps({"error": "patent_id is required (e.g. EP3221665A1)"}, ensure_ascii=False)
        page = max(1, int(drawing_number or 1))
        # Step 1 — inquiry to get the image path.
        inquiry = await self._epo_get(
            f"{EPO_PUBLICATION_URL}/{pid}/images",
            accept="application/json",
        )
        if isinstance(inquiry, str):
            return inquiry  # error envelope
        try:
            world = inquiry.get("ops:world-patent-data", {})
            inq_docs = world.get("document-instance", [])
            if isinstance(inq_docs, dict):
                inq_docs = [inq_docs]
            if not inq_docs:
                return json.dumps({"error": f"No drawings available for patent {pid}"}, ensure_ascii=False)
            link = inq_docs[0].get("@attributes", {}).get("link") or inq_docs[0].get("link", "")
            if not link:
                return json.dumps({"error": f"Could not resolve image link for patent {pid}"}, ensure_ascii=False)
        except Exception as exc:
            return json.dumps({"error": f"Failed to parse EPO OPS image inquiry: {exc}"}, ensure_ascii=False)
        # Step 2 — fetch the image page as TIFF.
        token = await self._get_token()
        if isinstance(token, str) and token.startswith("{"):
            return token
        session = self._get_async_session()
        image_url = f"{EPO_OPS_BASE}/rest-services/{link}" if not link.startswith("http") else link
        resp = await session.get(
            image_url,
            params={"Range": str(page)},
            headers={"Authorization": f"Bearer {token}", "Accept": "application/tiff"},
            timeout=self.valves.request_timeout,
        )
        if resp.status_code != 200:
            return json.dumps(
                {"error": f"EPO OPS image fetch failed (HTTP {resp.status_code}) for {pid} page {page}"},
                ensure_ascii=False,
            )
        # Step 3 — TIFF → PNG via Pillow.
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(resp.content))
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode()
            return json.dumps(
                {
                    "image": f"data:image/png;base64,{b64}",
                    "patent_id": pid,
                    "drawing_number": page,
                },
                ensure_ascii=False,
            )
        except Exception as exc:
            return json.dumps(
                {"error": f"TIFF→PNG conversion failed for {pid} page {page}: {exc}"},
                ensure_ascii=False,
            )

    async def browse_cpc(self, prefix: str = "") -> str:
        """Browse the CPC (Cooperative Patent Classification) hierarchy.

        CPC organizes all patentable technology into ~250 000 categories. The top
        sections most relevant to mechanical engineering start with F (e.g. F16 =
        fastenings, F02 = combustion engines). Pass a prefix to drill into a
        subsection, or empty to list the 9 top-level sections.

        Args:
            prefix: CPC symbol prefix to expand (e.g. "F", "F16", "F16B"). Empty
                string lists the top-level sections A-H plus cross-sectional Y.

        Returns:
            JSON object {"prefix": "...", "entries": [{"symbol": "...", "text": "..."}]}.
            On error: {"error": "..."}.
        """
        sym = (prefix or "").strip().upper()
        if not sym:
            # Static top-level CPC sections (stable, no API call needed).
            sections = [
                {"symbol": "A", "text": "Human necessities"},
                {"symbol": "B", "text": "Performing operations; transporting"},
                {"symbol": "C", "text": "Chemistry; metallurgy"},
                {"symbol": "D", "text": "Textiles; paper"},
                {"symbol": "E", "text": "Fixed constructions"},
                {"symbol": "F", "text": "Mechanical engineering; lighting; heating; weapons; blasting"},
                {"symbol": "G", "text": "Physics"},
                {"symbol": "H", "text": "Electricity"},
                {"symbol": "Y", "text": "General tagging of new technology / cross-sectional"},
            ]
            return json.dumps({"prefix": "", "entries": sections}, ensure_ascii=False)
        # Live CPC lookup via EPO OPS (XML only — parse the classification entries).
        token = await self._get_token()
        if isinstance(token, str) and token.startswith("{"):
            return token
        session = self._get_async_session()
        resp = await session.get(
            f"{EPO_CPC_URL}/{sym}",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/cpc+xml"},
            timeout=self.valves.request_timeout,
        )
        if resp.status_code != 200:
            return json.dumps(
                {"error": f"CPC lookup failed (HTTP {resp.status_code}) for prefix {sym}"},
                ensure_ascii=False,
            )
        # CPC XML is small and simple — extract <classification-symbol> + <text>.
        # Real EPO CPC XML nests each symbol inside a <classification-item>
        # whose sibling branch <class-title> → <title-part> → <text> holds the
        # description. The <text> is NOT a child of <classification-symbol>,
        # so iterating the symbol's descendants never finds it (production bug).
        entries: List[dict] = []
        try:
            import xml.etree.ElementTree as ET

            root = ET.fromstring(resp.text)
            # Strip XML namespaces for easy matching.
            def _local(tag: str) -> str:
                return tag.split("}")[-1]

            def _text_from_title(item) -> str:
                """Find the descriptive text under a <class-title> node."""
                title_node = item.find(".//{*}class-title")
                if title_node is None:
                    return ""
                for t in title_node.iter():
                    if _local(t.tag) in ("text", "title"):
                        txt = (t.text or "").strip()
                        if txt:
                            return txt
                return ""

            # Primary path: real EPO structure wraps each symbol in a
            # <classification-item> with a sibling <class-title> branch.
            items = [n for n in root.iter() if _local(n.tag) == "classification-item"]
            if items:
                for item in items:
                    sym_node = item.find(".//{*}classification-symbol")
                    if sym_node is None:
                        continue
                    symbol = (sym_node.text or "").strip()
                    if not symbol:
                        continue
                    entries.append({"symbol": symbol, "text": _text_from_title(item)})
            else:
                # Fallback for flat shapes (e.g. legacy test fixtures):
                # <classification-symbol> with a sibling <text>/<title>.
                # Build a parent map (stdlib ElementTree has no getparent()).
                parent_map = {child: parent for parent in root.iter() for child in parent}
                for node in root.iter():
                    if _local(node.tag) != "classification-symbol":
                        continue
                    symbol = (node.text or "").strip()
                    if not symbol:
                        continue
                    text = ""
                    parent = parent_map.get(node)
                    if parent is not None:
                        for sib in parent:
                            if sib is node:
                                continue
                            if _local(sib.tag) in ("text", "title"):
                                text = (sib.text or "").strip()
                                break
                    entries.append({"symbol": symbol, "text": text})
        except Exception as exc:
            return json.dumps({"error": f"Failed to parse CPC XML: {exc}"}, ensure_ascii=False)
        if not entries:
            return json.dumps(
                {"prefix": sym, "entries": [], "note": f"No CPC subcategories found under {sym}."},
                ensure_ascii=False,
            )
        return json.dumps({"prefix": sym, "entries": entries}, ensure_ascii=False)

    async def generate_schematic(
        self,
        spec: Any,
        diagram_type: str = "sequence",
    ) -> str:
        """Generate a Mermaid schematic diagram from a JSON spec.

        Produces Mermaid diagram source (sequence or flowchart) describing a machine
        architecture or component interaction. This is the validated Output A path —
        Mermaid renders natively in the OpenWebUI chat. v1 does NOT produce 2D
        dimensioned CAD drawings (deferred to v2).

        Args:
            spec: JSON string (or JSON-parseable) describing the diagram. For a
                sequence diagram: {"title": "...", "actors": ["A","B"], "messages":
                [{"from":"A","to":"B","text":"..."}]}. For a flowchart:
                {"title":"...", "nodes": [{"id":"n1","label":"..."}], "edges":
                [{"from":"n1","to":"n2","label":"..."}]}.
            diagram_type: "sequence" (default) or "flowchart".

        Returns:
            JSON object {"diagram_type": "...", "mermaid": "...", "title": "..."}.
            The mermaid field is ready to render in a Mermaid code block. On error:
            {"error": "..."}.
        """
        dtype = (diagram_type or "sequence").strip().lower()
        if dtype not in ("sequence", "flowchart"):
            return json.dumps(
                {"error": f"diagram_type must be 'sequence' or 'flowchart', got '{diagram_type}'"},
                ensure_ascii=False,
            )
        # Accept either a JSON string or a dict.
        if isinstance(spec, dict):
            data = spec
        else:
            try:
                data = json.loads(spec)
            except Exception as exc:
                return json.dumps(
                    {"error": f"spec must be valid JSON: {exc}"},
                    ensure_ascii=False,
                )
        if not isinstance(data, dict):
            return json.dumps({"error": "spec must be a JSON object"}, ensure_ascii=False)
        title = data.get("title", "")
        if dtype == "sequence":
            mermaid = self._mermaid_sequence(data, title)
        else:
            mermaid = self._mermaid_flowchart(data, title)
        return json.dumps(
            {"diagram_type": dtype, "mermaid": mermaid, "title": title},
            ensure_ascii=False,
        )

    # -- Mermaid generators ------------------------------------------------

    @staticmethod
    def _mermaid_sequence(data: dict, title: str) -> str:
        actors = data.get("actors", [])
        messages = data.get("messages", [])
        lines: List[str] = []
        if title:
            # Mermaid frontmatter — a bare `title:` line above the diagram
            # type is invalid syntax; the `---\ntitle: ...\n---` block is
            # the supported form for every diagram type.
            lines.append(f"---\ntitle: {_mermaid_clean(title)}\n---")
        lines.append("sequenceDiagram")
        for actor in actors:
            if isinstance(actor, dict):
                aid = _mermaid_clean_id(actor.get("id", actor.get("name", "")))
                alabel = _mermaid_clean(actor.get("label", aid))
                lines.append(f"participant {aid} as {alabel}")
            else:
                lines.append(f"participant {_mermaid_clean_id(actor)}")
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            src = _mermaid_clean_id(msg.get("from", ""))
            dst = _mermaid_clean_id(msg.get("to", ""))
            # Skip messages with an empty participant id on either side —
            # Mermaid refuses to render a sequenceDiagram with an empty id
            # (silent broken render otherwise).
            if not src or not dst:
                continue
            text = _mermaid_clean(msg.get("text", ""))
            arrow = _mermaid_arrow(msg.get("arrow", "->>"), _MERMAID_SEQ_ARROWS, "->>")
            lines.append(f"{src} {arrow} {dst}: {text}")
        return "\n".join(lines)

    @staticmethod
    def _mermaid_flowchart(data: dict, title: str) -> str:
        nodes = data.get("nodes", [])
        edges = data.get("edges", [])
        lines: List[str] = []
        if title:
            lines.append(f"---\ntitle: {_mermaid_clean(title)}\n---")
        lines.append("flowchart TD")
        for node in nodes:
            if not isinstance(node, dict):
                continue
            nid = _mermaid_clean_id(node.get("id", ""))
            nlabel = _mermaid_clean(node.get("label", nid))
            shape = node.get("shape", "[]")
            if shape == "[]":
                lines.append(f'    {nid}["{nlabel}"]')
            elif shape == "()":
                lines.append(f'    {nid}("{nlabel}")')
            elif shape == "{}":
                lines.append(f'    {nid}{{"{nlabel}"}}')
            else:
                lines.append(f'    {nid}["{nlabel}"]')
        for edge in edges:
            if not isinstance(edge, dict):
                continue
            src = _mermaid_clean_id(edge.get("from", ""))
            dst = _mermaid_clean_id(edge.get("to", ""))
            # Skip edges with an empty node id on either side — Mermaid
            # refuses to render a flowchart with an empty node id.
            if not src or not dst:
                continue
            elabel = _mermaid_clean(edge.get("label", ""))
            arrow = _mermaid_arrow(edge.get("arrow", "-->"), _MERMAID_FLOW_ARROWS, "-->")
            if elabel:
                lines.append(f"    {src} {arrow}|{elabel}| {dst}")
            else:
                lines.append(f"    {src} {arrow} {dst}")
        return "\n".join(lines)