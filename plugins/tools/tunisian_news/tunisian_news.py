"""
title: News
author: Badreddine
description: Aggregates news from Tunisian and international sources via RSS and scraping with multi-language categorization and date filtering. Each article returned includes a "url" field — ALWAYS include the source URL when presenting articles to the user (format: [Source](url) or Source — url). Never cite a source name without its link.
requirements: curl-cffi, feedparser, beautifulsoup4, python-dateutil
version: 1.3.1
"""

import json
import logging
import re
import unicodedata
import asyncio
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Optional, List, Dict, Tuple
from collections import defaultdict
from pydantic import BaseModel, Field
from curl_cffi.requests import AsyncSession
from bs4 import BeautifulSoup
from dateutil import parser as date_parser
from dateutil.relativedelta import relativedelta
from urllib.parse import urljoin, urlparse

logger = logging.getLogger(__name__)


# Per-source in-memory cache: cache_key -> list[dict]
# Keyed by (method, url, source_name, scope, max_articles).
# `lru_cache` doesn't work on async callables, so we use a module-level dict
# with a sync lookup helper exposed to the async fetchers.
_news_cache: dict = {}


# Instruction returned alongside the article JSON so the link-formatting rule
# travels with the data (the model often paraphrases and drops links otherwise).
PRESENTATION_INSTRUCTION = (
    "Chaque article contient un champ 'url' (lien vers l'article) et 'source' (nom du média). "
    "Présente TOUJOURS chaque article avec son lien source cliquable au format Markdown : "
    "`[Titre — Source](url)`. JAMAIS de nom de source sans lien, JAMAIS de titre sans URL. "
    "Regroupe par catégorie ou source si pertinent, mais chaque entrée doit rester cliquable."
)


def _news_cache_get(key):
    """Sync cache lookup — safe to call from async code."""
    return _news_cache.get(key)


def _news_cache_set(key, value):
    """Sync cache insert — safe to call from async code."""
    _news_cache[key] = value


@lru_cache(maxsize=256)
def _news_cache_key(method: str, url: str, source_name: str, scope: str, max_articles: int):
    """Build a hashable cache key. The lru_cache here is for the key
    builder itself, not the result. Returns a tuple suitable for the
    `_news_cache` dict lookup."""
    return (method, url, source_name, scope, max_articles)


def normalize_text(text: str) -> str:
    if not text:
        return ""
    text = text.lower()
    text = unicodedata.normalize('NFD', text)
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
    text = re.sub(r'[^\w\s]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def clean_html_entities(text: str) -> str:
    if not text:
        return ""
    import html
    text = html.unescape(text)
    text = re.sub(r'&#\d+;', '', text)
    text = re.sub(r'&[a-z]+;', '', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:300]

def get_ngrams(text: str, n: int = 3) -> set:
    text = text.replace(' ', '_')
    return set(text[i:i+n] for i in range(len(text) - n + 1))

def jaro_winkler(s1: str, s2: str, prefix_weight: float = 0.1) -> float:
    if not s1 or not s2:
        return 0.0
    if s1 == s2:
        return 1.0
    
    len1, len2 = len(s1), len(s2)
    match_distance = max(len1, len2) // 2 - 1
    
    s1_matches = [False] * len1
    s2_matches = [False] * len2
    
    matches = 0
    transpositions = 0
    
    for i in range(len1):
        start = max(0, i - match_distance)
        end = min(i + match_distance + 1, len2)
        
        for j in range(start, end):
            if s2_matches[j] or s1[i] != s2[j]:
                continue
            s1_matches[i] = True
            s2_matches[j] = True
            matches += 1
            break
    
    if matches == 0:
        return 0.0
    
    k = 0
    for i in range(len1):
        if not s1_matches[i]:
            continue
        while not s2_matches[k]:
            k += 1
        if s1[i] != s2[k]:
            transpositions += 1
        k += 1
    
    jaro = (matches / len1 + matches / len2 + (matches - transpositions / 2) / matches) / 3
    
    prefix_len = 0
    for i in range(min(4, len1, len2)):
        if s1[i] == s2[i]:
            prefix_len += 1
        else:
            break
    
    return jaro + prefix_len * prefix_weight * (1 - jaro)

def ngram_similarity(s1: str, s2: str, n: int = 3) -> float:
    if not s1 or not s2:
        return 0.0
    
    ng1 = get_ngrams(s1, n)
    ng2 = get_ngrams(s2, n)
    
    if not ng1 or not ng2:
        return 0.0
    
    intersection = len(ng1 & ng2)
    union = len(ng1 | ng2)
    
    return intersection / union if union > 0 else 0.0

def combined_similarity(s1: str, s2: str, weights: Tuple[float, float] = (0.5, 0.5)) -> float:
    s1_norm = normalize_text(s1)
    s2_norm = normalize_text(s2)
    
    jw = jaro_winkler(s1_norm, s2_norm)
    ngram = ngram_similarity(s1_norm, s2_norm)
    
    return weights[0] * jw + weights[1] * ngram

def cluster_articles(articles: List[Dict], threshold: float = 0.65) -> List[List[Dict]]:
    if not articles:
        return []
    
    clusters = []
    used = set()
    
    for i, article in enumerate(articles):
        if i in used:
            continue
        
        cluster = [article]
        used.add(i)
        
        title_i = article.get('title', '')
        
        for j in range(i + 1, len(articles)):
            if j in used:
                continue
            
            title_j = articles[j].get('title', '')
            similarity = combined_similarity(title_i, title_j)
            
            if similarity >= threshold:
                cluster.append(articles[j])
                used.add(j)
        
        clusters.append(cluster)
    
    return clusters

try:
    import feedparser
    FEEDPARSER_AVAILABLE = True
except ImportError:
    FEEDPARSER_AVAILABLE = False


CATEGORIES = {
    # Remove technologie - replaced by societe
    "politique": {
        "fr": ["politique", "gouvernement", "président", "parlement", "élection", "parti politique", "ministre", "loi", "décret", "assembly", "zh", "zied", "heni", "kaouane", "saied", "bouden", "parlementaire", "députée", "sénateur", "gouverneur", "walis", "commission", "projet de loi", "initiative législative", "arp", "députés", "gouvernement", "cabinet", "séANCE", "session", "matin", "polémique", "controversé", "affaire", "enquête", "instruction", "justice", "tn", "cnss", "cnam", "cnrps", "commission", "directeur général", "pdg", "patronat", "patron", " dg ", "wali", "gouvernorat", "municipalité", " commune ", "arrondissement", "chef de state", "chef du gouvernement", "première ministre", "secrétaire d'état", "vice président"],
        "ar": ["سياسة", "حكومة", "رئيس", "برلمان", "انتخاب", "Minister", "قانون", "نظام", "حزب", "نائب", "برلماني", "وزیر", "حکومه"],
        "en": ["politics", "government", "president", "parliament", "election", "minister", "law", "political", "governance", "mp", "senator", "legislation", "governor", "cabinet", "chairman", "ceo", "director"]
    },
    "economie": {
        "fr": ["économie", "économic", "business", "entreprise", "finance", "banque", "investissement", "export", "import", "marché", "bourse", "taux", "inflation", "dj", "commerce", "entreprises", "marchés", "bénéfice", "chiffre d'affaires", "inflation", "désinflation", "tnd", "dt", "dinar", "agriculture", "pêche", "industrie", "tourisme", "btp", "construction", "immobilier", "action", "boursier", "devises", "dollar", "euro", "bourse de Tunis", "bftr", "ugtt", "syndicat", "grève", "salaire", "traitement", "emploi", "chomage", "population active", "recette", "fiscalité", "impôt", "taxe", "douane", "balance commerciale", "déficit", "excédent", "dette", "crédit", "prêt", "financement", " méga raffinerie", "dangote"],
        "ar": ["اقتصاد", "أعمال", "مالية", "بنك", "استثمار", "تجارة", "سوق", "بورصة", "صادرات", "واردات", "زراعة", "صناعة", "سياحة"],
        "en": ["economy", "economic", "business", "finance", "bank", "investment", "trade", "market", "stock", "export", "import", "commerce", "gdp", "revenue", "agriculture", "industry", "tourism", "refinery"]
    },
    "sport": {
        "fr": ["football", "match de football", "joueur de football", "équipe de football", "stade de foot", "championnat de football", "liga", "tennis", "basketball", "volleyball", "afcon", "can", "cup", "champion de foot", "winner", "compétition sportive", "trophée", "club de foot", "css", "est", "ess", "club africain", "espérance", "étoile", "stade", "stade tunisien", "but", "score", "match nul", "victoire", "défaite", "entraineur", "Sélection nationale", "les aigles", "les lions", "transfert", "mercato", "ballon", "penalty", "carton", "fc", "liga 1", "ligue 1", "championnat national", "super league", "playoffs", "crisis", "afc", "championnat", "compétition", "rencontre", "phase", "demi finale", "finale", "vainqueur", "classement", "journal", "journalier", "para athlete", "para athletics", "handisport", "marathon", "athlétisme", "course", "record", "olympique", "jeux", "médailles", "or", "argent", "bronze"],
        "ar": ["رياضة", "football", "كرة قدم", "لاعب", "فريق", "ملعب", "بطولة", " Championship", "tennis", "basket", "volley", "كرة", "هدف", "مباراة", "فوز", "هزيمة", "بطل"],
        "en": ["football", "soccer", "player", "team", "stadium", "championship", "league", "tennis", "basketball", "volleyball", "tournament", "goal", "score", "match", "win", "lose", "champion", "transfer", "penalty", "marathon", "athletics", "para athlete", "olympic", "medals"]
    },
    "culture": {
        "fr": ["culture", "art", "musique", "cinéma", "théâtre", "exposition", "festival", "filt", "livre", "museum", "musée", "concert", "spectacle", "patrimoine", "artiste", "chanteur", "chanteuse", "album", "tournée", "événement culturel", "dîner", "gala", "célébrité", "calligraphie", "manuscrit", "patrimoine", "architecture", "monument", "historique", "événement", "commémoration", "anniversaire", " centenaire", "driss chraibi", "écrivain", "auteur", "publication", "edition", "bibliothèque", "bibliotheque", "roman", "poésie", "poeme", "théâtre", "opéra", "danse", "peinture", "sculpture"],
        "ar": ["ثقافة", "فن", "موسيقى", "سينما", "مسرح", "معرض", "مهرجانات", "كتاب", "متحف", "تراث", "أدب", "شعر", "رواية"],
        "en": ["culture", "art", "music", "cinema", "theater", "exhibition", "festival", "book", "museum", "heritage", "concert", "artist", "album", "calligraphy", "manuscript", "literature", "book fair"]
    },
    "societe": {
        "fr": ["société", "social", "grève", "grève générale", "manifestation", "éducation", "santé", "environnement", "justice", "police", "criminalité", "accident", "école", "université", "hôpital", "transport", "travail", "ouvrier", "employé", "syndicat", "droit du travail", "conditions de travail", "salaire", "chomage", "chômeurs", "précarité", "pauvreté", "handicap", "immigration", "migration", "réfugié", "demandeur d'asile", "famille", "enfant", "femmes", "violences", "municipalité", "commune", "urbanisation", "logement", "immobilier", "flick", "ul", "ul", "jihadiste", "attentat", "terrorisme", "menace", "sécurité", "défense", "militaire", "armées", "arme", "soldat", "réserve", "recrutement", "civil", "engagé", "garde à vue", "arrestation", "détention", "prison", "condamné", "verdict", "procès", "jugement", "enfant", "ados", "jeune", "tribunal", "avocat", "droit", "législation", " CNSS", " CNAM", " CNRPS", "BTS", "bureau de la sureté", "stade", "fosse", "pollution", "climat", "meteo", "météo", "orage", "pluie", "inondation", "sécheresse", "dj", "dinar", "journalier", "quotidien", "quotidienne", "handisport", "para athlete", "para athletes", "diaspora", "expatrié", "émigration", "migration", "réfugié", "sexual", "harcèlement", "avortement", "IVG", "femme", "viol", "agression"],
        "ar": ["مجتمع", "اجتماعي", "تعليم", "صحة", "بيئة", "عدالة", "شرطة", "جريمة", "حادث", "مدرسة", "جامعة", "مستشفى", "إضراب", "تظاهرة", "أمن", "terrorisme"],
        "en": ["society", "social", "strike", "protest", "education", "health", "environment", "justice", "police", "crime", "accident", "school", "university", "hospital", "labor", "workers", "unemployment", "housing", "terrorism", "attack", "arrest", "detention", "diaspora", "expatriate", "harassment", "abortion"]
    },
    "technologie": {
        "fr": ["technologie", "tech", "digital", "internet", "ia", "intelligence artificielle", "startup", "innovation", "smartphone", "ordinateur", "téléphone", "application", "mobile", "cybersécurité", "data", "données", "algorithme", "robot", "automatique", "numérique", "spatial", "fusée", "satellite", "nasa", "space", "énergies renouvelables", "solaire", "éolien", "photovoltaïque", "transition énergétique", "verte", "écologie", "energie"],
        "ar": ["تكنولوجيا", "تقنية", "رقمية", "إنترنت", "ذكاء اصطناعي", "ابتكار", "smartphone", "كمبيوتر", "طاقة", "شمسية"],
        "en": ["technology", "tech", "digital", "internet", "ai", "artificial intelligence", "startup", "innovation", "smartphone", "computer", "app", "mobile", "space", "rocket", "satellite", "renewable", "solar", "energy"]
    },
    "international": {
        "fr": ["monde", "international", "étranger", "diplomatie", "guerre", "conflit", "onu", "union européenne", "france", "algérie", "maroc", "libye", "egypte", "usa", "états-unis", "russie", "chine", "ukraine", "gaza", "palestin", "israel", "otan", "otan", "OTAN", "moyen orient", "moyen-orient", "iran", "tahran", "amérique", "afrique", "asie", "europe", "amérique latine", "colombie", "kenya", "kenyan", "south africa", "afrique du sud", "burkina faso", "mali", "nigeria", "dangote", "arabie saoudite", "égé", "égypt", "jär"],
        "ar": ["عالمي", "دولي", "خارج", "دبلوماسية", "حرب", "صراع", "الأمم المتحدة"],
        "en": ["world", "international", "foreign", "diplomacy", "war", "conflict", "un", "european union", "usa", "russia", "china", "ukraine", "gaza", "palestine", "iran", "middle east"]
    }
}

CATEGORY_ALIASES = {
    "سياسة": "politique",
    "رياضة": "sport",
    "ثقافة": "culture",
    "اقتصاد": "economie",
    "مجتمع": "societe",
    "technology": "technologie",
    "tech": "technologie",
    "world": "international",
    "monde": "international",
    "news": "autres",
    "actualités": "autres"
}


TUNISIA_SOURCES = {
    "tekiano": {
        "name": "Tekiano",
        "name_ar": "تيكيانو",
        "url": "https://www.tekiano.com/",
        "rss": "https://www.tekiano.com/feed/",
        "method": "rss"
    },
    "lapresse": {
        "name": "La Presse",
        "name_ar": "لابراس",
        "url": "https://www.lapresse.tn/",
        "rss": "https://www.lapresse.tn/feed",
        "method": "rss"
    },
    "letemps": {
        "name": "Le Temps",
        "name_ar": "الوقت",
        "url": "https://letemps.news/",
        "rss": "https://letemps.news/feed",
        "method": "rss"
    },
    "gnet": {
        "name": "Gnet",
        "name_ar": "جيس نت",
        "url": "https://news.gnet.tn/",
        "rss": "https://news.gnet.tn/feed",
        "method": "rss"
    },
    "radioexpress": {
        "name": "Radio Express",
        "name_ar": "راديو إكسبراس",
        "url": "https://radioexpressfm.com/fr/",
        "method": "scraper",
        "selectors": {
            "articles": "div.news-item, article.post",
            "title": "h3 a, h2 a",
            "link": "h3 a, h2 a"
        }
    },
    "mosaiquefm": {
        "name": "Mosaique FM",
        "name_ar": "موزاييك أف أم",
        "url": "https://www.mosaiquefm.net/",
        "rss": "https://www.mosaiquefm.net/fr/rss",
        "method": "rss"
    },
    "kapitalis": {
        "name": "Kapitalis",
        "name_ar": "كابيتاليس",
        "url": "https://kapitalis.com/",
        "rss": "https://kapitalis.com/tunisie/feed/",
        "method": "rss"
    },
    "businessnews": {
        "name": "Business News",
        "name_ar": "بيزنيس نيوز",
        "url": "https://businessnews.com.tn/",
        "rss": "https://businessnews.com.tn/feed/",
        "method": "rss"
    },
    "webdo": {
        "name": "Webdo",
        "name_ar": "ويبدو",
        "url": "https://www.webdo.tn/fr/",
        "method": "scraper",
        "selectors": {
            "articles": "div.post-item, article",
            "title": "h2 a, h3 a",
            "link": "h2 a, h3 a"
        }
    },
    "tunisienumerique": {
        "name": "Tunisie Numerique",
        "name_ar": "تونس الرقمية",
        "url": "https://www.tunisienumerique.com/",
        "rss": "https://www.tunisienumerique.com/feed/",
        "method": "rss"
    },
    "rachma": {
        "name": "Rachma",
        "name_ar": "راشمة",
        "url": "https://rachma.tn/",
        "rss": "https://rachma.tn/feed/",
        "method": "rss"
    },
    "kawarji": {
        "name": "Kawarji",
        "name_ar": "كوارجي",
        "url": "https://www.kawarji.com/",
        "rss": "https://www.kawarji.com/rss",
        "method": "rss"
    }
}

INTERNATIONAL_SOURCES = {
    "middleeasteye": {
        "name": "Middle East Eye",
        "name_ar": "عين الشرق الأوسط",
        "url": "https://www.middleeasteye.net/",
        "rss": "https://www.middleeasteye.net/rss.xml",
        "method": "rss"
    },
    "bbcworld": {
        "name": "BBC World",
        "name_ar": "بي بي سي العالمية",
        "url": "https://www.bbc.com/news/world",
        "rss": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "method": "rss"
    },
    "jeuneafrique": {
        "name": "Jeune Afrique",
        "name_ar": "أفريقا jeunes",
        "url": "https://www.jeuneafrique.com/",
        "rss": "https://www.jeuneafrique.com/feed/",
        "method": "rss"
    },
    "france24": {
        "name": "France 24",
        "name_ar": "فرانس 24",
        "url": "https://www.france24.com/fr/",
        "rss": "https://www.france24.com/fr/rss",
        "method": "rss"
    },
    "mondoweiss": {
        "name": "Mondoweiss",
        "name_ar": "موندو يس",
        "url": "https://mondoweiss.net/",
        "rss": "https://mondoweiss.net/feed/",
        "method": "rss"
    },
    "lemonde": {
        "name": "Le Monde",
        "name_ar": "لوموند",
        "url": "https://www.lemonde.fr/",
        "rss": "https://www.lemonde.fr/rss/une.xml",
        "method": "rss"
    },
    "lorientlejour": {
        "name": "L'Orient-Le Jour",
        "name_ar": "لوريان لي جور",
        "url": "https://www.lorientlejour.com/",
        "method": "scraper",
        "selectors": {
            "articles": "div.main-item",
            "title": "a",
            "link": "a",
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"
            }
        }
    },
    "almasryalyoum": {
        "name": "Al Masry Al Youm",
        "name_ar": "المصري اليوم",
        "url": "https://www.almasryalyoum.com/",
        "rss": "https://www.almasryalyoum.com/rss/rss",
        "method": "rss"
    },
    "bbcafrica": {
        "name": "BBC Africa",
        "name_ar": "بي بي سي أفريقيا",
        "url": "https://www.bbc.com/news/world/africa",
        "rss": "https://feeds.bbci.co.uk/news/world/africa/rss.xml",
        "method": "rss"
    }
}


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        # Shared async session for all RSS/scraper fetches. Created lazily
        # on first async call because the event loop may not be ready at
        # `__init__` time in some embedding contexts.
        self.async_session: Optional[AsyncSession] = None
        # `self.session` is kept as a backward-compatible alias — a
        # `requests.Session`-shaped stub pointing at the async session once
        # initialised. Tests that probe for the attribute (e.g.
        # `hasattr(self.tools, 'session')`) will still pass.
        self.session: Optional[AsyncSession] = None

    def _get_async_session(self) -> AsyncSession:
        """Return a shared AsyncSession, creating it on first use."""
        if self.async_session is None:
            self.async_session = AsyncSession(impersonate="chrome120")
            self.async_session.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            })
            # Mirror the new session on the legacy `self.session` alias.
            self.session = self.async_session
        return self.async_session

    class Valves(BaseModel):
        max_articles_per_source: int = Field(default=10, description="Max articles per source")
        timeout_seconds: int = Field(default=8, description="Request timeout")
        prefer_rss: bool = Field(default=True, description="Prefer RSS when available")
        default_categories: List[str] = Field(
            default=["politique", "economie", "sport", "culture", "societe"],
            description="Default content categories to include"
        )



    def _resolve_url(self, link: str, base_url: str) -> str:
        if not link:
            return ""
        link = link.strip()
        if urlparse(link).scheme not in ("", "http", "https"):
            return ""
        absolute = urljoin(base_url, link)
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https"):
            return ""
        return absolute

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        if not date_str:
            return None
        try:
            return date_parser.parse(date_str)
        except (ValueError, OverflowError):
            logger.debug("Failed to parse date: %s", date_str)
            return None

    def _is_recent(self, date_str: str, max_days: Optional[int] = None) -> bool:
        if not date_str:
            return True
        parsed = self._parse_date(date_str)
        if not parsed:
            return True
        if max_days:
            cutoff = datetime.now() - timedelta(days=max_days)
            return parsed >= cutoff
        return True

    def _normalize_category(self, cat: str) -> str:
        cat_lower = cat.lower().strip()
        if cat_lower in CATEGORY_ALIASES:
            return CATEGORY_ALIASES[cat_lower]
        for cat_name, langs in CATEGORIES.items():
            for keywords in langs.values():
                if cat_lower in keywords:
                    return cat_name
        return "autres"

    def _categorize(self, title: str, summary: str, source_category: Optional[str] = None) -> str:
        if source_category:
            normalized = self._normalize_category(source_category)
            if normalized != "autres":
                return normalized
        
        text = f"{title} {summary}".lower()
        scores = {}
        
        for cat_name, langs in CATEGORIES.items():
            score = 0
            for keywords in langs.values():
                score += sum(1 for kw in keywords if kw in text)
            scores[cat_name] = score
        
        max_score = max(scores.values()) if scores else 0
        final_cat = "autres"
        if max_score > 0:
            for cat, score in scores.items():
                if score == max_score:
                    final_cat = cat
        
        # Replace technologie with societe
        if final_cat == "technologie":
            final_cat = "societe"
        
        return final_cat

    def _filter_by_categories(self, articles: List[Dict], include: List[str], exclude: List[str]) -> List[Dict]:
        filtered = []
        for article in articles:
            cat = article.get("category", "autres")
            cat_part = cat.split(",")[-1].strip() if "," in cat else cat

            if exclude:
                skip = False
                for ex in exclude:
                    ex_part = ex.split(",")[-1].strip() if "," in ex else ex
                    if ex_part in cat_part:
                        skip = True
                        break
                if skip:
                    continue

            if include:
                match = False
                for inc in include:
                    inc_part = inc.split(",")[-1].strip() if "," in inc else inc
                    if inc_part in cat_part:
                        match = True
                        break
                if not match:
                    continue

            filtered.append(article)
        return filtered

    def _filter_by_age(self, articles: List[Dict], older_than: Optional[str]) -> List[Dict]:
        if not older_than:
            return articles
        
        now = datetime.now()
        
        if older_than == "today":
            today = now.strftime("%Y-%m-%d")
            return [a for a in articles if a.get("published", "").startswith(today)]
        
        if older_than == "yesterday":
            yesterday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
            return [a for a in articles if a.get("published", "").startswith(yesterday)]
        
        if older_than == "week":
            return [a for a in articles if self._is_recent(a.get("published"), 7)]
        
        if older_than == "month":
            return [a for a in articles if self._is_recent(a.get("published"), 30)]
        
        match = re.match(r"last(\d+)days?", older_than.lower())
        if match:
            days = int(match.group(1))
            return [a for a in articles if self._is_recent(a.get("published"), days)]
        
        return articles

    def _get_age_context(self, older_than: Optional[str]) -> str:
        if not older_than:
            return "all dates"
        if older_than == "today":
            return "today"
        if older_than == "yesterday":
            return "yesterday"
        if older_than == "week":
            return "last 7 days"
        if older_than == "month":
            return "last 30 days"
        match = re.match(r"last(\d+)days?", older_than.lower())
        if match:
            days = int(match.group(1))
            return f"last {days} days"
        return "all dates"

    async def _parse_rss(self, url: str, source_name: str, scope: str = "tunisie") -> List[Dict]:
        """Parse an RSS feed.

        The `feedparser` library fetches the URL synchronously internally.
        We wrap that in `asyncio.to_thread` so the event loop isn't blocked
        while it does the blocking HTTP fetch + XML parse. RSS feeds don't
        change every minute, so we cache the parsed result keyed by URL.
        """
        cache_key = _news_cache_key("rss", url, source_name, scope, self.valves.max_articles_per_source)
        cached = _news_cache_get(cache_key)
        if cached is not None:
            return cached

        if not FEEDPARSER_AVAILABLE:
            articles = await self._parse_rss_manual(url, source_name, scope)
            _news_cache_set(cache_key, articles)
            return articles

        try:
            # feedparser is sync (it fetches via http.client internally);
            # offload to a worker thread so the event loop is not blocked.
            feed = await asyncio.to_thread(feedparser.parse, url)
            articles = []
            for entry in feed.entries[:self.valves.max_articles_per_source]:
                summary = ""
                if hasattr(entry, 'summary'):
                    summary = entry.summary
                elif hasattr(entry, 'description'):
                    summary = entry.description

                summary = re.sub(r'<[^>]+>', '', summary)
                summary = clean_html_entities(summary)
                title = entry.get("title", "").strip()

                # Special handling for Rachma - split title by " | " and fix summary
                if source_name.lower() == "rachma" and " | " in title:
                    parts = title.split(" | ", 1)
                    if len(parts) > 1:
                        title = parts[1].strip()
                        # Use cleaned title as summary
                        summary = parts[0].strip()[:150]

                source_cat = None
                if hasattr(entry, 'tags'):
                    for tag in entry.tags:
                        if hasattr(tag, 'term') and tag.term:
                            source_cat = tag.term
                            break

                published = ""
                if hasattr(entry, 'published'):
                    published = entry.published
                elif hasattr(entry, 'updated'):
                    published = entry.updated

                date_obj = self._parse_date(published)
                if date_obj:
                    published = date_obj.strftime("%Y-%m-%d")

                cat = self._categorize(title, summary, source_cat)

                articles.append({
                    "title": title,
                    "summary": summary.strip(),
                    "url": self._resolve_url(entry.get("link", ""), url),
                    "source": source_name,
                    "published": published,
                    "published_raw": entry.get("published", ""),
                    "category": cat,
                    "source_category": source_cat
                })
            _news_cache_set(cache_key, articles)
            return articles
        except Exception as e:
            logger.warning("RSS parse failed for %s (%s): %s", url, source_name, e)
            return []

    async def _parse_rss_manual(self, url: str, source_name: str, scope: str = "tunisie") -> List[Dict]:
        try:
            session = self._get_async_session()
            resp = await session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "xml")
            articles = []
            
            is_atom = bool(soup.find("feed"))
            items = soup.find_all("entry") if is_atom else soup.find_all("item")
            
            for item in items[:self.valves.max_articles_per_source]:
                if is_atom:
                    title = item.find("title")
                    link = item.find("link")
                    desc = item.find("summary") or item.find("content") or item.find("subtitle")
                    pub_date = item.find("updated") or item.find("published")
                    category = item.find("category")
                    
                    title_text = title.text.strip() if title else ""
                    summary = desc.text if desc else ""
                    summary = re.sub(r'<[^>]+>', '', summary)
                    summary = clean_html_entities(summary)
                    
                    link_text = ""
                    if link:
                        link_text = link.get("href", "") or link.text.strip()
                    
                    source_cat = category.get("term", "").strip() if category and category.get("term") else None
                    
                    published = ""
                    if pub_date:
                        date_obj = self._parse_date(pub_date.text)
                        if date_obj:
                            published = date_obj.strftime("%Y-%m-%d")
                else:
                    title = item.find("title")
                    link = item.find("link")
                    desc = item.find("description")
                    pub_date = item.find("pubDate")
                    category = item.find("category")
                    
                    title_text = title.text.strip() if title else ""
                    summary = desc.text if desc else ""
                    summary = re.sub(r'<[^>]+>', '', summary)
                    summary = clean_html_entities(summary)
                    
                    link_text = link.text.strip() if link else ""
                    source_cat = category.text.strip() if category else None
                    
                    published = ""
                    if pub_date:
                        date_obj = self._parse_date(pub_date.text)
                        if date_obj:
                            published = date_obj.strftime("%Y-%m-%d")
                
                cat = self._categorize(title_text, summary, source_cat)
                
                articles.append({
                    "title": title_text,
                    "summary": summary.strip(),
                    "url": self._resolve_url(link_text, url),
                    "source": source_name,
                    "published": published,
                    "published_raw": pub_date.text if pub_date else "",
                    "category": cat,
                    "source_category": source_cat
                })
            return articles
        except Exception as e:
            logger.warning("RSS manual parse failed for %s (%s): %s", url, source_name, e)
            return []

    async def _parse_scraper(self, url: str, source_name: str, selectors: Dict, scope: str = "tunisie") -> List[Dict]:
        try:
            session = self._get_async_session()
            headers = selectors.get("headers", {})
            req_headers = {**session.headers, **headers} if headers else None
            resp = await session.get(url, timeout=self.valves.timeout_seconds, headers=req_headers)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")
            
            articles = []
            article_selector = selectors.get("articles", "article, div.post, div.article")
            for article in soup.select(article_selector)[:self.valves.max_articles_per_source]:
                title_elem = article.select_one(selectors.get("title", "h2 a, h3 a"))
                link_elem = article.select_one(selectors.get("link", "a"))
                summary_elem = article.select_one(selectors.get("summary", "p"))
                date_elem = article.select_one(selectors.get("date", "time, span.date, .date"))
                cat_elem = article.select_one(selectors.get("category", ".category, .tag, span.cat"))
                
                title = title_elem.text.strip() if title_elem else ""
                link = link_elem.get("href", "") if link_elem else ""
                summary = summary_elem.text.strip()[:300] if summary_elem else ""
                
                # Fallback: if summary is empty or too generic, use truncated title
                if not summary or len(summary) < 10 or summary.lower() in ['a la une', 'à la une', 'breaking', 'latest']:
                    summary = title[:280] + "..." if len(title) > 280 else title
                
                source_cat = cat_elem.text.strip() if cat_elem else None
                
                date_text = date_elem.get("datetime", "") or date_elem.text.strip() if date_elem else ""
                published = ""
                if date_text:
                    date_obj = self._parse_date(date_text)
                    if date_obj:
                        published = date_obj.strftime("%Y-%m-%d")
                
                if not published:
                    published = datetime.now().strftime("%Y-%m-%d")
                
                cat = self._categorize(title, summary, source_cat)
                
                if title and link:
                    articles.append({
                        "title": title,
                        "summary": summary,
                        "url": self._resolve_url(link, url),
                        "source": source_name,
                        "published": published,
                        "category": cat,
                        "source_category": source_cat
                    })
            return articles
        except Exception as e:
            logger.warning("Scraper failed for %s (%s): %s", url, source_name, e)
            return []

    async def _parse_instagram(self, url: str, source_name: str, scope: str = "tunisie") -> List[Dict]:
        try:
            session = self._get_async_session()
            resp = await session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")
            
            articles = []
            posts = soup.select("article")[:self.valves.max_articles_per_source]
            
            for post in posts:
                caption_elem = post.select_one("div._a9zr, span._aacl")
                img_elem = post.select_one("img._aagt, img._8ycp")
                
                caption = caption_elem.text.strip() if caption_elem else ""
                caption = caption[:300] if len(caption) > 300 else caption
                
                img_url = img_elem.get("src", "") if img_elem else ""
                
                if caption:
                    articles.append({
                        "title": caption.split("\n")[0][:100],
                        "summary": caption,
                        "url": self._resolve_url("/", url),
                        "source": source_name,
                        "published": datetime.now().strftime("%Y-%m-%d"),
                        "category": f"{scope},social",
                        "source_category": "social"
                    })
            return articles
        except Exception as e:
            logger.warning("Instagram parse failed for %s (%s): %s", url, source_name, e)
            return []

    async def _fetch_source(self, source_key: str, source_config: Dict) -> List[Dict]:
        method = source_config.get("method", "rss")
        url = source_config.get("rss", source_config.get("url", ""))
        name = source_config.get("name", source_key)

        # Determine scope and language
        if source_key in TUNISIA_SOURCES:
            scope = "tunisie"
            language = "fr"
        elif source_key in INTERNATIONAL_SOURCES:
            scope = "international"
            # Detect language from source name or content
            name_lower = name.lower()
            if any(ar in name_lower for ar in ['al', 'arab', 'almanar', 'annahar']):
                language = "ar"
            elif any(fr in name_lower for fr in ['france', 'jeune', 'courrier', 'l\'orient']):
                language = "fr"
            else:
                language = "en"
        else:
            scope = "tunisie"
            language = "fr"

        if method == "rss" and url:
            articles = await self._parse_rss(url, name, scope)
        elif method == "scraper":
            selectors = source_config.get("selectors", {})
            articles = await self._parse_scraper(source_config["url"], name, selectors, scope)
        elif method == "instagram":
            articles = await self._parse_instagram(source_config["url"], name, scope)
        else:
            return []
        
        homepage = source_config.get("url", "")
        # Add scope and language to each article
        for a in articles:
            a['scope'] = scope
            a['language'] = language
            a['source_url'] = homepage
            a['source_favicon'] = f"https://favicon.shopeer.com/{homepage.rstrip('/')}" if homepage else ""
            
            # Force sport category for kawarji (dedicated sports site)
            if 'kawarji' in source_key.lower():
                a['category'] = 'sport'
        
        return articles

    def _get_sources_for_scope(self, scope: str) -> Dict:
        if scope == "tunisie":
            return TUNISIA_SOURCES
        elif scope == "international":
            return INTERNATIONAL_SOURCES
        return {**TUNISIA_SOURCES, **INTERNATIONAL_SOURCES}

    async def get_news(
        self,
        scope: str = "both",
        max_articles: Optional[int] = None,
        include_categories: Optional[List[str]] = None,
        exclude_categories: Optional[List[str]] = None,
        older_than: Optional[str] = None
    ) -> str:
        """Fetch news articles by category.

        Ask the user for the desired category (or "all") before calling.
        Date filtering is optional and should not be the first question.
        Each article includes a "url" field — ALWAYS include the source URL
        when presenting results (format: [Source](url) or Source — url).

        Args:
            scope: "tunisie", "international", or "both".
            max_articles: Max articles per source.
            include_categories: List of categories to include, e.g. ["sport", "economie"].
                Categories: politique, economie, sport, culture, societe, technologie, international, autres.
            exclude_categories: List of categories to exclude.
            older_than: Optional date filter: "today", "yesterday", "week", "month", "lastNdays".

        Returns:
            JSON string with articles and metadata.
        """
        max_per = max_articles or self.valves.max_articles_per_source
        sources = self._get_sources_for_scope(scope)

        results = []
        # Run all source fetches concurrently on the event loop directly
        # (no thread offload — the fetchers are now true async coroutines
        # driving an `AsyncSession`, except for the feedparser path which
        # is wrapped in `asyncio.to_thread` internally).
        fetch_tasks = [
            self._fetch_source(source_key, source_config)
            for source_key, source_config in sources.items()
        ]

        try:
            fetch_results = await asyncio.gather(*fetch_tasks, return_exceptions=True)
            for result in fetch_results:
                if isinstance(result, Exception):
                    logger.warning("Source fetch failed: %s", result)
                    continue
                if isinstance(result, list):
                    results.extend(result)
        except Exception as e:
            logger.error("Concurrent fetch error: %s", e)
        
        if include_categories or exclude_categories:
            results = self._filter_by_categories(
                results,
                include_categories or [],
                exclude_categories or []
            )
        
        if older_than:
            results = self._filter_by_age(results, older_than)
        
        age_context = self._get_age_context(older_than)
        
        return json.dumps({
            "count": len(results),
            "scope": scope,
            "query": {
                "scope": scope,
                "categories": include_categories or [],
                "excluded": exclude_categories or [],
                "older_than": older_than,
                "date_context": age_context
            },
            "articles": results[:max_per * 10],
            "fetched_at": datetime.now().isoformat(),
            "_instruction": PRESENTATION_INSTRUCTION
        }, indent=2, ensure_ascii=False)

    async def get_tunisia_news(
        self,
        max_articles: Optional[int] = None,
        include_categories: Optional[List[str]] = None,
        exclude_categories: Optional[List[str]] = None,
        older_than: Optional[str] = None
    ) -> str:
        """Fetch Tunisian news. Ask for category first; date filter is optional."""
        return await self.get_news(
            scope="tunisie",
            max_articles=max_articles,
            include_categories=include_categories,
            exclude_categories=exclude_categories,
            older_than=older_than
        )

    async def get_international_news(
        self,
        max_articles: Optional[int] = None,
        include_categories: Optional[List[str]] = None,
        exclude_categories: Optional[List[str]] = None,
        older_than: Optional[str] = None
    ) -> str:
        """Fetch international news. Ask for category first; date filter is optional."""
        return await self.get_news(
            scope="international",
            max_articles=max_articles,
            include_categories=include_categories,
            exclude_categories=exclude_categories,
            older_than=older_than
        )

    async def get_all_news(
        self,
        max_articles: Optional[int] = None,
        include_categories: Optional[List[str]] = None,
        exclude_categories: Optional[List[str]] = None,
        older_than: Optional[str] = None
    ) -> str:
        """Fetch both Tunisian and international news. Ask for category first; date filter is optional."""
        return await self.get_news(
            scope="both",
            max_articles=max_articles,
            include_categories=include_categories,
            exclude_categories=exclude_categories,
            older_than=older_than
        )

    async def get_news_by_source(
        self,
        source_name: str,
        include_categories: Optional[List[str]] = None,
        exclude_categories: Optional[List[str]] = None,
        older_than: Optional[str] = None
    ) -> str:
        """Fetch news from a specific source.

        Args:
            source_name: Source key or name, e.g. "tekiano", "La Presse", "BBC World".
            include_categories: Optional categories to include.
            exclude_categories: Optional categories to exclude.
            older_than: Optional date filter.

        Returns:
            JSON string with articles from the requested source.
        """
        source_key = source_name.lower()

        if source_key in TUNISIA_SOURCES:
            articles = await self._fetch_source(source_key, TUNISIA_SOURCES[source_key])
        elif source_key in INTERNATIONAL_SOURCES:
            articles = await self._fetch_source(source_key, INTERNATIONAL_SOURCES[source_key])
        else:
            return json.dumps({"error": f"Source '{source_name}' not found"})
        
        if include_categories or exclude_categories:
            articles = self._filter_by_categories(articles, include_categories or [], exclude_categories or [])
        
        if older_than:
            articles = self._filter_by_age(articles, older_than)
        
        return json.dumps({
            "source": source_name,
            "count": len(articles),
            "articles": articles,
            "_instruction": PRESENTATION_INSTRUCTION
        }, indent=2, ensure_ascii=False)

    @staticmethod
    def _tokenize_query(query: str) -> List[str]:
        """Split a search query into normalized keyword tokens.

        Splits on whitespace, strips surrounding punctuation, drops tokens
        shorter than 2 chars (e.g. Arabic و / French de). Lowercasing is a
        no-op for Arabic but normalizes Latin queries.
        """
        import re
        raw = re.split(r"\s+", (query or "").strip())
        tokens = []
        for tok in raw:
            tok = tok.strip(".,،؛:!؟()[]{}\"'«»-—–…\u060c\u061b\u061f")
            tok = tok.lower()
            if len(tok) >= 2:
                tokens.append(tok)
        return tokens

    def _score_article(self, article: Dict, tokens: List[str]) -> int:
        """Return how many distinct query tokens appear in title+summary."""
        haystack = (
            article.get("title", "") + " " + article.get("summary", "")
        ).lower()
        return sum(1 for t in tokens if t and t in haystack)

    async def search_news(
        self,
        query: str,
        scope: str = "both",
        include_categories: Optional[List[str]] = None,
        exclude_categories: Optional[List[str]] = None,
        older_than: Optional[str] = None
    ) -> str:
        """Search news by keyword.

        Multi-word queries are tokenized and matched token-by-token (not as a
        single contiguous phrase). Articles containing ALL tokens are returned
        first (AND); if none match, articles containing ANY token are returned,
        ranked by how many tokens matched (OR). This handles Arabic morphology
        (كهرباء vs الكهربائي) and word-order differences gracefully.

        Args:
            query: Keyword or phrase to search in titles and summaries.
            scope: "tunisie", "international", or "both".
            include_categories: Optional categories to include.
            exclude_categories: Optional categories to exclude.
            older_than: Optional date filter.

        Returns:
            JSON string with matching articles.
        """
        result = await self.get_news(
            scope=scope,
            max_articles=80,
            include_categories=include_categories,
            exclude_categories=exclude_categories,
            older_than=older_than
        )
        try:
            data = json.loads(result)
            articles = data.get("articles", [])
            tokens = self._tokenize_query(query)

            if not tokens:
                # Empty / single-char query — fall back to raw substring
                query_lower = (query or "").lower()
                filtered = [
                    a for a in articles
                    if query_lower in a.get("title", "").lower() or
                       query_lower in a.get("summary", "").lower()
                ]
            else:
                # AND: all tokens present
                and_matches = [
                    a for a in articles
                    if self._score_article(a, tokens) == len(tokens)
                ]
                if and_matches:
                    filtered = and_matches
                else:
                    # OR fallback: any token, ranked by match count
                    scored = [
                        (self._score_article(a, tokens), a)
                        for a in articles
                    ]
                    filtered = [
                        a for (score, a) in scored if score >= 1
                    ]
                    filtered.sort(
                        key=lambda a: self._score_article(a, tokens),
                        reverse=True,
                    )

            return json.dumps({
                "query": query,
                "count": len(filtered),
                "articles": filtered[:20],
                "_instruction": PRESENTATION_INSTRUCTION
            }, indent=2, ensure_ascii=False)
        except Exception:
            logger.warning("search_news filter failed for query: %s", query)
            return result

    class Meta:
        name = "News"
        description = "Récupère les actualités tunisiennes et internationales par catégorie (politique, économie, sport, culture, société, technologie, international, autres). Demande d'abord la ou les catégories souhaitées, ou 'toutes'. Le filtrage par date est optionnel. IMPORTANT : chaque article contient un champ 'url' — inclus TOUJOURS le lien source dans ta réponse (format: [Source](url) ou Source — url). JAMAIS de nom de source sans lien."
        icon_url = "https://favicon.shopeer.com/https://www.webdo.tn"
        category = "information"