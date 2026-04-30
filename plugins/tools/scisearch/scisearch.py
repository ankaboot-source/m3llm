"""
title: SciSearch - Scientific Paper Search & PDF Download
author: Badreddine
description: Search scientific papers via OpenAlex, arXiv and download PDFs via Sci-Hub mirror (sci-hub.africa)
requirements: requests
version: 1.2.0
"""

import json
import subprocess
from typing import Optional, List
from pydantic import BaseModel, Field
import requests


OPENALEX_API = "https://api.openalex.org"
ARXIV_API = "http://export.arxiv.org/api/query"

SCIMESH_AVAILABLE = False
try:
    import scimesh
    SCIMESH_AVAILABLE = True
except ImportError:
    pass


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "SciSearch-OpenWebUI/1.0"})

    class Valves(BaseModel):
        scihub_mirror: str = Field(default="https://sci-hub.africa", description="Sci-Hub mirror URL")
        default_providers: str = Field(default="openalex,arxiv", description="Providers: openalex, arxiv")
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

    def _search_openalex(self, query: str, max_results: int) -> List[dict]:
        # Simplify query for OpenAlex: remove complex operators, just keep words
        import re
        simple_query = re.sub(r'[^\w\s]', ' ', query)  # Remove special chars
        simple_query = re.sub(r'\s+', ' ', simple_query).strip()  # Normalize spaces
        
        url = f"{OPENALEX_API}/works"
        params = {"search": simple_query, "per_page": max_results,
                  "select": "id,title,doi,authorships,publication_year,open_access,host_venue,abstract"}
        if self.valves.openalex_api_key:
            self.session.headers["Authorization"] = f"Bearer {self.valves.openalex_api_key}"
        try:
            resp = self.session.get(url, params=params, timeout=30)
            resp.raise_for_status()
            return [self._format_paper(w) for w in resp.json().get("results", [])]
        except Exception as e:
            return []

    def _search_arxiv(self, query: str, max_results: int) -> List[dict]:
        params = {"search_query": f"all:{query}", "max_results": max_results, "sortBy": "relevance"}
        try:
            import xml.etree.ElementTree as ET
            resp = self.session.get(ARXIV_API, params=params, timeout=30)
            root = ET.fromstring(resp.content)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            papers = []
            for entry in root.findall("atom:entry", ns)[:max_results]:
                arxiv_id = entry.find('atom:id', ns).text.split('/')[-1]
                paper = {
                    "id": f"arXiv:{arxiv_id}",
                    "doi": "", "title": entry.find("atom:title", ns).text.replace("\n", " ").strip(),
                    "authors": [a.find("atom:name", ns).text for a in entry.findall("atom:author", ns)[:5]],
                    "year": entry.find("atom:published", ns).text[:4] if entry.find("atom:published", ns) is not None else "",
                    "open_access": True, 
                    "oa_url": f"https://arxiv.org/pdf/{arxiv_id}", 
                    "host": "arXiv",
                    "abstract": entry.find("atom:summary", ns).text.replace("\n", " ").strip()[:500]
                }
                papers.append(paper)
            return papers
        except Exception as e:
            return []

    def _format_paper(self, work: dict) -> dict:
        oa_url = work.get("open_access", {}).get("oa_url", "")
        doi = work.get("doi", "")
        
        # Always try to provide a sci-hub URL if no OA URL
        if not oa_url and doi:
            oa_url = f"{self.valves.scihub_mirror}/{doi}"
        elif not oa_url and doi:
            # Last resort: generic sci-hub URL
            oa_url = f"{self.valves.scihub_mirror}/{doi}"
            
        return {
            "id": doi, "doi": doi, "title": work.get("title", ""),
            "authors": [a["author"]["display_name"] for a in work.get("authorships", [])[:5]],
            "year": work.get("publication_year", ""), "open_access": work.get("open_access", {}).get("is_oa", False),
            "oa_url": oa_url,
            "host": work.get("host_venue", {}).get("display_name", ""),
            "abstract": work.get("abstract", "")[:500] if work.get("abstract") else ""
        }

    async def search_papers(self, query: str, max_results: Optional[int] = None, 
                           providers: Optional[str] = None, output_format: str = "json") -> str:
        """Search papers. Tries scimesh first, falls back to direct API."""
        max_results = max_results or self.valves.max_results
        providers = providers or self.valves.default_providers
        
        if self.valves.use_scimesh and SCIMESH_AVAILABLE:
            result = self._run_scimesh(["search", query, "-p", providers, "-n", str(max_results), "-f", "json"])
            if "error" not in result:
                return result.get("output", "")
        
        results = []
        for p in providers.split(","):
            p = p.strip()
            if p == "openalex":
                results.extend(self._search_openalex(query, max_results))
            elif p == "arxiv":
                results.extend(self._search_arxiv(query, max_results))
        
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
        """Get paper by DOI."""
        if self.valves.use_scimesh and SCIMESH_AVAILABLE:
            result = self._run_scimesh(["get", doi, "-f", output_format])
            if "error" not in result:
                return result.get("output", "")
        
        if doi.startswith("arXiv:"):
            arxiv_id = doi.replace("arXiv:", "")
            papers = self._search_arxiv(arxiv_id, 1)
            if papers and papers[0].get("title"):
                return json.dumps(papers[0], indent=2)
        
        url = f"{OPENALEX_API}/works/{doi}"
        try:
            resp = self.session.get(url, timeout=15)
            if resp.status_code == 200:
                return json.dumps(self._format_paper(resp.json()), indent=2)
        except:
            pass
        return json.dumps({"error": "Paper not found", "doi": doi})

    async def get_citations(self, doi: str, direction: str = "in", max_results: Optional[int] = None) -> str:
        """Get citation graph."""
        max_results = max_results or self.valves.max_results
        if self.valves.use_scimesh and SCIMESH_AVAILABLE:
            result = self._run_scimesh(["citations", doi, "--direction", direction, "-n", str(max_results)])
            if "error" not in result:
                return result.get("output", "")
        return json.dumps([{"error": "Use scimesh for citations or implement via OpenAlex API"}])

    async def download_pdf(self, doi: str, use_scihub: bool = True) -> str:
        """Download PDF."""
        if self.valves.use_scimesh and SCIMESH_AVAILABLE:
            cmd = ["download", doi]
            if use_scihub:
                cmd.append("--scihub")
            result = self._run_scimesh(cmd)
            if "error" not in result:
                return result.get("output", "")
        return json.dumps({"error": "PDF download requires scimesh", "doi": doi})

    async def get_bibtex(self, doi: str) -> str:
        """Get BibTeX."""
        return await self.get_paper(doi, output_format="bibtex")

    async def get_scihub_url(self, doi: str) -> str:
        """Get Sci-Hub URL."""
        mirror = self.valves.scihub_mirror
        url = f"{mirror}/{doi}"
        try:
            resp = self.session.head(url, timeout=10, allow_redirects=True)
            available = resp.status_code == 200
        except:
            available = False
        return json.dumps({"doi": doi, "scihub_url": url, "available": available, "mirror": mirror}, indent=2)

    async def search_and_download(self, query: str, max_results: Optional[int] = None, download_first: bool = True) -> str:
        """Search and optionally download first result."""
        result = await self.search_papers(query, max_results=max_results or 5)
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