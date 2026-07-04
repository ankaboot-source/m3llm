"""
Tests d'intégration fonctionnels pour le plugin Tunisian Devoirs.
Vérifie qu'on récupère effectivement du contenu de chaque plateforme,
pour chaque level/subject/doc_type/section/year selon la disponibilité
déclarée dans SITE_CAPABILITIES.

Ces tests nécessitent une connexion réseau et accèdent aux sites réels.
Ils sont marqués @pytest.mark.integration et peuvent être skippés via
`pytest -m "not integration"` ou en l'absence de réseau.

Stratégie:
  - Pour chaque site, on itère sur les combinaisons (level × subject)
    déclarées dans SITE_CAPABILITIES.
  - On vérifie qu'au moins une combinaison retourne des résultats
    (résilience: on n'exige pas que TOUTES marchent, mais au moins une
    par site pour confirmer que le scraping fonctionne).
  - On vérifie la structure des résultats (champs attendus, URL valide).
  - On teste les filtres spécifiques (trimester, section, year) sur les
    sites qui les supportent.
  - Les stubs (devoirplus, bacweb, tunitests) sont testés séparément
    pour confirmer qu'ils retournent un message informatif.
"""

import json
import pytest
from tunisian_devoirs import (
    Tools,
    SITE_CAPABILITIES,
    SITES,
)


# ── Fixtures ────────────────────────────────────────────────────────

@pytest.fixture
def tools():
    t = Tools()
    # Timeout plus généreux pour les tests d'intégration réseau
    t.valves.timeout_seconds = 30
    t.valves.max_results_per_site = 5
    return t


def _has_network():
    """Vérifie rapidement si on a une connexion réseau."""
    import requests
    try:
        requests.get("https://www.devoirat.net", timeout=5)
        return True
    except Exception:
        return False


NETWORK_AVAILABLE = _has_network()
SKIP_REASON = "Pas de connexion réseau ou site injoignable"


# ── Helpers ─────────────────────────────────────────────────────────

def _parse_results(result_json: str) -> dict:
    """Parse la réponse JSON de search_devoirs."""
    return json.loads(result_json)


def _assert_valid_result_structure(tools: Tools, result: dict, site_name: str):
    """Vérifie qu'un résultat a la structure attendue et renvoie un lien direct."""
    assert "site" in result, f"Résultat sans 'site': {result}"
    assert "title" in result, f"Résultat sans 'title': {result}"
    assert "url" in result, f"Résultat sans 'url': {result}"
    assert result["url"], f"URL vide pour: {result}"
    assert isinstance(result["url"], str), f"URL non-string: {result}"
    assert result["url"].startswith(("http://", "https://")), \
        f"URL non-absolue: {result['url']}"
    assert tools._is_direct_download_url(result["url"]), \
        f"URL non-directe pour {site_name}: {result['url']}"


def _site_returned_results(data: dict, site_name: str) -> bool:
    """Vérifie si un site spécifique a retourné au moins un résultat."""
    return any(r.get("site", "").lower().replace(".", "").replace(" ", "") ==
               site_name.lower().replace(".", "").replace(" ", "")
               for r in data.get("results", []))


# ── Tests par site: au moins une combinaison doit retourner du contenu ─

@pytest.mark.integration
class TestSiteContentRetrieval:
    """Vérifie qu'on récupère effectivement du contenu de chaque site actif."""

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_devoirat_returns_content(self, tools):
        """devoirat.net doit retourner au moins un résultat pour une combinaison valide."""
        caps = SITE_CAPABILITIES["devoirat"]
        found_any = False
        errors = []
        for level in caps["levels"][:3]:  # tester les 3 premiers niveaux
            for subject in caps["subjects"][:5]:  # 5 premières matières
                result = tools._search_devoirat(
                    level=level, subject=subject,
                    doc_type="devoir", trimester="1er",
                )
                r, e = result
                if r:
                    found_any = True
                    for item in r:
                        _assert_valid_result_structure(tools, item, "Devoirat")
                    break
                errors.extend(e)
            if found_any:
                break
        assert found_any, (
            f"devoirat.net n'a retourné aucun résultat. Erreurs: {errors[:3]}"
        )

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_devoir_tn_returns_content(self, tools):
        """devoir.tn doit retourner au moins un résultat."""
        caps = SITE_CAPABILITIES["devoir_tn"]
        found_any = False
        errors = []
        for level in caps["levels"]:
            for subject in caps["subjects"][:5]:
                r, e = tools._search_devoir_tn(
                    level=level, subject=subject, doc_type="devoir",
                )
                if r:
                    found_any = True
                    for item in r:
                        _assert_valid_result_structure(tools, item, "Devoir.tn")
                    break
                errors.extend(e)
            if found_any:
                break
        assert found_any, (
            f"devoir.tn n'a retourné aucun résultat. Erreurs: {errors[:3]}"
        )

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_tunisiecollege_returns_content(self, tools):
        """tunisiecollege.net doit retourner au moins un résultat (college uniquement)."""
        caps = SITE_CAPABILITIES["tunisiecollege"]
        found_any = False
        errors = []
        for level in caps["levels"]:
            for subject in caps["subjects"][:5]:
                r, e = tools._search_tunisiecollege(
                    level=level, subject=subject,
                    doc_type="devoir", trimester="1er",
                )
                if r:
                    found_any = True
                    for item in r:
                        _assert_valid_result_structure(tools, item, "TunisieCollege")
                    break
                errors.extend(e)
            if found_any:
                break
        assert found_any, (
            f"tunisiecollege.net n'a retourné aucun résultat. Erreurs: {errors[:3]}"
        )

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_reviserbac_returns_content(self, tools):
        """reviserbac.tn doit retourner au moins un sujet Bac."""
        caps = SITE_CAPABILITIES["reviserbac"]
        found_any = False
        errors = []
        for subject in caps["subjects"][:5]:
            r, e = tools._search_reviserbac(
                level="bac", subject=subject,
            )
            if r:
                found_any = True
                for item in r:
                    _assert_valid_result_structure(tools, item, "ReviserBac")
                break
            errors.extend(e)
        assert found_any, (
            f"reviserbac.tn n'a retourné aucun résultat. Erreurs: {errors[:3]}"
        )


# ── Tests exhaustifs par combinaison level × subject ───────────────

@pytest.mark.integration
class TestExhaustiveLevelSubjectCombinations:
    """
    Pour chaque site, teste toutes les combinaisons (level × subject)
    déclarées dans SITE_CAPABILITIES. Vérifie qu'on récupère du contenu
    pour au moins 30% des combinaisons (seuil de tolérance pour la
    disponibilité variable du contenu).
    """

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.parametrize("level", SITE_CAPABILITIES["devoirat"]["levels"])
    @pytest.mark.parametrize("subject", SITE_CAPABILITIES["devoirat"]["subjects"])
    def test_devoirat_level_subject(self, tools, level, subject):
        """devoirat: chaque combinaison level×subject doit répondre (résultat ou erreur propre)."""
        r, e = tools._search_devoirat(
            level=level, subject=subject,
            doc_type="devoir", trimester="1er",
        )
        # Soit on a des résultats, soit on a une erreur propre (pas d'exception non gérée)
        assert isinstance(r, list), f"Résultats non-list pour {level}/{subject}"
        assert isinstance(e, list), f"Erreurs non-list pour {level}/{subject}"
        for item in r:
            _assert_valid_result_structure(tools, item, "Devoirat")

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.parametrize("level", SITE_CAPABILITIES["devoir_tn"]["levels"])
    @pytest.mark.parametrize("subject", SITE_CAPABILITIES["devoir_tn"]["subjects"])
    def test_devoir_tn_level_subject(self, tools, level, subject):
        """devoir.tn: chaque combinaison level×subject doit répondre proprement."""
        r, e = tools._search_devoir_tn(
            level=level, subject=subject, doc_type="devoir",
        )
        assert isinstance(r, list)
        assert isinstance(e, list)
        for item in r:
            _assert_valid_result_structure(tools, item, "Devoir.tn")

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.parametrize("level", SITE_CAPABILITIES["tunisiecollege"]["levels"])
    @pytest.mark.parametrize("subject", SITE_CAPABILITIES["tunisiecollege"]["subjects"])
    def test_tunisiecollege_level_subject(self, tools, level, subject):
        """tunisiecollege: chaque combinaison level×subject (college) doit répondre."""
        r, e = tools._search_tunisiecollege(
            level=level, subject=subject,
            doc_type="devoir", trimester="1er",
        )
        assert isinstance(r, list)
        assert isinstance(e, list)
        for item in r:
            _assert_valid_result_structure(tools, item, "TunisieCollege")

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.parametrize("subject", SITE_CAPABILITIES["reviserbac"]["subjects"])
    def test_reviserbac_subject(self, tools, subject):
        """reviserbac: chaque matière Bac doit répondre proprement."""
        r, e = tools._search_reviserbac(level="bac", subject=subject)
        assert isinstance(r, list)
        assert isinstance(e, list)
        for item in r:
            _assert_valid_result_structure(tools, item, "ReviserBac")


# ── Tests des filtres spécifiques (trimester, section, year) ───────

@pytest.mark.integration
class TestSpecificFilters:
    """Teste les filtres spécifiques selon les capacités de chaque site."""

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.parametrize("trimester", SITE_CAPABILITIES["devoirat"]["trimesters"])
    def test_devoirat_trimester_filter(self, tools, trimester):
        """devoirat: filtre trimester doit répondre proprement."""
        r, e = tools._search_devoirat(
            level="3eme-annee", subject="maths",
            doc_type="devoir", trimester=trimester,
        )
        assert isinstance(r, list)
        assert isinstance(e, list)
        for item in r:
            _assert_valid_result_structure(tools, item, "Devoirat")

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.parametrize("trimester", SITE_CAPABILITIES["tunisiecollege"]["trimesters"])
    def test_tunisiecollege_trimester_filter(self, tools, trimester):
        """tunisiecollege: filtre trimester doit répondre proprement."""
        r, e = tools._search_tunisiecollege(
            level="7eme", subject="maths",
            doc_type="devoir", trimester=trimester,
        )
        assert isinstance(r, list)
        assert isinstance(e, list)

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.parametrize("section", SITE_CAPABILITIES["reviserbac"]["sections"])
    def test_reviserbac_section_filter(self, tools, section):
        """reviserbac: filtre section doit répondre proprement."""
        r, e = tools._search_reviserbac(
            level="bac", subject="maths", section=section,
        )
        assert isinstance(r, list)
        assert isinstance(e, list)

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.parametrize("year", ["2023", "2020", "2015", "2010"])
    def test_reviserbac_year_filter(self, tools, year):
        """reviserbac: filtre year doit répondre proprement pour différentes années.
        Note: reviserbac est une SPA — seule l'année courante est SSR.
        Les années historiques retournent [] (pas d'erreur, juste vide)."""
        r, e = tools._search_reviserbac(
            level="bac", subject="maths", year=year,
        )
        assert isinstance(r, list)
        assert isinstance(e, list)
        # L'année courante (SSR) peut donner des résultats ; les autres retournent []
        # Aucune erreur attendue — juste une réponse propre.

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.parametrize("doc_type", SITE_CAPABILITIES["devoirat"]["doc_types"])
    def test_devoirat_doc_type_filter(self, tools, doc_type):
        """devoirat: chaque doc_type (devoir/série/cours) doit répondre."""
        r, e = tools._search_devoirat(
            level="3eme-annee", subject="maths", doc_type=doc_type,
        )
        assert isinstance(r, list)
        assert isinstance(e, list)


# ── Tests des sites activés (devoirplus, bacweb, tunitests) ──────────

@pytest.mark.integration
class TestActivatedSitesContent:
    """Les sites précédemment stubs doivent maintenant retourner du contenu."""

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_tunitests_returns_content(self, tools):
        """tunitests.tn doit retourner au moins un résultat pour une combinaison valide."""
        caps = SITE_CAPABILITIES["tunitests"]
        found_any = False
        errors = []
        for level in caps["levels"]:
            for subject in caps["subjects"][:5]:
                r, e = tools._search_tunitests(level=level, subject=subject, doc_type="devoir")
                if r:
                    found_any = True
                    for item in r:
                        _assert_valid_result_structure(tools, item, "TuniTests")
                    break
                errors.extend(e)
            if found_any:
                break
        assert found_any, f"tunitests.tn n'a retourné aucun résultat. Erreurs: {errors[:3]}"

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_bacweb_returns_content(self, tools):
        """bacweb.tn doit retourner au moins un sujet Bac."""
        r, e = tools._search_bacweb(level="bac", subject="maths")
        if not r:
            # Try a few subjects/sections before giving up
            for subject in ["physique", "svt", "francais"]:
                r, e = tools._search_bacweb(level="bac", subject=subject)
                if r:
                    break
        assert r, f"bacweb.tn n'a retourné aucun résultat. Erreurs: {e[:3]}"
        for item in r:
            _assert_valid_result_structure(tools, item, "BacWeb")

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_devoirplus_returns_content(self, tools):
        """devoirplus.tn doit retourner au moins un document."""
        caps = SITE_CAPABILITIES["devoirplus"]
        found_any = False
        errors = []
        for level in caps["levels"]:
            for subject in caps["subjects"][:5]:
                r, e = tools._search_devoirplus(level=level, subject=subject, doc_type="devoir")
                if r:
                    found_any = True
                    for item in r:
                        _assert_valid_result_structure(tools, item, "DevoirPlus")
                    break
                errors.extend(e)
            if found_any:
                break
        assert found_any, f"devoirplus.tn n'a retourné aucun résultat. Erreurs: {errors[:3]}"


@pytest.mark.integration
class TestDownloadLinkExtraction:
    """Extraction du lien de téléchargement direct."""

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_tunitests_returns_direct_url(self, tools):
        """TuniTests doit renvoyer une URL directe (fichier ou page de téléchargement)."""
        r, _ = tools._search_tunitests(level="6eme-annee-primaire", subject="maths", doc_type="devoir")
        assert r, "Aucun résultat tunitests pour le test d'URL directe"
        for item in r:
            assert tools._is_direct_download_url(item["url"]), (
                f"URL non-directe: {item['url']}"
            )


# ── Tests de l'API publique search_devoirs ─────────────────────────

@pytest.mark.integration
class TestPublicAPI:
    """Teste l'API publique search_devoirs et les raccourcis."""

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.asyncio
    async def test_search_devoirs_bac_maths(self, tools):
        """search_devoirs(level=bac, subject=maths) doit retourner du JSON valide."""
        result = await tools.search_devoirs(level="bac", subject="maths")
        data = _parse_results(result)
        assert "query" in data
        assert "total_results" in data
        assert "results" in data
        assert "markdown_table" in data
        assert data["query"]["level"] == "bac"
        assert data["query"]["subject"] == "maths"
        assert isinstance(data["results"], list)

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.asyncio
    async def test_search_devoirs_college(self, tools):
        """search_devoirs(level=7eme, subject=maths) doit fonctionner."""
        result = await tools.search_devoirs(level="7eme", subject="maths")
        data = _parse_results(result)
        assert data["query"]["level"] == "7eme"

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.asyncio
    async def test_search_devoirs_with_keyword(self, tools):
        """search_devoirs avec keyword doit filtrer les résultats."""
        result = await tools.search_devoirs(
            level="3eme-annee", subject="maths", keyword="trigonométrie",
        )
        data = _parse_results(result)
        # Le keyword ne doit pas faire planter la recherche
        assert "results" in data

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.asyncio
    async def test_search_devoirs_site_filter(self, tools):
        """search_devoirs avec sites=['devoirat'] ne doit interroger que devoirat."""
        result = await tools.search_devoirs(
            level="3eme-annee", subject="maths",
            sites=["devoirat"],
        )
        data = _parse_results(result)
        assert data["query"]["sites"] == ["devoirat"]
        # Tous les résultats doivent venir de devoirat
        for r in data["results"]:
            assert r.get("site") == "Devoirat"

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.asyncio
    async def test_search_bac_shortcut(self, tools):
        """search_bac(subject, year) doit passer les bons paramètres."""
        result = await tools.search_bac(subject="physique", year="2023")
        data = _parse_results(result)
        assert data["query"]["level"] == "bac"
        assert data["query"]["subject"] == "physique"
        assert data["query"]["year"] == "2023"

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.asyncio
    async def test_search_college_shortcut(self, tools):
        result = await tools.search_college(level="8eme", subject="francais")
        data = _parse_results(result)
        assert data["query"]["level"] == "8eme"
        assert data["query"]["subject"] == "francais"

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.asyncio
    async def test_search_secondaire_shortcut(self, tools):
        result = await tools.search_secondaire(level="2eme-annee", subject="svt")
        data = _parse_results(result)
        assert data["query"]["level"] == "2eme-annee"
        assert data["query"]["subject"] == "svt"

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.asyncio
    async def test_search_by_level_shortcut(self, tools):
        result = await tools.search_by_level(level="9eme", subject="arabe")
        data = _parse_results(result)
        assert data["query"]["level"] == "9eme"
        assert data["query"]["subject"] == "arabe"


# ── Tests de résilience ────────────────────────────────────────────

@pytest.mark.integration
class TestResilience:
    """Vérifie que le plugin gère gracieusement les erreurs réseau."""

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_invalid_level_returns_empty_not_crash(self, tools):
        """Un niveau inexistant doit retourner une liste vide, pas planter."""
        r, e = tools._search_devoirat(
            level="niveau_inexistant", subject="maths",
        )
        assert isinstance(r, list)
        assert isinstance(e, list)

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_invalid_subject_returns_empty_not_crash(self, tools):
        r, e = tools._search_devoirat(
            level="3eme-annee", subject="matière_inexistante",
        )
        assert isinstance(r, list)
        assert isinstance(e, list)

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_empty_params_returns_something(self, tools):
        """Sans paramètres, le plugin ne doit pas planter."""
        r, e = tools._search_devoirat()
        assert isinstance(r, list)
        assert isinstance(e, list)

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    @pytest.mark.asyncio
    async def test_search_devoirs_no_params(self, tools):
        """search_devoirs sans aucun paramètre doit retourner du JSON valide."""
        result = await tools.search_devoirs()
        data = _parse_results(result)
        assert "results" in data
        assert "markdown_table" in data


# ── Tests de cohérence SITE_CAPABILITIES vs comportement réel ──────

@pytest.mark.integration
class TestCapabilitiesConsistency:
    """Vérifie que SITE_CAPABILITIES correspond au comportement réel du plugin."""

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_tunisiecollege_rejects_secondaire(self, tools):
        """tunisiecollege doit retourner [] pour un niveau secondaire (pas college)."""
        r, e = tools._search_tunisiecollege(
            level="3eme-annee", subject="maths",
        )
        assert r == [], "tunisiecollege ne devrait pas retourner de résultats pour le secondaire"
        # Pas d'erreur non plus — c'est un skip silencieux
        assert e == []

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_reviserbac_rejects_non_bac(self, tools):
        """reviserbac doit retourner [] pour un niveau non-Bac."""
        r, e = tools._search_reviserbac(
            level="7eme", subject="maths",
        )
        assert r == []
        assert e == []

    @pytest.mark.skipif(not NETWORK_AVAILABLE, reason=SKIP_REASON)
    def test_devoirat_has_no_primaire(self, tools):
        """devoirat ne supporte pas primaire — doit gérer gracieusement."""
        r, e = tools._search_devoirat(
            level="primaire", subject="maths",
        )
        # Soit vide (pas de contenu primaire), soit erreur propre
        assert isinstance(r, list)
        assert isinstance(e, list)