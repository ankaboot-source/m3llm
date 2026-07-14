"""
title: Classifieds
author: Badreddine
description: Recherche les annonces et produits sur les principaux sites tunisiens (neuf et occasion) par catégorie, mot-clé et date avec affichage en tableau Markdown
requirements: requests, beautifulsoup4
version: 1.1.0
"""

import json
import re
import html
import unicodedata
from datetime import datetime, timedelta
from typing import Optional, List, Dict
from urllib.parse import quote, urlparse, urlunparse
from pydantic import BaseModel, Field
import requests
from bs4 import BeautifulSoup


CATEGORIES = {
    "immobilier": {
        "tayara": "immobilier",
        "affare": "immobilier",
        "forsa": "",
        "tunisie_annonce": "AnnoncesImmobilier.asp",
        "sparkauto": "",
        # E-commerce sites don't sell real estate.
        "mytek": "",
        "spacenet": "",
        "tunisianet": "",
        "wamia": "",
        "peaksports": "",
        "pharma_shop": "",
        "drest": "",
        "batam": "",
        "lamode": "",
        "wiki": "",
        "tunisie_para": "",
        "para_pharma": ""
    },
    "véhicules": {
        "tayara": "véhicules",
        "affare": "voiture-neuve-occassion-prix-tayara-a-vendre",
        "forsa": "",
        "tunisie_annonce": "AnnoncesAuto.asp",
        # Spark Auto is a used-car dealership — only the véhicules category applies.
        "sparkauto": "véhicules",
        # MyTek has a moto/sports section; Spacenet/Tunisianet don't sell vehicles.
        "mytek": "sports",
        "spacenet": "",
        "tunisianet": "",
        # E-commerce sites don't sell vehicles.
        "wamia": "",
        "peaksports": "",
        "pharma_shop": "",
        "drest": "",
        "batam": "",
        "lamode": "",
        "wiki": "",
        "tunisie_para": "",
        "para_pharma": ""
    },
    "multimédia": {
        "tayara": "informatique-et-multimedias",
        "affare": "multimedia-high-tech-a-vendre",
        "forsa": "",
        "tunisie_annonce": "AnnoncesInformatique.asp",
        "sparkauto": "",
        "mytek": "informatique",
        "spacenet": "high-tech",
        "tunisianet": "informatique",
        # General e-commerce sites use the "informatique" search term.
        "wamia": "informatique",
        "peaksports": "",
        "pharma_shop": "",
        "drest": "",
        "batam": "informatique",
        "lamode": "",
        "wiki": "informatique",
        "tunisie_para": "",
        "para_pharma": ""
    },
    "maison": {
        "tayara": "pour-la-maison-et-jardin",
        "affare": "equipements-maison-a-vendre",
        "forsa": "",
        "tunisie_annonce": "AnnoncesElectromenager.asp",
        "sparkauto": "",
        "mytek": "electromenager",
        "spacenet": "electromenager",
        "tunisianet": "electromenager",
        # Pharma-shop specialises in parapharmacy — fall back to keyword search.
        "wamia": "electromenager",
        "peaksports": "",
        "pharma_shop": "parapharmacie",
        "drest": "",
        "batam": "electromenager",
        "lamode": "",
        "wiki": "electromenager",
        "tunisie_para": "parapharmacie",
        "para_pharma": "parapharmacie"
    },
    "mode": {
        "tayara": "habillement-et-bien-etre",
        "affare": "vetements-objets-a-vendre",
        "forsa": "",
        # Tunisie Annonce has no equivalent category.
        "tunisie_annonce": "",
        "sparkauto": "",
        # MyTek has a mode/beauté section; Spacenet/Tunisianet don't sell clothing.
        "mytek": "beaute",
        "spacenet": "",
        "tunisianet": "",
        "wamia": "mode",
        "peaksports": "sport",
        "pharma_shop": "",
        "drest": "mode",
        "batam": "mode",
        "lamode": "mode",
        "wiki": "",
        "tunisie_para": "",
        "para_pharma": ""
    },
    "emploi": {
        "tayara": "emploi-et-services",
        "affare": "emploi-formation-service",
        "forsa": "",
        "tunisie_annonce": "AnnoncesEmploi.asp",
        "sparkauto": "",
        # E-commerce sites don't have job listings.
        "mytek": "",
        "spacenet": "",
        "tunisianet": "",
        "wamia": "",
        "peaksports": "",
        "pharma_shop": "",
        "drest": "",
        "batam": "",
        "lamode": "",
        "wiki": "",
        "tunisie_para": "",
        "para_pharma": ""
    },
    "loisirs": {
        "tayara": "loisirs-et-divertissement",
        "affare": "loisir",
        "forsa": "",
        # Tunisie Annonce has no equivalent category.
        "tunisie_annonce": "",
        "sparkauto": "",
        "mytek": "gaming",
        "spacenet": "sport",
        "tunisianet": "gaming",
        "wamia": "gaming",
        # Peak Sports is a sports shop — loisirs maps to "sport".
        "peaksports": "sport",
        "pharma_shop": "",
        "drest": "",
        "batam": "gaming",
        "lamode": "",
        "wiki": "gaming",
        "tunisie_para": "",
        "para_pharma": ""
    },
    "autres": {
        "tayara": "autres",
        "affare": "autres",
        "forsa": "",
        "tunisie_annonce": "AnnoncesAffaire.asp",
        "sparkauto": "",
        "mytek": "promotion",
        "spacenet": "promotions",
        "tunisianet": "promotion",
        # General e-commerce fallback to keyword search; explicit "promotion"
        # term gives a sensible result even without a keyword.
        "wamia": "promotion",
        "peaksports": "",
        "pharma_shop": "",
        "drest": "",
        "batam": "promotion",
        "lamode": "",
        "wiki": "promotion",
        "tunisie_para": "",
        "para_pharma": ""
    }
}

# Semantic site groups. Use these via `condition="neuf"|"occasion"` instead
# of naming individual sites — the LLM shouldn't need to know which backend
# serves what. Forsa and tunisie-para are intentionally excluded (domain dead).
SITE_GROUPS = {
    "neuf":     ["mytek", "spacenet", "tunisianet", "wamia", "peaksports",
                 "pharma_shop", "drest", "batam", "lamode", "wiki", "tunisie_para",
                 "para_pharma"],
    "occasion": ["tayara", "affare", "tunisie_annonce", "sparkauto"],
}


# Category name aliases (accented vs unaccented, common typos, etc.)
CATEGORY_ALIASES = {
    "multimedia":   "multimédia",
    "vehicules":    "véhicules",
    "vehicule":     "véhicules",
    "immobilier":   "immobilier",
    "maison":       "maison",
    "emploi":       "emploi",
    "loisirs":      "loisirs",
    "mode":         "mode",
    "autres":       "autres",
}


SITES = {
        "tayara": {
        "name": "Tayara",
        "base_url": "https://www.tayara.tn",
        "search_url": "https://www.tayara.tn/listing/c/{category}/",
        "date_filter": "?page={page}"
    },
    "affare": {
        "name": "Affare",
        "base_url": "https://www.affare.tn",
        "search_url": "https://www.affare.tn/petites-annonces/tunisie/{category}",
        "date_filter": ""
    },
    "forsa": {
        "name": "Forsa",
        "base_url": "https://www.forsa.tn",
        "search_url": "https://www.forsa.tn/category/{category}",
        "date_filter": "",
        "dead": True   # Domain now shows "Coming Soon" — no longer a classifieds site.
    },
    "tunisie_annonce": {
        "name": "Tunisie Annonce",
        # HTTPS (443) is down on this host; only HTTP (80) responds.
        "base_url": "http://www.tunisie-annonce.com",
        "search_url": "http://www.tunisie-annonce.com/{category}",
        "date_filter": ""
    },
    # E-commerce sites (new products only). Search-based; the {keyword} placeholder
    # is URL-encoded at request time. No date filter — listings are evergreen.
    "mytek": {
        "name": "MyTek",
        "base_url": "https://www.mytek.tn",
        "search_url": "https://www.mytek.tn/catalogsearch/result/?q={keyword}",
        "date_filter": ""
    },
    "spacenet": {
        "name": "Spacenet",
        # Spacenet serves on http (no www); HTTPS redirects to HTTP.
        "base_url": "https://spacenet.tn",
        "search_url": "https://spacenet.tn/recherche?controller=search&s={keyword}",
        "date_filter": ""
    },
    "tunisianet": {
        "name": "Tunisianet",
        "base_url": "https://www.tunisianet.com.tn",
        "search_url": "https://www.tunisianet.com.tn/recherche?controller=search&s={keyword}",
        "date_filter": ""
    },
    "sparkauto": {
        "name": "Spark Auto",
        "base_url": "https://www.sparkauto.tn",
        # Listings are loaded via AJAX; the static page is just a shell.
        # The endpoint returns an HTML fragment of car cards.
        "search_url": "https://www.sparkauto.tn/search-listing-result",
        "date_filter": "?page={page}"
    },
    # --- New e-commerce sites (Magento / Shopify / PrestaShop / WooCommerce). ---
    "wamia": {
        "name": "Wamia",
        # Magento 2 — same engine as mytek.
        "base_url": "https://www.wamia.tn",
        "search_url": "https://www.wamia.tn/catalogsearch/result/?q={keyword}",
        "date_filter": ""
    },
    "peaksports": {
        "name": "Peak Sports",
        # Shopify — custom theme (no Dawn markup).
        "base_url": "https://www.peaksports.tn",
        "search_url": "https://www.peaksports.tn/search?q={keyword}",
        "date_filter": ""
    },
    "pharma_shop": {
        "name": "Pharma Shop",
        # PrestaShop — same engine as spacenet/tunisianet.
        "base_url": "https://pharma-shop.tn",
        "search_url": "https://pharma-shop.tn/recherche?controller=search&s={keyword}",
        "date_filter": ""
    },
    "drest": {
        "name": "Drest",
        # WooCommerce — search must use ?post_type=product to render product
        # results (default ?s= returns the home page).
        "base_url": "https://www.drest.tn",
        "search_url": "https://www.drest.tn/?s={keyword}&post_type=product",
        "date_filter": ""
    },
    "batam": {
        "name": "Batam",
        # Magento 2 — same engine as mytek/wamia.
        "base_url": "https://batam.com.tn",
        "search_url": "https://batam.com.tn/catalogsearch/result/?q={keyword}",
        "date_filter": ""
    },
    "lamode": {
        "name": "La Mode",
        # PrestaShop — returns 403 for default User-Agent, override per-request.
        "base_url": "https://lamode.tn",
        "search_url": "https://lamode.tn/recherche?controller=search&s={keyword}",
        "date_filter": ""
    },
    "wiki": {
        "name": "Wiki",
        # WooCommerce + Bricks builder — custom DOM (brxe-* classes). Returns
        # 403 for default User-Agent, override per-request.
        "base_url": "https://wiki.tn",
        "search_url": "https://wiki.tn/?s={keyword}&post_type=product",
        "date_filter": ""
    },
    "tunisie_para": {
        "name": "Tunisie Para",
        # WooCommerce (standard markup). Returns 403 for default User-Agent,
        # override per-request. Pharmacy / parapharmacy e-commerce.
        "base_url": "https://tunisiepara.com",
        "search_url": "https://tunisiepara.com/?s={keyword}",
        "date_filter": ""
    },
    "para_pharma": {
        "name": "Para Pharma",
        # PrestaShop (classic theme). Pharmacy / parapharmacy e-commerce.
        "base_url": "https://para-pharma.tn",
        "search_url": "https://para-pharma.tn/recherche?controller=search&search_query={keyword}&submit_search=",
        "date_filter": ""
    }
}


class Tools:
    def __init__(self):
        self.valves = self.Valves()
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"
        })

    class Valves(BaseModel):
        max_results_per_site: int = Field(default=10, description="Max results per site")
        timeout_seconds: int = Field(default=15, description="Request timeout")
        enabled_sites: List[str] = Field(
            # forsa.tn and tunisie-para.com domains are dead; excluded.
            # E-commerce sites (mytek, spacenet, tunisianet + 7 new shops) are
            # opt-in to keep used-goods searches fast; users can scope via the
            # `sites` arg or `condition="neuf"`. Spark Auto is a used-car
            # dealership — included by default since it's the only source for
            # véhicules with structured specs (year/km/fuel).
            default=["tayara", "affare", "tunisie_annonce", "sparkauto",
                     "mytek", "spacenet", "tunisianet",
                     "wamia", "peaksports", "pharma_shop",
                     "drest", "batam", "lamode", "wiki", "tunisie_para",
                     "para_pharma"],
            description="Sites to search"
        )

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        if not date_str:
            return None
        try:
            date_str = date_str.strip()
            formats = [
                "%Y-%m-%d",
                "%d/%m/%Y",
                "%d-%m-%Y",
                "%d %B %Y",
                "%d %b %Y"
            ]
            for fmt in formats:
                try:
                    return datetime.strptime(date_str, fmt)
                except:
                    continue
            return None
        except:
            return None

    def _filter_by_date(self, date_str: str, target_date: Optional[str]) -> bool:
        if not target_date:
            return True
        parsed_date = self._parse_date(date_str)
        if not parsed_date:
            return True
        try:
            target = datetime.strptime(target_date, "%Y-%m-%d")
            return parsed_date.date() == target.date()
        except:
            return True

    def _build_markdown_table(self, results: List[Dict]) -> str:
        if not results:
            return "Aucune annonce trouvée pour les critères spécifiés."

        header = "| Site | Titre | Prix | Ville | Date | Lien |\n"
        separator = "|------|-------|------|-------|------|------|\n"
        rows = []

        for item in results:
            site = item.get("site", "")
            title = item.get("title", "")[:50]
            price = item.get("price", "-")
            city = item.get("city", "-")
            date = item.get("date", "-")
            url = item.get("url", "")
            # Show the full URL as the link text so it stays visible even if
            # the LLM reconstructs the table or markdown rendering is stripped.
            # Truncate very long URLs to keep the table readable.
            if url:
                display = url if len(url) <= 70 else url[:67] + "..."
                link = f"[{display}]({url})"
            else:
                link = "-"

            rows.append(f"| {site} | {title} | {price} | {city} | {date} | {link} |")

        return header + separator + "\n".join(rows)

    def _search_tayara(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("tayara", "autres")
        url = SITES["tayara"]["search_url"].format(category=cat_slug)

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()

            next_data_match = re.search(
                r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',
                resp.text, re.DOTALL
            )
            if not next_data_match:
                errors.append({"site": "Tayara", "error": "No __NEXT_DATA__ found in response"})
                return results, errors

            data = json.loads(next_data_match.group(1))
            listings = (
                data.get("props", {})
                .get("pageProps", {})
                .get("searchedListingsAction", {})
                .get("newHits", [])
            )

            # Tayara ad URLs follow /item/{subcategory}/{governorate?}/{delegation?}/{title-slug}/{id}/
            # but __NEXT_DATA__ only exposes `id` (no slug/subcategory), so the old
            # /ad/{id}/{slug}/ construction 404'd. The real hrefs are server-rendered
            # in the HTML, so build an id -> href map and look the URL up by id.
            # hrefs may contain HTML entities (e.g. &#x27; for ') — decode them so
            # the constructed URL is valid and doesn't trigger 30-redirect chains.
            href_map = {}
            for href in re.findall(r'href="(/item/[^"]+)"', resp.text):
                href = html.unescape(href)
                parts = href.strip("/").split("/")
                if len(parts) >= 2:
                    href_map[parts[-1]] = href

            for item in listings[:self.valves.max_results_per_site]:
                try:
                    title = item.get("title", "Sans titre")
                    price = item.get("price")
                    if price is not None:
                        price = f"{price} DT"
                    else:
                        price = "-"
                    location = item.get("location", {})
                    city = location.get("governorate", "-")
                    date_text = item.get("metadata", {}).get("publishedOn", "")
                    item_id = item.get("id", "")
                    href = href_map.get(item_id)
                    if href:
                        link = f"{SITES['tayara']['base_url']}{href}"
                    elif item_id:
                        link = f"{SITES['tayara']['base_url']}/item/{item_id}/"
                    else:
                        link = ""

                    if link and self._filter_by_date(date_text, target_date) and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Tayara",
                            "title": title,
                            "price": price,
                            "city": city,
                            "date": date_text,
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Tayara", "error": str(e)})
        except json.JSONDecodeError as e:
            errors.append({"site": "Tayara", "error": f"JSON parse error: {e}"})
        except Exception as e:
            errors.append({"site": "Tayara", "error": str(e)})

        return results, errors

    def _search_affare(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("affare", "autres")
        url = SITES["affare"]["search_url"].format(category=cat_slug)

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            # Affare migrated to Next.js with CSS-module hashed class names
            # (e.g. AnnoncesList_article__o74ul). Match on the stable prefix.
            for card in soup.select("div[class*=AnnoncesList_article]")[:self.valves.max_results_per_site]:
                try:
                    title_elem = card.select_one("h2[class*=AnnoncesList_annonceTitle]")
                    price_elem = card.select_one("span[class*=AnnoncesList_price]")
                    # bottomAnnonce holds two <p>: category, then "city, date".
                    bottom = card.select_one("div[class*=AnnoncesList_bottomAnnonce]")
                    bottom_ps = bottom.find_all("p") if bottom else []

                    title = title_elem.get_text(strip=True) if title_elem else "Sans titre"
                    price = price_elem.get_text(strip=True) if price_elem else "-"
                    city = "-"
                    date_text = ""
                    if len(bottom_ps) >= 2:
                        loc_date = bottom_ps[1].get_text(strip=True)
                        # Format: "Ariana, aujourd'hui" -> split on last ", ".
                        if ", " in loc_date:
                            city, date_text = loc_date.rsplit(", ", 1)
                        else:
                            city = loc_date

                    # The link is on an <a href="/annonce/..."> inside the card
                    # (it wraps the image, not the whole card).
                    link = ""
                    anchor = card.select_one("a[href*='/annonce/']")
                    if anchor and anchor.get("href"):
                        link = str(anchor.get("href"))
                        if not link.startswith("http"):
                            link = SITES["affare"]["base_url"] + link

                    if link and self._filter_by_date(date_text, target_date) and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Affare",
                            "title": title[:60],
                            "price": price,
                            "city": city,
                            "date": date_text,
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Affare", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Affare", "error": str(e)})

        return results, errors

    def _search_forsa(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None):
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("forsa", "autres")
        url = SITES["forsa"]["search_url"].format(category=cat_slug)

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            for item in soup.select("div.ad-box, article.post, .classifieds-list .item")[:self.valves.max_results_per_site]:
                try:
                    title_elem = item.select_one("h3 a, h2 a, .title a, a.post-title")
                    price_elem = item.select_one(".price, .post-price")
                    city_elem = item.select_one(".location, .city, .post-location")
                    date_elem = item.select_one(".date, time, .post-date")
                    link_elem = item.select_one("a[href]")

                    title = title_elem.text.strip() if title_elem else "Sans titre"
                    price = price_elem.text.strip() if price_elem else "-"
                    city = city_elem.text.strip() if city_elem else "-"
                    date_text = date_elem.text.strip() if date_elem else ""
                    link = str(link_elem.get("href", "")) if link_elem else ""

                    if link and not link.startswith("http"):
                        link = SITES["forsa"]["base_url"] + link

                    if link and self._filter_by_date(date_text, target_date) and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Forsa",
                            "title": title[:60],
                            "price": price,
                            "city": city,
                            "date": date_text,
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Forsa", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Forsa", "error": str(e)})

        return results, errors

    def _search_tunisie_annonce(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("tunisie_annonce", "AnnoncesAffaire.asp")
        # Some m3llm categories have no equivalent on Tunisie Annonce.
        if not cat_slug:
            return results, errors
        url = SITES["tunisie_annonce"]["search_url"].format(category=cat_slug)

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            # Site is served as ISO-8859-1; decode bytes explicitly.
            soup = BeautifulSoup(resp.content, "html.parser", from_encoding="iso-8859-1")

            # Listings are <tr> rows containing a link to Details_Annonces*.asp.
            # Row layout (13 <td>): [1]=city [3]=category [5]=subcategory
            # [7]=title [9]=price [11]=date.
            seen_links = set()
            for anchor in soup.select("a[href*=Details_Annonces]")[:self.valves.max_results_per_site]:
                try:
                    href = str(anchor.get("href", ""))
                    if href in seen_links:
                        continue
                    seen_links.add(href)

                    row = anchor.find_parent("tr")
                    tds = row.find_all("td") if row else []
                    if len(tds) < 12:
                        continue

                    city = tds[1].get_text(strip=True) or "-"
                    title = tds[7].get_text(strip=True) or "Sans titre"
                    price = tds[9].get_text(strip=True) or "-"
                    date_text = tds[11].get_text(strip=True)
                    href = str(anchor.get("href", ""))
                    # Tunisie Annonce hrefs contain unencoded spaces in query params
                    # (e.g. `&titre=Bureau 500m haut standing`). URL-encode the path
                    # so the link is valid and doesn't 404.
                    if href.startswith("http"):
                        parsed = urlparse(href)
                        link = urlunparse(parsed._replace(path=quote(parsed.path, safe="/")))
                    else:
                        link = SITES["tunisie_annonce"]["base_url"] + "/" + quote(href, safe="/?&=")

                    if self._filter_by_date(date_text, target_date) and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Tunisie Annonce",
                            "title": title[:60],
                            "price": price,
                            "city": city,
                            "date": date_text,
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Tunisie Annonce", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Tunisie Annonce", "error": str(e)})

        return results, errors

    def _search_sparkauto(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("sparkauto", "")
        # Spark Auto is a used-car dealership — only the véhicules category applies.
        if not cat_slug:
            return results, errors

        # Listings are loaded via AJAX; the static page is just a shell.
        # The endpoint returns an HTML fragment of car cards.
        url = SITES["sparkauto"]["search_url"]

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            # Card structure:
            #   div.box-product.listing-item
            #     a[href*="listing-detail"]  -> detail URL
            #     h3.lib-car                 -> title (model)
            #     div.price div.fw-bold      -> price (e.g. "63 000 DT")
            #     div.options > div > span   -> [year, km, fuel, transmission]
            for card in soup.select("div.box-product.listing-item")[:self.valves.max_results_per_site]:
                try:
                    anchor = card.select_one("a[href*='listing-detail']")
                    if not anchor or not anchor.get("href"):
                        continue
                    link = str(anchor.get("href"))
                    if not link.startswith("http"):
                        link = SITES["sparkauto"]["base_url"] + link

                    title_elem = card.select_one("h3.lib-car")
                    title = title_elem.get_text(strip=True) if title_elem else "Sans titre"

                    price_elem = card.select_one("div.price div.fw-bold")
                    price = price_elem.get_text(strip=True) if price_elem else "-"

                    # Options: 4 spans in order — year, km, fuel, transmission.
                    # Spark Auto is a dealership (no city/date fields).
                    options = card.select("div.options > div > span")
                    year = options[0].get_text(strip=True) if len(options) >= 1 else ""
                    km = options[1].get_text(strip=True) if len(options) >= 2 else ""
                    fuel = options[2].get_text(strip=True) if len(options) >= 3 else ""
                    transmission = options[3].get_text(strip=True) if len(options) >= 4 else ""

                    # Enrich title with specs so users can distinguish listings.
                    specs = " ".join(filter(None, [year, km, fuel, transmission]))
                    full_title = f"{title} ({specs})" if specs else title

                    if self._filter_by_keyword(full_title, keyword):
                        results.append({
                            "site": "Spark Auto",
                            "title": full_title[:80],
                            "price": price,
                            "city": "Tunis",  # dealership, no per-listing city
                            "date": "",       # no date field on the site
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Spark Auto", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Spark Auto", "error": str(e)})

        return results, errors

    def _normalize_price(self, price_text: str) -> str:
        """Normalize e-commerce price strings to a clean display form.

        Handles Tunisian formats like:
          - "1 219,000 DT"  (space as thousands sep)
          - "1\u202f219,000 DT"  (narrow no-break space)
          - "1\xa0219,000 DT"  (no-break space)
          - "45,000 DT"  (no thousands sep)
          - "1.219,000 DT"  (period as thousands sep, comma as decimal)
          - "285,000DT"  (currency suffix without space)
          - "610TND52.0TND"  (concatenated regular + sale prices)
          - "49,00TNDEnstock"  (trailing non-numeric text)
        Extracts the first valid price number and returns it with " DT" suffix.
        """
        if not price_text:
            return "-"
        cleaned = price_text.strip()
        # Remove all whitespace (regular + non-breaking + narrow no-break).
        cleaned = re.sub(r"[\s\u00a0\u202f\u2009]+", "", cleaned)
        if not cleaned:
            return "-"

        # Extract the first valid price number from the string. This handles
        # concatenated prices (e.g. "610TND52.0TND" -> "610"), trailing text
        # (e.g. "49,00TNDEnstock" -> "49,00"), and currency markers embedded
        # in the string (e.g. "285,000DT" -> "285,000").
        match = re.search(r"\d[\d.,]*", cleaned)
        if not match:
            return "-"
        cleaned = match.group(0)

        # Disambiguate period vs comma as decimal separator.
        # When both are present, the rightmost one is the decimal separator.
        has_period = "." in cleaned
        has_comma = "," in cleaned
        if has_period and has_comma:
            if cleaned.rfind(".") > cleaned.rfind(","):
                # Period is decimal: "1.299" -> keep as-is, commas are thousands.
                cleaned = cleaned.replace(",", "")
            else:
                # Comma is decimal: "1.299,50" -> drop periods, comma stays.
                cleaned = cleaned.replace(".", "")
        elif has_period:
            # Only periods. If there are multiple periods, the last group is
            # the decimal and earlier groups are thousands separators
            # (e.g. "1.299.00" -> "1299.00"). If there's a single period with
            # exactly 3 digits after it, it's a thousands separator
            # (e.g. "1.299" -> "1299"). Otherwise it's a decimal point.
            parts = cleaned.split(".")
            if len(parts) > 2:
                # Multiple periods: last is decimal, rest are thousands.
                decimal = parts[-1]
                integer = "".join(parts[:-1])
                cleaned = f"{integer}.{decimal}" if decimal != "00" else integer
            elif len(parts) == 2 and len(parts[1]) == 3:
                # Single period with 3 digits after = thousands separator.
                cleaned = cleaned.replace(".", "")
            # else: single period, not 3 digits = decimal point, keep as-is.
        # If only commas, leave as-is (already in Tunisian decimal format).

        # Drop trailing zero-padded decimals (".00", ",00", ",000", etc.).
        # Tunisian dinar has 3 decimal places (millimes), so ",000" is
        # zero millimes and should be stripped just like ",00" in EUR format.
        cleaned = re.sub(r"[.,]0+$", "", cleaned)
        if not cleaned:
            return "-"
        return f"{cleaned} DT"

    def _search_spacenet(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search Spacenet.tn (PrestaShop) for new products.

        Uses the site's internal search endpoint. If no keyword is provided,
        falls back to the category's mapped search term (e.g. "high-tech"
        for multimédia). Returns empty results for categories that don't
        exist on Spacenet (immobilier, véhicules, mode, emploi).
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("spacenet", "")
        if not cat_slug and not keyword:
            return results, errors  # No equivalent category on Spacenet.

        search_term = keyword or cat_slug
        url = SITES["spacenet"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            # PrestaShop product card: <article class="product-miniature ...">
            # or <div class="product-miniature ...">. Title in h3.product-title,
            # price in .product-price .price, link on .thumbnail.product-thumbnail.
            for product in soup.select("article.product-miniature, div.product-miniature")[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one("h2 a, h3.product-title a, .product-title a")
                    price_el = product.select_one(".product-price-and-shipping .price, .product-price .price, .price")
                    link_el = product.select_one("a.thumbnail.product-thumbnail, a.product-thumbnail, h2 a, h3.product-title a")

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["spacenet"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Spacenet",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Spacenet", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Spacenet", "error": str(e)})

        return results, errors

    def _search_tunisianet(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search Tunisianet.com.tn (PrestaShop) for new products.

        Same approach as Spacenet — both sites share PrestaShop's product
        card markup. Returns empty results for categories that don't exist
        on Tunisianet (immobilier, véhicules, mode, emploi).
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("tunisianet", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["tunisianet"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            for product in soup.select("article.product-miniature, div.product-miniature")[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one("h3.product-title a, .product-title a, h2.product-title a")
                    price_el = product.select_one(".product-price .price, .price")
                    link_el = product.select_one("a.thumbnail.product-thumbnail, a.product-thumbnail, h3.product-title a")

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["tunisianet"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Tunisianet",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Tunisianet", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Tunisianet", "error": str(e)})

        return results, errors

    def _search_mytek(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search MyTek.tn (Magento) for new products.

        MyTek's search endpoint often redirects to a category page when the
        query is empty or generic. We handle both cases by parsing whatever
        HTML comes back and looking for Magento product listings.
        Returns empty results for categories that don't exist on MyTek
        (immobilier, emploi).
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("mytek", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["mytek"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            # Magento 2 product listing: <li class="product-item"> inside
            # <ol class="products list">. Title in .product-item-link,
            # price in .price-box .price or .price.
            for product in soup.select(
                "li.product-item, div.product-item-info, ol.products li"
            )[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one("a.product-item-link, .product-item-name a, h3.product-name a")
                    price_el = product.select_one(".price-box .price, .price, span.price")
                    link_el = product.select_one("a.product-item-link, a.product-item-photo")

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["mytek"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "MyTek",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "MyTek", "error": str(e)})
        except Exception as e:
            errors.append({"site": "MyTek", "error": str(e)})

        return results, errors

    def _search_wamia(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search Wamia.tn (Magento 2) for new products.

        Same engine/selectors as MyTek. Wamia is a general e-commerce shop.
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("wamia", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["wamia"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            for product in soup.select(
                "li.product-item, div.product-item-info, ol.products li"
            )[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one("a.product-item-link, .product-item-name a, h3.product-name a")
                    price_el = product.select_one(".price-box .price, .price, span.price, .price-wrapper .price")
                    link_el = product.select_one("a.product-item-link, a.product-item-photo")

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["wamia"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Wamia",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Wamia", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Wamia", "error": str(e)})

        return results, errors

    def _search_batam(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search Batam.com.tn (Magento 2) for new products.

        Same engine/selectors as MyTek. Batam is a general e-commerce shop.
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("batam", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["batam"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            for product in soup.select(
                "li.product-item, div.product-item-info, ol.products li"
            )[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one("a.product-item-link, .product-item-name a, h3.product-name a")
                    price_el = product.select_one(".price-box .price, .price, span.price, .price-wrapper .price")
                    link_el = product.select_one("a.product-item-link, a.product-item-photo")

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["batam"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Batam",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Batam", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Batam", "error": str(e)})

        return results, errors

    def _search_peaksports(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search PeakSports.tn (Shopify) for new products.

        Peak Sports uses a custom Shopify theme — product cards are
        .card.card--product, titles in .card__title, prices in .price__default
        / .price__current. No standard price-from/compare-at markup.
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("peaksports", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["peaksports"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            for product in soup.select(
                ".card.card--product, .product-card, li.grid__item"
            )[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one(".card__title, h3.card__title, .product-card__title, h2 a, h3 a")
                    price_el = product.select_one(
                        ".price__default, .price__current, .price__regular, "
                        ".price-item, .price, span.price"
                    )
                    link_el = product.select_one("a.card__title, .card__title a, a[href*='/products/']")

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["peaksports"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Peak Sports",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Peak Sports", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Peak Sports", "error": str(e)})

        return results, errors

    def _search_pharma_shop(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search Pharma-Shop.tn (PrestaShop) for new products.

        Same engine/selectors as Spacenet/Tunisianet. Pharma-shop specialises
        in parapharmacy; the only category it serves well is "maison".
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("pharma_shop", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["pharma_shop"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            for product in soup.select("article.product-miniature, div.product-miniature")[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one("h3.product-title a, .product-title a, h2.product-title a")
                    price_el = product.select_one(".product-price-and-shipping .price, .price")
                    link_el = product.select_one(
                        "a.thumbnail.product-thumbnail, a.product-thumbnail, "
                        "h3.product-title a"
                    )

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["pharma_shop"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Pharma Shop",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Pharma Shop", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Pharma Shop", "error": str(e)})

        return results, errors

    def _search_lamode(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search LaMode.tn (PrestaShop) for new products.

        LaMode returns 403 for the default User-Agent — we override with a
        browser-like UA per request. Theme differs from Spacenet/Pharma-shop:
        title is in `.product-name` (not `.product-title`).
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("lamode", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["lamode"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(
                url,
                timeout=self.valves.timeout_seconds,
                headers={
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
                                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                                  "Chrome/120.0.0.0 Safari/537.36"
                },
            )
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            for product in soup.select("article.product-miniature, div.product-miniature")[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one(".product-name a, h3.product-title a, .product-title a")
                    price_el = product.select_one(".product-price-and-shipping .price, .price")
                    link_el = product.select_one(
                        "a.thumbnail.product-thumbnail, a.product-thumbnail, "
                        ".product-name a"
                    )

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["lamode"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "La Mode",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "La Mode", "error": str(e)})
        except Exception as e:
            errors.append({"site": "La Mode", "error": str(e)})

        return results, errors

    def _search_drest(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search Drest.tn (WooCommerce) for new products.

        Drest's product search is gated by `?post_type=product`; the bare `?s=`
        URL returns the home page (no product list). Product cards don't use
        the standard `ul.products > li.product` markup, so we match the search
        results list directly.
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("drest", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["drest"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            # Drest's product search results don't expose a stable `li.product`
            # container; iterate over the well-known product detail URL pattern
            # (e.g. /product/adidas-samba-xlg-marron-JI3196/) and use the first
            # matching anchor per result to extract a card.
            seen_links = set()
            for product in soup.select("li.product, .products li, .product")[:self.valves.max_results_per_site * 2]:
                try:
                    link_el = product.select_one("a[href*='/product/']")
                    if not link_el or not link_el.get("href"):
                        continue
                    link = str(link_el.get("href"))
                    if not link.startswith("http"):
                        link = SITES["drest"]["base_url"] + link
                    if link in seen_links:
                        continue
                    seen_links.add(link)

                    title_el = product.select_one(
                        "h2.woocommerce-loop-product__title, h3 a, h2 a, "
                        ".woocommerce-loop-product__title a, a[href*='/product/']"
                    )
                    title = title_el.get_text(strip=True) if title_el else "Sans titre"

                    price_el = product.select_one(".price, .woocommerce-Price-amount")
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    if self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Drest",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                    if len(results) >= self.valves.max_results_per_site:
                        break
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Drest", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Drest", "error": str(e)})

        return results, errors

    def _search_wiki(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search Wiki.tn (WooCommerce + Bricks builder) for new products.

        Wiki returns 403 for the default User-Agent — we override with a
        browser-like UA. The Bricks builder emits no standard WC markup
        (`ul.products > li.product`); product cards are arbitrary divs
        identified by `brxe-product-add-to-cart` (one per card). We walk up
        from that marker to find each card's title/price/link container.
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("wiki", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["wiki"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(
                url,
                timeout=self.valves.timeout_seconds,
                headers={
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
                                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                                  "Chrome/120.0.0.0 Safari/537.36"
                },
            )
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            # Walk up from each add-to-cart marker to the card root (the
            # nearest ancestor that also contains title + price markers).
            seen_links = set()
            for atc in soup.select(".brxe-product-add-to-cart")[:self.valves.max_results_per_site * 2]:
                try:
                    card = atc
                    for _ in range(6):
                        if not card.parent:
                            break
                        card = card.parent
                        if card.select_one(".product-card__title, .product-card__price"):
                            break

                    link_el = card.select_one(".product-card__image a, a[href*='.tn/']")
                    if not link_el or not link_el.get("href"):
                        continue
                    link = str(link_el.get("href"))
                    if link in seen_links:
                        continue
                    seen_links.add(link)
                    if not link.startswith("http"):
                        link = SITES["wiki"]["base_url"] + link

                    title_el = card.select_one(".product-card__title, h2, h3")
                    title = title_el.get_text(strip=True) if title_el else "Sans titre"

                    price_el = card.select_one(".product-card__price .price, .product-card__price, .price")
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    if self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Wiki",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                    if len(results) >= self.valves.max_results_per_site:
                        break
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Wiki", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Wiki", "error": str(e)})

        return results, errors

    def _search_tunisie_para(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search TunisiePara.com (WooCommerce) for new products.

        Standard WooCommerce product grid (ul.products > li.product).
        Returns 403 for the default User-Agent — override with a browser-like
        UA per request. Pharmacy / parapharmacy e-commerce.
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("tunisie_para", "")
        if not cat_slug and not keyword:
            return results, errors

        search_term = keyword or cat_slug
        url = SITES["tunisie_para"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(
                url,
                timeout=self.valves.timeout_seconds,
                headers={
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) "
                                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                                  "Chrome/120.0.0.0 Safari/537.36"
                },
            )
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            # Standard WooCommerce: ul.products > li.product
            for product in soup.select("ul.products li.product, li.product")[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one(
                        ".woocommerce-loop-product__title, h2.woocommerce-loop-product__title, "
                        "h3.woocommerce-loop-product__title, h2 a, h3 a"
                    )
                    price_el = product.select_one(
                        ".price, .woocommerce-Price-amount, ins .woocommerce-Price-amount"
                    )
                    link_el = product.select_one(
                        "a.woocommerce-loop-product__link, a[href*='/produit/'], "
                        "a[href*='/product/'], h2 a, h3 a"
                    )

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["tunisie_para"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Tunisie Para",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Tunisie Para", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Tunisie Para", "error": str(e)})

        return results, errors

    def _search_para_pharma(self, category: str, target_date: Optional[str] = None, keyword: Optional[str] = None) -> tuple:
        """Search para-pharma.tn (PrestaShop classic theme) for new products.

        Uses the site's internal search endpoint with `search_query` param.
        Returns empty results for categories that don't exist on Para Pharma
        (all except maison/parapharmacie and keyword-driven searches).
        """
        results = []
        errors = []
        cat_slug = CATEGORIES.get(category, {}).get("para_pharma", "")
        if not cat_slug and not keyword:
            return results, errors  # No equivalent category on Para Pharma.

        search_term = keyword or cat_slug
        url = SITES["para_pharma"]["search_url"].format(keyword=quote(search_term))

        try:
            resp = self.session.get(url, timeout=self.valves.timeout_seconds)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            # PrestaShop classic theme: <li class="ajax_block_product"> containing
            # <div class="product-container">. Title in a.product-name,
            # price in .price, link on a.product-name (full URL).
            for product in soup.select("li.ajax_block_product")[:self.valves.max_results_per_site]:
                try:
                    title_el = product.select_one("a.product-name, .product-name a")
                    price_el = product.select_one(".price, .product-price .price")
                    link_el = product.select_one("a.product-name, a.product_img_link")

                    title = title_el.get_text(strip=True) if title_el else "Sans titre"
                    price = self._normalize_price(price_el.get_text(strip=True)) if price_el else "-"

                    link = ""
                    if link_el and link_el.get("href"):
                        link = str(link_el.get("href"))
                        if not link.startswith("http"):
                            link = SITES["para_pharma"]["base_url"] + link

                    if link and self._filter_by_keyword(title, keyword):
                        results.append({
                            "site": "Para Pharma",
                            "title": title[:60],
                            "price": price,
                            "city": "-",
                            "date": "",
                            "url": link
                        })
                except Exception:
                    continue
        except requests.RequestException as e:
            errors.append({"site": "Para Pharma", "error": str(e)})
        except Exception as e:
            errors.append({"site": "Para Pharma", "error": str(e)})

        return results, errors

    def _normalize_text(self, text: str) -> str:
        """Lowercase and strip accents for robust keyword matching."""
        text = text.lower()
        text = unicodedata.normalize("NFD", text)
        return "".join(c for c in text if unicodedata.category(c) != "Mn")

    def _filter_by_keyword(self, title: str, keyword: Optional[str]) -> bool:
        """Word-based keyword matching: ALL significant words must appear in title.

        Tokenizes the keyword into alphanumeric words (len >= 2), normalizes
        accents, and requires EVERY word to appear as a substring in the title.
        AND semantics avoids low-relevance matches where only one word of a
        multi-word query matches (e.g. "vélo 20" matching "Cable HDMI 20
        Métres"). The site's search engine already narrows the result set;
        this filter enforces that every query term is present.
        """
        if not keyword:
            return True
        title_norm = self._normalize_text(title)
        # Tokenize: keep alphanumeric sequences (letters + digits together).
        words = re.findall(r"[a-zà-ÿ0-9]+", self._normalize_text(keyword))
        words = [w for w in words if len(w) >= 2]
        if not words:
            return True
        return all(w in title_norm for w in words)

    async def search_ads(
        self,
        category: Optional[str] = None,
        date: Optional[str] = None,
        sites: Optional[List[str]] = None,
        keyword: Optional[str] = None,
        condition: Optional[str] = None,
    ) -> str:
        """Search Tunisian classifieds and e-commerce sites.

        Site resolution priority:
          1. Explicit `sites` (debug/override only — avoid in routine calls).
          2. `condition` ("neuf" → e-commerce, "occasion" → classifieds).
          3. Default `enabled_sites` from Valves.

        `category` is optional. When the user knows the exact product name
        (e.g. "Huawei MateBook D15"), pass `keyword` and leave `category`
        as None — it defaults to "autres" which all sites can serve.

        IMPORTANT — LINKS ARE MANDATORY:
        The returned JSON includes a `markdown_table` field with a "Lien"
        column containing clickable links to every listing. You MUST
        include this column (with working links) in any table you present
        to the user. Never drop, hide, or omit the Lien column. If you
        rebuild the table, copy the exact URL from each result's `url`
        field. Users need the links to open the listings.
        """
        # Resolve which sites to query. Explicit `sites` always wins so
        # callers can override (e.g. tests, debugging).
        if sites:
            enabled = sites
        elif condition:
            cond_lower = condition.lower().strip()
            enabled = SITE_GROUPS.get(cond_lower, self.valves.enabled_sites)
        else:
            enabled = self.valves.enabled_sites

        # Default category: "autres" is a safe catch-all that every site can
        # serve (no site-specific empty slugs). Users can override with
        # "immobilier", "multimédia", etc.
        if not category:
            category = "autres"

        # Normalize category (handle accent variations like multimedia → multimédia)
        category = CATEGORY_ALIASES.get(category.lower().strip(), category)

        all_results = []
        all_errors = []

        if "tayara" in enabled:
            results, errors = self._search_tayara(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "affare" in enabled:
            results, errors = self._search_affare(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "forsa" in enabled:
            forsa_cfg = SITES.get("forsa", {})
            if forsa_cfg.get("dead"):
                all_errors.append({"site": "Forsa", "error": "Forsa.tn n'est plus un site d'annonces (domaine en 'Coming Soon'). Ignoré."})
            else:
                results, errors = self._search_forsa(category, date, keyword)
                all_results.extend(results)
                all_errors.extend(errors)

        if "tunisie_para" in enabled:
            results, errors = self._search_tunisie_para(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "para_pharma" in enabled:
            results, errors = self._search_para_pharma(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "tunisie_annonce" in enabled:
            results, errors = self._search_tunisie_annonce(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "sparkauto" in enabled:
            results, errors = self._search_sparkauto(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "spacenet" in enabled:
            results, errors = self._search_spacenet(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "tunisianet" in enabled:
            results, errors = self._search_tunisianet(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "mytek" in enabled:
            results, errors = self._search_mytek(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "wamia" in enabled:
            results, errors = self._search_wamia(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "peaksports" in enabled:
            results, errors = self._search_peaksports(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "pharma_shop" in enabled:
            results, errors = self._search_pharma_shop(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "drest" in enabled:
            results, errors = self._search_drest(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "batam" in enabled:
            results, errors = self._search_batam(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "lamode" in enabled:
            results, errors = self._search_lamode(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "wiki" in enabled:
            results, errors = self._search_wiki(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        table = self._build_markdown_table(all_results)

        response = {
            "_instruction": (
                "OBLIGATOIRE: affichez le tableau markdown_table tel quel, "
                "y compris la colonne 'Lien' avec les liens cliquables vers "
                "chaque annonce. Ne supprimez jamais les liens."
            ),
            "query": {
                "category": category,
                "date": date,
                "keyword": keyword,
                "sites": enabled
            },
            "total_results": len(all_results),
            "results": all_results,
            "markdown_table": table
        }
        if all_errors:
            response["errors"] = all_errors

        return json.dumps(response, indent=2, ensure_ascii=False)

    async def search_by_category(
        self,
        category: str,
        max_results: Optional[int] = None
    ) -> str:
        return await self.search_ads(category=category, date=None)

    async def search_new(
        self,
        keyword: Optional[str] = None,
        category: Optional[str] = None,
    ) -> str:
        """Search new products on Tunisian e-commerce sites."""
        return await self.search_ads(category=category, keyword=keyword, condition="neuf")

    async def search_used(
        self,
        keyword: Optional[str] = None,
        category: Optional[str] = None,
    ) -> str:
        """Search used/second-hand listings on Tunisian classifieds sites."""
        return await self.search_ads(category=category, keyword=keyword, condition="occasion")

    async def search_immobilier(
        self,
        date: Optional[str] = None
    ) -> str:
        return await self.search_ads(category="immobilier", date=date)

    async def search_vehicules(
        self,
        date: Optional[str] = None
    ) -> str:
        return await self.search_ads(category="véhicules", date=date)

    async def search_multimedia(
        self,
        date: Optional[str] = None
    ) -> str:
        return await self.search_ads(category="multimédia", date=date)

    async def search_emploi(
        self,
        date: Optional[str] = None
    ) -> str:
        return await self.search_ads(category="emploi", date=date)


class Meta:
    name = "Classifieds"
    description = "Recherche les petites annonces sur les principaux sites tunisiens (Tayara, Affare, Forsa) avec résultats en tableau Markdown"
    icon_url = "https://favicon.shopeer.com/https://www.tayara.tn"
    category = "shopping"

    class Valves:
        pass
