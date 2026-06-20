"""
title: Classifieds
author: Badreddine
description: Recherche les petites annonces sur les principaux sites tunisiens (Tayara, Affare, Forsa) par catégorie et date avec affichage en tableau Markdown
requirements: requests, beautifulsoup4
version: 1.0.0
"""

import json
import re
from datetime import datetime, timedelta
from typing import Optional, List, Dict
from pydantic import BaseModel, Field
import requests
from bs4 import BeautifulSoup


CATEGORIES = {
    "immobilier": {
        "tayara": "immobilier",
        "affare": "immobilier",
        "forsa": "immobilier",
        "tunisie_annonce": "AnnoncesImmobilier.asp"
    },
    "véhicules": {
        "tayara": "véhicules",
        "affare": "voiture-neuve-occassion-prix-tayara-a-vendre",
        "forsa": "vehicules",
        "tunisie_annonce": "AnnoncesAuto.asp"
    },
    "multimédia": {
        "tayara": "informatique-et-multimedias",
        "affare": "multimedia-high-tech-a-vendre",
        "forsa": "multimedia",
        "tunisie_annonce": "AnnoncesInformatique.asp"
    },
    "maison": {
        "tayara": "pour-la-maison-et-jardin",
        "affare": "equipements-maison-a-vendre",
        "forsa": "pour-la-maison",
        "tunisie_annonce": "AnnoncesElectromenager.asp"
    },
    "mode": {
        "tayara": "habillement-et-bien-etre",
        "affare": "vetements-objets-a-vendre",
        "forsa": "mode",
        # Tunisie Annonce has no equivalent category.
        "tunisie_annonce": ""
    },
    "emploi": {
        "tayara": "emploi-et-services",
        "affare": "emploi-formation-service",
        "forsa": "emploi",
        "tunisie_annonce": "AnnoncesEmploi.asp"
    },
    "loisirs": {
        "tayara": "loisirs-et-divertissement",
        "affare": "loisir",
        "forsa": "loisirs",
        # Tunisie Annonce has no equivalent category.
        "tunisie_annonce": ""
    },
    "autres": {
        "tayara": "autres",
        "affare": "autres",
        "forsa": "autres",
        "tunisie_annonce": "AnnoncesAffaire.asp"
    }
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
        "date_filter": ""
    },
    "tunisie_annonce": {
        "name": "Tunisie Annonce",
        # HTTPS (443) is down on this host; only HTTP (80) responds.
        "base_url": "http://www.tunisie-annonce.com",
        "search_url": "http://www.tunisie-annonce.com/{category}",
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
            # forsa.tn domain no longer resolves (dead); excluded from defaults.
            default=["tayara", "affare", "tunisie_annonce"],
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
            link = f"[Voir]({url})"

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
            href_map = {}
            for href in re.findall(r'href="(/item/[^"]+)"', resp.text):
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
        cat_slug = CATEGORIES.get(category, {}).get("tunisie_annonce", "autres")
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
                    link = href if href.startswith("http") else SITES["tunisie_annonce"]["base_url"] + "/" + href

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

    def _filter_by_keyword(self, title: str, keyword: Optional[str]) -> bool:
        if not keyword:
            return True
        title_lower = title.lower()
        keyword_lower = keyword.lower()
        return keyword_lower in title_lower

    async def search_ads(
        self,
        category: str = "immobilier",
        date: Optional[str] = None,
        sites: Optional[List[str]] = None,
        keyword: Optional[str] = None
    ) -> str:
        enabled = sites or self.valves.enabled_sites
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
            results, errors = self._search_forsa(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        if "tunisie_annonce" in enabled:
            results, errors = self._search_tunisie_annonce(category, date, keyword)
            all_results.extend(results)
            all_errors.extend(errors)

        table = self._build_markdown_table(all_results)

        response = {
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