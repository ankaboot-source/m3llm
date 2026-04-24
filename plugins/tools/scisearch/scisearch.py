"""
title: SciSearch - Scientific Paper Search & PDF Download
author: Badreddine
description: Search scientific papers via arXiv, OpenAlex, Semantic Scholar and download PDFs via Sci-Hub mirror (sci-hub.africa)
requirements: scimesh, requests
version: 1.0.0
"""


import json
import subprocess
import re
import os
from typing import Optional, List
from pydantic import BaseModel, Field
import requests


SCIHUB_MIRRORS = [
    "https://sci-hub.africa",
    "https://sci-hub.se",
    "https://sci-hub.st",
]


class Tools:
    def __init__(self):
        """Initialize the SciSearch tool."""
        self.valves = self.Valves()

    class Valves(BaseModel):
        scihub_mirror: str = Field(
            default="https://sci-hub.africa",
            description="Sci-Hub mirror URL for PDF downloads"
        )
        default_providers: str = Field(
            default="openalex,arxiv",
            description="Default search providers (comma-separated): openalex, arxiv, semantic_scholar, scopus, crossref"
        )
        max_results: int = Field(
            default=10,
            description="Maximum number of results to return"
        )
        openalex_api_key: str = Field(
            default="",
            description="OpenAlex API key (optional, for higher rate limits)"
        )
        semantic_scholar_api_key: str = Field(
            default="",
            description="Semantic Scholar API key (optional)"
        )

    def _run_scimesh(self, args: List[str]) -> dict:
        """Run scimesh CLI command."""
        cmd = ["scimesh"] + args
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60
            )
            if result.returncode != 0:
                return {"error": result.stderr}
            return {"output": result.stdout}
        except FileNotFoundError:
            return {"error": "scimesh not installed. Run: pip install scimesh"}
        except subprocess.TimeoutExpired:
            return {"error": "Command timed out"}
        except Exception as e:
            return {"error": str(e)}

    def _parse_json_output(self, output: str) -> List[dict]:
        """Parse JSON output from scimesh."""
        try:
            return json.loads(output)
        except json.JSONDecodeError:
            lines = output.strip().split("\n")
            results = []
            for line in lines:
                line = line.strip()
                if line.startswith("{") and line.endswith("}"):
                    try:
                        results.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
            return results

    async def search_papers(
        self,
        query: str,
        max_results: Optional[int] = None,
        providers: Optional[str] = None,
        output_format: str = "json"
    ) -> str:
        """
        Search for scientific papers across academic databases.
        
        Supports Scopus-style query syntax:
        - TITLE(attention) - search in title
        - AUTHOR(vaswani) - search by author
        - DOI(10.1038/...) - search by DOI
        - YEAR:2020 - filter by year
        - ALL(...) - full text search
        
        :param query: Search query
        :param max_results: Maximum results (default from valves)
        :param providers: Providers to search (openalex, arxiv, semantic_scholar, scopus, crossref)
        :param output_format: Output format (json, bibtex, csv, tree)
        """
        max_results = max_results or self.valves.max_results
        providers = providers or self.valves.default_providers
        output_format = output_format or "json"
        
        cmd = [
            "search", query,
            "-p", providers,
            "-n", str(max_results),
            "-f", output_format
        ]
        
        result = self._run_scimesh(cmd)
        
        if "error" in result:
            return json.dumps({"error": result["error"]}, indent=2)
        
        return result.get("output", "")

    async def get_paper(
        self,
        doi: str,
        output_format: str = "json"
    ) -> str:
        """
        Get detailed metadata for a specific paper by DOI.
        
        :param doi: DOI of the paper (e.g., 10.1038/nature14539 or arXiv:1706.03762)
        :param output_format: Output format (json, bibtex, tree)
        """
        output_format = output_format or "json"
        
        cmd = ["get", doi, "-f", output_format]
        
        result = self._run_scimesh(cmd)
        
        if "error" in result:
            return json.dumps({"error": result["error"]}, indent=2)
        
        return result.get("output", "")

    async def get_citations(
        self,
        doi: str,
        direction: str = "in",
        max_results: Optional[int] = None
    ) -> str:
        """
        Get papers citing or cited by a specific paper.
        
        :param doi: DOI of the paper
        :param direction: "in" (citing this paper) or "out" (cited by this paper)
        :param max_results: Maximum results
        """
        max_results = max_results or self.valves.max_results
        
        cmd = ["citations", doi, "--direction", direction, "-n", str(max_results)]
        
        result = self._run_scimesh(cmd)
        
        if "error" in result:
            return json.dumps({"error": result["error"]}, indent=2)
        
        return result.get("output", "")

    async def download_pdf(
        self,
        doi: str,
        use_scihub: bool = True
    ) -> str:
        """
        Download PDF for a paper via Open Access or Sci-Hub.
        
        :param doi: DOI of the paper
        :param use_scihub: Use Sci-Hub fallback if Open Access not available
        """
        cmd = ["download", doi]
        if use_scihub:
            cmd.append("--scihub")
        
        result = self._run_scimesh(cmd)
        
        if "error" in result:
            return json.dumps({"error": result["error"]}, indent=2)
        
        return result.get("output", "")

    async def get_bibtex(
        self,
        doi: str
    ) -> str:
        """
        Get BibTeX citation for a paper.
        
        :param doi: DOI of the paper
        """
        cmd = ["get", doi, "-f", "bibtex"]
        
        result = self._run_scimesh(cmd)
        
        if "error" in result:
            return json.dumps({"error": result["error"]}, indent=2)
        
        return result.get("output", "")

    async def get_scihub_url(
        self,
        doi: str
    ) -> str:
        """
        Get Sci-Hub download URL for a paper.
        
        :param doi: DOI of the paper
        """
        mirror = self.valves.scihub_mirror
        scihub_url = f"{mirror}/{doi}"
        
        try:
            response = requests.head(scihub_url, timeout=10, allow_redirects=True)
            available = response.status_code == 200
            final_url = response.url if available else None
        except Exception as e:
            available = False
            final_url = None
        
        return json.dumps({
            "doi": doi,
            "scihub_url": scihub_url,
            "available": available,
            "redirect_url": final_url,
            "mirror_used": mirror
        }, indent=2)

    async def search_and_download(
        self,
        query: str,
        max_results: Optional[int] = None,
        download_first: bool = True
    ) -> str:
        """
        Search papers and optionally download PDF of the first result.
        
        :param query: Search query
        :param max_results: Maximum results to search
        :param download_first: Download PDF of first result
        """
        search_result = await self.search_papers(query, max_results=max_results or 5)
        
        try:
            papers = json.loads(search_result)
            if not papers:
                return json.dumps({"error": "No papers found", "query": query}, indent=2)
            
            first_paper = papers[0]
            doi = first_paper.get("doi") or first_paper.get("id", "")
            
            result = {
                "search_query": query,
                "papers_found": len(papers),
                "first_paper": first_paper
            }
            
            if download_first and doi:
                pdf_result = await self.download_pdf(doi)
                result["pdf_download"] = json.loads(pdf_result) if "error" not in pdf_result else {"error": pdf_result}
            
            return json.dumps(result, indent=2, ensure_ascii=False)
            
        except json.JSONDecodeError as e:
            return json.dumps({"error": f"Failed to parse results: {e}", "raw": search_result}, indent=2)