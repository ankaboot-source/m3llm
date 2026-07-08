"""
title: SciSearch
author: Badreddine
description: Global scientific paper search tool (OpenAlex, arXiv, Semantic Scholar, PubMed) with PDF download via Sci-Hub mirror (sci-hub.africa). Prioritizes Tunisian research when relevant. Can also synthesize the state of the art on a specific topic.
requirements: curl-cffi
version: 2.1.0
"""

import asyncio
import json
import subprocess
from typing import Optional, List
from pydantic import BaseModel, Field
from curl_cffi.requests import AsyncSession, Session


OPENALEX_API = "https://api.openalex.org"
ARXIV_API = "https://export.arxiv.org/api/query"
SEMANTIC_SCHOLAR_API = "https://api.semanticscholar.org/graph/v1"
PUBMED_ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_ESUMMARY = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"

# Domains that should never be presented as primary open-access links
BLACKLISTED_HOSTS = {
    "sciencedirect.com", "elsevier.com", "springer.com", "link.springer.com",
    "wiley.com", "onlinelibrary.wiley.com", "tandfonline.com", "nature.com",
    "ieee.org", "ieeexplore.ieee.org", "acs.org", "pubs.acs.org", "cell.com",
    "thelancet.com", "nejm.org", "jstor.org", "cambridge.org", "oup.com",
    "oxfordacademic.oup.com", "karger.com", "sagepub.com", "journals.lww.com",
    "dl.acm.org", "sci-hub.se", "sci-hub.st", "sci-hub.wf", "sci-hub.ren"
}

SCIMESH_AVAILABLE = False
try:
    import scimesh
    SCIMESH_AVAILABLE = True
except ImportError:
    pass


# Per-provider in-memory cache: cache_key -> list[dict]
# Keyed by (provider, query, max_results, year_from, year_to).
# `lru_cache` doesn't work on async callables, so we use a module-level dict
# with a sync lookup helper exposed to `_search_*` async methods.
_provider_cache: dict = {}


def _cache_get(key):
    """Sync cache lookup — safe to call from async code."""
    return _provider_cache.get(key)


def _cache_set(key, value):
    """Sync cache insert — safe to call from async code."""
    _provider_cache[key] = value


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        # `self.session` is a sync `curl_cffi` session. It is used by
        # legacy sync methods (preserved for backward compatibility) and
        # by the few non-async helpers (`get_paper`, `get_scihub_url`).
        # The new async provider fetchers use `self.async_session`.
        self.session = Session(impersonate="chrome120")
        self.session.headers.update({"User-Agent": "SciSearch-OpenWebUI/1.0"})
        # Async session is lazily created on first async call because
        # `AsyncSession()` is not always safe to instantiate at import
        # time (event loop may not exist yet in some embedding contexts).
        self.async_session: Optional[AsyncSession] = None

    class Valves(BaseModel):
        scihub_mirror: str = Field(default="https://sci-hub.africa", description="Sci-Hub mirror URL")
        default_providers: str = Field(default="openalex,arxiv,semantic_scholar,pubmed", description="Providers: openalex, arxiv, semantic_scholar, pubmed")
        max_results: int = Field(default=10, description="Max results")
        openalex_api_key: str = Field(default="", description="OpenAlex API key (optional)")
        use_scimesh: bool = Field(default=True, description="Use scimesh if available")

    def _run_scimesh(self, args: List[str]) -> dict:
        if not SCIMESH_AVAILABLE:
            return {"error": "scimesh not available"}
        cmd = ["scimesh"] + args
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if result.returncode != 0:
                return {"error": result.stderr}
            return {"output": result.stdout}
        except FileNotFoundError:
            return {"error": "scimesh not installed"}
        except Exception as e:
            return {"error": str(e)}

    def _get_async_session(self) -> AsyncSession:
        """Return a shared AsyncSession, creating it on first use."""
        if self.async_session is None:
            self.async_session = AsyncSession(impersonate="chrome120")
            self.async_session.headers.update({"User-Agent": "SciSearch-OpenWebUI/1.0"})
        return self.async_session

    async def _search_openalex(self, query: str, max_results: int,
                                year_from: Optional[int] = None, year_to: Optional[int] = None) -> List[dict]:
        import re
        # Cache lookup (sync helper — lru_cache is unsuitable for async).
        cache_key = ("openalex", query, max_results, year_from, year_to)
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

        simple_query = re.sub(r'[^\w\s]', ' ', query)
        simple_query = re.sub(r'\s+', ' ', simple_query).strip()

        url = f"{OPENALEX_API}/works"
        params = {"search": simple_query, "per_page": max_results}
        if year_from:
            params["from_publication_date"] = f"{year_from}-01-01"
        if year_to:
            params["to_publication_date"] = f"{year_to}-12-31"

        session = self._get_async_session()
        headers = {}
        if self.valves.openalex_api_key:
            headers["Authorization"] = f"Bearer {self.valves.openalex_api_key}"
        try:
            resp = await session.get(url, params=params, headers=headers, timeout=30)
            resp.raise_for_status()
            results = [self._format_paper(w) for w in resp.json().get("results", [])]
            results = [r for r in results if r is not None]
        except Exception:
            results = []
        _cache_set(cache_key, results)
        return results

    async def _search_arxiv(self, query: str, max_results: int,
                             year_from: Optional[int] = None, year_to: Optional[int] = None) -> List[dict]:
        cache_key = ("arxiv", query, max_results, year_from, year_to)
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

        params = {"search_query": f"all:{query}", "max_results": max_results, "sortBy": "relevance"}
        session = self._get_async_session()
        try:
            import xml.etree.ElementTree as ET
            resp = await session.get(ARXIV_API, params=params, timeout=30)
            root = ET.fromstring(resp.content)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            papers = []
            for entry in root.findall("atom:entry", ns)[:max_results]:
                pub_elem = entry.find("atom:published", ns)
                pub_year = pub_elem.text[:4] if pub_elem is not None and pub_elem.text else ""
                if year_from and pub_year and int(pub_year) < year_from:
                    continue
                if year_to and pub_year and int(pub_year) > year_to:
                    continue
                id_elem = entry.find('atom:id', ns)
                if id_elem is not None and id_elem.text:
                    arxiv_id = id_elem.text.split('/')[-1]
                else:
                    arxiv_id = ""
                title_elem = entry.find("atom:title", ns)
                if title_elem is not None and title_elem.text:
                    title = title_elem.text.replace("\n", " ").strip()
                else:
                    title = ""
                summary_elem = entry.find("atom:summary", ns)
                if summary_elem is not None and summary_elem.text:
                    summary = summary_elem.text.replace("\n", " ").strip()[:500]
                else:
                    summary = ""
                authors = []
                for a in entry.findall("atom:author", ns)[:5]:
                    name_elem = a.find("atom:name", ns)
                    if name_elem is not None:
                        name_text = name_elem.text
                        if name_text:
                            authors.append(name_text)
                paper = {
                    "id": f"arXiv:{arxiv_id}",
                    "doi": "", "title": title,
                    "authors": authors,
                    "year": pub_year,
                    "open_access": True,
                    "oa_url": f"https://arxiv.org/pdf/{arxiv_id}" if arxiv_id else "",
                    "host": "arXiv",
                    "abstract": summary
                }
                papers.append(paper)
        except Exception:
            papers = []
        _cache_set(cache_key, papers)
        return papers

    async def _search_semantic_scholar(self, query: str, max_results: int,
                                        year_from: Optional[int] = None, year_to: Optional[int] = None) -> List[dict]:
        cache_key = ("semantic_scholar", query, max_results, year_from, year_to)
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

        url = f"{SEMANTIC_SCHOLAR_API}/paper/search"
        params = {
            "query": query,
            "limit": min(max_results, 100),
            "fields": "title,authors,year,abstract,openAccessPdf,externalIds,venue"
        }
        session = self._get_async_session()
        try:
            resp = await session.get(url, params=params, timeout=30)
            if resp.status_code == 429:
                _cache_set(cache_key, [])
                return []  # Rate limited — graceful fallback
            resp.raise_for_status()
            data = resp.json().get("data", [])
            papers = []
            for item in data[:max_results]:
                year = item.get("year")
                if year_from and year and year < year_from:
                    continue
                if year_to and year and year > year_to:
                    continue
                ext_ids = item.get("externalIds") or {}
                doi = ext_ids.get("DOI", "")
                arxiv_id = ext_ids.get("ArXiv", "")
                oa_pdf = item.get("openAccessPdf") or {}
                oa_url = oa_pdf.get("url", "")
                # Replace paywalled/uncertain URLs with Sci-Hub via DOI
                if oa_url and self._is_blacklisted(oa_url):
                    oa_url = ""
                if not oa_url and arxiv_id:
                    oa_url = f"https://arxiv.org/pdf/{arxiv_id}"
                if not oa_url and doi:
                    oa_url = f"{self.valves.scihub_mirror}/{doi}"
                title = item.get("title", "")
                if not title:
                    continue
                papers.append({
                    "id": doi or item.get("paperId", ""),
                    "doi": doi, "title": title,
                    "authors": [a.get("name", "") for a in item.get("authors", [])[:5]],
                    "year": year or "",
                    "open_access": bool(oa_pdf.get("url")),
                    "oa_url": oa_url,
                    "host": item.get("venue", "") or "Semantic Scholar",
                    "abstract": (item.get("abstract") or "")[:500]
                })
        except Exception:
            papers = []
        _cache_set(cache_key, papers)
        return papers

    async def _search_pubmed(self, query: str, max_results: int,
                              year_from: Optional[int] = None, year_to: Optional[int] = None) -> List[dict]:
        cache_key = ("pubmed", query, max_results, year_from, year_to)
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

        session = self._get_async_session()
        try:
            # Step 1: esearch to get PMIDs
            search_params = {
                "db": "pubmed",
                "term": query,
                "retmax": max_results,
                "retmode": "json",
                "sort": "relevance"
            }
            if year_from:
                search_params["mindate"] = f"{year_from}/01/01"
                search_params["datetype"] = "pdat"
            if year_to:
                search_params["maxdate"] = f"{year_to}/12/31"
                search_params["datetype"] = "pdat"

            resp = await session.get(PUBMED_ESEARCH, params=search_params, timeout=30)
            resp.raise_for_status()
            idlist = resp.json().get("esearchresult", {}).get("idlist", [])
            if not idlist:
                _cache_set(cache_key, [])
                return []

            # Step 2: esummary to get details
            summary_params = {
                "db": "pubmed",
                "id": ",".join(idlist[:max_results]),
                "retmode": "json"
            }
            resp = await session.get(PUBMED_ESUMMARY, params=summary_params, timeout=30)
            resp.raise_for_status()
            result = resp.json().get("result", {})
            papers = []
            for pmid in result.get("uids", []):
                item = result.get(pmid, {})
                title = item.get("title", "")
                if not title:
                    continue
                # Extract DOI from articleids or elocationid
                doi = ""
                for aid in item.get("articleids", []):
                    if aid.get("idtype") == "doi":
                        doi = aid.get("value", "")
                        break
                if not doi:
                    eloc = item.get("elocationid", "")
                    if eloc.startswith("doi: "):
                        doi = eloc[5:]
                # Extract year from pubdate
                pubdate = item.get("pubdate", "")
                year = pubdate[:4] if pubdate and pubdate[:4].isdigit() else ""
                # OA URL: Sci-Hub via DOI (PubMed doesn't provide OA URLs directly)
                oa_url = f"{self.valves.scihub_mirror}/{doi}" if doi else ""
                papers.append({
                    "id": doi or pmid,
                    "doi": doi, "title": title,
                    "authors": [a.get("name", "") for a in item.get("authors", [])[:5]],
                    "year": year,
                    "open_access": False,
                    "oa_url": oa_url,
                    "host": item.get("source", "") or "PubMed",
                    "abstract": ""
                })
        except Exception:
            papers = []
        _cache_set(cache_key, papers)
        return papers

    @staticmethod
    def _normalize_title(title: str) -> str:
        import re
        t = title.lower().strip()
        t = re.sub(r'[^\w\s]', '', t)
        t = re.sub(r'\s+', ' ', t)
        return t

    @staticmethod
    def _deduplicate(papers: List[dict]) -> List[dict]:
        """Remove duplicates by normalized DOI and title similarity."""
        seen_doi = set()
        seen_title = set()
        result = []
        for p in papers:
            doi = (p.get("doi") or "").lower().strip()
            title_key = Tools._normalize_title(p.get("title", ""))
            if doi and doi in seen_doi:
                continue
            if title_key and title_key in seen_title:
                continue
            if doi:
                seen_doi.add(doi)
            if title_key:
                seen_title.add(title_key)
            result.append(p)
        return result

    @staticmethod
    def _interleave(provider_results: List[List[dict]]) -> List[dict]:
        """Round-robin interleave results from multiple providers for balanced coverage."""
        interleaved = []
        max_len = max(len(r) for r in provider_results) if provider_results else 0
        for i in range(max_len):
            for results in provider_results:
                if i < len(results):
                    interleaved.append(results[i])
        return interleaved

    @staticmethod
    def _reconstruct_abstract(work: dict) -> str:
        aii = work.get("abstract_inverted_index")
        if not aii:
            return ""
        words = {}
        for word, positions in aii.items():
            for pos in positions:
                words[pos] = word
        return " ".join(words[k] for k in sorted(words.keys()))[:500]

    @staticmethod
    def _is_blacklisted(url: str) -> bool:
        if not url:
            return True
        from urllib.parse import urlparse
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            if domain.startswith("www."):
                domain = domain[4:]
            for blacklisted in BLACKLISTED_HOSTS:
                if domain == blacklisted or domain.endswith("." + blacklisted):
                    return True
            return False
        except Exception:
            return True

    @staticmethod
    def _get_host_name(work: dict) -> str:
        pl = work.get("primary_location") or {}
        source = pl.get("source") or {}
        return source.get("display_name", "")

    def _format_paper(self, work: dict) -> Optional[dict]:
        doi = work.get("doi", "")
        host = self._get_host_name(work)
        oa_url = ""

        # Strategy 1: Force arXiv PDF if host is arXiv or arxiv in locations
        if "arxiv" in host.lower():
            arxiv_id = None
            for loc in work.get("locations") or []:
                landing = (loc or {}).get("landing_page_url", "")
                if "arxiv.org" in landing:
                    parts = landing.rstrip("/").split("/")
                    if parts:
                        arxiv_id = parts[-1]
                        break
            if arxiv_id:
                oa_url = f"https://arxiv.org/pdf/{arxiv_id}"

        # Strategy 2: Use best_oa_location if available and not blacklisted
        if not oa_url:
            best_oa = work.get("best_oa_location") or {}
            candidate = best_oa.get("url_for_pdf") or best_oa.get("landing_page_url") or work.get("open_access", {}).get("oa_url", "")
            if candidate and not self._is_blacklisted(candidate):
                oa_url = candidate

        # Strategy 3: Sci-Hub fallback via DOI for paywalled or no-OA papers
        if not oa_url and doi:
            oa_url = f"{self.valves.scihub_mirror}/{doi}"

        # Strategy 4: No longer exclude — return paper even without URL (like Google Scholar)
        title = work.get("title", "")
        if not title:
            return None

        return {
            "id": doi, "doi": doi, "title": title,
            "authors": [a["author"]["display_name"] for a in work.get("authorships", [])[:5]],
            "year": work.get("publication_year", ""), "open_access": work.get("open_access", {}).get("is_oa", False),
            "oa_url": oa_url,
            "host": host,
            "abstract": self._reconstruct_abstract(work)
        }

    async def search_papers(self, query: str, max_results: Optional[int] = None, 
                           providers: Optional[str] = None, output_format: str = "json",
                           year_from: Optional[int] = None, year_to: Optional[int] = None) -> str:
        """Search for scientific and academic papers across OpenAlex, arXiv, Semantic Scholar, and PubMed.
        
        MANDATORY for any scientific article search — NEVER use search_web or web_search 
        for scientific papers. Always use this tool instead.
        
        The query should be KEYWORDS, not a full sentence. NEVER put years or dates in the 
        query — use year_from/year_to for date filtering instead.
        Good: "Tunisia", "renewable energy", "deep learning medical imaging"
        Bad: "articles scientifiques récents sur la Tunisie" → Better: "Tunisia"
        Bad: "Tunisia 2023 2024" → NEVER put years in query, use year_from=2023, year_to=2024
        
        Args:
            query: Search keywords (e.g., "Tunisia", "climate change North Africa", "machine learning").
                   Do NOT include years/dates in the query.
            max_results: Max results to return (default: 10)
            providers: Comma-separated providers (default: "openalex,arxiv,semantic_scholar,pubmed")
            output_format: "json" or "bibtex"
            year_from: Filter papers published from this year. IMPORTANT: When user asks for 
                       "recent" or "latest" papers, set this to current_year - 1 or current_year.
                       (e.g., 2024 for recent papers in 2025)
            year_to: Filter papers published up to this year (e.g., 2025)
        
        Returns:
            JSON list of articles with title, authors, DOI, year, open access status, abstract.
            Results are interleaved across providers and deduplicated by DOI/title.
            Paywalled papers are included with Sci-Hub mirror URLs as fallback.
        """
        max_results = max_results or self.valves.max_results
        providers = providers or self.valves.default_providers
        
        if self.valves.use_scimesh and SCIMESH_AVAILABLE:
            scimesh_args = ["search", query, "-p", providers, "-n", str(max_results), "-f", "json"]
            if year_from:
                scimesh_args += ["--year-from", str(year_from)]
            if year_to:
                scimesh_args += ["--year-to", str(year_to)]
            result = self._run_scimesh(scimesh_args)
            if "error" not in result:
                return result.get("output", "")
        
        results = []
        provider_results = []
        # Run all providers concurrently using the async event loop directly
        # (no thread offload — the providers are now true async coroutines
        # driving `AsyncSession`).
        tasks = []
        for p in providers.split(","):
            p = p.strip()
            if p == "openalex":
                tasks.append(self._search_openalex(query, max_results, year_from, year_to))
            elif p == "arxiv":
                tasks.append(self._search_arxiv(query, max_results, year_from, year_to))
            elif p == "semantic_scholar":
                tasks.append(self._search_semantic_scholar(query, max_results, year_from, year_to))
            elif p == "pubmed":
                tasks.append(self._search_pubmed(query, max_results, year_from, year_to))

        if tasks:
            raw = await asyncio.gather(*tasks, return_exceptions=True)
            for r in raw:
                if isinstance(r, list):
                    provider_results.append(r)
        
        # Interleave results from all providers (round-robin) then deduplicate
        results = self._deduplicate(self._interleave(provider_results))
        
        if not results:
            return json.dumps([{"error": "No results", "query": query}])
        
        if output_format == "bibtex":
            lines = []
            for r in results:
                if not r.get("title"):
                    continue
                doi, title, authors, year = r.get("doi", ""), r.get("title", ""), r.get("authors", []), r.get("year", "")
                key = doi.split("/")[-1] if doi else title.split()[0].lower()
                lines.append(f"@article{{{key},\n  title={{{title}}},\n  author={{{' and '.join(authors)}}},\n  year={{{year}}},\n  doi={{{doi}}}}}")
            return "\n\n".join(lines)
        
        # Filter out any error entries or empty results
        filtered = [r for r in results if r.get("title") and not r.get("error")]
        return json.dumps(filtered[:max_results], indent=2, ensure_ascii=False)

    async def get_paper(self, doi: str, output_format: str = "json") -> str:
        """Get a specific scientific paper by its DOI.
        
        Args:
            doi: DOI identifier (e.g., "10.1038/nature12373")
            output_format: "json" or "bibtex"
        
        Returns:
            Paper details: title, authors, DOI, year, abstract, open access status
        """
        if self.valves.use_scimesh and SCIMESH_AVAILABLE:
            result = self._run_scimesh(["get", doi, "-f", output_format])
            if "error" not in result:
                return result.get("output", "")
        
        if doi.startswith("arXiv:"):
            arxiv_id = doi.replace("arXiv:", "")
            papers = await self._search_arxiv(arxiv_id, 1)
            if papers and papers[0].get("title"):
                return json.dumps(papers[0], indent=2)
        
        url = f"{OPENALEX_API}/works/{doi}"
        try:
            resp = self.session.get(url, timeout=15)
            if resp.status_code == 200:
                paper = self._format_paper(resp.json())
                if paper:
                    return json.dumps(paper, indent=2)
        except:
            pass
        return json.dumps({"error": "Paper not found", "doi": doi})

    async def get_citations(self, doi: str, direction: str = "in", max_results: Optional[int] = None) -> str:
        """Get citation graph for a paper — papers that cite it or that it cites.
        
        Args:
            doi: DOI of the source paper
            direction: "in" (papers citing this paper) or "out" (papers cited by this paper)
            max_results: Max results to return (default: 10)
        
        Returns:
            JSON list of related papers via citations
        """
        max_results = max_results or self.valves.max_results
        if self.valves.use_scimesh and SCIMESH_AVAILABLE:
            result = self._run_scimesh(["citations", doi, "--direction", direction, "-n", str(max_results)])
            if "error" not in result:
                return result.get("output", "")
        return json.dumps([{"error": "Use scimesh for citations or implement via OpenAlex API"}])

    async def download_pdf(self, doi: str, use_scihub: bool = True) -> str:
        """Download PDF of a paper via Sci-Hub.
        
        Args:
            doi: DOI of the paper
            use_scihub: Use Sci-Hub as source (default: True)
        
        Returns:
            Download URL or error message
        """
        if self.valves.use_scimesh and SCIMESH_AVAILABLE:
            cmd = ["download", doi]
            if use_scihub:
                cmd.append("--scihub")
            result = self._run_scimesh(cmd)
            if "error" not in result:
                return result.get("output", "")
        return await self.get_scihub_url(doi)

    async def get_bibtex(self, doi: str) -> str:
        """Get BibTeX reference for a paper by DOI.
        
        Args:
            doi: DOI of the paper
        
        Returns:
            BibTeX formatted reference
        """
        return await self.get_paper(doi, output_format="bibtex")

    async def get_scihub_url(self, doi: str) -> str:
        """Get Sci-Hub URL for a paper by DOI.
        
        Args:
            doi: DOI of the paper
        
        Returns:
            JSON with Sci-Hub URL and availability status
        """
        mirror = self.valves.scihub_mirror
        url = f"{mirror}/{doi}"
        try:
            resp = self.session.head(url, timeout=10, allow_redirects=True)
            available = resp.status_code == 200
        except:
            available = False
        return json.dumps({"doi": doi, "scihub_url": url, "available": available, "mirror": mirror}, indent=2)

    async def search_and_download(self, query: str, max_results: Optional[int] = None, download_first: bool = True,
                                   year_from: Optional[int] = None, year_to: Optional[int] = None) -> str:
        """Search for scientific papers and optionally download the first result.
        
        NEVER use search_web for scientific papers — always use this method or search_papers.
        The query should be KEYWORDS, not a full sentence.
        
        Args:
            query: Search keywords (e.g., "Tunisia", "machine learning")
            max_results: Max results to return (default: 5)
            download_first: Download PDF of first result (default: True)
            year_from: Filter papers published from this year (e.g., 2020)
            year_to: Filter papers published up to this year (e.g., 2025)
        
        Returns:
            Search result with DOI and Sci-Hub URL if available
        """
        result = await self.search_papers(query, max_results=max_results or 5, 
                                          year_from=year_from, year_to=year_to)
        try:
            papers = json.loads(result)
            if not papers or "error" in papers[0]:
                return json.dumps({"error": "No papers found"})
            first = papers[0]
            doi = first.get("doi") or first.get("id", "")
            out = {"query": query, "found": len(papers), "paper": first, "doi": doi}
            if download_first and doi:
                out["scihub_url"] = f"{self.valves.scihub_mirror}/{doi}"
            return json.dumps(out, indent=2, ensure_ascii=False)
        except:
            return json.dumps({"error": "Failed to parse results"})
