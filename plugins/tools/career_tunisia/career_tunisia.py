"""
title: Career Tunisia
author: M3LLM Team
description: Tunisia career assistant — builds user profiles from CV text, parses job offers, generates tailored CV PDF and cover letter as editable DOCX uploaded to Supabase Storage
requirements: requests, supabase, fpdf2, curl-cffi, beautifulsoup4, python-dateutil, python-docx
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
from bs4 import BeautifulSoup
from dateutil import parser as dateutil_parser
from dateutil.relativedelta import relativedelta
import requests
from pydantic import BaseModel, Field

logger = logging.getLogger("career_tunisia")


from fpdf import FPDF

"""Bundled DejaVu font directory for the career_tunisia plugin.

Fonts ship as binary .ttf files in this plugin's ``fonts/`` directory
(deployed alongside ``career_tunisia.py`` via OpenWebUI's sync mechanism)
instead of being embedded in the source. This keeps the plugin file small
and avoids breaking OpenWebUI's single-file upload limits.
"""

import os


_FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
_FONT_FILES = {
    "": "DejaVuSans.ttf",
    "B": "DejaVuSans-Bold.ttf",
    "I": "DejaVuSans-Oblique.ttf",
    "BI": "DejaVuSans-BoldOblique.ttf",
}


def _ensure_fonts() -> str:
    """Return the path to the bundled DejaVu font directory.

    The directory is returned unchanged — FPDF can register fonts directly
    from there. Raises ``RuntimeError`` if any font file is missing.
    """
    if not os.path.isdir(_FONTS_DIR):
        raise RuntimeError(
            f"DejaVu fonts directory not found at {_FONTS_DIR}. "
            "Re-install the career_tunisia plugin."
        )
    missing = [
        fname for fname in _FONT_FILES.values()
        if not os.path.isfile(os.path.join(_FONTS_DIR, fname))
    ]
    if missing:
        raise RuntimeError(
            f"Missing DejaVu font files in {_FONTS_DIR}: {missing}"
        )
    return _FONTS_DIR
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
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "CareerTunisia-OpenWebUI/1.0"})
        # Lazy import so module-load doesn't fail if json2docx is missing.
        # In production OpenWebUI, each tool is a standalone single file
        # loaded from the database — cross-tool imports are not possible.
        # json2docx is only needed for cover-letter DOCX generation; if
        # unavailable, the tool still loads and CV PDF generation works.
        try:
            from plugins.tools.json2docx.json2docx import Tools as Json2Docx
            self.json2docx = Json2Docx()
        except Exception:
            self.json2docx = None

    class Valves(BaseModel):
        supabase_url: str = Field(
            default="http://kong:8000",
            description="Supabase project URL for API calls (Docker-internal: http://kong:8000)",
        )
        supabase_public_url: str = Field(
            default="https://db.m3llm.cafe",
            description="Public-facing Supabase URL for user-facing download links. "
            "Leave empty to fall back to supabase_url.",
        )
        supabase_service_role_key: str = Field(
            default="",
            description="Supabase service_role key for Storage admin operations",
        )
        bucket_name: str = Field(
            default="career",
            description="Supabase Storage bucket for career documents",
        )
        pdf_purge_days: int = Field(
            default=30,
            description="Number of days after which PDFs should be purged",
        )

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

    def _scrape_tanitjobs(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape job listings from TanitJobs.com."""
        jobs = []
        session = self._get_cffi_session()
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

                response = session.get(base_url, params=params, timeout=15)
                if response.status_code == 403:
                    logger.warning("TanitJobs: 403 Forbidden (Cloudflare). Skipping.")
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

                time.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"TanitJobs: error on page {page}: {e}")
                break

        logger.info(f"TanitJobs: found {len(jobs)} jobs")
        return jobs

    def _scrape_keejob(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape job listings from Keejob.com (Tailwind CSS redesign)."""
        jobs = []
        session = self._get_cffi_session()
        base_url = "https://www.keejob.com/offres-emploi/"
        _CONTRACT_TYPES = {"CDI", "CDD", "SIVP", "Stage", "Stage/PFE", "Freelance", "Indépendant/Freelance", "Intérim", "Saisonnier", "Fonction publique"}

        for page in range(1, max_pages + 1):
            try:
                params = {}
                if keywords:
                    params["keywords"] = keywords
                if page > 1:
                    params["page"] = str(page)

                response = session.get(base_url, params=params, timeout=15)
                if response.status_code == 403:
                    logger.warning("Keejob: 403 Forbidden. Skipping.")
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

                time.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"Keejob: error on page {page}: {e}")
                break

        logger.info(f"Keejob: found {len(jobs)} jobs")
        return jobs

    def _scrape_farojob(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape job listings from Farojob.net (WordPress-based)."""
        jobs = []
        session = self._get_cffi_session()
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

                response = session.get(base_url, params=params, timeout=15)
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

                time.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"Farojob: error on page {page}: {e}")
                break

        logger.info(f"Farojob: found {len(jobs)} jobs")
        return jobs

    def _scrape_aneti(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape job listings from ANETI (emploi.nat.tn) — government portal.

        ANETI's cadre offers list (page=146) shows ALL ~480 offers on a single
        page (client-side jQuery DataTable). Server-side keyword search is
        broken, so we fetch the full list and filter client-side.
        """
        jobs = []
        session = self._get_cffi_session()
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
            response = session.get(base_url, params=params, timeout=20, verify=False)

            if response.status_code == 403:
                logger.warning("ANETI: 403 Forbidden. Skipping.")
                return jobs
            if response.status_code != 200:
                logger.warning(f"ANETI returned status {response.status_code}")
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

    def _scrape_tunisietravail(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape TunisieTravail.net for job listings.

        Uses URL path /search/{keyword}/page/{n}/. Server-rendered HTML.
        Date format: French month+year only (e.g. 'Juin, 2026'), no day.
        Now properly extracts company name from title and location from the article HTML.
        """
        import re
        from urllib.parse import quote_plus
        from bs4 import BeautifulSoup

        jobs = []
        session = self._get_cffi_session()
        kw_slug = quote_plus(keywords.strip().lower().replace(" ", "-"))

        for page in range(1, max_pages + 1):
            url = f"https://www.tunisietravail.net/search/{kw_slug}/page/{page}/"
            try:
                resp = session.get(url, timeout=20)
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

                time.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"TunisieTravail page {page} failed: {e}")
                break

        logger.info(f"TunisieTravail: found {len(jobs)} jobs")
        return jobs

    def _scrape_emploitunisie(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape EmploiTunisie.com for job listings.

        Uses POST to /recherche-jobs-tunisie with 'keys' field. Server-rendered HTML.
        Pagination: ?page=N (0-indexed).
        """
        from urllib.parse import urljoin
        from bs4 import BeautifulSoup

        jobs = []
        session = self._get_cffi_session()
        base_url = "https://www.emploitunisie.com"

        for page in range(0, max_pages):
            url = f"{base_url}/recherche-jobs-tunisie?page={page}" if page > 0 else f"{base_url}/recherche-jobs-tunisie"
            try:
                data = {"keys": keywords}
                resp = session.post(url, data=data, timeout=20)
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

                time.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"EmploiTunisie page {page} failed: {e}")
                break

        logger.info(f"EmploiTunisie: found {len(jobs)} jobs")
        return jobs

    def _scrape_tunisie_emploi(self, keywords: str, location: str = "", max_pages: int = 3) -> list:
        """Scrape Tunisie-Emploi.tn for job listings.

        Uses GET with ?s=<query> and ?jobsearch_paged=<page>. WP JobSearch plugin.
        Selectors: .jobsearch-joblisting-classic-wrap cards.
        """
        from urllib.parse import urljoin, quote_plus
        from bs4 import BeautifulSoup

        jobs = []
        session = self._get_cffi_session()
        base_url = "https://www.tunisie-emploi.tn"
        kw_encoded = quote_plus(keywords)

        for page in range(1, max_pages + 1):
            url = f"{base_url}/?s={kw_encoded}&jobsearch_paged={page}"
            try:
                resp = session.get(url, timeout=20)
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

                time.sleep(self.valves.request_delay)
            except Exception as e:
                logger.error(f"Tunisie-Emploi page {page} failed: {e}")
                break

        logger.info(f"Tunisie-Emploi: found {len(jobs)} jobs")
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
        After the user picks a job, call generate_cv + generate_cover_letter + create_pdf_documents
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

        # Run scrapers concurrently
        loop = asyncio.get_event_loop()
        tasks = [
            loop.run_in_executor(None, scraper_fn, keywords, location, max_pages)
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
        # when the user picks a specific job via generate_cv + create_pdf_documents)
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

    async def create_pdf_documents(self, user_profile, job_offer) -> str:
        """
        Generate CV + cover letter PDFs, upload to Supabase Storage, return public URLs.

        Requires supabase_url and supabase_service_role_key in valves.
        """
        try:
            profile = json.loads(user_profile) if isinstance(user_profile, str) else user_profile
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid user_profile (expected dict or JSON string)"})

        try:
            offer = json.loads(job_offer) if isinstance(job_offer, str) else job_offer
        except (json.JSONDecodeError, TypeError):
            return json.dumps({"error": "Invalid job_offer (expected dict or JSON string)"})

        supabase_url = self.valves.supabase_url or os.environ.get("SUPABASE_URL") or os.environ.get("SH_SUPABASE_PROJECT_URL", "")
        supabase_key = self.valves.supabase_service_role_key or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SH_SUPABASE_SERVICE_ROLE_KEY", "")
        supabase_public_url = self.valves.supabase_public_url or os.environ.get("SUPABASE_PUBLIC_PROJECT_URL", "") or supabase_url
        bucket = self.valves.bucket_name

        has_supabase = bool(supabase_url and supabase_key)

        name = profile.get("name", "Candidat")
        lang = offer.get("language", "fr")
        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        offer_title = self._sanitize_filename(offer.get("title", "Offre"))
        suffix = self._random_suffix()

        # Generate CV as Markdown then convert to PDF
        try:
            cv_markdown = await self.generate_cv(user_profile, job_offer)
            cv_pdf_bytes = self._markdown_to_pdf(cv_markdown, title=f"CV - {name} — {offer.get('title', '')}")
        except Exception as e:
            return json.dumps({"error": f"Erreur lors de la génération du CV PDF: {str(e)}"})

        # Generate cover letter as Markdown then convert to editable DOCX via json2docx
        try:
            cl_markdown = await self.generate_cover_letter(user_profile, job_offer)
            cl_content = self._markdown_cover_letter_to_json(cl_markdown, profile, offer)
            if self.json2docx is None:
                return json.dumps({
                    "error": "La génération de lettre de motivation DOCX n'est pas disponible (json2docx non chargé). Le CV PDF a été généré avec succès."
                }, ensure_ascii=False)
            cl_docx_path = self.json2docx.generate_docx(
                template_name="cover_letter",
                content=cl_content,
                output_path="",
            )
            if cl_docx_path.startswith("{"):
                # json2docx returned an error envelope
                return cl_docx_path
            with open(cl_docx_path, "rb") as _f:
                cl_docx_bytes = _f.read()
        except Exception as e:
            return json.dumps({"error": f"Erreur lors de la génération de la lettre de motivation DOCX: {str(e)}"})

        if not has_supabase:
            return json.dumps({
                "error": "Supabase Storage n'est pas configuré. Définissez supabase_url et supabase_service_role_key dans les paramètres de l'outil."
            }, indent=2, ensure_ascii=False)

        # Ensure bucket exists before upload
        bucket_created = False
        try:
            supabase_url = supabase_url.rstrip("/")
            supabase_public_url = supabase_public_url.rstrip("/")
            bucket_url = f"{supabase_url}/storage/v1/bucket/{bucket}"
            bucket_check = self.session.get(bucket_url, headers={"Authorization": f"Bearer {supabase_key}"}, timeout=10)

            def _is_bucket_not_found(resp):
                if resp.status_code == 404:
                    return True
                if resp.status_code != 400:
                    return False
                try:
                    body = resp.json()
                except ValueError:
                    body = {}
                text = " ".join(
                    str(body.get(k, "")) for k in ("error", "message", "statusCode")
                ).lower()
                return "bucket not found" in text

            if _is_bucket_not_found(bucket_check):
                create_resp = self.session.post(
                    f"{supabase_url}/storage/v1/bucket",
                    headers={"Authorization": f"Bearer {supabase_key}", "Content-Type": "application/json"},
                    json={"id": bucket, "name": bucket, "public": True},
                    timeout=10,
                )
                if create_resp.status_code in (200, 201):
                    bucket_created = True
                else:
                    return json.dumps({
                        "error": f"Bucket '{bucket}' introuvable et création impossible (HTTP {create_resp.status_code}). Créez-le manuellement dans Supabase Studio."
                    }, indent=2, ensure_ascii=False)
            elif bucket_check.status_code >= 400:
                return json.dumps({
                    "error": f"Vérification du bucket Supabase échouée : HTTP {bucket_check.status_code} — {bucket_check.text[:200]}"
                }, indent=2, ensure_ascii=False)
        except Exception as e:
            return json.dumps({
                "error": f"Erreur réseau Supabase : {str(e)}."
            }, indent=2, ensure_ascii=False)

        # Upload to Supabase Storage
        try:
            storage_url = f"{supabase_url}/storage/v1/object/{bucket}"
            sanitized_name = self._sanitize_filename(name).replace(" ", "_")

            cv_filename = f"CV_{sanitized_name}_{date_str}_{offer_title}-{suffix}.pdf"
            cl_filename = f"LM_{sanitized_name}_{date_str}_{offer_title}-{suffix}.docx"

            cv_headers = {
                "Authorization": f"Bearer {supabase_key}",
                "Content-Type": "application/pdf",
            }
            cl_headers = {
                "Authorization": f"Bearer {supabase_key}",
                "Content-Type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }

            # Upload CV
            cv_upload = self.session.post(
                f"{storage_url}/{cv_filename}",
                headers=cv_headers,
                data=cv_pdf_bytes,
                timeout=30,
            )
            if cv_upload.status_code not in (200, 201):
                raise RuntimeError(
                    f"CV upload failed: {cv_upload.status_code} — {cv_upload.text[:500]}"
                )

            # Upload cover letter
            cl_upload = self.session.post(
                f"{storage_url}/{cl_filename}",
                headers=cl_headers,
                data=cl_docx_bytes,
                timeout=30,
            )
            if cl_upload.status_code not in (200, 201):
                raise RuntimeError(
                    f"Cover-letter upload failed: {cv_upload.status_code} — {cv_upload.text[:500]}"
                )

            # Build user-facing URLs with public host, internal URLs for API calls
            public_storage_url = f"{supabase_public_url}/storage/v1/object/public/{bucket}"
            cv_url = f"{public_storage_url}/{cv_filename}"
            cl_url = f"{public_storage_url}/{cl_filename}"

            result = {
                "cv_url": cv_url,
                "cover_letter_url": cl_url,
                "cv_filename": cv_filename,
                "cl_filename": cl_filename,
                "name": name,
                "offer_title": offer.get("title", ""),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            return json.dumps(result, indent=2, ensure_ascii=False)

        except Exception as supabase_err:
            return json.dumps({
                "error": f"Échec upload Supabase : {str(supabase_err)}"
            }, indent=2, ensure_ascii=False)

    def _strip_emojis(self, text: str) -> str:
        """Remove common emojis from text for PDF rendering."""
        emojis = {"📍", "📧", "📞", "✅", "💼", "📅", "🎯", "🏢", "📄", "✉️", "📨", "📌"}
        for e in emojis:
            text = text.replace(e, "")
        return text.strip()

    def _markdown_to_pdf(self, markdown_text: str, title: str = "Document") -> bytes:
        """Render Markdown text as professionally styled PDF using m3llm brand colors.

        Uses a state machine parser that handles:
        - CV mode (# Name header, contact lines, section/subsection/bullet structure)
        - Cover letter mode (**Name** header, date, recipient, subject, body, signature)
        - Arabic text via DejaVu Sans Unicode support

        Returns PDF bytes.
        """
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()

        # Register all 4 DejaVu Sans variants (extracts embedded fonts on first call)
        _font_dir = _ensure_fonts()
        pdf.add_font("DejaVu", "", os.path.join(_font_dir, "DejaVuSans.ttf"))           # regular
        pdf.add_font("DejaVu", "B", os.path.join(_font_dir, "DejaVuSans-Bold.ttf"))     # bold
        pdf.add_font("DejaVu", "I", os.path.join(_font_dir, "DejaVuSans-Oblique.ttf"))  # oblique → I
        pdf.add_font("DejaVu", "BI", os.path.join(_font_dir, "DejaVuSans-BoldOblique.ttf"))  # bold+oblique → BI

        # m3llm brand palette
        DARK = (61, 43, 32)
        ACCENT = (114, 6, 3)
        MUTED = (138, 122, 106)
        BORDER = (212, 196, 180)

        margin = 15
        content_w = pdf.w - 2 * margin

        lines = markdown_text.split("\n")
        i = 0

        # Auto-detect document type from first content line
        first_line = ""
        for line in lines:
            s = line.strip()
            if s:
                first_line = s
                break
        is_cv = first_line.startswith("# ") and not first_line.startswith("## ")
        is_letter = first_line.startswith("**")

        # Helper: parse inline **bold** and *italic* segments from a string
        def _parse_inline(text):
            """Return list of (style, segment) tuples. Style is 'bold', 'italic', or 'plain'."""
            segments = []
            j = 0
            n = len(text)
            while j < n:
                # Bold: **...**
                if text[j:j+2] == "**":
                    end = text.find("**", j + 2)
                    if end == -1:
                        segments.append(("plain", text[j:]))
                        break
                    segments.append(("bold", text[j + 2:end]))
                    j = end + 2
                # Italic: *...* (single star, not **)
                elif text[j] == "*" and (j == 0 or text[j - 1] != "*") and j + 1 < n and text[j + 1] != "*":
                    end = text.find("*", j + 1)
                    if end == -1 or (end + 1 < n and text[end + 1] == "*"):
                        # orphan star or part of ** — treat as plain
                        segments.append(("plain", text[j]))
                        j += 1
                    else:
                        segments.append(("italic", text[j + 1:end]))
                        j = end + 1
                else:
                    # Plain text run up to next marker
                    start = j
                    while j < n:
                        if text[j:j+2] == "**":
                            break
                        if text[j] == "*" and (j == 0 or text[j - 1] != "*") and j + 1 < n and text[j + 1] != "*":
                            break
                        j += 1
                    segments.append(("plain", text[start:j]))
            return segments

        # Helper: render parsed segments on the current line
        def _render_segments(segs, base_size=10.0, base_color=DARK, italic_size=None, muted_color=None):
            """Render a list of (style, text) segments horizontally, wrapping if needed."""
            x0 = pdf.get_x()
            for stype, stext in segs:
                if not stext:
                    continue
                if stype == "bold":
                    pdf.set_font("DejaVu", "B", base_size)
                    pdf.set_text_color(*DARK)
                elif stype == "italic":
                    sz = italic_size or base_size
                    pdf.set_font("DejaVu", "I", sz)
                    pdf.set_text_color(*(muted_color or DARK))
                else:
                    pdf.set_font("DejaVu", "", base_size)
                    pdf.set_text_color(*(muted_color or base_color))
                seg_w = pdf.get_string_width(stext)
                avail = pdf.w - margin - pdf.get_x()
                if seg_w > avail and pdf.get_x() > x0:
                    pdf.ln()
                    pdf.set_x(margin)
                pdf.cell(seg_w, 6, stext)
            pdf.ln()

        while i < len(lines):
            line = lines[i].rstrip()
            stripped = line.strip()

            if not stripped:
                pdf.ln(4)
                i += 1
                continue

            # ---- CV HEADER: # Name ----
            if is_cv and stripped.startswith("# ") and not stripped.startswith("## "):
                name = stripped[2:].strip()
                pdf.set_font("DejaVu", "B", 22)
                pdf.set_text_color(*ACCENT)
                pdf.cell(content_w, 12, name, align="C")
                pdf.ln(12)

                # Collect contact lines until first empty line or ##
                i += 1
                contact_parts = []
                while i < len(lines):
                    cl = lines[i].rstrip()
                    cs = cl.strip()
                    if not cs or cs.startswith("## "):
                        break
                    clean = self._strip_emojis(cs)
                    if clean:
                        contact_parts.append(clean)
                    i += 1

                if contact_parts:
                    pdf.set_font("DejaVu", "", 10)
                    pdf.set_text_color(*MUTED)
                    pdf.cell(content_w, 8, " | ".join(contact_parts), align="C")
                    pdf.ln(10)

                # Accent bar
                pdf.set_draw_color(*ACCENT)
                pdf.set_line_width(2)
                y = pdf.get_y()
                if y < pdf.h - 15:
                    pdf.line(margin, y, pdf.w - margin, y)
                pdf.ln(8)
                continue

            # ---- COVER LETTER HEADER: **Name** ----
            if is_letter and stripped.startswith("**") and stripped.endswith("**") and i < 3:
                name_text = stripped.strip("*").strip()
                pdf.set_font("DejaVu", "B", 16)
                pdf.set_text_color(*DARK)
                pdf.cell(content_w, 10, name_text)
                pdf.ln(10)

                # Collect contact lines (non-empty until blank line)
                i += 1
                while i < len(lines):
                    cl = lines[i].rstrip()
                    cs = cl.strip()
                    if not cs:
                        i += 1
                        break
                    clean = self._strip_emojis(cs)
                    if clean:
                        pdf.set_font("DejaVu", "", 9.5)
                        pdf.set_text_color(*MUTED)
                        pdf.cell(content_w, 6, clean)
                        pdf.ln(6)
                    i += 1

                # Accent bar
                pdf.set_draw_color(*ACCENT)
                pdf.set_line_width(2)
                y = pdf.get_y()
                if y < pdf.h - 15:
                    pdf.line(margin, y, pdf.w - margin, y)
                pdf.ln(8)
                continue

            # ---- SECTIONS: ## Title ----
            if stripped.startswith("## ") and not stripped.startswith("### "):
                # Page break check
                if pdf.get_y() > pdf.h - 50:
                    pdf.add_page()

                text = stripped[3:].strip()
                pdf.set_font("DejaVu", "B", 11)
                pdf.set_text_color(*ACCENT)
                pdf.cell(content_w, 7, text.upper())
                pdf.ln(7)

                # Section border line
                pdf.set_draw_color(*BORDER)
                pdf.set_line_width(1.5)
                y = pdf.get_y()
                if y < pdf.h - 15:
                    pdf.line(margin, y, pdf.w - margin, y)
                pdf.ln(6)
                i += 1
                continue

            # ---- SUBSECTIONS: ### **Title** — *Company* (Period) ----
            if stripped.startswith("### "):
                text = stripped[4:].strip()
                pdf.set_x(margin)
                _render_segments(_parse_inline(text), base_size=10.5, italic_size=10)
                pdf.ln(4)
                i += 1

                # Read description lines that follow (until next marker or blank)
                while i < len(lines):
                    nl = lines[i].rstrip()
                    ns = nl.strip()
                    if not ns:
                        i += 1
                        break
                    if ns.startswith("- ") or ns.startswith("- "):
                        break
                    if ns.startswith("##") or ns.startswith("###"):
                        break
                    pdf.set_x(margin + 8)
                    pdf.set_font("DejaVu", "", 9.5)
                    pdf.set_text_color(*MUTED)
                    clean_ns = ns.replace("**", "")
                    pdf.multi_cell(content_w - 8, 5, clean_ns)
                    pdf.ln(4)
                    i += 1
                continue

            # ---- LANGUAGE COLUMNS: "Arabe | Français | Anglais" ----
            if " | " in stripped and not stripped.startswith("-") and not stripped.startswith("##"):
                cols = [c.strip() for c in stripped.split(" | ") if c.strip()]
                if cols:
                    col_w = content_w / min(len(cols), 3)
                    pdf.set_font("DejaVu", "", 10)
                    pdf.set_text_color(*DARK)
                    for col_text in cols:
                        pdf.cell(col_w, 6, col_text)
                    pdf.ln(7)
                i += 1
                continue

            # ---- HOBBY / MEMBERSHIP LINE: **Label** : value1, value2 ----
            if stripped.startswith("**") and " : " in stripped:
                label_end = stripped.index("**", 2)
                if label_end != -1:
                    label = stripped[2:label_end]
                    rest = stripped[label_end + 2:].strip()
                    if rest.startswith(":"):
                        rest = rest[1:].strip()
                    pdf.set_x(margin)
                    pdf.set_font("DejaVu", "B", 10)
                    pdf.set_text_color(*DARK)
                    pdf.cell(pdf.get_string_width(label) + 2, 6, label)
                    pdf.set_font("DejaVu", "", 10)
                    pdf.cell(pdf.get_string_width(f" : {rest}") + 2, 6, f" : {rest}")
                    pdf.ln(7)
                    i += 1
                    continue

            # ---- BULLET LIST: - text ----
            if stripped.startswith("- ") or stripped.startswith("- "):
                bullet_text = stripped[2:].strip()

                # ✅ **skill** → bold skill in accent color
                if bullet_text.startswith("✅ ") or bullet_text.startswith("✅"):
                    skill_text = bullet_text.replace("✅", "").strip()
                    if skill_text.startswith("**") and skill_text.endswith("**"):
                        skill_text = skill_text[2:-2].strip()
                    pdf.set_x(margin + 8)
                    pdf.set_font("DejaVu", "B", 10)
                    pdf.set_text_color(*ACCENT)
                    pdf.cell(pdf.get_string_width(f"• {skill_text}") + 4, 6, f"• {skill_text}")
                    pdf.ln(8)
                    i += 1
                    continue

                # **degree** — *school* (period): inline formatted
                if "**" in bullet_text:
                    # Check if there's a * outside ** (italic marker, not bold)
                    no_bb = bullet_text.replace("**", "")
                    has_italic = "*" in no_bb
                    if has_italic:
                        pdf.set_x(margin + 8)
                        pdf.set_font("DejaVu", "", 10)
                        pdf.set_text_color(*DARK)
                        # Bullet character
                        pdf.cell(5, 6, "• ")
                        _render_segments(_parse_inline(bullet_text), base_size=10, italic_size=9.5)
                        pdf.ln(4)
                        i += 1
                        continue

                # Regular bullet
                pdf.set_x(margin + 8)
                pdf.set_font("DejaVu", "", 10)
                pdf.set_text_color(*DARK)
                clean_bullet = bullet_text.replace("**", "")
                pdf.multi_cell(content_w - 8, 6, f"• {clean_bullet}")
                pdf.ln(2)
                i += 1
                continue

            # ---- COVER LETTER SPECIFIC HANDLING ----
            if is_letter:
                # **Objet : ...** → subject line
                if stripped.startswith("**") and stripped.endswith("**"):
                    obj_text = stripped[2:-2].strip()
                    pdf.set_font("DejaVu", "B", 11)
                    pdf.set_text_color(*ACCENT)
                    pdf.multi_cell(content_w, 7, obj_text)
                    pdf.ln(6)
                    i += 1
                    continue

                # Madame, Monsieur → bold salutation
                lower = stripped.strip(",").lower()
                if lower in ("madame, monsieur", "madame, monsieur", "madame, monsieur,"):
                    pdf.set_font("DejaVu", "B", 11)
                    pdf.set_text_color(*DARK)
                    pdf.cell(content_w, 7, stripped)
                    pdf.ln(8)
                    i += 1
                    continue

                # Date line: "Le XX/XX/XXXX" → right aligned
                if stripped.startswith("Le ") and "/" in stripped:
                    pdf.set_font("DejaVu", "", 10)
                    pdf.set_text_color(*MUTED)
                    pdf.cell(content_w, 7, stripped, align="R")
                    pdf.ln(8)
                    i += 1
                    continue

                # Recipient block
                if stripped.startswith("À l'attention") or "à l'attention" in stripped.lower():
                    pdf.set_font("DejaVu", "", 10)
                    pdf.set_text_color(*DARK)
                    # Handle bold inline in recipient line
                    segs = _parse_inline(stripped)
                    if any(s[0] != "plain" for s in segs):
                        _render_segments(segs, base_size=10)
                    else:
                        pdf.cell(content_w, 6, stripped)
                    pdf.ln(6)
                    i += 1
                    continue

                # Closing: "Je vous prie..."
                je_vous_prie = stripped.lower().startswith("je vous prie")
                if je_vous_prie:
                    pdf.set_font("DejaVu", "I", 10.5)
                    pdf.set_text_color(*DARK)
                    pdf.multi_cell(content_w, 6, stripped)
                    pdf.ln(6)
                    i += 1
                    continue

            # ---- SKILL FAMILY LINE: **Family** : skill1, skill2 ----
            if is_cv and stripped.startswith("**") and " : " in stripped:
                sep_idx = stripped.find(" : ")
                label_part = stripped[:sep_idx]
                value_part = stripped[sep_idx + 3:]
                pdf.set_x(margin)
                # Bold family label
                label_segs = _parse_inline(label_part)
                for stype, stext in label_segs:
                    if not stext:
                        continue
                    if stype == "bold":
                        pdf.set_font("DejaVu", "B", 9.5)
                    else:
                        pdf.set_font("DejaVu", "", 9.5)
                    pdf.set_text_color(*DARK)
                    pdf.cell(pdf.get_string_width(stext), 5.5, stext)
                # Separator
                pdf.set_font("DejaVu", "", 9.5)
                sep_w = pdf.get_string_width(" : ")
                pdf.cell(sep_w, 5.5, " : ")
                # Wrapped value list
                value_x = pdf.get_x()
                value_w = pdf.w - margin - value_x
                pdf.set_xy(value_x, pdf.get_y())
                pdf.set_font("DejaVu", "", 9.5)
                pdf.set_text_color(*DARK)
                pdf.multi_cell(value_w, 5.5, value_part)
                pdf.ln(2)
                i += 1
                continue

            # ---- PARAGRAPH / BODY TEXT ----
            pdf.set_font("DejaVu", "", 10.5)
            pdf.set_text_color(*DARK)
            clean_text = stripped.replace("**", "")
            pdf.multi_cell(content_w, 6, clean_text)
            pdf.ln(4)
            i += 1

        # Footer
        footer_h = 10
        if pdf.get_y() > pdf.h - pdf.b_margin - footer_h:
            pdf.add_page()
        pdf.set_y(-15)
        pdf.set_font("DejaVu", "I", 7)
        pdf.set_text_color(170, 170, 170)
        date_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")
        pdf.cell(content_w, 5, f"Généré par m3llm.cafe — {date_str}", align="C")

        result = pdf.output()
        return bytes(result) if isinstance(result, bytearray) else result

    def _markdown_cover_letter_to_json(
                self,
                markdown_text,
                profile,
                offer,
        ):
            """Convert cover-letter Markdown (output of ``generate_cover_letter``)
            into the JSON content shape expected by ``json2docx.generate_docx``
            with ``template_name="cover_letter"``.
    
            Splits the markdown into blank-line-separated blocks, then maps them
            to the cover-letter sections (header, date, recipient, subject, body,
            signature). This avoids the off-by-one bugs of the original state
            machine, which over-advanced on blank lines and silently dropped the
            recipient block.
            """
            text = self._strip_emojis(markdown_text)
            raw_lines = text.split("\n")
    
            # Detect language from the first non-blank, non-code-fence line.
            is_arabic = False
            for line in raw_lines:
                stripped = line.strip()
                if stripped and not stripped.startswith("```"):
                    is_arabic = stripped.startswith("## ")
                    break
            if not is_arabic and (offer.get("language") or "").lower() in (
                "ar",
                "arabic",
                "arabe",
            ):
                is_arabic = True
    
            # Group non-blank lines into blocks separated by blank lines.
            blocks = []
            current = []
            for line in raw_lines:
                stripped = line.strip()
                if stripped:
                    current.append(stripped)
                elif current:
                    blocks.append(current)
                    current = []
            if current:
                blocks.append(current)
    
            # Need at least: header, date, recipient, subject, body, signature.
            if not blocks:
                return {
                    "language": "ar" if is_arabic else "fr",
                    "name": profile.get("name", ""),
                    "contact_lines": [],
                    "date": "",
                    "recipient": [],
                    "subject": "",
                    "body_paragraphs": [],
                    "closing": "",
                    "signature": "",
                }
    
            # --- Block 0: header (name + contact lines) ---
            header_block = blocks[0]
            name = ""
            contact_lines = []
            if is_arabic:
                if header_block and header_block[0].startswith("## "):
                    name = header_block[0][3:].strip()
                    contact_lines = header_block[1:]
                else:
                    contact_lines = list(header_block)
            else:
                if header_block and header_block[0].startswith("**"):
                    name = header_block[0].strip("*").strip()
                    contact_lines = header_block[1:]
                else:
                    contact_lines = list(header_block)
            if not name:
                name = (
                    profile.get("name")
                    or profile.get("nom")
                    or profile.get("full_name")
                    or ""
                )
    
            # --- Subsequent blocks: date, recipient, subject, body..., signature ---
            remaining = blocks[1:]
    
            date_text = remaining[0][0] if len(remaining) > 0 else ""
            recipient_lines = remaining[1] if len(remaining) > 1 else []
            subject = remaining[2][0] if len(remaining) > 2 else ""
            body_blocks = remaining[3:-1] if len(remaining) > 4 else []
            signature = remaining[-1][0] if len(remaining) > 3 else ""
    
            # If there are very few blocks after the subject, the "body" is just
            # whatever sits between subject and signature. Flatten body_blocks
            # (one paragraph per block) into a list of strings.
            body_paragraphs = [b[0] for b in body_blocks]
    
            # The closing, in the original convention, is the last body paragraph
            # (typically a polite formula like "Je vous prie d'agréer..."). We
            # leave it inside ``body_paragraphs`` rather than carving it out,
            # because there's no reliable signal to detect it.
            closing = ""
    
            return {
                "language": "ar" if is_arabic else "fr",
                "name": name,
                "contact_lines": contact_lines,
                "date": date_text,
                "recipient": recipient_lines,
                "subject": subject,
                "body_paragraphs": body_paragraphs,
                "closing": closing,
                "signature": signature,
            }