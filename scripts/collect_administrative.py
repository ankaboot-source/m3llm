#!/usr/bin/env python3
"""Scrape idaraty.tn procedures into normalized Markdown fiches for RAG.

This script fetches the Tunisian e-gov portal https://idaraty.tn and converts
each administrative procedure page into a normalized "fiche" (front-matter +
body) saved under ``knowledge/administrative/<domaine>/<slug>.md``.

It is designed to be re-runnable: when re-scraping a procedure that already
has a fiche on disk, the ``## Conseils & pièges à éviter`` section is preserved
verbatim (it is a manual section, not generated from idaraty).

Constraints
-----------
* HTTP client: ``curl_cffi`` with impersonate="chrome120" (no ``requests``).
* YAML front-matter: generated as a formatted string (no PyYAML dependency).
* Python 3.9+, type hints on public functions.
* Under 400 lines.

Usage
-----
    python scripts/collect_administrative.py [--domain <domaine>] [--limit N]
                                             [--dry-run] [--verbose]

Domains: etat_civil, fiscalite, securite_sociale, foncier_urbanisme,
         education, transport_permis, entreprise (or "all" for every procedure).
"""
from __future__ import annotations

import argparse
import logging
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterable, Optional

from bs4 import BeautifulSoup
from curl_cffi import requests as cffi_requests

BASE_URL = "https://idaraty.tn"
LIST_URL = f"{BASE_URL}/fr/procedures"
OUTPUT_ROOT = Path(__file__).resolve().parent.parent / "knowledge" / "administrative"

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "etat_civil": ("naissance", "mariage", "décès", "deces", "cin", "identite", "identité", "passeport", "etat civil", "état civil"),
    "fiscalite": ("impot", "impôts", "impots", "fiscal", "timbre", "matricule", "taxe", "declaration", "déclaration"),
    "securite_sociale": ("cnss", "cnam", "assurance", "retraite", "maladie", "social"),
    "foncier_urbanisme": ("permis de construire", "construire", "foncier", "urbanisme", "cadastre", "propriete", "propriété", "terrain"),
    "education": ("scolaire", "ecole", "école", "universite", "université", "diplome", "diplôme", "equivalence", "équivalence", "concours", "education", "éducation"),
    "transport_permis": ("permis de conduire", "conduire", "immatriculation", "vehicule", "véhicule", "voiture", "controle technique", "contrôle technique", "attt"),
    "entreprise": ("societe", "société", "commerce", "registre", "patente", "auto-entrepreneur", "entreprise"),
    "douanes": ("douane", "douanes", "importation", "dédouanement", "dedouanement", "transit", "drone", "contrefacon", "contrefaçon"),
}
ALL_DOMAINS = tuple(DOMAIN_KEYWORDS.keys())
DEFAULT_FALLBACK_DOMAIN = "autres"
CONSEILS_HEADER = "## Conseils & pièges à éviter"
CONSEILS_PLACEHOLDER = (
    f"{CONSEILS_HEADER}\n"
    "<!-- SECTION MANUELLE — ne pas écraser lors du re-scraping. "
    "À compléter depuis le catalogue de conseils. -->"
)
HTTP_TIMEOUT = 30  # seconds

logger = logging.getLogger("collect_administrative")

def setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

# --- Data model ---

@dataclass
class Procedure:
    """Parsed procedure page."""

    slug: str
    title: str
    summary: str = ""
    prerequis: list[str] = field(default_factory=list)
    pieces: list[str] = field(default_factory=list)
    etapes: list[str] = field(default_factory=list)
    recours: list[str] = field(default_factory=list)
    date_publication: str = "Non spécifiée"
    organisme: str = "Non spécifié"
    reference_juridique: str = "Non spécifiée"
    duree: str = "Non spécifiée"
    frais: list[str] = field(default_factory=lambda: ["Non spécifiés"])
    lieu: str = "Non spécifié"

    @property
    def source_url(self) -> str:
        return f"{BASE_URL}/fr/procedures/{self.slug}"

# --- Domain mapping ---

def map_domain(slug: str, title: str) -> str:
    """Map a procedure to a domain folder based on slug + title keywords."""
    haystack = f"{slug} {title}".lower()
    for domain, keywords in DOMAIN_KEYWORDS.items():
        for kw in keywords:
            if kw in haystack:
                return domain
    logger.warning("No domain match for slug=%r title=%r — falling back to %r", slug, title, DEFAULT_FALLBACK_DOMAIN)
    return DEFAULT_FALLBACK_DOMAIN

def slug_to_filename(slug: str) -> str:
    """Convert a URL slug to a safe filename stem."""
    stem = re.sub(r"[^a-zA-Z0-9_\-]+", "-", slug).strip("-").lower()
    return stem or "procedure"

# --- HTTP layer ---

def make_session() -> cffi_requests.Session:
    """Build a curl_cffi session impersonating Chrome 120."""
    return cffi_requests.Session(impersonate="chrome120")

def fetch_listing(session: cffi_requests.Session) -> list[str]:
    """Fetch the procedures list page and return procedure slugs."""
    logger.info("Fetching procedures list: %s", LIST_URL)
    try:
        resp = session.get(LIST_URL, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
    except Exception as exc:
        raise RuntimeError(f"Failed to fetch {LIST_URL}: {exc}") from exc
    soup = BeautifulSoup(resp.text, "html.parser")
    slugs: set[str] = set()
    pattern = re.compile(r"^(?:https?://[^/]+)?/fr/procedures/([a-z0-9][a-z0-9\-]*)/?$")
    for a in soup.find_all("a", href=True):
        href = a.get("href")
        if not isinstance(href, str):
            continue
        m = pattern.match(href)
        if m:
            slugs.add(m.group(1))
    return sorted(slugs)

def fetch_procedure(session: cffi_requests.Session, slug: str) -> str:
    """Fetch a single procedure page HTML."""
    url = f"{BASE_URL}/fr/procedures/{slug}"
    resp = session.get(url, timeout=HTTP_TIMEOUT)
    resp.raise_for_status()
    return resp.text

# --- HTML parsing ---

def _normalize_text(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()

def _section_after_heading(soup: BeautifulSoup, heading_text: str):
    """Return the element immediately following a heading that contains heading_text."""
    pat = re.compile(re.escape(heading_text), re.IGNORECASE)
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "strong", "b", "p", "div"]):
        text = _normalize_text(tag.get_text(" "))
        if not text or not pat.search(text):
            continue
        nxt = tag.find_next_sibling()
        if nxt is not None:
            return nxt
        parent = tag.parent
        if parent is not None:
            sibling = parent.find_next_sibling()
            if sibling is not None:
                return sibling
    return None

def _list_items(container) -> list[str]:
    if container is None:
        return []
    items: list[str] = [_normalize_text(li.get_text(" ")) for li in container.find_all("li")]
    items = [t for t in items if t]
    if items:
        return items
    return [t for t in (_normalize_text(p.get_text(" ")) for p in container.find_all("p")) if t]

def parse_procedure(slug: str, html: str) -> Procedure:
    """Parse a procedure page HTML into a Procedure dataclass."""
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    title = _normalize_text(h1.get_text(" ")) if h1 else slug.replace("-", " ").capitalize()
    resume_container = _section_after_heading(soup, "Résumé") or _section_after_heading(soup, "Resume")
    prerequis_container = _section_after_heading(soup, "Pré-requis") or _section_after_heading(soup, "Prerequis")
    pieces_container = _section_after_heading(soup, "Pièces à fournir") or _section_after_heading(soup, "Pièces")
    etapes_container = (
        _section_after_heading(soup, "Étapes")
        or _section_after_heading(soup, "Etapes")
        or _section_after_heading(soup, "Procédure")
        or _section_after_heading(soup, "Procedure")
    )
    recours_container = _section_after_heading(soup, "Recours")
    maj_container = _section_after_heading(soup, "Dernière mise à jour") or _section_after_heading(soup, "Derniere mise a jour")
    summary = _normalize_text(resume_container.get_text(" ")) if resume_container is not None else ""
    date_publication = "Non spécifiée"
    if maj_container is not None:
        text = _normalize_text(maj_container.get_text(" "))
        m = re.search(r"\d{4}-\d{2}-\d{2}", text) or re.search(r"\d{2}/\d{2}/\d{4}", text)
        if m:
            raw = m.group(0)
            if "/" in raw:
                d, mo, y = raw.split("/")
                date_publication = f"{y}-{int(mo):02d}-{int(d):02d}"
            else:
                date_publication = raw
    return Procedure(
        slug=slug, title=title, summary=summary,
        prerequis=_list_items(prerequis_container),
        pieces=_list_items(pieces_container),
        etapes=_list_items(etapes_container),
        recours=_list_items(recours_container),
        date_publication=date_publication,
    )

# --- YAML front-matter (manual, no PyYAML) ---

def _yaml_escape(value: str) -> str:
    """Quote a string for safe YAML output."""
    if not value or any(c in value for c in [":", "#", "\n", '"', "'"]) or value.strip() != value:
        return f'"{value.replace(chr(92), chr(92)*2).replace(chr(34), chr(92)+chr(34))}"'
    return value

def build_front_matter(proc: Procedure) -> str:
    """Build a YAML front-matter block (no PyYAML)."""
    frais = proc.frais or ["Non spécifiés"]
    if len(frais) == 1:
        frais_line = f"frais: {_yaml_escape(frais[0])}"
    else:
        frais_line = "frais:\n" + "\n".join(f"  - {_yaml_escape(f)}" for f in frais)
    lignes = [
        "---",
        f"titre: {_yaml_escape(proc.title)}",
        f"domaine: {map_domain(proc.slug, proc.title)}",
        f"organisme: {_yaml_escape(proc.organisme)}",
        f"source_url: {_yaml_escape(proc.source_url)}",
        f"reference_juridique: {_yaml_escape(proc.reference_juridique)}",
        f"date_publication: {proc.date_publication}",
        f"date_collecte: {date.today().isoformat()}",
        f"duree: {_yaml_escape(proc.duree)}",
        frais_line,
        f"lieu: {_yaml_escape(proc.lieu)}",
        f"pour_aller_plus_loin: {_yaml_escape(proc.source_url)}",
        "---",
    ]
    return "\n".join(lignes) + "\n"

# --- Fiche generation ---

def _section(title: str, items: Iterable[str], fallback: str = "Non spécifié.") -> str:
    items = [i for i in items if i]
    if not items:
        return f"## {title}\n- {fallback}\n"
    body = "\n".join(f"- {i}" for i in items)
    return f"## {title}\n{body}\n"

def extract_conseils(existing_md: str) -> Optional[str]:
    """Extract the Conseils section body from an existing fiche, or None."""
    lines = existing_md.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.strip() == CONSEILS_HEADER), None)
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## ") or lines[j].strip() == "---":
            end = j
            break
    body = "\n".join(lines[start:end]).rstrip()
    return body + "\n" if body.strip() else None

def build_fiche(proc: Procedure, existing_path: Optional[Path] = None) -> str:
    """Build the full fiche Markdown, preserving Conseils if existing file has one."""
    sections: list[str] = [build_front_matter(proc), f"# {proc.title}", ""]
    if proc.summary:
        sections += ["## Résumé", proc.summary, ""]
    sections.append(_section("Pré-requis", proc.prerequis))
    if proc.pieces:
        sections.append(_section("Pièces à fournir", proc.pieces))
    etapes = [i for i in proc.etapes if i]
    if etapes:
        body = "\n".join(f"{idx}. {item}" for idx, item in enumerate(etapes, 1))
        sections.append(f"## Procédure\n{body}\n")
    else:
        sections.append("## Procédure\n- Non spécifiée.\n")
    conseils: Optional[str] = None
    if existing_path is not None and existing_path.exists():
        try:
            conseils = extract_conseils(existing_path.read_text(encoding="utf-8"))
        except OSError as exc:
            logger.warning("Cannot read existing fiche %s: %s", existing_path, exc)
    sections.append((conseils or CONSEILS_PLACEHOLDER) + "\n")
    if proc.recours:
        sections.append(_section("Recours en cas de refus", proc.recours))
    sections += ["## Pour aller plus loin", f"- [idaraty.tn — procédure détaillée]({proc.source_url})\n"]
    return "\n".join(sections)

# --- Orchestration ---

def ensure_directories(domains: Iterable[str]) -> None:
    """Create the output directory structure if missing."""
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    for d in list(domains) + [DEFAULT_FALLBACK_DOMAIN]:
        (OUTPUT_ROOT / d).mkdir(parents=True, exist_ok=True)

def process_procedure(
    session: cffi_requests.Session, slug: str, dry_run: bool, verbose: bool,
) -> Optional[Path]:
    """Fetch, parse, write a single procedure fiche. Returns the output path."""
    try:
        html = fetch_procedure(session, slug)
    except Exception as exc:
        logger.warning("Failed to fetch procedure %s: %s", slug, exc)
        return None
    try:
        proc = parse_procedure(slug, html)
    except Exception as exc:
        logger.warning("Failed to parse procedure %s: %s", slug, exc)
        return None
    domain = map_domain(slug, proc.title)
    out_path = OUTPUT_ROOT / domain / f"{slug_to_filename(slug)}.md"
    fiche = build_fiche(proc, existing_path=out_path)
    if verbose:
        logger.info("[%s] %s", domain, slug)
    if dry_run:
        print(f"DRY-RUN would write: {out_path}")
        return out_path
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(fiche, encoding="utf-8")
    except OSError as exc:
        logger.warning("Cannot write fiche %s: %s", out_path, exc)
        return None
    return out_path

def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scrape idaraty.tn procedures into normalized Markdown fiches.",
    )
    parser.add_argument("--domain", choices=ALL_DOMAINS, help="Limit to one domain.")
    parser.add_argument("--limit", type=int, default=0, help="Cap the number of procedures scraped.")
    parser.add_argument("--dry-run", action="store_true", help="Print what would be done, write nothing.")
    parser.add_argument("--verbose", action="store_true", help="Verbose logging.")
    args = parser.parse_args(argv)

    setup_logging(args.verbose)

    session = make_session()
    try:
        slugs = fetch_listing(session)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if not slugs:
        print("No procedures found in the listing page.", file=sys.stderr)
        return 0

    logger.info("Found %d procedures on the listing page.", len(slugs))
    if args.domain:
        kws = DOMAIN_KEYWORDS[args.domain]
        slugs = [s for s in slugs if any(kw in s.lower() for kw in kws)]
        logger.info("Filtered to %d slugs matching domain=%s", len(slugs), args.domain)

    if args.limit > 0:
        slugs = slugs[: args.limit]
        logger.info("Capping to first %d procedures.", len(slugs))

    ensure_directories(ALL_DOMAINS)

    written = 0
    for slug in slugs:
        result = process_procedure(session, slug, dry_run=args.dry_run, verbose=args.verbose)
        if result is not None:
            written += 1

    logger.info("Done. %d/%d procedures processed.", written, len(slugs))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
