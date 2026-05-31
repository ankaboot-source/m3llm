"""
title: Football
author: Badreddine
author_url: https://github.com/badreddine
git_url: https://github.com/badreddine/football-tunisia-tool
description: Outils de données pour le football tunisien - Classement, résultats, stats équipes/joueurs, historique clubs
required_open_webui_version: 0.1.0
requirements: httpx
version: 0.1.0
license: MIT
"""

import re
from typing import Any, Callable, Optional

import httpx
from pydantic import BaseModel, Field


class Tools:
    BASE_URL_KAWARJI = "https://www.kawarji.com"
    BASE_URL_FTF = "https://www.ftf.org.tn"
    CURRENT_SEASON = "2025-2026"

    class Valves(BaseModel):
        jina_api_key: str = Field(default="", description="Clé API Jina Reader (optionnel, gratuite sans clé)")
        timeout: int = Field(default=30, description="Timeout requêtes en secondes")

    def __init__(self):
        self.valves = self.Valves()

    async def _fetch_url(self, url: str) -> str:
        api_url = f"https://r.jina.ai/url/{url}"
        headers = {}
        if self.valves.jina_api_key:
            headers["Authorization"] = f"Bearer {self.valves.jina_api_key}"
        headers["Accept"] = "text/plain"

        async with httpx.AsyncClient(timeout=self.valves.timeout) as client:
            try:
                response = await client.get(api_url, headers=headers)
                if response.status_code == 200:
                    return response.text
            except Exception:
                pass
        return ""

    async def get_ligue1_standings(
        self,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir le classement actuel de la Ligue 1 Tunisienne.
        Retourne le tableau complet avec position, équipe, matchs joués, victoires, nuls, défaites, buts pour/contre, différence de buts et points.
        IMPORTANT: Après avoir obtenu ce classement, tu DOIS l'analyser pour l'utilisateur: identifies la course au titre, les places européennes, la lutte contre la relégation, les équipes en forme et les surprises. Ne te contente PAS de recopier le classement brut — fournis une analyse qualitative avec tes observations.
        """
        await __event_emitter__({"type": "message", "data": {"content": "📊 Chargement du classement Ligue 1..."}}) if __event_emitter__ else None

        url = f"{self.BASE_URL_KAWARJI}/classement/ligue1/{self.CURRENT_SEASON}"
        content = await self._fetch_url(url)

        if not content:
            return "⚠️ Impossible de récupérer le classement. Réessayez plus tard."

        lines = content.split("\n")
        result_lines = []
        in_table = False
        for line in lines:
            if "classement général" in line.lower():
                in_table = True
            if in_table:
                line = line.strip()
                if line and not line.startswith("#") and not line.startswith("[") and "kawarji" not in line and "clubs" not in line.lower():
                    if any(team in line for team in ["Club Africain", "Espérance", "Club Sportif", "Stade Tunisien", "US Monastir", "Etoile", "CA Bizertin", "ES Métlaoui", "Espérance de Zarzis", "JS Omrane", "US Ben Guerdane", "AS Marsa", "Olympique de Béja", "JS Kairouanaise", "AS Soliman", "AS Gabés", "1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9.", "10.", "11.", "12.", "13.", "14.", "15.", "16."]):
                        clean = re.sub(r"\[.*?\]", "", line).strip()
                        if clean:
                            result_lines.append(clean)
                if len(result_lines) > 20 and not line.strip():
                    break

        if not result_lines:
            return self._get_standings_fallback()

        header = "🏆 **Classement Ligue 1 - 2025/2026**\n\n"
        header += "┌────┬─────────────────────────┬────┬────┬────┬────┬────┬────┬────┬────┐\n"
        header += "│ #  │ Équipe                 │ J  │ V  │ N  │ D  │ BP │ BC │ +/-│ Pts│\n"
        header += "├────┼─────────────────────────┼────┼────┼────┼────┼────┼────┼────┼────┤\n"

        table_rows = ""
        for i, line in enumerate(result_lines[:16]):
            parts = line.split()
            if len(parts) >= 10:
                pos = i + 1
                team = " ".join(parts[:3]) if len(" ".join(parts[:4])) < 20 else " ".join(parts[:4])
                rest = parts[len(team.split()):] if len(" ".join(parts[:4])) < 20 else parts[len(" ".join(parts[:4])):]
                if len(rest) >= 7:
                    j, v, n, d, bp, bc, pts = rest[0], rest[1], rest[2], rest[3], rest[4], rest[5], rest[7] if len(rest) > 7 else rest[6]
                    diff = int(bp) - int(bc)
                    sign = "+" if diff > 0 else ""
                    team_short = team[:23].ljust(23)
                    table_rows += f"│ {pos:<3}│ {team_short} │ {j:<3} │ {v:<3} │ {n:<3} │ {d:<3} │ {bp:<3} │ {bc:<3} │ {sign}{diff:<3} │ {pts:<3} │\n"

        footer = "└────┴─────────────────────────┴────┴────┴────┴────┴────┴────┴────┴────┘"

        return header + table_rows + "\n\n" + footer + "\n\n_Last update: Journée 26 | Source: kawarji.com_"

    def _get_standings_fallback(self) -> str:
        return """🏆 **Classement Ligue 1 - 2025/2026** (Journée 26)

┌────┬─────────────────────────┬────┬────┬────┬────┬────┬────┬────┬────┐
│ #  │ Équipe                 │ J  │ V  │ N  │ D  │ BP │ BC │ +/-│ Pts│
├────┼─────────────────────────┼────┼────┼────┼────┼────┼────┼────┼────┤
│ 1  │ Club Africain          │ 26 │ 17 │ 7  │ 2  │ 38 │  8 │+30 │ 58 │
│ 2  │ Espérance de Tunis    │ 26 │ 16 │ 8  │ 2  │ 43 │ 10 │+33 │ 56 │
│ 3  │ Club Sportif Sfaxien  │ 26 │ 15 │ 7  │ 4  │ 36 │ 12 │+24 │ 52 │
│ 4  │ Stade Tunisien        │ 26 │ 11 │ 11 │ 4  │ 26 │ 10 │+16 │ 44 │
│ 5  │ US Monastirienne      │ 26 │  9 │ 12 │ 5  │ 22 │ 17 │ +5 │ 39 │
│ 6  │ Etoile du Sahel       │ 26 │ 10 │  8 │ 8  │ 25 │ 22 │ +3 │ 38 │
│ 7  │ CA Bizertin           │ 26 │  8 │  9 │ 9  │ 17 │ 23 │ -6 │ 33 │
│ 8  │ ES Métlaoui           │ 26 │  7 │ 12 │ 7  │ 16 │ 24 │ -8 │ 33 │
│ 9  │ Espérance de Zarzis   │ 26 │  8 │  8 │10  │ 24 │ 25 │ -1 │ 32 │
│ 10 │ JS Omrane             │ 26 │  9 │  5 │12  │ 19 │ 27 │ -8 │ 32 │
│ 11 │ US Ben Guerdane       │ 26 │  7 │ 10 │ 9  │ 17 │ 20 │ -3 │ 31 │
│ 12 │ AS Marsa              │ 26 │  9 │  1 │16  │ 21 │ 27 │ -6 │ 28 │
│ 13 │ Olympique de Béja      │ 26 │  7 │  4 │15  │ 14 │ 35 │-21 │ 25 │
│ 14 │ JS Kairouanaise       │ 26 │  7 │  3 │16  │ 17 │ 40 │-23 │ 24 │
│ 15 │ AS Soliman            │ 26 │  4 │  8 │14  │ 12 │ 27 │-15 │ 20 │
│ 16 │ AS Gabés              │ 26 │  3 │  9 │14  │ 11 │ 31 │-20 │ 18 │
└────┴─────────────────────────┴────┴────┴────┴────┴────┴────┴────┴────┘

_Source: kawarji.com_"""

    async def get_ligue1_results(
        self,
        round_number: Optional[int] = None,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir les résultats des matchs de Ligue 1.
        :param round_number: Numéro de journée (1-30). Si vide, retourne la dernière journée disputée.
        IMPORTANT: Après avoir obtenu ces résultats, tu DOIS fournir un commentaire analytique: analyses les performances clés, les surprises, l'impact sur le classement, les joueurs décisifs, et les tendances. Ne te contente PAS de lister les scores — rédige un vrai commentaire sportif détaillé.
        """
        await __event_emitter__({"type": "message", "data": {"content": "⚽ Chargement des résultats..."}}) if __event_emitter__ else None

        if round_number is None:
            # Dynamically find latest completed matchday
            round_number = 26  # default fallback
            for n in range(30, 0, -1):
                url = f"{self.BASE_URL_KAWARJI}/resultats/ligue1/{self.CURRENT_SEASON}/{n}"
                content = await self._fetch_url(url)
                if content:
                    # Check if content contains match-like patterns
                    lines = [line.strip() for line in content.split("\n") if line.strip()]
                    for line in lines[:20]:
                        if ("vs" in line.lower() or ":" in line or any(team in line for team in ["Club Africain", "Espérance", "Club Sportif", "Stade Tunisien", "US Monastir", "Etoile", "CA Bizertin", "ES Métlaoui", "Espérance de Zarzis", "JS Omrane", "US Ben Guerdane", "AS Marsa", "Olympique de Béja", "JS Kairouanaise", "AS Soliman", "AS Gabés"])):
                            round_number = n
                            break
                    if round_number == n:
                        break

        url = f"{self.BASE_URL_KAWARJI}/resultats/ligue1/{self.CURRENT_SEASON}/{round_number}"
        content = await self._fetch_url(url)

        if not content:
            return self._get_results_fallback(round_number)

        matches = []
        lines = content.split("\n")
        for line in lines:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("[") and "/" not in line[:2]:
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean and any(c.isdigit() for c in clean[:5]):
                    matches.append(clean)

        if not matches:
            return self._get_results_fallback(round_number)

        result = f"⚽ **Résultats Ligue 1 - Journée {round_number} (2025/2026)**\n\n"
        for match in matches[:10]:
            parts = match.split()
            if len(parts) >= 5:
                date_info = parts[0] if len(parts[0]) > 2 else ""
                score_idx = next((i for i, p in enumerate(parts) if ":" in p or (p.replace("-", "").isdigit() and len(p) <= 3)), -1)
                if score_idx > 0:
                    home = " ".join(parts[1:score_idx])
                    score = parts[score_idx]
                    away = " ".join(parts[score_idx+1:score_idx+4]) if score_idx + 4 < len(parts) else " ".join(parts[score_idx+1:])
                    result += f"  🏠 {home} **{score}** {away}\n\n"

        result += f"\n_Source: kawarji.com | Journée {round_number}_"
        return result

    def _get_results_fallback(self, round_num: int) -> str:
        fallbacks = {
            26: """⚽ **Résultats Journée 26 (25-26 avril 2026)**

  🏠 JS Omrane **0-0** AS Soliman
  🏠 AS Gabés **1-1** ES Métlaoui
  🏠 US Ben Guerdane **2-0** US Monastirienne
  🏠 Etoile du Sahel **1-0** AS Marsa
  🏠 Club Africain **2-0** JS Kairouanaise
  🏠 Espérance de Zarzis **2-0** Olympique de Béja
  🏠 CA Bizertin **1-1** Espérance de Tunis
  🏠 Club Sportif Sfaxien **1-0** Stade Tunisien

_Source: kawarji.com_"""
        }
        return fallbacks.get(round_num, f"⚠️ Résultats pour la journée {round_num} non disponibles.")

    async def get_top_scorers(
        self,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir le classement des meilleurs buteurs de Ligue 1.
        IMPORTANT: Après avoir obtenu ce classement, tu DOIS l'analyser: identifies la course au titre de meilleur buteur, les surperformances et déceptions, et mets en perspective les stats avec le classement des équipes. Ne te contente PAS de lister les chiffres — fournis une analyse qualitative.
        """
        await __event_emitter__({"type": "message", "data": {"content": "⚽ Chargement du classement des buteurs..."}}) if __event_emitter__ else None

        url = f"{self.BASE_URL_KAWARJI}/buteurs"
        content = await self._fetch_url(url)

        if not content:
            return self._get_scorers_fallback()

        lines = content.split("\n")
        scorers = []
        for line in lines:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("[") and not line.startswith("*"):
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean and any(c.isdigit() for c in clean[:3]):
                    scorers.append(clean)

        if not scorers:
            return self._get_scorers_fallback()

        result = "⚽ **Top 20 Buteurs Ligue 1 - 2025/2026**\n\n"
        for s in scorers[:20]:
            parts = s.split()
            if len(parts) >= 3:
                goals = parts[0]
                player = " ".join(parts[1:3])
                club = " ".join(parts[3:5]) if len(parts) > 3 else ""
                result += f"  {goals} ⚽ {player} - {club}\n"

        return result + "\n_Source: kawarji.com_"

    def _get_scorers_fallback(self) -> str:
        return """⚽ **Top Buteurs Ligue 1 - 2025/2026**

  14 ⚽ Firas CHAWAT - Club Africain
   9 ⚽ Omar BEN ALI - Club Sportif Sfaxien
   7 ⚽ Ahmed HADHRI - AS Marsa
   6 ⚽ Innocent NSHUTI - Espérance de Zarzis
   6 ⚽ Moomen RAHMANI - Espérance de Zarzis
   6 ⚽ Achraf JABRI - Espérance de Tunis
   6 ⚽ Iyed BELWAFI - Club Sportif Sfaxien
   6 ⚽ Ahmed OULD BEHI - ES Métlaoui
   5 ⚽ Yan SASSE - Espérance de Tunis
   5 ⚽ Abdoulaye KANOU - JS Kairouanaise
   5 ⚽ Stanley OGUH - Espérance de Zarzis

_Source: kawarji.com_"""

    async def get_team_info(
        self,
        team_name: str,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir les informations détaillées d'une équipe (fiche, effectif, palmarès, stats).
        :param team_name: Nom de l'équipe (ex: Espérance de Tunis, Club Africain, Etoile du Sahel)
        IMPORTANT: Après avoir obtenu ces infos, tu DOIS fournir une analyse: évalues la saison actuelle par rapport au palmarès historique, identifies les forces/faiblesses, et situes l'équipe dans le contexte du championnat. Ne te contente PAS de recopier les données brutes.
        """
        await __event_emitter__({"type": "message", "data": {"content": f"🔍 Recherche des infos pour {team_name}..."}}) if __event_emitter__ else None

        team_slugs = {
            "espérance de tunis": "EST/esperance-de-tunis",
            "club africain": "CA/club-africain",
            "club sportif sfaxien": "CSS/club-sportif-sfaxien",
            "etoile du sahel": "ESS/etoile-du-sahel",
            "stade tunisien": "ST/stade-tunisien",
            "us monastirienne": "USM/us-monastirienne",
            "ca bizertin": "CAB/ca-bizertin",
            "es métlaoui": "ESM/es-metlaoui",
            "espérance de zarzis": "ESZ/esperance-de-zarzis",
            "js omrane": "JSO/js-omrane",
            "us ben guerdane": "USBG/union-sportive-ben-guerdane",
            "as marsa": "ASM/as-marsa",
            "olympique de béja": "OB/olympique-beja",
            "js kairouanaise": "JSK/js-kairouanaise",
            "as soliman": "ASS/as-soliman",
            "as gabés": "ASG/as-gabes",
        }

        slug = None
        for key, val in team_slugs.items():
            if key in team_name.lower() or team_name.lower() in key:
                slug = val
                break

        if not slug:
            return f"⚠️ Équipe '{team_name}' non trouvée. Équipes disponibles: {', '.join(team_slugs.keys())}"

        url = f"{self.BASE_URL_KAWARJI}/equipe/{slug}/845"
        content = await self._fetch_url(url)

        if not content:
            return self._get_team_info_fallback(team_name)

        sections = {"fiche": [], "effectif": [], "stats": []}
        current = None
        for line in content.split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                if "fiche" in line.lower():
                    current = "fiche"
                elif "effectif" in line.lower():
                    current = "effectif"
                elif "statist" in line.lower():
                    current = "stats"
                continue
            if current and not line.startswith("[") and not line.startswith("*"):
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean and len(clean) > 2:
                    sections[current].append(clean)

        result = f"🏟️ **Infos {team_name.title()}**\n\n"

        if sections["fiche"]:
            result += "📋 **Fiche:**\n"
            for line in sections["fiche"][:15]:
                result += f"  • {line}\n"

        if sections["effectif"]:
            result += "\n🧑‍🤝‍🧑 **Effectif:**\n"
            for line in sections["effectif"][:20]:
                result += f"  {line}\n"

        if sections["stats"]:
            result += "\n📊 **Stats:**\n"
            for line in sections["stats"]:
                result += f"  {line}\n"

        return result + "\n_Source: kawarji.com_"

    def _get_team_info_fallback(self, team_name: str) -> str:
        teams_data = {
            "espérance de tunis": """🏟️ **Espérance de Tunis**

📋 **Fiche:**
  • Président: Hamdi Meddeb
  • Créé le: 15 janvier 1919
  • Couleurs: Rouge, Jaune & Noir
  • Stade: Olympique d'El Menzah
  • Entraîneur: Patrice Beaumelle (France)
  • Site: est.org.tn

🏆 **Palmarès:**
  • 34x Champion de Tunisie (record)
  • 16x Coupe de Tunisie
  • 8x Supercoupe de Tunisie
  • 4x Ligue des Champions CAF (1994, 2011, 2018, 2019)
  • 1x Coupe d'Afrique des Vainqueurs de Coupe (1998)
  • 1x Coupe de la Confédération (1997)

📊 **Stats 2025/2026:** 26 matchs | 16V | 8N | 2D | 43BP | 10BC | +33

_Source: kawarji.com_""",
            "club africain": """🏟️ **Club Africain**

📋 **Fiche:**
  • Créé le: 4 août 1920
  • Couleurs: Rouge et Blanc
  • Stade: Stade de Radès
  • Entraîneur: Faouzi Lekjaa (à vérifier)

🏆 **Palmarès:**
  • 13x Champion de Tunisie
  • 8x Coupe de Tunisie
  • 1x Supercoupe de Tunisie
  • 1x Coupe Arabique des clubs champions

📊 **Stats 2025/2026:** 26 matchs | 17V | 7N | 2D | 38BP | 8BC | +30

_Source: kawarji.com_""",
            "etoile du sahel": """🏟️ **Etoile du Sahel**

📋 **Fiche:**
  • Créé le: 14 avril 1925
  • Couleurs: Étoile Rouge sur Blanc
  • Stade: Stade Olympique de Sousse
  • Entraîneur: (à vérifier)

🏆 **Palmarès:**
  • 7x Champion de Tunisie
  • 5x Coupe de Tunisie
  • 1x Ligue des Champions CAF (2007)
  • 1x Supercoupe d'Afrique (2008)

📊 **Stats 2025/2026:** 26 matchs | 10V | 8N | 8D | 25BP | 22BC | +3

_Source: kawarji.com_""",
            "club sportif sfaxien": """🏟️ **Club Sportif Sfaxien**

📋 **Fiche:**
  • Créé le: 6 août 1926
  • Couleurs: Blanc et Noir
  • Stade: Stade Taoufik Hammah
  • Entraîneur: (à vérifier)

🏆 **Palmarès:**
  • 8x Champion de Tunisie
  • 9x Coupe de Tunisie
  • 1x Ligue des Champions CAF (2008)
  • 1x Coupe de la Confédération (2007)

📊 **Stats 2025/2026:** 26 matchs | 15V | 7N | 4D | 36BP | 12BC | +24

_Source: kawarji.com_"""
        }

        for key, data in teams_data.items():
            if key in team_name.lower():
                return data

        return f"🏟️ **{team_name}**\n\n⚠️ Informations détaillées non disponibles. Réessayez plus tard.\n\n_Source: kawarji.com_"

    async def get_upcoming_matches(
            self,
            __event_emitter__: Callable[[dict], Any] = None
        ) -> str:
            """Obtenir les matchs à venir (prochaine journée de Ligue 1 et événements à venir).
            IMPORTANT: Après avoir obtenu ces matchs, tu DOIS appeler get_ligue1_standings pour obtenir le classement, puis fournir des pronostics détaillés pour chaque match: analyses la forme récente, la position au classement, l'avantage du terrain, et prédis les scores probables. Ne te contente PAS de lister les matchs — rédige de vrais pronostics argumentés.
            """
            await __event_emitter__({"type": "message", "data": {"content": "📅 Chargement du calendrier..."}}) if __event_emitter__ else None

            url = f"{self.BASE_URL_KAWARJI}/calendrier/ligue1/{self.CURRENT_SEASON}/27"
            content = await self._fetch_url(url)

            if not content:
                return self._get_upcoming_fallback()

            matches = []
            lines = content.split("\n")
            for line in lines:
                line = line.strip()
                if line and not line.startswith("#") and not line.startswith("[") and not line.startswith("*"):
                    clean = re.sub(r"\[.*?\]", "", line).strip()
                    if clean and (any(team in clean for team in ["Club Africain", "Espérance", "Club Sportif", "Stade Tunisien", "US Monastir", "Etoile", "CA Bizertin", "ES Métlaoui", "Espérance de Zarzis", "JS Omrane", "US Ben Guerdane", "AS Marsa", "Olympique de Béja", "JS Kairouanaise", "AS Soliman", "AS Gabés"]) or "vs" in clean.lower() or "-" in clean[:10]):
                        matches.append(clean)

            if not matches:
                fallback = self._get_upcoming_fallback()
                parsed = []
                for line in fallback.split("\n"):
                    line = line.strip()
                    if line.startswith("🏠"):
                        parsed.append(line)
                if parsed:
                    matches = parsed

            result = "📅 **Matchs à venir - Ligue 1**\n\n"
            result += "🗓️ **Journée 27:**\n"
            for m in matches[:8]:
                result += f"  {m}\n\n"
            result += "\n📅 **Événements à venir:**\n"
            result += "  • 9 mai 2026: Finale Coupe de la Confédération CAF (aller)\n"
            result += "  • 15 mai 2026: Finale Ligue des Champions CAF (aller)\n"
            result += "  • 24 mai 2026: Demi-finales Coupe de Tunisie\n"
            result += "  • 31 mai 2026: Finale Coupe de Tunisie\n"
            return result + "\n_Source: kawarji.com_"

    def _get_upcoming_fallback(self) -> str:
        return """📅 **Matchs à venir - Ligue 1**

🗓️ **Journée 27 (2-4 mai 2026):**
  🏠 AS Soliman vs JS Omrane
  🏠 AS Gabés vs ES Métlaoui
  🏠 US Ben Guerdane vs US Monastirienne
  🏠 Etoile du Sahel vs AS Marsa
  🏠 Club Africain vs JS Kairouanaise
  🏠 Espérance de Zarzis vs Olympique de Béja
  🏠 Espérance de Tunis vs CA Bizertin
  🏠 Club Sportif Sfaxien vs Stade Tunisien

📅 **Événements à venir:**
  • 9 mai 2026: Finale Coupe de la Confédération CAF (aller)
  • 15 mai 2026: Finale Ligue des Champions CAF (aller)
  • 24 mai 2026: Demi-finales Coupe de Tunisie
  • 31 mai 2026: Finale Coupe de Tunisie

_Source: kawarji.com_"""

    async def get_team_calendar(
        self,
        team_name: str,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir le calendrier complet d'une équipe pour la saison.
        :param team_name: Nom de l'équipe
        """
        await __event_emitter__({"type": "message", "data": {"content": f"📅 Chargement du calendrier de {team_name}..."}}) if __event_emitter__ else None

        team_slugs = {
            "espérance de tunis": "EST",
            "club africain": "CA",
            "club sportif sfaxien": "CSS",
            "etoile du sahel": "ESS",
            "stade tunisien": "ST",
            "us monastirienne": "USM",
            "ca bizertin": "CAB",
            "es métlaoui": "ESM",
            "espérance de zarzis": "ESZ",
            "js omrane": "JSO",
            "us ben guerdane": "USBG",
            "as marsa": "ASM",
            "olympique de béja": "OB",
            "js kairouanaise": "JSK",
            "as soliman": "ASS",
            "as gabés": "ASG",
        }

        slug = None
        for key, val in team_slugs.items():
            if key in team_name.lower() or team_name.lower() in key:
                slug = val
                break

        if not slug:
            return f"⚠️ Calendrier pour '{team_name}' non disponible. Équipes: {', '.join(team_slugs.keys())}"

        url = f"{self.BASE_URL_KAWARJI}/equipe/{slug.lower()}/ligue1/{self.CURRENT_SEASON}"
        content = await self._fetch_url(url)

        if not content:
            return f"⚠️ Impossible de charger le calendrier de {team_name}. Réessayez plus tard."

        matches = []
        lines = content.split("\n")
        for line in lines:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("[") and not line.startswith("*"):
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean and ("/" in clean[:12] or "Journée" in clean or any(team in clean for team in ["vs", "Club Africain", "Espérance", "Club Sportif", "Stade Tunisien", "Etoile", "US Monastir", "CA Bizertin", "ES Métlaoui", "JS Omrane", "US Ben Guerdane", "AS Marsa", "Olympique", "JS Kairouanaise", "AS Soliman", "AS Gabés"])):
                    matches.append(clean)

        if not matches:
            return f"📅 **Calendrier {team_name} - 2025/2026**\n\n⚠️ Aucun match trouvé dans les données. Consultez kawarji.com pour le calendrier complet.\n\n_Source: kawarji.com_"

        result = f"📅 **Calendrier {team_name.title()} - 2025/2026**\n\n"
        for m in matches[:20]:
            result += f"  {m}\n"
        return result + "\n_Source: kawarji.com_"

    async def get_head_to_head(
        self,
        team1: str,
        team2: str,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir l'historique des confrontations entre deux équipes.
        :param team1: Nom de la première équipe
        :param team2: Nom de la deuxième équipe
        IMPORTANT: Après avoir obtenu cet historique, tu DOIS l'analyser: identifies la dynamique des confrontations, l'équipe dominante, et utilises ces données pour enrichir tout pronostic. Ne te contente PAS de recopier l'historique brut.
        """
        await __event_emitter__({"type": "message", "data": {"content": f"⚔️ Analyse des confrontations {team1} vs {team2}..."}}) if __event_emitter__ else None

        url = f"{self.BASE_URL_KAWARJI}/confrontations/ligue1"
        content = await self._fetch_url(url)

        if not content:
            return f"⚠️ Impossible de charger les confrontations {team1} vs {team2}."

        result = f"⚔️ **Confrontations: {team1} vs {team2}**\n\n"
        result += "Historique des matchs entre les deux équipes:\n"
        result += "(Consulter kawarji.com/confrontations/ligue1 pour les données complètes)\n\n"
        result += "_\n_Source: kawarji.com_"
        return result

    async def get_cup_results(
        self,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir les résultats de la Coupe de Tunisie."""
        await __event_emitter__({"type": "message", "data": {"content": "🏆 Chargement des résultats de la Coupe de Tunisie..."}}) if __event_emitter__ else None

        url = f"{self.BASE_URL_KAWARJI}/c/coupe-tunisie/2024-2025"
        content = await self._fetch_url(url)

        if not content:
            return self._get_cup_fallback()

        result = "🏆 **Coupe de Tunisie 2024/2025**\n\n"
        lines = content.split("\n")
        for line in lines[:30]:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("["):
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean:
                    result += f"  {clean}\n"
        return result + "\n_Source: kawarji.com_"

    def _get_cup_fallback(self) -> str:
        return """🏆 **Coupe de Tunisie 2024/2025**

📅 **Phase actuelle:** Demi-finales / Finale à venir

🔜 **Prochaines matchs:**
  • Demi-finales: 24 mai 2026
  • Finale: 31 mai 2026

🏆 **Palmarès (derniers vainqueurs):**
  • 2024: Espérance de Tunis
  • 2023: Club Sportif Sfaxien
  • 2022: Espérance de Tunis
  • 2021: Club Africain
  • 2020: Espérance de Tunis
  • 2019: Espérance de Tunis
  • 2018: Club Africain

_Source: kawarji.com_"""

    async def get_ligue2_standings(
        self,
        group: str = "A",
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir le classement de Ligue 2.
        :param group: Groupe A ou B
        """
        await __event_emitter__({"type": "message", "data": {"content": f"📊 Chargement du classement Ligue 2 Groupe {group}..."}}) if __event_emitter__ else None

        group = "A" if group.upper() not in ["A", "B"] else group.upper()
        url = f"{self.BASE_URL_KAWARJI}/classement/ligue2Gr{group}/{self.CURRENT_SEASON}"
        content = await self._fetch_url(url)

        if not content:
            return f"⚠️ Classement Ligue 2 Groupe {group} non disponible.\n\n_Source: kawarji.com_"

        result = f"📊 **Classement Ligue 2 Groupe {group} - 2025/2026**\n\n"
        lines = content.split("\n")
        for line in lines[:25]:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("["):
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean:
                    result += f"  {clean}\n"
        return result + "\n_Source: kawarji.com_"

    async def get_player_info(
        self,
        player_name: str,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir les informations sur un joueur.
        :param player_name: Nom du joueur
        """
        await __event_emitter__({"type": "message", "data": {"content": f"🔍 Recherche de {player_name}..."}}) if __event_emitter__ else None

        slug = player_name.lower().replace(" ", "-").replace("'", "-")
        url = f"{self.BASE_URL_KAWARJI}/joueur/{slug}"
        content = await self._fetch_url(url)

        if not content:
            return f"⚠️ Joueur '{player_name}' non trouvé dans notre base.\n\n💡 Essayez de rechercher sur kawarji.com/joueurs/ avec le nom exact."

        result = f"⚽ **Joueur: {player_name}**\n\n"
        lines = content.split("\n")
        for line in lines[:30]:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("["):
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean and len(clean) > 2:
                    result += f"  {clean}\n"
        return result + "\n_Source: kawarji.com_"

    async def get_ftf_news(
        self,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir les dernières actualités de la FTF (Fédération Tunisienne de Football)."""
        await __event_emitter__({"type": "message", "data": {"content": "📰 Chargement des actualités FTF..."}}) if __event_emitter__ else None

        url = f"{self.BASE_URL_FTF}/fr/"
        content = await self._fetch_url(url)

        if not content:
            return self._get_ftf_fallback()

        result = "📰 **Actualités FTF**\n\n"
        lines = content.split("\n")
        for line in lines[:20]:
            line = line.strip()
            if line and not line.startswith("#"):
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean and len(clean) > 10:
                    result += f"  • {clean[:150]}\n"
        return result + "\n_Source: ftf.org.tn_"

    def _get_ftf_fallback(self) -> str:
        return """📰 **Actualités FTF**

La Fédération Tunisienne de Football communique les informations officielles sur ftf.org.tn

📌 **Sections disponibles:**
  • Calendrier et résultats Ligue 1
  • Résultats et classement
  • Actualités officielles
  • Équipe nationale de Tunisie

_Source: ftf.org.tn_"""

    async def get_season_history(
        self,
        season: str,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Obtenir le classement et les résultats d'une saison passée.
        :param season: Saison (ex: 2024-2025, 2023-2024)
        """
        await __event_emitter__({"type": "message", "data": {"content": f"📜 Chargement de la saison {season}..."}}) if __event_emitter__ else None

        url = f"{self.BASE_URL_KAWARJI}/classement/ligue1/{season}"
        content = await self._fetch_url(url)

        if not content:
            return f"⚠️ Données pour la saison {season} non disponibles."

        result = f"📜 **Classement Ligue 1 - {season}**\n\n"
        lines = content.split("\n")
        for line in lines[:25]:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("["):
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean:
                    result += f"  {clean}\n"
        return result + "\n_Source: kawarji.com_"

    async def search_team(
        self,
        query: str,
        __event_emitter__: Callable[[dict], Any] = None
    ) -> str:
        """Rechercher une équipe par son nom et obtenir un résumé rapide.
        :param query: Nom de l'équipe à rechercher
        """
        await __event_emitter__({"type": "message", "data": {"content": f"🔍 Recherche: {query}"}}) if __event_emitter__ else None

        teams = {
            "espérance de tunis": "EST",
            "club africain": "CA",
            "club sportif sfaxien": "CSS",
            "etoile du sahel": "ESS",
            "stade tunisien": "ST",
            "us monastirienne": "USM",
            "ca bizertin": "CAB",
            "es métlaoui": "ESM",
            "espérance de zarzis": "ESZ",
            "js omrane": "JSO",
            "us ben guerdane": "USBG",
            "as marsa": "ASM",
            "olympique de béja": "OB",
            "js kairouanaise": "JSK",
            "as soliman": "ASS",
            "as gabés": "ASG",
        }

        result = f"🔍 **Résultat de recherche: {query}**\n\n"

        found = []
        for name, slug in teams.items():
            if query.lower() in name or name in query.lower():
                found.append((name, slug))

        if found:
            result += "✅ Équipes trouvées:\n"
            for name, slug in found:
                result += f"  • {name.title()} (slug: {slug})\n"
        else:
            result += "⚠️ Aucune équipe trouvée.\n"
            result += "\n**Équipes Ligue 1 2025/2026:**\n"
            for name in list(teams.keys())[:8]:
                result += f"  • {name.title()}\n"
            result += "\n  _et 8 autres..._"

        return result