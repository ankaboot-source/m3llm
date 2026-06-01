"""
title: Football
author: Badreddine
author_url: https://github.com/badreddine
git_url: https://github.com/badreddine/football-tunisia-tool
description: Outils de données pour le football tunisien - Classement, résultats, stats équipes/joueurs, historique clubs
required_open_webui_version: 0.1.0
requirements: httpx, curl_cffi
version: 0.1.0
license: MIT
"""

import re
import logging
from typing import Any, Callable, Optional

import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class Tools:
    BASE_URL_KAWARJI = "https://www.kawarji.com"
    BASE_URL_FTF = "https://www.ftf.org.tn"
    CURRENT_SEASON = "2025-2026"
    LIGUE1_TEAMS = (
        "Club Africain", "Espérance", "Club Sportif", "Stade Tunisien",
        "US Monastir", "Etoile", "CA Bizertin", "ES Métlaoui",
        "Espérance de Zarzis", "JS Omrane", "US Ben Guerdane", "AS Marsa",
        "Olympique de Béja", "JS Kairouanaise", "AS Soliman", "AS Gabés",
    )

    class Valves(BaseModel):
        jina_api_key: str = Field(default="", description="Clé API Jina Reader (optionnel, gratuite sans clé)")
        timeout: int = Field(default=30, description="Timeout requêtes en secondes")

    def __init__(self):
        self.valves = self.Valves()

    async def _fetch_url(self, url: str, retries: int = 2) -> str:
        """Fetch a URL using multiple strategies: curl_cffi (Chrome impersonation) → Jina reader proxy."""
        # Strategy 1: Direct fetch with curl_cffi (Chrome impersonation for anti-bot)
        try:
            from curl_cffi import requests as curl_requests
            for attempt in range(retries + 1):
                try:
                    resp = curl_requests.get(
                        url,
                        impersonate="chrome",
                        timeout=self.valves.timeout,
                    )
                    if resp.status_code == 200:
                        return resp.text
                except Exception as e:
                    if attempt == retries:
                        logger.warning(f"[football] curl_cffi failed after {retries + 1} attempts: {url} — {e}")
        except ImportError:
            logger.info("[football] curl_cffi not installed, falling back to Jina reader")

        # Strategy 2: Jina reader proxy
        api_url = f"https://r.jina.ai/url/{url}"
        headers = {}
        if self.valves.jina_api_key:
            headers["Authorization"] = f"Bearer {self.valves.jina_api_key}"
        headers["Accept"] = "text/plain"

        for attempt in range(retries + 1):
            async with httpx.AsyncClient(timeout=self.valves.timeout) as client:
                try:
                    response = await client.get(api_url, headers=headers)
                    if response.status_code == 200:
                        return response.text
                except Exception as e:
                    if attempt == retries:
                        logger.warning(f"[football] Jina reader failed after {retries + 1} attempts: {url} — {e}")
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
                    if any(team in line for team in self.LIGUE1_TEAMS + ("1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9.", "10.", "11.", "12.", "13.", "14.", "15.", "16.")):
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
        return """🏆 **Classement Ligue 1 - 2025/2026**

⚠️ Les données du classement ne sont pas disponibles pour le moment. Veuillez réessayer plus tard ou consulter directement kawarji.com.

_Source: kawarji.com_"""

    async def _detect_latest_round(self) -> int:
        """Auto-détecte la dernière journée disputée en testant les rounds 30→1."""
        for n in range(30, 0, -1):
            url = f"{self.BASE_URL_KAWARJI}/resultats/ligue1/{self.CURRENT_SEASON}/{n}"
            content = await self._fetch_url(url)
            if content:
                lines = [line.strip() for line in content.split("\n") if line.strip()]
                for line in lines[:30]:
                    # Look for score patterns like "1-0", "2:1", "0 - 0" etc.
                    if re.search(r"\d+\s*[-:]\s*\d+", line):
                        return n
        return 0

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
            round_number = await self._detect_latest_round()

        if round_number == 0:
            return "⚠️ Impossible de détecter la dernière journée. Veuillez réessayer plus tard.\n\n💡 Essayez `get_ligue1_results(30)` pour la journée 30.\n\n_Source: kawarji.com_"

        url = f"{self.BASE_URL_KAWARJI}/resultats/ligue1/{self.CURRENT_SEASON}/{round_number}"
        content = await self._fetch_url(url)

        if not content:
            return self._get_results_unavailable(round_number)

        matches = []
        lines = content.split("\n")
        for line in lines:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("[") and "/" not in line[:2]:
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean and any(c.isdigit() for c in clean[:5]):
                    matches.append(clean)

        if not matches:
            return self._get_results_unavailable(round_number)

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

    def _get_results_unavailable(self, round_num: int) -> str:
        return f"⚠️ Résultats de la journée {round_num} non disponibles. Veuillez réessayer plus tard ou consulter directement kawarji.com/resultats/ligue1/{self.CURRENT_SEASON}/{round_num}\n\n_Source: kawarji.com_"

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

⚠️ Les données des buteurs ne sont pas disponibles pour le moment. Veuillez réessayer plus tard ou consulter kawarji.com.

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
        return f"🏟️ **{team_name}**\n\n⚠️ Informations détaillées non disponibles. Veuillez réessayer plus tard ou consulter directement kawarji.com.\n\n_Source: kawarji.com_"

    async def get_upcoming_matches(
            self,
            __event_emitter__: Callable[[dict], Any] = None
        ) -> str:
            """Obtenir les matchs à venir (prochaine journée de Ligue 1 et événements à venir).
            IMPORTANT: Après avoir obtenu ces matchs, tu DOIS appeler get_ligue1_standings pour obtenir le classement, puis fournir des pronostics détaillés pour chaque match: analyses la forme récente, la position au classement, l'avantage du terrain, et prédis les scores probables. Ne te contente PAS de lister les matchs — rédige de vrais pronostics argumentés.
            """
            await __event_emitter__({"type": "message", "data": {"content": "📅 Chargement du calendrier..."}}) if __event_emitter__ else None

            latest_round = await self._detect_latest_round()
            next_round = min(latest_round + 1, 30)

            url = f"{self.BASE_URL_KAWARJI}/calendrier/ligue1/{self.CURRENT_SEASON}/{next_round}"
            content = await self._fetch_url(url)

            if not content:
                return self._get_upcoming_fallback(next_round)

            matches = []
            lines = content.split("\n")
            for line in lines:
                line = line.strip()
                if line and not line.startswith("#") and not line.startswith("[") and not line.startswith("*"):
                    clean = re.sub(r"\[.*?\]", "", line).strip()
                    if clean and (any(team in clean for team in self.LIGUE1_TEAMS) or "vs" in clean.lower() or "-" in clean[:10]):
                        matches.append(clean)

            if not matches:
                fallback = self._get_upcoming_fallback(next_round)
                parsed = []
                for line in fallback.split("\n"):
                    line = line.strip()
                    if line.startswith("🏠"):
                        parsed.append(line)
                if parsed:
                    matches = parsed

            result = "📅 **Matchs à venir - Ligue 1**\n\n"
            result += f"🗓️ **Journée {next_round}:**\n"
            for m in matches[:8]:
                result += f"  {m}\n\n"
            return result + "\n_Source: kawarji.com_"

    def _get_upcoming_fallback(self, next_round: int = 31) -> str:
        if next_round > 30:
            return f"""📅 **Matchs à venir - Ligue 1**

🗓️ **La saison {self.CURRENT_SEASON} est terminée** — toutes les journées ont été disputées.

_Source: kawarji.com_"""

        return f"""📅 **Matchs à venir - Ligue 1**

🗓️ **Journée {next_round}** — Consultez kawarji.com/calendrier/ligue1/{self.CURRENT_SEASON}/{next_round} pour le programme complet.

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
                if clean and ("/" in clean[:12] or "Journée" in clean or any(team in clean for team in self.LIGUE1_TEAMS) or "vs" in clean.lower()):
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

        url = f"{self.BASE_URL_KAWARJI}/c/coupe-tunisie/{self.CURRENT_SEASON}/finale"
        content = await self._fetch_url(url)

        if not content:
            return self._get_cup_fallback()

        result = f"🏆 **Coupe de Tunisie {self.CURRENT_SEASON}**\n\n"
        lines = content.split("\n")
        for line in lines[:30]:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("["):
                clean = re.sub(r"\[.*?\]", "", line).strip()
                if clean:
                    result += f"  {clean}\n"
        return result + "\n_Source: kawarji.com_"

    def _get_cup_fallback(self) -> str:
        return f"""🏆 **Coupe de Tunisie {self.CURRENT_SEASON}**

⚠️ Les résultats de la Coupe de Tunisie ne sont pas disponibles pour le moment. Veuillez réessayer plus tard ou consulter kawarji.com.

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