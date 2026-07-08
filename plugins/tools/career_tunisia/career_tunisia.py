"""
title: Career Tunisia
author: M3LLM Team
description: Tunisia career assistant — job board scraper, CV and cover letter markdown generator
requirements: curl-cffi, beautifulsoup4, python-dateutil
version: 1.1.0
"""

import asyncio
import io
import json
import logging
import os
import random
import re
import string
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, quote_plus

from curl_cffi import requests as cffi_requests
from curl_cffi.requests import AsyncSession as CffiAsyncSession
from functools import lru_cache
from bs4 import BeautifulSoup
from dateutil import parser as dateutil_parser
from dateutil.relativedelta import relativedelta
from pydantic import BaseModel, Field

logger = logging.getLogger("career_tunisia")


# Per-scraper in-memory cache: cache_key -> list[dict]
# Keyed by (scraper, keywords, location, max_pages).
# `lru_cache` doesn't work on async callables, so we use a module-level
# dict with a sync lookup helper exposed to the async scrapers.
_scraper_cache: dict = {}


def _scraper_cache_get(key):
    """Sync cache lookup — safe to call from async code."""
    return _scraper_cache.get(key)


def _scraper_cache_set(key, value):
    """Sync cache insert — safe to call from async code."""
    _scraper_cache[key] = value


@lru_cache(maxsize=128)
def _scraper_cache_key(scraper: str, keywords: str, location: str, max_pages: int):
    """Build a hashable cache key (the lru_cache here is for the key builder
    itself, not the result). Returns a tuple suitable for `_scraper_cache`
    dict lookup."""
    return (scraper, keywords or "", location or "", max_pages)


_SECTOR_KEYWORDS: dict[str, list[str]] = {
    "Administration / Secrétariat": [
        "administrateur des biens publics", "agent de l'administration publique", "archiviste",
        "assistant aux achats", "assistant aux ressources humaines", "assistante", "assistante de direction",
        "assistante dentaire", "assistant export", "directeur administratif", "documentariste",
        "employé de bureau", "fonctionnaire", "haut fonctionnaire", "opérateur de saisie",
        "secrétaire", "secrétaire administrative", "secrétaire aux ressources humaines",
        "secrétaire comptable", "secrétaire juridique", "standardiste",
    ],
    "Aéronautique / Aviation / Voyages": [
        "agent de voyages", "hôtesse de l'air", "steward", "ingénieur de l'aviation civile",
        "ingénieur des études et de l'exploitation de l'aviation civile", "ingénieur électromécanique",
        "ingénieur électronicien des systèmes de la sécurité aérienne", "mécanicien avion",
        "pilote de ligne", "responsable agence de voyage", "stratificateur",
        "technicien de préparation des vols", "technicien des études et de l'exploitation de l'aviation civile",
        "technicien d'intégration d'équipements électroniques",
    ],
    "Agent Polyvalent / Ouvrier Spécialisé": [
        "chauffeur", "chauffeur de direction", "chauffeur livreur", "chef de chantier",
        "commis de cuisine", "coursier", "déménageur", "électricien", "électricien automobile",
        "employé de bureau", "femme de chambre", "femme de ménage", "forgeron",
        "gardien", "agent de sécurité", "hygiéniste", "jardinier", "maçon", "magasinier",
        "mécanicien", "menuisier", "monteur structures métalliques", "opérateur de saisie",
        "ouvrier agricole", "ouvrier spécialisé", "peintre en bâtiment", "peintre en carrosserie",
        "pisciniste", "plâtrier", "plombier", "préparateur de jus", "serveur", "solier-moquettiste",
        "soudeur", "tapissier", "travail de la pierre", "veilleur de nuit",
    ],
    "Agriculture / Agro-Alimentaire / Environnement": [
        "chef d'équipe production", "conducteurs d'engins agricoles", "contrôleur qualité",
        "ingénieur agroalimentaire", "ingénieur agronome", "ingénieur environnement", "jardinier",
        "ouvrier agricole", "responsable laboratoires agroalimentaire", "responsable sécurité alimentaire",
        "technicien agronome", "technicien en environnement",
        "agriculture", "agriculture biologique", "permaculture", "certification ab",
        "formation agricole", "compost", "agro", "agronomie", "viticulture", "arboriculture",
        "production végétale", "production animale", "culture maraîchère", "agroécologie",
    ],
    "Architecture / Immobilier": [
        "agent immobilier", "responsable d'agence", "architecte", "architecte d'intérieur",
        "dessinateur dao pao", "expert immobilier", "notaire", "paysagiste", "promoteur immobilier",
        "responsable de gestion de patrimoine immobilier", "urbaniste",
    ],
    "Artisanat / Métiers De L'Art": [
        "artisan du cuir", "forgeron", "peintre en décor", "professeur d'arts plastique",
        "restaurateur d'art", "technicien du bois", "technicien du verre", "technicien en céramique",
        "technicien en métal", "travail de la pierre", "architecte d'intérieur", "designer graphique",
        "designer produit",
    ],
    "Automobile / Moteurs / Engins Mécaniques": [
        "contrôleur technique", "designer automobile", "électricien automobile", "expert automobile",
        "ingénieur automobile", "ingénieur mécanique", "ingénieur nautique", "mécanicien",
        "mécanicien-réparateur automobile", "peintre en carrosserie", "pilote d'installations automatisées",
        "régleur de machines", "technicien en mécanique", "technicien nautique",
    ],
    "Banque / Assurances / Finance Marché": [
        "agent de guichets", "analyste financier", "caissier", "conseiller en assurance",
        "conseiller en fusion-acquisition", "conseiller en patrimoine financier", "courtier",
        "développeur de produits", "directeur d'agence bancaire", "directeur d'agences",
        "gestionnaire de patrimoine", "inspecteur-vérificateur", "opérateur back", "opérateur middle office",
        "rédacteur", "responsable base de données", "risk-manager", "souscripteur",
    ],
    "Bâtiment Travaux Public Btp": [
        "chef de chantier", "chef de projet btp", "conducteur d'engins de chantiers",
        "conducteur de travaux", "forgeron", "géomètre-topographe", "ingénieur du btp",
        "ingénieur en génie civil", "maçon", "menuisier", "monteur structures métalliques",
        "paysagiste", "peintre en bâtiment", "plâtrier", "plombier", "solier-moquettiste",
        "technicien du btp", "technicien supérieur en génie civil",
    ],
    "Call Center / Télévente": [
        "chef de plateau", "superviseur", "manager", "télé-acteur", "télé-conseiller",
        "télé-marketing", "télé-opérateur", "télé-vendeur",
    ],
    "Chimie / Biologie / Physique": [
        "analyste sensoriel", "aromaticien parfumeur", "bio-informaticien", "biologiste",
        "biostatisticien", "botaniste", "conducteur d'appareils des industries chimiques",
        "formulateur", "hydraulicien", "hydrobiologiste", "hydrogéologue", "ingénieur chimiste",
        "ingénieur de fabrication", "technicien biologiste",
    ],
    "Commercial / Vente / Distribution": [
        "administrateur des ventes", "agent de recouvrement", "assistante commerciale",
        "assistant vente export", "caissier", "chargé de clientèle", "chargé de grands comptes",
        "chargé de mission", "chargé de prospection", "chef de caisse", "chef de département",
        "chef de produit", "chef de rayon", "chef des ventes", "commercial export", "commercial junior",
        "commercial sénior", "conseiller vendeur en parfumerie", "développeur d'enseigne",
        "directeur commercial", "directeur de branches", "directeur de magasins", "directeur de réseau",
        "directeur des opérations", "directeur de supermarché", "directeur régional des ventes",
        "employé libre-service", "hôtesse commercial", "manager des ventes", "merchandiser",
        "représentant commercial", "représentant médical", "responsable merchandising",
        "responsable prospection export", "responsable secteur", "technico-commercial", "télé-vendeur",
        "vendeur itinérant", "vendeur magasin", "vendeur produits de luxe",
    ],
    "Comptabilité / Gestion Finance / Audit": [
        "agent de recouvrement", "aide comptable", "aide financier", "analyste financier",
        "assistant comptable", "auditeur", "chargé de comptabilité analytique", "commissaire aux comptes",
        "comptable", "contrôleur de gestion", "directeur administratif et financier",
        "directeur financier", "expert comptable", "responsable administratif et financier",
        "responsable reporting", "responsable trésorerie", "secrétaire comptable",
        "spécialiste de la consolidation",
    ],
    "Consultant / Étude / Conseil": [
        "analyste", "chargé d'affaires", "chargé de mission", "chargé d'études",
        "consultant", "consultant en recrutement", "directeur d'études", "directeur de cabinet",
        "expert", "responsable d'affaires", "responsable de missions",
    ],
    "Culture / Edition / Médias / Arts": [
        "animateur", "animateur radio", "chanteur", "comédien", "directeur artistique",
        "directeur de collection", "écrivain", "journaliste", "maquettiste", "musicien",
        "photographe", "producteur", "professeur d'arts plastiques", "réalisateur", "rédacteur",
        "scénariste", "technicien de spectacle",
    ],
    "Défense / Securité Civile": [
        "agent de sécurité", "agent forestier", "chargé de la sécurité", "garde champêtre",
        "garde forestier", "gardien", "officier", "officier de police", "pompier",
        "responsable sécurité", "sous-officier", "technicien de police technique et scientifique",
        "technicien en sûreté",
    ],
    "Direction / Gestion Entreprise": [
        "administrateur", "assistant de direction", "assistante de direction", "chef d'entreprise",
        "directeur", "directeur commercial", "directeur de production", "directeur des achats",
        "directeur des opérations", "directeur des ressources humaines", "directeur financier",
        "directeur général", "directeur technique", "dirigeant", "entrepreneur", "fondateur",
        "gérant", "manager", "pdg", "président", "responsable", "responsable d'équipe",
    ],
    "Énergie / Électricité / Eau / Environnement": [
        "agent technique", "chef de chantier", "contrôleur", "électricien", "électromécanicien",
        "énergéticien", "hydraulicien", "hydrogéologue", "ingénieur électricien", "ingénieur énergie",
        "ingénieur environnement", "ingénieur génie climatique", "technicien de maintenance",
        "technicien d'exploitation", "technicien électricien", "technicien en électrotechnique",
        "technicien en environnement", "technicien frigoriste",
    ],
    "Enseignement / Formation / Éducation": [
        "animateur", "chargé de cours", "conseiller d'éducation", "directeur d'école",
        "éducateur", "enseignant", "formateur", "instituteur", "maître auxiliaire",
        "moniteur", "professeur", "professeur d'arts plastiques", "professeur de langues",
        "responsable pédagogique",
    ],
    "Esthétique / Coiffure / Beauté / Bien-être": [
        "barbier", "coiffeur", "conseiller en image", "esthéticien", "esthéticienne",
        "maquilleur", "masseur", "masseuse", "nail artist", "pédicure", "podologue",
        "professeur de yoga", "prothésiste ongulaire", "technicien en soins esthétiques",
    ],
    "Hôtellerie / Restauration / Tourisme": [
        "barman", "chef de rang", "chef de réception", "chef de village", "commis de cuisine",
        "cuisinier", "directeur d'hôtel", "directeur de restaurant", "femme de chambre",
        "garçon de café", "gouvernante", "hôtesse", "hôtesse de l'air", "maître d'hôtel",
        "manager d'hôtel", "pâtissier", "plongeur", "préparateur de jus", "réceptionniste",
        "responsable d'hébergement", "responsable restauration", "serveur", "sommelier",
        "steward",
    ],
    "Informatique / Multimédia": [
        "administrateur base de données", "administrateur réseau", "administrateur système",
        "analyste", "analyste d'application", "analyste programmeur", "animateur 3d",
        "architecte logiciel", "assistant en multimédia", "chargé de communication",
        "chief technical officer", "consultant en recrutement", "consultant informatique",
        "développeur", "développeur d'application", "développeur informatique", "développeur logiciel",
        "développeur mobile", "développeur web", "directeur informatique", "directeur technique",
        "game designer", "graphiste", "ingénieur avant-vente", "ingénieur cloud", "ingénieur d'études",
        "ingénieur data", "ingénieur devops", "ingénieur informatique", "ingénieur logiciel",
        "ingénieur réseau", "ingénieur sécurité informatique", "ingénieur support",
        "ingénieur système", "ingénieur test", "intégrateur", "lead developer", "motion designer",
        "product owner", "programmeur", "responsable communication", "responsable informatique",
        "responsable marketing digital", "responsable technique", "scrum master", "sysadmin",
        "technicien de maintenance", "technicien informatique", "technicien réseau",
        "technicien supérieur en informatique", "testeur", "webdesigner",
        # Skills / tools (kept for backwards compatibility)
        "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust", "ruby", "php",
        "swift", "kotlin", "sql", "html", "css", "react", "vue", "angular", "node", "django",
        "flask", "fastapi", "spring", "docker", "kubernetes", "linux", "git", "api", "rest",
        "graphql", "microservice", "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
        "spark", "hadoop", "kafka", "etl", "data warehouse", "data lake", "pipeline", "dbt",
        "airflow", "tableau", "power bi", "looker", "metabase", "analytics", "statistique",
        "excel", "machine learning", "deep learning", "nlp", "computer vision", "tensorflow",
        "pytorch", "keras", "scikit", "huggingface", "llm", "gpt", "bert", "transformer",
        "neural", "ia", "ai", "intelligence artificielle", "ml", "classification", "regression",
        "clustering", "embedding", "rag", "fine-tun", "prompt", "jira", "confluence", "slack",
        "figma", "notion", "trello", "asana", "ci/cd", "github actions", "jenkins", "terraform",
        "ansible", "aws", "azure", "gcp", "cloud", "devops", "agile", "scrum", "kanban",
        "postman", "vscode", "intellij",
    ],
    "Juridique / Droit / Fiscalité": [
        "avocat", "clerc", "commissaire aux comptes", "conseiller fiscal", "expert comptable",
        "expert juridique", "fiscaliste", "huissier", "juge", "juriste", "magistrat", "notaire",
        "parajuriste", "responsable conformité", "responsable contentieux", "secrétaire juridique",
    ],
    "Logistique / Transport / Supply Chain": [
        "acheteur", "agent de quai", "agent transit", "approvisionneur", "assistant logistique",
        "chauffeur", "chauffeur de direction", "chauffeur livreur", "chef d'equipe logistique",
        "conducteur", "coursier", "déménageur", "expéditionnaire", "gestionnaire de stock",
        "ingénieur logistique", "ingénieur supply chain", "magasinier", "responsable achats",
        "responsable logistique", "responsable supply chain", "responsable transport",
        "technicien logistique",
    ],
    "Maintenance / Réparation / Technique": [
        "agent technique", "chaudronnier", "dépannage", "électricien", "électricien automobile",
        "électromécanicien", "électronicien", "frigoriste", "maintenance", "mécanicien",
        "menuisier", "monteur", "peintre en carrosserie", "régleur de machines", "soudeur",
        "technicien de maintenance", "technicien électricien", "technicien en mécanique",
    ],
    "Marketing / Communication / Publicité": [
        "assistant marketing", "chargé de communication", "chargé de marketing", "chef de produit",
        "community manager", "content manager", "copywriter", "directeur artistique",
        "directeur de communication", "directeur marketing", "graphiste", "motion designer",
        "responsable communication", "responsable marketing", "responsable marketing digital",
        "rédacteur", "rédacteur web", "seo", "social media manager", "webdesigner",
    ],
    "Médical / Paramédical / Pharmacie": [
        "aide soignant", "anesthésiste", "assistant dentaire", "assistante dentaire", "biologiste",
        "chirurgien", "dentiste", "gynécologue", "infirmier", "kinésithérapeute", "médecin",
        "ophtalmologiste", "orthophoniste", "orthoptiste", "pédiatre", "pharmacien", "psychologue",
        "psychomotricien", "sage-femme", "technicien de laboratoire", "vétérinaire",
    ],
    "Production / Industrie / Textile": [
        "agent de production", "chef d'équipe production", "conducteur de machine",
        "contrôleur qualité", "couturier", "gérant", "magasinier", "ouvrier",
        "responsable production", "responsable qualité", "régleur de machines",
        "technicien de fabrication", "technicien qualité", "textile", "couture",
    ],
    "Ressources Humaines / Recrutement": [
        "assistant aux ressources humaines", "chargé de recrutement", "consultant en recrutement",
        "directeur des ressources humaines", "gestionnaire de paie", "responsable formation",
        "responsable paie", "responsable recrutement", "responsable ressources humaines",
    ],
    "Santé / Social / Aide À Domicile": [
        "aide à domicile", "aide familiale", "aide ménagère", "aide soignant", "animateur",
        "auxiliaire de vie", "éducateur", "éducateur spécialisé", "ergothérapeute", "infirmier",
        "kinésithérapeute", "orthophoniste", "orthoptiste", "psychomotricien", "sage-female",
        "travailleur social",
    ],
    "Sciences Humaines / Recherche / Archeologie": [
        "anthropologue", "archéologue", "assistant de recherche", "chercheur", "géographe",
        "historien", "philosophe", "psychologue", "sociologue", "technicien de recherche",
    ],
    "Sport / Animation / Loisirs": [
        "animateur", "coach sportif", "éducateur sportif", "moniteur", "moniteur de ski",
        "professeur de yoga", "professeur d'arts plastiques",
    ],
    "Télécommunications / Réseaux / Internet": [
        "administrateur réseau", "administrateur système", "architecte réseau", "consultant informatique",
        "ingénieur réseau", "ingénieur sécurité informatique", "ingénieur système",
        "ingénieur télécom", "responsable réseau", "responsable sécurité informatique",
        "technicien fibre optique", "technicien réseau", "technicien télécom",
    ],
    "Traduction / Interprétariat / Langues": [
        "chargé d'affaires", "guide", "interprète", "professeur de langues", "rédacteur web",
        "rédacteur", "traducteur",
    ],
}


def _categorise_skill(skill: str) -> str:
    """Return the best-matching sector for a skill string."""
    if not skill:
        return "Autres"
    s_lower = skill.lower()
    for sector, keywords in _SECTOR_KEYWORDS.items():
        if any(kw in s_lower for kw in keywords):
            return sector
    return "Autres"


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        # Async session is created lazily on first async call (event loop
        # may not be ready at __init__ time in some embedding contexts).
        self.async_session: Optional[CffiAsyncSession] = None

    def _get_async_session(self) -> CffiAsyncSession:
        """Return a shared AsyncSession, creating it on first use."""
        if self.async_session is None:
            self.async_session = CffiAsyncSession(impersonate="chrome120")
            self.async_session.headers.update({
                "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "fr-TN,fr;q=0.9,ar;q=0.8,en;q=0.7",
                "Accept-Encoding": "gzip, deflate, br",
            })
        return self.async_session

    class Valves(BaseModel):
        # ---- Job Scraper Valves ----
        scrape_enabled: bool = Field(
            default=True,
            description="Enable/disable job scraping across Tunisian job boards",
        )
        tanitjobs_enabled: bool = Field(
            default=True,
            description="Enable scraping from TanitJobs.com",
        )
        keejob_enabled: bool = Field(
            default=True,
            description="Enable scraping from Keejob.com",
        )
        farojob_enabled: bool = Field(
            default=True,
            description="Enable scraping from Farojob.net",
        )
        aneti_enabled: bool = Field(
            default=True,
            description="Enable scraping from ANETI (emploi.nat.tn)",
        )
        tunisietravail_enabled: bool = Field(
            default=True,
            description="Enable scraping from TunisieTravail.net",
        )
        emploitunisie_enabled: bool = Field(
            default=True,
            description="Enable scraping from EmploiTunisie.com",
        )
        tunisie_emploi_enabled: bool = Field(
            default=False,
            description="Enable scraping from Tunisie-Emploi.tn (currently a blog, not a job board — disabled by default)",
        )
        max_pages_per_site: int = Field(
            default=3,
            description="Maximum number of pages to scrape per site",
        )
        request_delay: float = Field(
            default=1.5,
            description="Delay in seconds between HTTP requests to avoid rate limiting",
        )
        use_camoufox_for_js: bool = Field(
            default=False,
            description="Use camoufox for JS-heavy sites (requires camoufox installed)",
        )

    # ---- Helpers ----

    def _random_suffix(self, length: int = 5) -> str:
        return "".join(random.choices(string.ascii_letters + string.digits, k=length))

    def _sanitize_filename(self, text: str) -> str:
        """Return a Supabase-Storage-safe key: ASCII alphanumeric, underscores, dashes only."""
        import unicodedata, re
        # Normalize unicode → decompose accents, keep base letters
        nfkd = unicodedata.normalize("NFKD", text)
        ascii_only = nfkd.encode("ascii", "ignore").decode("ascii")
        # Replace non-safe chars with underscore, collapse multiples
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", ascii_only)
        return safe.strip("_-")

    def _detect_language(self, text: str) -> str:
        """Detect if text contains Arabic script; default to FR."""
        for ch in text:
            if "\u0600" <= ch <= "\u06ff":
                return "ar"
        return "fr"

    # ---- Job Scrapers ----

    def _get_cffi_session(self):
        """Create a curl_cffi session with mobile Chrome impersonation."""
        session = cffi_requests.Session(impersonate="chrome120")
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "fr-TN,fr;q=0.9,ar;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
        })
        return session

    def _parse_relative_date(self, date_str: str) -> Optional[str]:
        """Parse relative French date strings like 'Il y a 2 jours', 'Aujourd'hui', 'Hier'."""
        if not date_str:
            return None
        date_str = date_str.strip().lower()
        now = datetime.now()
        if "aujourd'hui" in date_str or "aujourdhui" in date_str:
            return now.strftime("%Y-%m-%d")
        if "hier" in date_str:
            return (now - relativedelta(days=1)).strftime("%Y-%m-%d")
        # "Il y a X jours/heures/semaines/mois"
        match = re.search(r"il\s*y\s*a\s+(\d+)\s+(jour|heure|semaine|mois)", date_str)
        if match:
            amount = int(match.group(1))
            unit = match.group(2)
            if unit == "jour":
                return (now - relativedelta(days=amount)).strftime("%Y-%m-%d")
            elif unit == "heure":
                return (now - relativedelta(hours=amount)).strftime("%Y-%m-%d")
            elif unit == "semaine":
                return (now - relativedelta(weeks=amount)).strftime("%Y-%m-%d")
            elif unit == "mois":
                return (now - relativedelta(months=amount)).strftime("%Y-%m-%d")
        # Try French month-name parsing first (dateutil has no French locale)
        french = self._parse_french_date(date_str)
        if french:
            return french
        # Try dateutil parser as final fallback
        try:
            parsed = dateutil_parser.parse(date_str, dayfirst=True)
            return parsed.strftime("%Y-%m-%d")
        except (ValueError, TypeError):
            return None

    def _parse_french_date(self, date_str: str) -> Optional[str]:
        """Parse absolute French date strings containing French month names.

        Handles full and abbreviated month names (with optional trailing dot and
        optional accents), e.g. "21 mai 2025", "13 février 2025", "Le 5 déc. 2025",
        "21 mai 25". When the year is missing the current year is assumed; when
        the day is missing the 1st of the month is used. Returns None if no
        French month is found, so callers can fall back to dateutil/relative
        parsing.
        """
        if not date_str:
            return None
        text = date_str.strip().lower()
        # Strip a leading "le " (e.g. "Le 21 mai 2025")
        text = re.sub(r"^\s*le\s+", "", text)
        # Drop trailing comma/period
        text = text.rstrip(",. ")
        # Mapping: full + abbreviated French month names → number.
        # Both accented and unaccented variants are listed.
        fr_months = {
            "janvier": 1, "janv": 1,
            "février": 2, "fevrier": 2, "févr": 2, "fevr": 2,
            "mars": 3,
            "avril": 4, "avr": 4,
            "mai": 5,
            "juin": 6,
            "juillet": 7, "juil": 7,
            "août": 8, "aout": 8,
            "septembre": 9, "sept": 9,
            "octobre": 10, "oct": 10,
            "novembre": 11, "nov": 11,
            "décembre": 12, "decembre": 12, "déc": 12, "dec": 12,
        }
        # Find any month token in the text. The token may end with an optional ".".
        # We support two layouts:
        #   (a) "<day> <month> <year>"   (e.g. "21 mai 2025", "Le 5 déc. 2025")
        #   (b) "<month> <year>"         (e.g. "mai 2025", "Juil, 2026") — day defaults to 1
        # We try (a) first because it's the more specific / more common layout on
        # keejob + farojob; we fall back to (b) for month+year-only pages.
        month_pattern = r"[a-zéèêëàâîôûùç]+\.?"
        # (a) day + month + year
        m = re.search(
            r"(\d{1,2})\s+(" + month_pattern + r")\s+(\d{2,4})",
            text,
        )
        if m:
            day = int(m.group(1))
            month_name = m.group(2)
            year_str = m.group(3)
        else:
            # (b) month + year (day defaults to 1)
            m = re.search(
                r"(" + month_pattern + r")\s+(\d{2,4})",
                text,
            )
            if not m:
                return None
            month_name = m.group(1)
            year_str = m.group(2)
            day = 1
        # Normalize month name: strip any trailing period, lookup
        month_name = month_name.rstrip(".")
        month_num = fr_months.get(month_name)
        if not month_num:
            return None
        # Normalize 2-digit year
        year = int(year_str)
        if year < 100:
            year = 2000 + year if year < 70 else 1900 + year
        # Clamp day to the month's last day
        from calendar import monthrange
        last_day = monthrange(year, month_num)[1]
        day = min(day, last_day)
        try:
            return f"{year:04d}-{month_num:02d}-{day:02d}"
        except ValueError:
            return None

    async def _scrape_tanitjobs(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape job listings from TanitJobs.com."""
        cache_key = _scraper_cache_key("tanitjobs", keywords, location, max_pages)
        cached = _scraper_cache_get(cache_key)
        if cached is not None:
            return cached

        jobs = []
        session = self._get_async_session()
        base_url = "https://www.tanitjobs.com/jobs/"

        for page in range(1, max_pages + 1):
            try:
                params = {
                    "action": "search",
                    "page": str(page),
                }
                if keywords:
                    params["keyword"] = keywords
                if location:
                    params["location"] = location

                response = await session.get(base_url, params=params, timeout=15)
                if response.status_code == 403:
                    logger.warning("TanitJobs: 403 Forbidden (Cloudflare). Skipping.")
                    _scraper_cache_set(cache_key, jobs)
                    return jobs
                if response.status_code != 200:
                    logger.warning(f"TanitJobs page {page} returned status {response.status_code}")
                    break

                soup = BeautifulSoup(response.text, "html.parser")
                job_cards = soup.select(".job-listing, .job-card, .job-item, article.job")

                if not job_cards:
                    # Try alternative selectors
                    job_cards = soup.select("[class*='job']")
                    job_cards = [c for c in job_cards if c.select_one("a[href*='/job/']")]

                if not job_cards:
                    logger.info(f"TanitJobs: no job cards found on page {page}")
                    break

                for card in job_cards:
                    try:
                        title_el = card.select_one(".job-title, h2, h3, a[href*='/job/']")
                        company_el = card.select_one(".company-name, .company, [class*='company']")
                        location_el = card.select_one(".location, .city, [class*='location']")
                        date_el = card.select_one(".date, .posted-date, time, [class*='date']")
                        type_el = card.select_one(".type, .contract, [class*='type']")
                        link_el = card.select_one("a[href*='/job/']")

                        if not title_el:
                            continue

                        job_url = ""
                        if link_el and link_el.get("href"):
                            job_url = urljoin("https://www.tanitjobs.com", link_el["href"])

                        posted_date = ""
                        if date_el:
                            posted_date = self._parse_relative_date(date_el.get_text(strip=True)) or ""

                        jobs.append({
                            "source": "tanitjobs",
                            "title": title_el.get_text(strip=True),
                            "company": company_el.get_text(strip=True) if company_el else "",
                            "location": location_el.get_text(strip=True) if location_el else "",
                            "contract_type": type_el.get_text(strip=True) if type_el else "",
                            "posted_date": posted_date,
                            "url": job_url,
                            "description": "",
                        })
                    except Exception as e:
                        logger.debug(f"TanitJobs: error parsing card: {e}")
                        continue

                await asyncio.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"TanitJobs: error on page {page}: {e}")
                break

        logger.info(f"TanitJobs: found {len(jobs)} jobs")
        _scraper_cache_set(cache_key, jobs)
        return jobs

    async def _scrape_keejob(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape job listings from Keejob.com (Tailwind CSS redesign)."""
        cache_key = _scraper_cache_key("keejob", keywords, location, max_pages)
        cached = _scraper_cache_get(cache_key)
        if cached is not None:
            return cached

        jobs = []
        session = self._get_async_session()
        base_url = "https://www.keejob.com/offres-emploi/"
        _CONTRACT_TYPES = {"CDI", "CDD", "SIVP", "Stage", "Stage/PFE", "Freelance", "Indépendant/Freelance", "Intérim", "Saisonnier", "Fonction publique"}

        for page in range(1, max_pages + 1):
            try:
                params = {}
                if keywords:
                    params["keywords"] = keywords
                if page > 1:
                    params["page"] = str(page)

                response = await session.get(base_url, params=params, timeout=15)
                if response.status_code == 403:
                    logger.warning("Keejob: 403 Forbidden. Skipping.")
                    _scraper_cache_set(cache_key, jobs)
                    return jobs
                if response.status_code != 200:
                    logger.warning(f"Keejob page {page} returned status {response.status_code}")
                    break

                soup = BeautifulSoup(response.text, "html.parser")
                # Keejob uses <article> cards; a card may contain several /offres-emploi/ links,
                # the first of which is often a /companies/ logo link. Filter to cards that have
                # at least one real job link (numeric ID, not /companies/).
                all_articles = soup.select("article")
                job_cards = []
                for art in all_articles:
                    for link in art.select("a[href*='/offres-emploi/']"):
                        href = link.get("href", "")
                        if href and "/companies/" not in href:
                            job_cards.append(art)
                            break

                if not job_cards:
                    logger.info(f"Keejob: no job cards found on page {page}")
                    break

                for card in job_cards:
                    try:
                        # Title + URL: first h2/h3/h4 a with href like /offres-emploi/242711/title/ (skip /companies/)
                        title_el = None
                        for cand in card.select("h2 a[href*='/offres-emploi/'], h3 a[href*='/offres-emploi/'], h4 a[href*='/offres-emploi/']"):
                            href = cand.get("href", "")
                            if href and "/companies/" not in href:
                                title_el = cand
                                break
                        if not title_el:
                            continue
                        title = title_el.get_text(strip=True)
                        job_url = urljoin("https://www.keejob.com", title_el["href"])

                        # Company: p a[href*='/companies/']
                        company_el = card.select_one("p a[href*='/companies/']")
                        company = company_el.get_text(strip=True) if company_el else ""

                        # Contract type: scan spans for known contract names
                        contract_type = ""
                        for span in card.select("span"):
                            txt = span.get_text(strip=True)
                            if txt in _CONTRACT_TYPES:
                                contract_type = txt
                                break

                        # Location: look for fa-map-marker-alt icon or location-like text
                        location_str = ""
                        loc_el = card.select_one("[class*='fa-map-marker-alt'], .fas.fa-map-marker-alt")
                        if loc_el:
                            # The icon's parent likely contains the location text
                            parent = loc_el.parent
                            if parent:
                                location_str = parent.get_text(strip=True)
                        if not location_str:
                            # Fallback: look for any text that looks like a Tunisian city
                            for el in card.select("span, p"):
                                txt = el.get_text(strip=True)
                                if txt and any(c in txt for c in ["Tunis", "Ariana", "Sousse", "Sfax", "Monastir", "Nabeul", "Bizerte", "Kairouan", "Gabès", "Médenine"]):
                                    if txt not in _CONTRACT_TYPES and len(txt) < 50:
                                        location_str = txt
                                        break

                        # Date: Keejob has no <time> element. The date usually sits
                        # in a <span> sibling of <i class="fas fa-clock"> (e.g. "22 juin 2026"),
                        # or as a relative date text like "Il y a 3 jours".
                        posted_date = ""
                        # 1) Try the explicit clock-icon sibling pattern
                        clock_el = card.select_one("i.fa-clock + span, i.fa-clock")
                        if clock_el:
                            if clock_el.name == "span":
                                txt = clock_el.get_text(strip=True)
                            else:
                                # <i> case — get the next sibling's text
                                sib = clock_el.find_next_sibling(string=True) or clock_el.find_next_sibling()
                                txt = sib.get_text(strip=True) if sib and hasattr(sib, "get_text") else (sib.strip() if sib else "")
                            if txt:
                                posted_date = self._parse_relative_date(txt) or txt
                        # 2) Fall back to a span scan for relative-date cues
                        if not posted_date:
                            for el in card.select("span, time, .text-xs"):
                                txt = el.get_text(strip=True)
                                if txt and any(w in txt.lower() for w in ["il y a", "jours", "mois", "semaines", "heures", "publié"]):
                                    posted_date = self._parse_relative_date(txt) or txt
                                    break

                        jobs.append({
                            "source": "keejob",
                            "title": title,
                            "company": company,
                            "location": location_str,
                            "contract_type": contract_type,
                            "posted_date": posted_date,
                            "url": job_url,
                            "description": "",
                        })
                    except Exception as e:
                        logger.debug(f"Keejob: error parsing card: {e}")
                        continue

                await asyncio.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"Keejob: error on page {page}: {e}")
                break

        logger.info(f"Keejob: found {len(jobs)} jobs")
        _scraper_cache_set(cache_key, jobs)
        return jobs

    async def _scrape_farojob(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape job listings from Farojob.net (WordPress-based)."""
        cache_key = _scraper_cache_key("farojob", keywords, location, max_pages)
        cached = _scraper_cache_get(cache_key)
        if cached is not None:
            return cached

        jobs = []
        session = self._get_async_session()
        base_url = "https://www.farojob.net/jobs/"

        for page in range(1, max_pages + 1):
            try:
                params = {}
                if keywords:
                    params["s"] = keywords
                if location:
                    params["location"] = location
                if page > 1:
                    params["paged"] = str(page)

                response = await session.get(base_url, params=params, timeout=15)
                if response.status_code != 200:
                    logger.warning(f"Farojob page {page} returned status {response.status_code}")
                    break

                soup = BeautifulSoup(response.text, "html.parser")
                # WordPress job listings
                job_cards = soup.select("article, .job-listing, .job-card, .type-job_listing")

                if not job_cards:
                    job_cards = soup.select("[class*='job'], .post")
                    job_cards = [c for c in job_cards if c.select_one("a[href*='/jobs/']")]

                if not job_cards:
                    logger.info(f"Farojob: no job cards found on page {page}")
                    break

                for card in job_cards:
                    try:
                        # Title: prefer the real heading link (h3.loop-item-title > a),
                        # then any heading, then a /jobs/ link with non-empty text.
                        # Avoid the empty <a class='job-details-link'> that precedes
                        # the heading in Farojob's WordPress markup.
                        title_el = (
                            card.select_one("h3.loop-item-title a")
                            or card.select_one("h1 a, h2 a, h3 a, h4 a")
                            or card.select_one("h1, h2, h3, h4, .job-title")
                        )
                        if not title_el:
                            link_candidates = card.select("a[href*='/jobs/']")
                            title_el = next(
                                (a for a in link_candidates if a.get_text(strip=True)),
                                None,
                            )

                        company_el = (
                            card.select_one(".job-company a")
                            or card.select_one(".company, .employer, [class*='company']")
                        )
                        location_el = (
                            card.select_one(".job-location a")
                            or card.select_one(".location, .job-location, [class*='location']")
                        )
                        # Prefer <time.entry-date>/<time[datetime]> first, then fall
                        # back to generic date classes. A combined selector returns the
                        # FIRST match in document order, which on Farojob's markup is
                        # the parent <span class='job-date'> wrapper, not the inner
                        # <time> — so we split the lookup.
                        date_el = card.select_one("time.entry-date, time[datetime]")
                        if not date_el:
                            date_el = card.select_one(".date, .posted-date, [class*='date']")
                        type_el = card.select_one(".job-type, .type, [class*='type']")
                        link_el = card.select_one("h3.loop-item-title a, a[href*='/jobs/']")

                        if not title_el:
                            continue

                        title_text = title_el.get_text(strip=True)
                        if not title_text:
                            continue

                        job_url = ""
                        if link_el and link_el.get("href"):
                            job_url = urljoin("https://www.farojob.net", link_el["href"])

                        posted_date = ""
                        if date_el:
                            # Prefer the ISO datetime attribute on <time> elements
                            # (e.g. "2025-11-05T13:33:10+01:00") — far more reliable
                            # than parsing French month names from the text content.
                            dt_attr = date_el.get("datetime") if date_el.name == "time" else None
                            if dt_attr:
                                try:
                                    parsed = dateutil_parser.parse(dt_attr)
                                    posted_date = parsed.strftime("%Y-%m-%d")
                                except (ValueError, TypeError):
                                    posted_date = ""
                            if not posted_date:
                                date_text = date_el.get_text(strip=True)
                                try:
                                    parsed = dateutil_parser.parse(date_text, dayfirst=True)
                                    posted_date = parsed.strftime("%Y-%m-%d")
                                except (ValueError, TypeError):
                                    # _parse_relative_date now calls _parse_french_date
                                    # internally, so this covers "22 juin 2026" too.
                                    posted_date = self._parse_french_date(date_text) or self._parse_relative_date(date_text) or ""

                        jobs.append({
                            "source": "farojob",
                            "title": title_text,
                            "company": company_el.get_text(strip=True) if company_el else "",
                            "location": location_el.get_text(strip=True) if location_el else "",
                            "contract_type": type_el.get_text(strip=True) if type_el else "",
                            "posted_date": posted_date,
                            "url": job_url,
                            "description": "",
                        })
                    except Exception as e:
                        logger.debug(f"Farojob: error parsing card: {e}")
                        continue

                await asyncio.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"Farojob: error on page {page}: {e}")
                break

        logger.info(f"Farojob: found {len(jobs)} jobs")
        _scraper_cache_set(cache_key, jobs)
        return jobs

    async def _scrape_aneti(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape job listings from ANETI (emploi.nat.tn) — government portal.

        ANETI's cadre offers list (page=146) shows ALL ~480 offers on a single
        page (client-side jQuery DataTable). Server-side keyword search is
        broken, so we fetch the full list and filter client-side.
        """
        cache_key = _scraper_cache_key("aneti", keywords, location, max_pages)
        cached = _scraper_cache_get(cache_key)
        if cached is not None:
            return cached

        jobs = []
        session = self._get_async_session()
        base_url = "https://www.emploi.nat.tn/fo/Fr/global.php"
        params = {
            "page": "146",
            "idggrpspec": "true",
            "FormLinks_Sorting": "7",
            "FormLinks_Sorted": "7",
        }

        # Normalize keywords/location for client-side filtering
        kw_lower = (keywords or "").strip().lower()
        loc_lower = (location or "").strip().lower()

        try:
            response = await session.get(base_url, params=params, timeout=20, verify=False)

            if response.status_code == 403:
                logger.warning("ANETI: 403 Forbidden. Skipping.")
                _scraper_cache_set(cache_key, jobs)
                return jobs
            if response.status_code != 200:
                logger.warning(f"ANETI returned status {response.status_code}")
                _scraper_cache_set(cache_key, jobs)
                return jobs

            soup = BeautifulSoup(response.text, "html.parser")
            # Job rows: <tr class='emp' id='emp_{bureau}{annee}{numoffre}'>
            job_rows = soup.select("tr.emp")

            if not job_rows:
                logger.info("ANETI: no job rows found (tr.emp)")
                return jobs

            for row in job_rows:
                try:
                    cells = row.select("td")
                    if len(cells) < 6:
                        continue

                    # Cell 0 (hidden): ref cell with detail link
                    # Cell 1: profession (title)
                    # Cell 2: nom (company, often empty)
                    # Cell 3: service (location)
                    # Cell 4: poste (nb_postes)
                    # Cell 5: status (date DD/MM/YYYY)
                    # Cell 6 (hidden): qualification
                    # Cell 7 (hidden): specialty
                    ref_cell = cells[0]
                    profession_cell = cells[1]
                    nom_cell = cells[2] if len(cells) > 2 else None
                    service_cell = cells[3] if len(cells) > 3 else None
                    date_cell = cells[5] if len(cells) > 5 else None
                    qual_cell = cells[6] if len(cells) > 6 else None
                    spec_cell = cells[7] if len(cells) > 7 else None

                    # Title from profession cell
                    title_el = profession_cell.select_one("a.ref")
                    if not title_el:
                        title_el = profession_cell.select_one("a")
                    title = title_el.get_text(strip=True) if title_el else profession_cell.get_text(strip=True)
                    if not title:
                        continue

                    # Detail URL from hidden ref cell
                    job_url = ""
                    ref_link = ref_cell.select_one("a[href]")
                    if ref_link and ref_link.get("href"):
                        job_url = urljoin("https://www.emploi.nat.tn/fo/Fr/", ref_link["href"])

                    company = nom_cell.get_text(strip=True) if nom_cell else ""
                    job_location = service_cell.get_text(strip=True) if service_cell else ""
                    qualification = qual_cell.get_text(strip=True) if qual_cell else ""
                    specialty = spec_cell.get_text(strip=True) if spec_cell else ""

                    # Date: DD/MM/YYYY in td.status (visible date cell)
                    posted_date = ""
                    if date_cell:
                        date_text = date_cell.get_text(strip=True)
                        if date_text:
                            parsed = self._parse_relative_date(date_text)
                            if parsed:
                                posted_date = parsed
                            else:
                                try:
                                    parsed = dateutil_parser.parse(date_text, dayfirst=True)
                                    posted_date = parsed.strftime("%Y-%m-%d")
                                except (ValueError, TypeError):
                                    posted_date = date_text

                    # Client-side keyword filter (ANETI server-side search is broken)
                    if kw_lower:
                        haystack = " ".join([
                            title, company, job_location, qualification, specialty
                        ]).lower()
                        # Match if any word in keywords appears
                        kw_words = [w for w in kw_lower.split() if w]
                        if kw_words and not any(w in haystack for w in kw_words):
                            continue

                    # Client-side location filter
                    if loc_lower:
                        if loc_lower not in job_location.lower():
                            continue

                    jobs.append({
                        "source": "aneti",
                        "title": title,
                        "company": company,
                        "location": job_location,
                        "contract_type": "",
                        "posted_date": posted_date,
                        "url": job_url,
                        "description": "",
                    })
                except Exception as e:
                    logger.debug(f"ANETI: error parsing row: {e}")
                    continue

        except Exception as e:
            logger.error(f"ANETI: error fetching page: {e}")

        logger.info(f"ANETI: found {len(jobs)} jobs")
        _scraper_cache_set(cache_key, jobs)
        return jobs


    # French month names → numbers (for TunisieTravail date parsing).
    # Both full and abbreviated forms (with or without accents) are listed.
    _FR_MONTHS = {
        "janvier": 1, "janv": 1,
        "février": 2, "fevrier": 2, "févr": 2, "fevr": 2,
        "mars": 3,
        "avril": 4, "avr": 4,
        "mai": 5,
        "juin": 6,
        "juillet": 7, "juil": 7,
        "août": 8, "aout": 8,
        "septembre": 9, "sept": 9,
        "octobre": 10, "oct": 10,
        "novembre": 11, "nov": 11,
        "décembre": 12, "decembre": 12, "déc": 12, "dec": 12,
    }

    def _parse_french_month_year(self, text: str) -> str:
        """Parse French month+year strings like 'Juin, 2026' → 'YYYY-MM-DD'.

        TunisieTravail only shows month+year (no day), so we default to the
        LAST day of the month. This ensures month-precision dates are not
        incorrectly filtered out by the days_old cutoff when the cutoff falls
        within the same month (e.g. cutoff=2026-06-04 vs. job=June 2026).
        Returns '' if parsing fails.
        """
        if not text:
            return ""
        text = text.strip().lower().rstrip(",.")
        # Try "month, year" or "month year"
        import re
        from calendar import monthrange
        m = re.search(r"([a-zéûôà]+)[,\s]+(\d{4})", text)
        if not m:
            return ""
        month_name, year = m.group(1), m.group(2)
        # Strip a trailing period from the captured month name (e.g. "janv." → "janv")
        month_name = month_name.rstrip(".")
        month_num = self._FR_MONTHS.get(month_name)
        if not month_num:
            return ""
        last_day = monthrange(int(year), month_num)[1]
        return f"{year}-{month_num:02d}-{last_day:02d}"

    @staticmethod
    def _extract_tunisietravail_company(title: str) -> str:
        """Extract company name from a TunisieTravail article title.

        Title format is consistently: "{Company} recrute {JobTitle}" or
        "{Company} recrute des/en {JobTitle}". Returns '' if parsing fails.
        """
        import re
        parts = re.split(r"\s+recrute(?:\s+(?:des|d'|en|une?)\s+|\s+)", title, maxsplit=1)
        if len(parts) > 1 and parts[0].strip():
            return parts[0].strip()
        return ""

    @staticmethod
    def _extract_tunisietravail_location(article) -> str:
        """Extract location from a TunisieTravail article element.

        Checks:
        1. Category links with /category/pays/ in href
        2. The job description text for patterns like 'Lieu :', 'Région :', 'Adresse ›'
        3. Breadcrumb/spans with location-like text
        """
        import re
        # 1) Look for category links with location (/category/pays/.../city/)
        for a in article.select('a[href*="/category/pays/"]'):
            href = a.get("href", "")
            # The last segment after the last / is the city name
            segments = [s for s in href.rstrip("/").split("/") if s]
            # Skip if the last segment is generic "tunisie" — take the one before
            if segments and segments[-1] not in ("tunisie", "pays"):
                city = segments[-1].replace("-", " ").title()
                return city
            elif len(segments) >= 2 and segments[-1] == "tunisie":
                # For "tunis" → use it, for "toutes-les-regions" → skip
                if segments[-2] not in ("toutes-les-regions",):
                    return segments[-2].replace("-", " ").title()

        # 2) Look in description text for location patterns
        desc_text = article.get_text(" ", strip=True)
        patterns = [
            r"(?:Lieu|Lieu\s*[dD]u\s*poste|Région|Ville|Adresse)\s*[:\-›»]\s*([^\n,.]+)",
            r"Pays\s*/\s*Ville\s*›\s*([^,\n]+)",
        ]
        for pat in patterns:
            m = re.search(pat, desc_text)
            if m:
                loc = m.group(1).strip()
                if loc and len(loc) < 60:
                    return loc

        # 3) Fallback: check spans/paragraphs for known Tunisian city names
        known_cities = [
            "Tunis", "Ariana", "Ben Arous", "Sousse", "Sfax", "Monastir",
            "Nabeul", "Bizerte", "Kairouan", "Gabès", "Médenine", "Gafsa",
            "Mahdia", "Jendouba", "Béja", "Kasserine", "Tozeur", "Tataouine",
            "Kebili", "Siliana", "Zaghouan", "Le Kef", "Sidi Bouzid",
        ]
        for el in article.select("p, span, li, div"):
            txt = el.get_text(strip=True)
            if not txt:
                continue
            for city in known_cities:
                if city.lower() in txt.lower():
                    return city

        return ""

    async def _scrape_tunisietravail(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape TunisieTravail.net for job listings.

        Uses URL path /search/{keyword}/page/{n}/. Server-rendered HTML.
        Date format: French month+year only (e.g. 'Juin, 2026'), no day.
        Now properly extracts company name from title and location from the article HTML.
        """
        import re
        from urllib.parse import quote_plus
        from bs4 import BeautifulSoup

        cache_key = _scraper_cache_key("tunisietravail", keywords, location, max_pages)
        cached = _scraper_cache_get(cache_key)
        if cached is not None:
            return cached

        jobs = []
        session = self._get_async_session()
        kw_slug = quote_plus(keywords.strip().lower().replace(" ", "-"))

        for page in range(1, max_pages + 1):
            url = f"https://www.tunisietravail.net/search/{kw_slug}/page/{page}/"
            try:
                resp = await session.get(url, timeout=20)
                if resp.status_code != 200:
                    logger.warning(f"TunisieTravail page {page}: HTTP {resp.status_code}")
                    break
                soup = BeautifulSoup(resp.text, "html.parser")
                articles = soup.find_all("article")
                if not articles:
                    logger.info(f"TunisieTravail page {page}: no articles, stopping")
                    break

                for article in articles:
                    try:
                        title_link = article.select_one("h2 a.h1titleall")
                        if not title_link:
                            continue
                        title = title_link.get_text(strip=True)
                        job_url = title_link.get("href", "")

                        # Extract company from title (e.g. "Elite Conseil recrute Commercial..." → "Elite Conseil")
                        company = self._extract_tunisietravail_company(title)

                        # Extract location from article category links, description, etc.
                        job_location = self._extract_tunisietravail_location(article)
                        if not job_location:
                            job_location = location or "Tunisie"

                        date_el = article.select_one(".PostDateIndex strong.month")
                        posted_date = self._parse_french_month_year(date_el.get_text()) if date_el else ""

                        desc_el = article.select_one("div[style*='font-family:Verdana']")
                        description = desc_el.get_text(" ", strip=True)[:500] if desc_el else ""

                        jobs.append({
                            "source": "tunisietravail",
                            "title": title,
                            "company": company,
                            "location": job_location,
                            "contract_type": "",
                            "posted_date": posted_date,
                            "url": job_url,
                            "description": description,
                        })
                    except Exception as e:
                        logger.warning(f"TunisieTravail parse error: {e}")
                        continue

                await asyncio.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"TunisieTravail page {page} failed: {e}")
                break

        logger.info(f"TunisieTravail: found {len(jobs)} jobs")
        _scraper_cache_set(cache_key, jobs)
        return jobs

    async def _scrape_emploitunisie(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape EmploiTunisie.com for job listings.

        Uses POST to /recherche-jobs-tunisie with 'keys' field. Server-rendered HTML.
        Pagination: ?page=N (0-indexed).
        """
        from urllib.parse import urljoin
        from bs4 import BeautifulSoup

        cache_key = _scraper_cache_key("emploitunisie", keywords, location, max_pages)
        cached = _scraper_cache_get(cache_key)
        if cached is not None:
            return cached

        jobs = []
        session = self._get_async_session()
        base_url = "https://www.emploitunisie.com"

        for page in range(0, max_pages):
            url = f"{base_url}/recherche-jobs-tunisie?page={page}" if page > 0 else f"{base_url}/recherche-jobs-tunisie"
            try:
                data = {"keys": keywords}
                resp = await session.post(url, data=data, timeout=20)
                if resp.status_code != 200:
                    logger.warning(f"EmploiTunisie page {page}: HTTP {resp.status_code}")
                    break
                soup = BeautifulSoup(resp.text, "html.parser")
                cards = soup.select(".card.card-job")
                if not cards:
                    logger.info(f"EmploiTunisie page {page}: no cards, stopping")
                    break

                for card in cards:
                    try:
                        title_el = card.select_one(".card h3 a")
                        if not title_el:
                            continue
                        title = title_el.get_text(strip=True)
                        job_url = card.get("data-href", "") or title_el.get("href", "")
                        if job_url and not job_url.startswith("http"):
                            job_url = urljoin(base_url, job_url)

                        company_el = card.select_one(".card-job-company")
                        company = company_el.get_text(strip=True) if company_el else ""

                        loc = ""
                        contract = ""
                        for li in card.select(".card-job-detail ul li"):
                            li_text = li.get_text(" ", strip=True)
                            if "Région de" in li_text or "Région :" in li_text:
                                loc = li_text.split(":", 1)[-1].strip() if ":" in li_text else li_text
                            elif "Contrat proposé" in li_text or "Contrat :" in li_text:
                                contract = li_text.split(":", 1)[-1].strip() if ":" in li_text else li_text

                        date_el = card.select_one("time[datetime]")
                        posted_date = date_el.get("datetime", "") if date_el else ""

                        jobs.append({
                            "source": "emploitunisie",
                            "title": title,
                            "company": company,
                            "location": loc or location or "Tunisie",
                            "contract_type": contract,
                            "posted_date": posted_date,
                            "url": job_url,
                            "description": "",
                        })
                    except Exception as e:
                        logger.warning(f"EmploiTunisie parse error: {e}")
                        continue

                await asyncio.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"EmploiTunisie page {page} failed: {e}")
                break

        logger.info(f"EmploiTunisie: found {len(jobs)} jobs")
        _scraper_cache_set(cache_key, jobs)
        return jobs

    async def _scrape_tunisie_emploi(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape Tunisie-Emploi.tn for job listings.

        Uses GET with ?s=<query> and ?jobsearch_paged=<page>. WP JobSearch plugin.
        Selectors: .jobsearch-joblisting-classic-wrap cards.
        """
        from urllib.parse import urljoin, quote_plus
        from bs4 import BeautifulSoup

        cache_key = _scraper_cache_key("tunisie_emploi", keywords, location, max_pages)
        cached = _scraper_cache_get(cache_key)
        if cached is not None:
            return cached

        jobs = []
        session = self._get_async_session()
        base_url = "https://www.tunisie-emploi.tn"
        kw_encoded = quote_plus(keywords)

        for page in range(1, max_pages + 1):
            url = f"{base_url}/?s={kw_encoded}&jobsearch_paged={page}"
            try:
                resp = await session.get(url, timeout=20)
                if resp.status_code != 200:
                    logger.warning(f"Tunisie-Emploi page {page}: HTTP {resp.status_code}")
                    break
                soup = BeautifulSoup(resp.text, "html.parser")
                cards = soup.select(".jobsearch-joblisting-classic-wrap")
                if not cards:
                    logger.info(f"Tunisie-Emploi page {page}: no cards, stopping")
                    break

                for card in cards:
                    try:
                        title_el = card.select_one(".careerfy-joblisting-text h2 a")
                        if not title_el:
                            continue
                        title = title_el.get_text(strip=True)
                        job_url = title_el.get("href", "")
                        if job_url and not job_url.startswith("http"):
                            job_url = urljoin(base_url, job_url)

                        company_el = card.select_one(".jobsearch-list-option ul li.job-company-name a")
                        company = company_el.get_text(strip=True) if company_el else ""

                        jobs.append({
                            "source": "tunisie_emploi",
                            "title": title,
                            "company": company,
                            "location": location or "Tunisie",
                            "contract_type": "",
                            "posted_date": "",
                            "url": job_url,
                            "description": "",
                        })
                    except Exception as e:
                        logger.warning(f"Tunisie-Emploi parse error: {e}")
                        continue

                await asyncio.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"Tunisie-Emploi page {page} failed: {e}")
                break

        logger.info(f"Tunisie-Emploi: found {len(jobs)} jobs")
        _scraper_cache_set(cache_key, jobs)
        return jobs

    def _match_job_to_profile(self, job: dict, user_profile: dict, keywords: str = "") -> float:
        """Score a job against user profile + search keywords (0.0 to 1.0).

        When a user_profile is provided, skills/location/experience drive the
        score (profile-driven flow). When keywords are provided instead, keyword
        relevance drives the score (job-first flow) so that jobs whose title or
        description contain the search terms rank above irrelevant ones.
        """
        score = 0.0
        max_score = 0.0

        user_skills = [s.lower() for s in user_profile.get("skills", [])]
        user_city = user_profile.get("city", "").lower()
        user_experience = user_profile.get("experience", [])

        job_title = job.get("title", "").lower()
        job_desc = job.get("description", "").lower()
        job_location = job.get("location", "").lower()
        job_text = f"{job_title} {job_desc}"

        kw_lower = (keywords or "").strip().lower()
        kw_words = [w for w in re.split(r"\s+", kw_lower) if w]

        # --- Keyword relevance (weight: 40%) — only when keywords provided ---
        if kw_words:
            max_score += 40
            # Title match is worth more than description match
            title_hits = sum(1 for w in kw_words if w in job_title)
            desc_hits = sum(1 for w in kw_words if w in job_desc)
            # Title hits count double
            total_hits = (title_hits * 2) + desc_hits
            total_possible = len(kw_words) * 2  # title weight
            if total_possible > 0:
                score += 40 * min(1.0, total_hits / total_possible)

        # Skill matching (weight: 50% when no keywords, else 0%)
        if user_skills and not kw_words:
            max_score += 50
            matched_skills = sum(1 for skill in user_skills if skill in job_text)
            if user_skills:
                score += 50 * (matched_skills / len(user_skills))

        # Location matching (weight: 20%)
        if user_city:
            max_score += 20
            if user_city in job_location:
                score += 20
            elif not job_location:
                score += 10  # partial credit for unspecified location
        elif not kw_words:
            # No profile location and no keywords: small neutral weight
            max_score += 20
            score += 10

        # Experience level heuristic (weight: 15%)
        if user_experience:
            max_score += 15
            years = len(user_experience)
            senior_keywords = ["senior", "lead", "manager", "directeur", "chef", "head"]
            junior_keywords = ["junior", "stagiaire", "stage", "débutant", "intern"]
            is_senior_job = any(k in job_title for k in senior_keywords)
            is_junior_job = any(k in job_title for k in junior_keywords)
            if years >= 5 and is_senior_job:
                score += 15
            elif years >= 5 and not is_junior_job:
                score += 10
            elif years < 3 and is_junior_job:
                score += 15
            elif years < 3 and not is_senior_job:
                score += 10
            else:
                score += 5
        else:
            max_score += 15
            score += 7  # neutral if no experience info

        # Job has a URL (weight: 15%) — ensures we can actually apply
        max_score += 15
        if job.get("url"):
            score += 15

        # Date freshness penalty (weight: 15%) — penalize stale/undated offers
        max_score += 15
        posted = job.get("posted_date", "")
        if posted:
            try:
                posted_dt = datetime.strptime(posted, "%Y-%m-%d")
                age_days = (datetime.now() - posted_dt).days
                if age_days <= 7:
                    score += 15       # fresh: full credit
                elif age_days <= 30:
                    score += 10       # recent: 2/3 credit
                elif age_days <= 60:
                    score += 5        # aging: 1/3 credit
                else:
                    score += 0        # stale: no credit
            except (ValueError, TypeError):
                score += 5  # unparseable date: small partial credit
        else:
            score += 3  # no date at all: minimal credit (slight penalty vs dated offers)

        return round(score / max_score, 2) if max_score > 0 else 0.0

    async def search_jobs(
        self,
        user_profile: str = "",
        keywords: str = "",
        location: str = "",
        contract_type: str = "",
        experience_level: str = "",
        max_results: int = 50,
        days_old: int = 30,
        min_match_score: float = 0.5,
    ) -> str:
        """
        Search Tunisian job boards for matching positions.

        Scrapes 7 Tunisian job sites concurrently (TanitJobs, Keejob, Farojob, ANETI,
        TunisieTravail, EmploiTunisie, Tunisie-Emploi), scores results against the user
        profile (when provided), and returns only the jobs with a match score
        >= min_match_score (default 0.5).

        This function returns job listings ONLY — it does NOT generate CVs or cover letters.
        After the user picks a job, call generate_cv + generate_cover_letter, then
        generate_docx("resume", ...) + convert_docx_to_pdf(docx_url) and
        generate_docx("cover_letter", ...) + convert_docx_to_pdf(docx_url)
        separately to produce the tailored documents.

        `user_profile` is OPTIONAL. When empty, the search is driven entirely by
        `keywords` / `location` / `contract_type` / `experience_level`, and every scraped
        job passes the match threshold (neutral scoring). This supports the job-first
        flow: search before the user has shared any CV.

        Args:
            user_profile: Optional JSON string of the user profile. Pass "" or "{}" to
                search by keywords/location only (job-first flow).
            keywords: Job search keywords (e.g., "développeur python", "comptable")
            location: Preferred city/region in Tunisia (e.g., "Tunis", "Sousse")
            contract_type: Contract type filter (CDI, CDD, SIVP, Stage, Freelance)
            experience_level: Experience level (junior, mid, senior)
            max_results: Maximum number of results to return (3-50, default 50)
            days_old: Only include jobs posted within this many days (default 30)
            min_match_score: Minimum match score (0.0-1.0) to include a job (default 0.5 = 50%)

        Returns:
            JSON string with: jobs (list of matched jobs with match_score >= min_match_score),
            total_scraped (total jobs found across all sites), total_matched (jobs above threshold),
            sources_used (list of sites scraped)
        """
        if not self.valves.scrape_enabled:
            return json.dumps({"error": "Le scraping d'emplois est désactivé. Activez-le dans les paramètres."})

        # Parse user profile (optional — empty/"" means keyword-driven search)
        try:
            if user_profile:
                profile = json.loads(user_profile) if isinstance(user_profile, str) else user_profile
            else:
                profile = {}
        except json.JSONDecodeError:
            return json.dumps({"error": "Profil utilisateur invalide. Fournissez un profil JSON valide."})

        max_results = max(3, min(max_results, 50))
        max_pages = self.valves.max_pages_per_site

        # Collect enabled scrapers
        scrapers = []
        if self.valves.tanitjobs_enabled:
            scrapers.append(("tanitjobs", self._scrape_tanitjobs))
        if self.valves.keejob_enabled:
            scrapers.append(("keejob", self._scrape_keejob))
        if self.valves.farojob_enabled:
            scrapers.append(("farojob", self._scrape_farojob))
        if self.valves.aneti_enabled:
            scrapers.append(("aneti", self._scrape_aneti))
        if self.valves.tunisietravail_enabled:
            scrapers.append(("tunisietravail", self._scrape_tunisietravail))
        if self.valves.emploitunisie_enabled:
            scrapers.append(("emploitunisie", self._scrape_emploitunisie))
        if self.valves.tunisie_emploi_enabled:
            scrapers.append(("tunisie_emploi", self._scrape_tunisie_emploi))
        if not scrapers:
            return json.dumps({"error": "Aucun site de scraping n'est activé. Activez au moins un site dans les paramètres."})

        # Run scrapers concurrently on the event loop — no thread offload.
        # Each scraper is a true async coroutine driving an `AsyncSession`.
        tasks = [
            scraper_fn(keywords, location, max_pages)
            for _, scraper_fn in scrapers
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Merge results
        all_jobs = []
        sources_used = []
        for (source_name, _), result in zip(scrapers, results):
            if isinstance(result, Exception):
                logger.error(f"Scraper {source_name} failed: {result}")
                continue
            if result:
                all_jobs.extend(result)
                sources_used.append(source_name)

        total_scraped = len(all_jobs)

        # Filter by date if days_old specified
        if days_old and days_old > 0:
            cutoff = (datetime.now() - relativedelta(days=days_old)).strftime("%Y-%m-%d")
            all_jobs = [
                j for j in all_jobs
                if not j.get("posted_date") or j["posted_date"] >= cutoff
            ]

        # Filter by contract type if specified
        if contract_type:
            ct_lower = contract_type.lower()
            all_jobs = [
                j for j in all_jobs
                if not j.get("contract_type") or ct_lower in j["contract_type"].lower()
            ]

        # Deduplicate by URL (keep first occurrence)
        seen_urls = set()
        unique_jobs = []
        for job in all_jobs:
            url = job.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                unique_jobs.append(job)
            elif not url:
                unique_jobs.append(job)

        # Score and rank (pass keywords so keyword-driven searches rank by relevance)
        for job in unique_jobs:
            job["match_score"] = self._match_job_to_profile(job, profile, keywords)

        unique_jobs.sort(key=lambda j: j.get("match_score", 0), reverse=True)

        # Filter by minimum match score (default 0.5 = 50%)
        min_match_score = max(0.0, min(min_match_score, 1.0))
        matched_jobs = [j for j in unique_jobs if j.get("match_score", 0) >= min_match_score]
        top_jobs = matched_jobs[:max_results]

        # Build response (no PDF generation here — too slow; PDFs generated on-demand
        # when the user picks a specific job via generate_cv → generate_docx → convert_docx_to_pdf)
        response = {
            "total_scraped": total_scraped,
            "total_after_filter": len(unique_jobs),
            "total_matched": len(matched_jobs),
            "min_match_score": min_match_score,
            "sources_used": sources_used,
            "jobs": [
                {
                    "title": j.get("title", ""),
                    "company": j.get("company", ""),
                    "location": j.get("location", ""),
                    "contract_type": j.get("contract_type", ""),
                    "posted_date": j.get("posted_date", ""),
                    "source": j.get("source", ""),
                    "url": j.get("url", ""),
                    "match_score": j.get("match_score", 0),
                }
                for j in top_jobs
            ],
        }

        return json.dumps(response, indent=2, ensure_ascii=False)

    # ---- Public methods ----

    async def parse_job_offer(self, offer_text: str) -> str:
        """
        Parse a job offer (plain text) into a structured dict.
        The LLM is expected to call this with the offer text copy-pasted by the user.

        Returns JSON with: title, company, location, required_skills (list),
        required_experience, contract_type, description, language (detected).
        """
        if not offer_text or not offer_text.strip():
            return json.dumps({"error": "Le texte de l'offre est vide. Veuillez copier-coller l'offre d'emploi."})

        lang = self._detect_language(offer_text)
        offer = {
            "title": "",
            "company": "",
            "location": "",
            "required_skills": [],
            "required_experience": "",
            "contract_type": "",
            "description": offer_text.strip(),
            "language": lang,
        }
        return json.dumps(offer, indent=2, ensure_ascii=False)

    async def generate_cv(self, user_profile, job_offer) -> str:
        """
        Generate a tailored CV in Markdown based on user profile and job offer.

        Both params are JSON strings of the user profile and parsed job offer.
        Returns a Markdown string (the LLM will format and display it).
        """
        try:
            profile = json.loads(user_profile) if isinstance(user_profile, str) else user_profile
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid user_profile (expected dict or JSON string)"})

        try:
            offer = json.loads(job_offer) if isinstance(job_offer, str) else job_offer
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid job_offer (expected dict or JSON string)"})

        name = profile.get("name", "Candidat")
        title = offer.get("title", "")
        company = offer.get("company", "")
        location = offer.get("location", "")
        skills = profile.get("skills", [])
        required_skills = offer.get("required_skills", [])
        experience = profile.get("experience", [])
        education = profile.get("education", [])
        languages = profile.get("languages", [])
        hobbies = profile.get("hobbies", [])
        memberships = profile.get("memberships", [])
        email = profile.get("email", "")
        phone = profile.get("phone", "")
        city = profile.get("city", "")
        lang = offer.get("language", "fr")

        # Build Markdown CV
        lines = []
        # Header
        lines.append(f"# {name}")
        if city:
            lines.append(f"📍 {city}")
        if email:
            lines.append(f"📧 {email}")
        if phone:
            lines.append(f"📞 {phone}")
        lines.append("")

        # Profile summary
        profile_summary = profile.get("profile_summary", "")
        if profile_summary:
            lines.append(profile_summary)
            lines.append("")

        # Skills (intersection with required) — grouped by family
        if skills:
            lines.append(f"## {'Compétences' if lang == 'fr' else 'المهارات'}")
            matched = [s for s in skills if any(r.lower() in s.lower() or s.lower() in r.lower() for r in required_skills)]
            remaining = [s for s in skills if s not in matched]

            # Categorise skills into families
            matched_groups: dict[str, list[str]] = {}
            for s in matched:
                fam = _categorise_skill(s)
                matched_groups.setdefault(fam, []).append(s)

            remaining_groups: dict[str, list[str]] = {}
            for s in remaining:
                fam = _categorise_skill(s)
                remaining_groups.setdefault(fam, []).append(s)

            # Render each family once: matched items first, then remaining items for that family.
            all_families = list(matched_groups.keys())
            for family in remaining_groups:
                if family not in all_families:
                    all_families.append(family)
            for family in all_families:
                items = matched_groups.get(family, []) + remaining_groups.get(family, [])
                lines.append(f"**{family}** : {', '.join(items)}")
            lines.append("")

        # Experience
        if experience:
            lines.append(f"## {'Expérience Professionnelle' if lang == 'fr' else 'الخبرة المهنية'}")
            for exp in experience:
                if isinstance(exp, dict):
                    period = exp.get("period") or exp.get("duree", "")
                    title_e = exp.get("title") or exp.get("intitule", "")
                    company_e = exp.get("company") or exp.get("entreprise", "")
                    desc = exp.get("description", "")
                    header = f"**{title_e}**"
                    if company_e:
                        header += f" — *{company_e}*"
                    if period:
                        header += f" ({period})"
                    lines.append(f"### {header}")
                    if desc:
                        lines.append(desc)
                    lines.append("")
                else:
                    lines.append(f"- {exp}")
                    lines.append("")

        # Education
        if education:
            lines.append(f"## {'Formation' if lang == 'fr' else 'التعليم'}")
            for edu in education:
                if isinstance(edu, dict):
                    period_e = edu.get("period") or edu.get("annee", "")
                    if not isinstance(period_e, str):
                        period_e = str(period_e)
                    degree = edu.get("degree") or edu.get("diplome", "")
                    school = edu.get("school") or edu.get("etablissement", "")
                    header = f"**{degree}**"
                    if school:
                        header += f" — *{school}*"
                    if period_e:
                        header += f" ({period_e})"
                    lines.append(f"- {header}")
                else:
                    lines.append(f"- {edu}")
            lines.append("")

        # Languages & Hobbies
        if languages or hobbies or memberships:
            section_title = "Langues & Loisirs" if lang == "fr" else "اللغات والهوايات"
            lines.append(f"## {section_title}")

            # Languages: up to 3 per line, column layout
            # Accept both list of strings and list of dicts ({"langue"/"language", "niveau"/"level"})
            if languages:
                formatted_langs = []
                for lang_item in languages:
                    if isinstance(lang_item, dict):
                        name = lang_item.get("langue") or lang_item.get("language") or ""
                        level = lang_item.get("niveau") or lang_item.get("level") or ""
                        if name and level:
                            formatted_langs.append(f"{name} ({level})")
                        elif name:
                            formatted_langs.append(str(name))
                    else:
                        formatted_langs.append(str(lang_item))
                for row_start in range(0, len(formatted_langs), 3):
                    row = formatted_langs[row_start:row_start + 3]
                    lines.append(" | ".join(row))

            # Hobbies
            if hobbies:
                label = "Loisirs" if lang == "fr" else "الهوايات"
                lines.append(f"**{label}** : {', '.join(hobbies)}")

            # Memberships
            if memberships:
                label = "Associations" if lang == "fr" else "الجمعيات"
                lines.append(f"**{label}** : {', '.join(memberships)}")

            lines.append("")

        return "\n".join(lines)

    async def generate_cover_letter(self, user_profile, job_offer) -> str:
        """
        Generate a cover letter in Markdown. Language matches the offer (FR or AR).
        """
        try:
            profile = json.loads(user_profile) if isinstance(user_profile, str) else user_profile
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid user_profile (expected dict or JSON string)"})

        try:
            offer = json.loads(job_offer) if isinstance(job_offer, str) else job_offer
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid job_offer (expected dict or JSON string)"})

        name = profile.get("name", "Candidat")
        title = offer.get("title", "")
        company = offer.get("company", "")
        location = offer.get("location", "")
        city = profile.get("city", "")
        email = profile.get("email", "")
        phone = profile.get("phone", "")
        lang = offer.get("language", "fr")
        date_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")

        lines = []
        
        if lang == "ar":
            # Arabic cover letter (RTL structure)
            if name:
                lines.append(f"## {name}")
            if city:
                lines.append(f"📍 {city}")
            if email:
                lines.append(f"📧 {email}")
            if phone:
                lines.append(f"📞 {phone}")
            lines.append("")
            lines.append(f"التاريخ: {date_str}")
            lines.append("")
            lines.append(f"إلى السيد/ة مدير/ة الموارد البشرية")
            if company:
                lines.append(f"شركة {company}")
            if location:
                lines.append(location)
            lines.append("")
            lines.append(f"**الموضوع: طلب توظيف — {title if title else 'فرصة عمل'}**")
            lines.append("")
            lines.append("السيد/تي المحترم/ة،")
            lines.append("")
            lines.append(f"يشرفني التقدم لشغل منصب **{title}** في شركتكم الموقرة.")
            lines.append("")
            lines.append("أمتلك خبرة قوية ومهارات تتماشى مع متطلبات هذا المنصب، وأنا متأكد أن بإمكاني المساهمة الفاعلة في نجاح فريقكم.")
            lines.append("")
            lines.append("أرفقت سيرتي الذاتية للاطلاع على تفاصيل مسيرتي المهنية، وأنا على أتم الاستعداد لإجراء مقابلة في الوقت الذي يناسبكم.")
            lines.append("")
            lines.append("تفضلوا بقبول فائق الاحترام والتقدير.")
            lines.append("")
            lines.append(f"**{name}**")
        else:
            # French cover letter
            if name:
                lines.append(f"**{name}**")
            if city:
                lines.append(city)
            if email:
                lines.append(email)
            if phone:
                lines.append(phone)
            lines.append("")
            lines.append(f"Le {date_str}")
            lines.append("")
            lines.append(f"À l'attention du responsable recrutement")
            if company:
                lines.append(f"**{company}**")
            if location:
                lines.append(location)
            lines.append("")
            lines.append(f"**Objet : Candidature au poste de {title if title else '[titre du poste]'}**")
            lines.append("")
            lines.append("Madame, Monsieur,")
            lines.append("")
            lines.append(f"C'est avec un grand intérêt que je vous soumets ma candidature pour le poste de **{title}** au sein de votre entreprise.")
            lines.append("")
            lines.append("Mon parcours professionnel et mes compétences sont en adéquation avec les exigences de ce poste, et je suis convaincu(e) de pouvoir apporter une contribution significative à votre équipe.")
            lines.append("")
            lines.append("Je me tiens à votre disposition pour un entretien afin de vous exposer plus en détail mes motivations.")
            lines.append("")
            lines.append("Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.")
            lines.append("")
            lines.append(f"**{name}**")

        return "\n".join(lines)

