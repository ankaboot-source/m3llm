"""
Tests unitaires pour le plugin Tunisian Devoirs.
Couvre la logique pure (normalisation, construction d'URL, markdown table, stubs)
sans aucune dépendance réseau.
"""

import json
import pytest
from tunisian_devoirs import (
    Tools,
    LEVEL_MAP,
    SUBJECT_MAP,
    SUBJECT_TO_DEV_SLUG,
    LEVEL_TO_DEV_MAP,
    LEVEL_TO_DTN_MAP,
    LEVEL_TO_DTN_URL_MAP,
    LEVEL_TO_TC_MAP,
    RB_SECTION_MAP,
    SITES,
    SITE_CAPABILITIES,
)


@pytest.fixture
def tools():
    return Tools()


# ── Normalisation des niveaux ──────────────────────────────────────

class TestLevelNormalization:
    @pytest.mark.parametrize("raw,expected", [
        ("primaire", "primaire"),
        ("التحضيري", "primaire"),
        ("1ère année", "1ere-annee"),
        ("1ère année secondaire", "1ere-annee"),
        ("1ere", "1ere-annee"),
        ("1ère", "1ere-annee"),
        ("السنة الأولى", "1ere-annee"),
        ("2ème année", "2eme-annee"),
        ("2ème", "2eme-annee"),
        ("3ème", "3eme-annee"),
        ("4ème", "4eme-annee"),
        ("bac", "bac"),
        ("بكالوريا", "bac"),
        ("baccalauréat", "bac"),
        ("7ème", "7eme"),
        ("7eme", "7eme"),
        ("السابعة", "7eme"),
        ("8ème", "8eme"),
        ("9ème", "9eme"),
        ("التاسعة", "9eme"),
    ])
    def test_norm_level_known(self, tools, raw, expected):
        assert tools._norm_level(raw) == expected

    def test_norm_level_empty(self, tools):
        assert tools._norm_level("") == ""

    def test_norm_level_none(self, tools):
        assert tools._norm_level(None) == ""  # type: ignore[arg-type]

    def test_norm_level_unknown_passthrough(self, tools):
        # Unknown level passes through unchanged
        assert tools._norm_level("niveau_inconnu") == "niveau_inconnu"

    def test_norm_level_partial_match(self, tools):
        assert tools._norm_level("1ère année secondaire sciences") == "1ere-annee"


# ── Normalisation des matières ─────────────────────────────────────

class TestSubjectNormalization:
    @pytest.mark.parametrize("raw,expected", [
        ("maths", "maths"),
        ("mathématiques", "maths"),
        ("رياضيات", "maths"),
        ("physique", "physique"),
        ("فيزياء", "physique"),
        ("svt", "svt"),
        ("sciences de la vie et de la terre", "svt"),
        ("علوم", "svt"),
        ("informatique", "informatique"),
        ("الإعلامية", "informatique"),
        ("histoire", "histoire-geo"),
        ("géographie", "histoire-geo"),
        ("histoire-géo", "histoire-geo"),
        ("anglais", "anglais"),
        ("english", "anglais"),
        ("إنجليزية", "anglais"),
        ("français", "francais"),
        ("francais", "francais"),
        ("french", "francais"),
        ("فرنسية", "francais"),
        ("economie", "economie-gestion"),
        ("économie-gestion", "economie-gestion"),
        ("اقتصاد", "economie-gestion"),
        ("philosophie", "philosophie"),
        ("فلسفة", "philosophie"),
        ("pensée islamique", "pensee-islamique"),
        ("تربية إسلامية", "pensee-islamique"),
        ("espagnol", "espagnol"),
        ("arabe", "arabe"),
        ("arabic", "arabe"),
        ("عربية", "arabe"),
        ("allemand", "allemand"),
        ("italien", "italien"),
    ])
    def test_norm_subject_known(self, tools, raw, expected):
        assert tools._norm_subject(raw) == expected

    def test_norm_subject_empty(self, tools):
        assert tools._norm_subject("") == ""

    def test_norm_subject_unknown_passthrough(self, tools):
        assert tools._norm_subject("matière_inconnue") == "matière_inconnue"


# ── Normalisation des types de document ────────────────────────────

class TestDocTypeNormalization:
    @pytest.mark.parametrize("raw,expected", [
        ("devoir", "devoir"),
        ("devoirs", "devoir"),
        ("ds", "devoir"),
        ("dc", "devoir"),
        ("composition", "devoir"),
        ("série", "série"),
        ("serie", "série"),
        ("series", "série"),
        ("séries", "série"),
        ("cours", "cours"),
        ("bac", "bac"),
        ("baccalauréat", "bac"),
        ("examen", "bac"),
        ("sujet", "bac"),
        ("sujets", "bac"),
    ])
    def test_norm_doc_type(self, tools, raw, expected):
        assert tools._norm_doc_type(raw) == expected

    def test_norm_doc_type_empty(self, tools):
        assert tools._norm_doc_type("") == ""

    def test_norm_doc_type_unknown(self, tools):
        assert tools._norm_doc_type("inconnu") == "inconnu"


# ── Helpers URL ─────────────────────────────────────────────────────

class TestUrlHelpers:
    @pytest.mark.parametrize("url,base,expected", [
        ("http://example.com/a.pdf", "https://base.com", "http://example.com/a.pdf"),
        ("https://example.com/a.pdf", "https://base.com", "https://example.com/a.pdf"),
        ("/path/to/file.pdf", "https://base.com", "https://base.com/path/to/file.pdf"),
        ("path/to/file.pdf", "https://base.com", "https://base.com/path/to/file.pdf"),
        ("", "https://base.com", ""),
        (None, "https://base.com", ""),
    ])
    def test_make_absolute_url(self, tools, url, base, expected):
        assert tools._make_absolute_url(url, base) == expected  # type: ignore[arg-type]

    def test_make_absolute_url_strips_slashes(self, tools):
        assert tools._make_absolute_url("/a/b.pdf", "https://base.com/") == "https://base.com/a/b.pdf"


# ── Filtre par mot-clé ──────────────────────────────────────────────

class TestKeywordFilter:
    def test_no_keyword_passes(self, tools):
        assert tools._filter_by_keyword("anything", "") is True
        assert tools._filter_by_keyword("anything", None) is True  # type: ignore[arg-type]

    def test_keyword_match(self, tools):
        assert tools._filter_by_keyword("Devoir Maths 3ème", "maths") is True

    def test_keyword_no_match(self, tools):
        assert tools._filter_by_keyword("Devoir Physique 3ème", "maths") is False

    def test_keyword_case_insensitive(self, tools):
        assert tools._filter_by_keyword("DEVOIR MATHS", "maths") is True
        assert tools._filter_by_keyword("devoir maths", "MATHS") is True


# ── Markdown table builder ─────────────────────────────────────────

class TestMarkdownTable:
    def test_empty_results(self, tools):
        table = tools._build_markdown_table([])
        assert "Aucun" in table

    def test_single_result(self, tools):
        results = [{
            "site": "Devoirat",
            "title": "Devoir Maths 3ème T1",
            "level": "3ème",
            "subject": "maths",
            "type": "devoir",
            "trimester": "1er",
            "year": "-",
            "url": "https://example.com/doc.pdf",
        }]
        table = tools._build_markdown_table(results)
        assert "| Site |" in table
        assert "|------|" in table
        assert "Devoirat" in table
        assert "Devoir Maths 3ème T1" in table
        assert "https://example.com/doc.pdf" in table
        assert "[Voir]" in table

    def test_title_truncated(self, tools):
        long_title = "A" * 100
        results = [{
            "site": "X", "title": long_title, "level": "-", "subject": "-",
            "type": "-", "trimester": "-", "year": "-", "url": "http://x.com",
        }]
        table = tools._build_markdown_table(results)
        # Title should be truncated to 60 chars in the table
        assert "A" * 100 not in table

    def test_multiple_results(self, tools):
        results = [
            {"site": "A", "title": "Doc1", "level": "L1", "subject": "S1",
             "type": "T1", "trimester": "-", "year": "-", "url": "http://a.com/1"},
            {"site": "B", "title": "Doc2", "level": "L2", "subject": "S2",
             "type": "T2", "trimester": "-", "year": "-", "url": "http://b.com/2"},
        ]
        table = tools._build_markdown_table(results)
        assert "Doc1" in table
        assert "Doc2" in table
        assert "http://a.com/1" in table
        assert "http://b.com/2" in table


# ── Map loading ─────────────────────────────────────────────────────

class TestSiteMapLoading:
    def test_maps_loaded_for_new_sites(self, tools):
        assert "tunitests" in tools.site_maps
        assert "bacweb" in tools.site_maps
        assert "devoirplus" in tools.site_maps

    def test_load_site_map_returns_dict(self):
        from site_maps import load_site_map
        assert isinstance(load_site_map("tunitests"), dict)


# ── Download link extraction (mocked) ───────────────────────────────

class TestDownloadLinkExtraction:
    def test_extract_download_link_finds_pdf(self, tools, monkeypatch):
        from unittest.mock import MagicMock

        html = b'<html><body><a href="/files/doc.pdf">Telecharger</a></body></html>'

        def mock_get(url, **kwargs):
            resp = MagicMock()
            resp.raise_for_status = lambda: None
            resp.content = html
            return resp

        monkeypatch.setattr(tools.session, "get", mock_get)
        url = tools._extract_download_link("https://example.com/doc/123")
        assert url == "https://example.com/files/doc.pdf"

    def test_extract_download_link_prefers_pdf_over_docx(self, tools, monkeypatch):
        from unittest.mock import MagicMock

        html = b'<html><body><a href="/files/doc.docx">DOCX</a><a href="/files/doc.pdf">PDF</a></body></html>'

        def mock_get(url, **kwargs):
            resp = MagicMock()
            resp.raise_for_status = lambda: None
            resp.content = html
            return resp

        monkeypatch.setattr(tools.session, "get", mock_get)
        url = tools._extract_download_link("https://example.com/doc/123")
        assert url.endswith(".pdf")

    def test_extract_download_link_empty_url(self, tools):
        assert tools._extract_download_link("") == ""


# ── Activated sites return lists (no stub errors) ──────────────────

class TestActivatedSites:
    def test_devoirplus_returns_list(self, tools, monkeypatch):
        from unittest.mock import MagicMock
        def mock_get(url, **kwargs):
            resp = MagicMock()
            resp.raise_for_status = lambda: None
            resp.content = b'[]'
            resp.json = lambda: []
            return resp
        monkeypatch.setattr(tools.session, "get", mock_get)
        monkeypatch.setattr(tools.session, "post", mock_get)
        results, errors = tools._search_devoirplus()
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_bacweb_returns_list(self, tools, monkeypatch):
        from unittest.mock import MagicMock
        def mock_post(url, **kwargs):
            resp = MagicMock()
            resp.raise_for_status = lambda: None
            resp.content = b'{"data": []}'
            resp.json = lambda: {"data": []}
            return resp
        monkeypatch.setattr(tools.session, "get", mock_post)
        monkeypatch.setattr(tools.session, "post", mock_post)
        results, errors = tools._search_bacweb()
        assert isinstance(results, list)
        assert isinstance(errors, list)

    def test_tunitests_returns_list(self, tools, monkeypatch):
        from unittest.mock import MagicMock
        def mock_get(url, **kwargs):
            resp = MagicMock()
            resp.raise_for_status = lambda: None
            resp.content = b'<html></html>'
            return resp
        monkeypatch.setattr(tools.session, "get", mock_get)
        results, errors = tools._search_tunitests()
        assert isinstance(results, list)
        assert isinstance(errors, list)


# ── SITE_CAPABILITIES consistency ──────────────────────────────────

class TestSiteCapabilities:
    def test_all_sites_have_capabilities(self):
        for site_key in SITES:
            assert site_key in SITE_CAPABILITIES, f"{site_key} missing from SITE_CAPABILITIES"

    def test_capabilities_have_required_keys(self):
        required = {"levels", "subjects", "doc_types", "sections",
                    "trimesters", "years", "notes"}
        for site, caps in SITE_CAPABILITIES.items():
            for key in required:
                assert key in caps, f"{site} missing capability key: {key}"

    def test_devoirat_no_primaire(self):
        assert "primaire" not in SITE_CAPABILITIES["devoirat"]["levels"]
        assert "7eme" not in SITE_CAPABILITIES["devoirat"]["levels"]

    def test_tunisiecollege_only_college(self):
        levels = SITE_CAPABILITIES["tunisiecollege"]["levels"]
        assert set(levels) == {"7eme", "8eme", "9eme"}

    def test_reviserbac_only_bac(self):
        assert SITE_CAPABILITIES["reviserbac"]["levels"] == ["bac"]

    def test_reviserbac_years_range(self):
        # reviserbac is a SPA — only current year is SSR'd, so years is empty
        # (archives 1994-2025 require client-side JS, unreachable via requests)
        years = SITE_CAPABILITIES["reviserbac"]["years"]
        assert years == [], "reviserbac years should be empty (SPA, current year only via SSR)"

    def test_devoir_tn_has_all_levels(self):
        levels = SITE_CAPABILITIES["devoir_tn"]["levels"]
        assert "primaire" in levels
        assert "7eme" in levels
        assert "1ere-annee" in levels
        assert "bac" in levels


# ── SITE_CAPABILITIES guard (Bug 1 & 3 fix) ────────────────────────

class TestSiteSupportsLevel:
    """Vérifie que le helper _site_supports_level() consulte SITE_CAPABILITIES."""

    def test_devoirat_supports_secondaire(self, tools):
        assert tools._site_supports_level("devoirat", "1ere-annee") is True
        assert tools._site_supports_level("devoirat", "bac") is True

    def test_devoirat_rejects_primaire(self, tools):
        assert tools._site_supports_level("devoirat", "primaire") is False

    def test_devoirat_rejects_college(self, tools):
        assert tools._site_supports_level("devoirat", "7eme") is False

    def test_devoir_tn_supports_primaire(self, tools):
        assert tools._site_supports_level("devoir_tn", "primaire") is True

    def test_devoir_tn_supports_all_levels(self, tools):
        for lvl in ["primaire", "7eme", "1ere-annee", "bac"]:
            assert tools._site_supports_level("devoir_tn", lvl) is True

    def test_tunisiecollege_only_college(self, tools):
        assert tools._site_supports_level("tunisiecollege", "7eme") is True
        assert tools._site_supports_level("tunisiecollege", "primaire") is False
        assert tools._site_supports_level("tunisiecollege", "1ere-annee") is False

    def test_reviserbac_only_bac(self, tools):
        assert tools._site_supports_level("reviserbac", "bac") is True
        assert tools._site_supports_level("reviserbac", "primaire") is False

    def test_empty_level_means_no_filter(self, tools):
        # Empty level = wildcard (don't skip)
        assert tools._site_supports_level("devoirat", "") is True
        assert tools._site_supports_level("tunisiecollege", "") is True


class TestResolveLevels:
    """Vérifie la résolution (level, classe) → sous-niveaux concrets."""

    def test_primaire_fanout(self, tools):
        # groupe primaire → 6 sous-niveaux
        out = tools._resolve_levels(level="primaire")
        assert len(out) == 6
        assert "1ere-annee-primaire" in out
        assert "6eme-annee-primaire" in out

    def test_base_fanout(self, tools):
        # groupe base → 7eme/8eme/9eme
        out = tools._resolve_levels(level="base")
        assert out == ["7eme", "8eme", "9eme"]

    def test_secondaire_fanout(self, tools):
        out = tools._resolve_levels(level="secondaire")
        assert "1ere-annee" in out
        assert "bac" in out

    def test_sous_niveau_direct(self, tools):
        out = tools._resolve_levels(level="9eme")
        assert out == ["9eme"]

    def test_classe_to_level(self, tools):
        assert tools._resolve_levels(classe="9") == ["9eme"]
        assert tools._resolve_levels(classe="6") == ["6eme-annee-primaire"]
        assert tools._resolve_levels(classe="10") == ["1ere-annee"]

    def test_classe_and_level_combined(self, tools):
        # classe=9 + level=base → précise
        out = tools._resolve_levels(level="base", classe="9")
        assert out == ["9eme"]
        # classe=6 + level=primaire
        out = tools._resolve_levels(level="primaire", classe="6")
        assert out == ["6eme-annee-primaire"]

    def test_empty(self, tools):
        assert tools._resolve_levels() == []
        assert tools._resolve_levels(level="", classe="") == []


class TestClasseSlugForms:
    """Bug B: `classe` doit accepter les slugs concrets, pas que les numériques.

    Avant: classe="6eme-annee-primaire" → [] → orchestrateur tombe en mode
    "no level filter" → pollue les résultats avec du contenu d'autres niveaux.
    Attendu: classe slug concret → [slug] (résolution identique au numérique).
    """

    def test_classe_slug_primaire_6eme_annee(self, tools):
        """classe=6eme-annee-primaire → [6eme-annee-primaire] (cas rapport user)."""
        assert tools._resolve_levels(classe="6eme-annee-primaire") == ["6eme-annee-primaire"]

    def test_classe_slug_college_9eme(self, tools):
        """classe=9eme → [9eme] (collège)."""
        assert tools._resolve_levels(classe="9eme") == ["9eme"]

    def test_classe_slug_college_7eme(self, tools):
        """classe=7eme → [7eme] (collège)."""
        assert tools._resolve_levels(classe="7eme") == ["7eme"]

    def test_classe_slug_lycee_1ere_annee(self, tools):
        """classe=1ere-annee → [1ere-annee] (lycée)."""
        assert tools._resolve_levels(classe="1ere-annee") == ["1ere-annee"]

    def test_classe_slug_bac(self, tools):
        """classe=bac → [bac] (lycée terminale)."""
        assert tools._resolve_levels(classe="bac") == ["bac"]

    def test_classe_slug_primaire_4eme_annee(self, tools):
        """classe=4eme-annee-primaire → [4eme-annee-primaire] (primaire intermédiaire)."""
        assert tools._resolve_levels(classe="4eme-annee-primaire") == ["4eme-annee-primaire"]

    def test_classe_slug_with_level_group(self, tools):
        """classe slug + level groupe → slug précis, pas fan-out."""
        assert tools._resolve_levels(level="primaire", classe="4eme-annee-primaire") == ["4eme-annee-primaire"]

    def test_classe_group_slug_fans_out(self, tools):
        """classe=base (clé de groupe) → fan-out vers 7eme/8eme/9eme."""
        assert tools._resolve_levels(classe="base") == ["7eme", "8eme", "9eme"]

    def test_classe_group_slug_primaire_fans_out(self, tools):
        """classe=primaire → fan-out vers les 6 années."""
        assert tools._resolve_levels(classe="primaire") == [
            "1ere-annee-primaire", "2eme-annee-primaire", "3eme-annee-primaire",
            "4eme-annee-primaire", "5eme-annee-primaire", "6eme-annee-primaire",
        ]

    def test_classe_unknown_slug_returns_empty(self, tools):
        """classe=unknown-slug → [] (slug non-reconnu = vide, comme avant)."""
        assert tools._resolve_levels(classe="unknown-slug") == []

    def test_classe_numeric_still_works_regression(self, tools):
        """Régression: classe=6 doit toujours fonctionner."""
        assert tools._resolve_levels(classe="6") == ["6eme-annee-primaire"]
        assert tools._resolve_levels(classe="9") == ["9eme"]

    def test_classe_strip_whitespace(self, tools):
        """Robustesse: espaces autour du slug sont strippés."""
        assert tools._resolve_levels(classe="  6eme-annee-primaire  ") == ["6eme-annee-primaire"]


class TestPrimaireBugRegression:
    """Tests de régression pour Bug 1+3: devoirat doit refuser primaire."""

    @pytest.mark.asyncio
    async def test_search_devoirs_skips_devoirat_for_primaire(self, tools, monkeypatch):
        """Bug 1: search_devoirs(level=primaire) ne doit PAS appeler _search_devoirat."""
        called = []
        monkeypatch.setattr(tools, "_search_devoirat",
                            lambda **kw: (called.append("devoirat") or []))
        monkeypatch.setattr(tools, "_search_devoir_tn", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_tunisiecollege", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))

        await tools.search_devoirs(level="primaire", subject="francais")
        assert "devoirat" not in called, (
            "devoirat.net doit être skippé pour level=primaire "
            "(sinon scrape homepage → faux PDFs secondaire étiquetés primaire)"
        )

    @pytest.mark.asyncio
    async def test_search_devoirs_skips_tunisiecollege_for_primaire(self, tools, monkeypatch):
        called = []
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoir_tn", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_tunisiecollege",
                            lambda **kw: (called.append("tc") or []))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))

        await tools.search_devoirs(level="primaire")
        assert "tc" not in called

    @pytest.mark.asyncio
    async def test_search_devoirs_skips_reviserbac_for_primaire(self, tools, monkeypatch):
        called = []
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoir_tn", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_tunisiecollege", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_reviserbac",
                            lambda **kw: (called.append("rb") or []))

        await tools.search_devoirs(level="primaire")
        assert "rb" not in called

    @pytest.mark.asyncio
    async def test_search_devoirs_calls_devoir_tn_for_primaire(self, tools, monkeypatch):
        """Bug 2 fix: _search_devoir_tn DOIT être appelé pour primaire (avec ses 6 year pages)."""
        called = []
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoir_tn",
                            lambda **kw: (called.append(kw) or ([], [])))
        monkeypatch.setattr(tools, "_search_tunisiecollege", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))

        await tools.search_devoirs(level="primaire")
        assert called, "devoir.tn doit être appelé pour primaire (seul site supportant primaire)"


class TestBaseBugRegression:
    """Bug 4: level=base doit fonctionner (et appeler les bons sites)."""

    @pytest.mark.asyncio
    async def test_search_devoirs_base_resolves(self, tools, monkeypatch):
        """level=base doit appeler devoir_tn et tunisiecollege (pas devoirat)."""
        called = []
        monkeypatch.setattr(tools, "_search_devoirat",
                            lambda **kw: (called.append("devoirat") or ([], [])))
        monkeypatch.setattr(tools, "_search_devoir_tn",
                            lambda **kw: (called.append("devoir_tn") or ([], [])))
        monkeypatch.setattr(tools, "_search_tunisiecollege",
                            lambda **kw: (called.append("tc") or ([], [])))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))

        result = await tools.search_devoirs(level="base", subject="maths")
        data = json.loads(result)
        assert "devoir_tn" in called
        assert "tc" in called
        assert "devoirat" not in called
        # concrete_levels doit montrer le fan-out
        assert data["query"]["concrete_levels"] == ["7eme", "8eme", "9eme"]

    @pytest.mark.asyncio
    async def test_search_by_classe(self, tools, monkeypatch):
        """search_by_classe(9) doit résoudre à 9eme (collège)."""
        called = []
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoir_tn",
                            lambda **kw: (called.append(kw.get("level")) or ([], [])))
        monkeypatch.setattr(tools, "_search_tunisiecollege",
                            lambda **kw: (called.append("tc:" + str(kw.get("level"))) or ([], [])))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))

        result = await tools.search_by_classe(classe="9", subject="maths")
        data = json.loads(result)
        assert data["query"]["concrete_levels"] == ["9eme"]
        # Le level passé à devoir_tn doit être "9eme" (sous-niveau direct)
        assert "9eme" in called

    @pytest.mark.asyncio
    async     def test_norm_level_base(self, tools):
        """base/collège/college doivent tous normaliser à 'base'."""
        assert tools._norm_level("base") == "base"
        assert tools._norm_level("collège") == "base"
        assert tools._norm_level("college") == "base"


class TestTrimesterAmbiguity:
    """Le trimestre est par-classe : ambigu si level est un groupe sans classe."""

    @pytest.mark.asyncio
    async def test_trimester_with_group_level_errors(self, tools, monkeypatch):
        """level=primaire + trimester=3ème sans classe → erreur explicite."""
        called = []
        monkeypatch.setattr(tools, "_search_devoirat",
                            lambda **kw: (called.append("devoirat") or ([], [])))
        monkeypatch.setattr(tools, "_search_devoir_tn",
                            lambda **kw: (called.append("devoir_tn") or ([], [])))
        monkeypatch.setattr(tools, "_search_tunisiecollege",
                            lambda **kw: (called.append("tc") or ([], [])))
        monkeypatch.setattr(tools, "_search_reviserbac",
                            lambda **kw: (called.append("rb") or ([], [])))

        result = await tools.search_devoirs(level="primaire", trimester="3ème")
        data = json.loads(result)

        assert "error" in data, "Une erreur explicite doit être retournée pour trimestre ambigu"
        assert "classe" in data["error"].lower(), "Le message doit suggérer d'utiliser 'classe'"
        assert data["total_results"] == 0
        assert data["results"] == []
        # Aucun site ne doit être appelé — on évite le réseau
        assert called == [], f"Aucun site ne doit être appelé, mais: {called}"

    @pytest.mark.asyncio
    async def test_trimester_with_group_level_and_classe_ok(self, tools, monkeypatch):
        """level=primaire + classe=4 + trimester=3ème → appel normal (1 classe résolue)."""
        called = []
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoir_tn",
                            lambda **kw: (called.append("dt") or ([], [])))
        monkeypatch.setattr(tools, "_search_tunisiecollege", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))

        result = await tools.search_devoirs(
            level="primaire", classe="4", trimester="3ème", subject="maths",
        )
        data = json.loads(result)

        assert "error" not in data
        assert data["query"]["concrete_levels"] == ["4eme-annee-primaire"]
        assert "dt" in called, "devoir.tn doit être appelé (seul site primaire)"

    @pytest.mark.asyncio
    async def test_trimester_with_concrete_level_ok(self, tools, monkeypatch):
        """level=4eme-annee-primaire + trimester=3ème → 1 classe, pas d'ambiguïté."""
        called = []
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoir_tn",
                            lambda **kw: (called.append("dt") or ([], [])))
        monkeypatch.setattr(tools, "_search_tunisiecollege", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))

        result = await tools.search_devoirs(
            level="4eme-annee-primaire", trimester="3ème", subject="maths",
        )
        data = json.loads(result)

        assert "error" not in data
        assert data["query"]["concrete_levels"] == ["4eme-annee-primaire"]
        assert "dt" in called

    @pytest.mark.asyncio
    async def test_trimester_with_only_classe_ok(self, tools, monkeypatch):
        """classe=9 + trimester=3ème → résout à 9eme, pas ambigu."""
        called = []
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoir_tn",
                            lambda **kw: (called.append("dt") or ([], [])))
        monkeypatch.setattr(tools, "_search_tunisiecollege",
                            lambda **kw: (called.append("tc") or ([], [])))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))

        result = await tools.search_devoirs(
            classe="9", trimester="3ème", subject="maths",
        )
        data = json.loads(result)

        assert "error" not in data
        assert data["query"]["concrete_levels"] == ["9eme"]

    @pytest.mark.asyncio
    async def test_trimester_with_base_group_errors(self, tools, monkeypatch):
        """level=base + trimester=3ème sans classe → erreur (3 classes collège)."""
        called = []
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoir_tn", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_tunisiecollege",
                            lambda **kw: (called.append("tc") or ([], [])))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))

        result = await tools.search_devoirs(level="base", trimester="3ème")
        data = json.loads(result)

        assert "error" in data
        assert data["total_results"] == 0
        assert called == []

    @pytest.mark.asyncio
    async def test_trimester_with_secondaire_group_errors(self, tools, monkeypatch):
        """level=secondaire + trimester=3ème → erreur (5 classes lycée)."""
        result = await tools.search_devoirs(level="secondaire", trimester="3ème")
        data = json.loads(result)
        assert "error" in data
        assert data["total_results"] == 0


# ── Valves defaults ────────────────────────────────────────────────

class TestValves:
    def test_default_valves(self, tools):
        assert tools.valves.max_results_per_site == 10
        assert tools.valves.timeout_seconds == 15
        for site in ["devoirat", "devoir_tn", "tunisiecollege", "reviserbac", "devoirplus", "bacweb", "tunitests"]:
            assert site in tools.valves.enabled_sites

    def test_session_headers(self, tools):
        assert "User-Agent" in tools.session.headers
        assert "Mozilla" in tools.session.headers["User-Agent"]


# ── Meta ───────────────────────────────────────────────────────────

class TestMeta:
    def test_meta_name(self):
        from tunisian_devoirs import Meta
        assert Meta.name == "Tunisian Devoirs"

    def test_meta_category(self):
        from tunisian_devoirs import Meta
        assert Meta.category == "education"


# ── search_devoirs response structure (mocked) ─────────────────────

class TestSearchResponseStructure:
    @pytest.mark.asyncio
    async def test_search_devoirs_returns_json(self, tools, monkeypatch):
        """search_devoirs should return valid JSON with expected keys."""
        # Mock all site searches to avoid network
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoir_tn", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_tunisiecollege", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoirplus", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_bacweb", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_tunitests", lambda **kw: ([], []))

        result = await tools.search_devoirs(level="bac", subject="maths")
        data = json.loads(result)
        assert "query" in data
        assert "total_results" in data
        assert "results" in data
        assert "markdown_table" in data
        assert data["query"]["level"] == "bac"
        assert data["query"]["subject"] == "maths"
        assert data["total_results"] == 0

    @pytest.mark.asyncio
    async def test_search_devoirs_includes_errors(self, tools, monkeypatch):
        monkeypatch.setattr(tools, "_search_devoirat", lambda **kw: ([], [{"site": "Devoirat", "error": "test"}]))
        monkeypatch.setattr(tools, "_search_devoir_tn", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_tunisiecollege", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoirplus", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_bacweb", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_tunitests", lambda **kw: ([], []))

        result = await tools.search_devoirs(level="bac", subject="maths")
        data = json.loads(result)
        assert "errors" in data
        assert len(data["errors"]) == 1

    @pytest.mark.asyncio
    async def test_search_devoirs_respects_sites_filter(self, tools, monkeypatch):
        calls = []
        def mock_devoirat(**kw):
            calls.append("devoirat")
            return [], []
        def mock_devoir_tn(**kw):
            calls.append("devoir_tn")
            return [], []
        monkeypatch.setattr(tools, "_search_devoirat", mock_devoirat)
        monkeypatch.setattr(tools, "_search_devoir_tn", mock_devoir_tn)
        monkeypatch.setattr(tools, "_search_tunisiecollege", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_reviserbac", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_devoirplus", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_bacweb", lambda **kw: ([], []))
        monkeypatch.setattr(tools, "_search_tunitests", lambda **kw: ([], []))

        await tools.search_devoirs(level="bac", subject="maths", sites=["devoirat"])
        assert "devoirat" in calls
        assert "devoir_tn" not in calls


# ── Shortcut methods ──────────────────────────────────────────────

class TestShortcuts:
    @pytest.mark.asyncio
    async def test_search_bac_passes_level(self, tools, monkeypatch):
        captured = {}
        async def mock_search(level="", subject="", **kw):
            captured["level"] = level
            captured["subject"] = subject
            return json.dumps({"total_results": 0, "results": [], "markdown_table": ""})
        monkeypatch.setattr(tools, "search_devoirs", mock_search)
        await tools.search_bac(subject="maths", year="2023")
        assert captured["level"] == "bac"
        assert captured["subject"] == "maths"

    @pytest.mark.asyncio
    async def test_search_college_passes_level(self, tools, monkeypatch):
        captured = {}
        async def mock_search(level="", subject="", **kw):
            captured["level"] = level
            return json.dumps({"total_results": 0, "results": [], "markdown_table": ""})
        monkeypatch.setattr(tools, "search_devoirs", mock_search)
        await tools.search_college(level="7eme", subject="maths")
        assert captured["level"] == "7eme"

    @pytest.mark.asyncio
    async def test_search_secondaire_passes_level(self, tools, monkeypatch):
        captured = {}
        async def mock_search(level="", subject="", **kw):
            captured["level"] = level
            return json.dumps({"total_results": 0, "results": [], "markdown_table": ""})
        monkeypatch.setattr(tools, "search_devoirs", mock_search)
        await tools.search_secondaire(level="3eme-annee", subject="physique")
        assert captured["level"] == "3eme-annee"

    @pytest.mark.asyncio
    async def test_search_by_level_passes_args(self, tools, monkeypatch):
        captured = {}
        async def mock_search(level="", subject="", **kw):
            captured["level"] = level
            captured["subject"] = subject
            return json.dumps({"total_results": 0, "results": [], "markdown_table": ""})
        monkeypatch.setattr(tools, "search_devoirs", mock_search)
        await tools.search_by_level(level="9eme", subject="arabe")
        assert captured["level"] == "9eme"
        assert captured["subject"] == "arabe"


# ── Bug A: devoir.tn selectors (2-level navigation) ───────────────

YEAR_PAGE_HTML = """
<html>
<body>
  <!-- Sidebar noise (must be ignored) -->
  <div class="uk-card uk-card-default uk-card-small">
    <a href="https://www.tadris.tn/?تدريس.html">المنصة التعليمة 📺 Tadris.TN</a>
  </div>
  <div class="uk-alert">
    <a href="https://www.devoir.tn/boutique/">Boutique</a>
  </div>
  <aside class="sidebar">
    <a href="https://facebook.com/page">Facebook</a>
  </aside>

  <!-- Real navigation: zippy containers -->
  <div class="zippy-container noselect cc" dir="rtl">
    <a class="zippy bgb-orange">
      <h3>Production écrite</h3>
    </a>
    <div class="zippy-overflow m-0">
      <div class="zippy-content p-0">
        <a class="list-group-item d-b bgb-orange"
           href="../../primaire/السـ4ـنة/Production-écrite/Cours.html">
          <b>Cours</b> ( Production écrite )
        </a>
        <a class="list-group-item d-b bgb-orange"
           href="../../primaire/السـ4ـنة/Production-écrite/Devoirs.html">
          <b>Devoirs</b> ( Production écrite )
        </a>
      </div>
    </div>
  </div>

  <div class="zippy-container noselect cc" dir="rtl">
    <a class="zippy bgb-orange"><h3>الرياضيات</h3></a>
    <div class="zippy-overflow m-0">
      <div class="zippy-content p-0">
        <a class="list-group-item"
           href="../../primaire/السـ4ـنة/الرياضيات/تقييمات.html">
          تقييمات ( الرياضيات )
        </a>
      </div>
    </div>
  </div>

  <!-- A link NOT inside zippy (must be ignored) -->
  <a href="https://www.devoir.tn/boutique/">Boutique 2</a>
</body>
</html>
"""


SUBPAGE_HTML = """
<html>
<body>
  <div class="uk-card uk-card-default">
    <a href="https://www.tadris.tn/?ad.html">Ad</a>
  </div>

  <div class="file-box">
    <a href="https://www.devoir.tn/files/dev1.pdf">Devoir français - Production écrite 1</a>
  </div>
  <div class="file-box">
    <a href="https://www.devoir.tn/files/dev2.pdf">Devoir français - Production écrite 2</a>
  </div>

  <div class="doc-item">
    <a href="https://www.devoir.tn/files/dev3.pdf">Devoir maths - 3ème année T1</a>
  </div>

  <!-- Sidebar noise (must be ignored) -->
  <div class="uk-alert">
    <a href="https://www.devoir.tn/boutique/">Boutique</a>
  </div>
</body>
</html>
"""


class TestDevoirTnBugA:
    """Bug A: _search_devoir_tn doit crawler 2 niveaux (year page → sub-pages).

    La year page (/primaire/السـNـنة.html) liste les sous-pages par matière
    via `a.list-group-item` dans `div.zippy-container`, pas les PDFs directs.
    Les selectors actuels (div.preview, div.card, etc.) matchent le sidebar
    (uk-card, uk-alert, Tadris.TN ad, boutique) au lieu des vrais items.
    """

    def test_extract_subpages_filters_sidebar_noise(self, tools):
        """L'extracteur doit retourner SEULEMENT les list-group-item dans zippy-container."""
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(YEAR_PAGE_HTML, "html.parser")
        subpages = tools._extract_devoir_tn_subpages(soup)

        urls = [s["url"] for s in subpages]
        # Real navigation links (relative paths inside devoir.tn/primaire)
        assert any("Production-écrite/Cours.html" in u for u in urls)
        assert any("Production-écrite/Devoirs.html" in u for u in urls)
        assert any("الرياضيات/تقييمات.html" in u for u in urls)
        # Sidebar/noise URLs must NOT appear
        assert not any("tadris.tn" in u for u in urls), \
            "Tadris.TN sidebar ad must be filtered out"
        assert not any("/boutique/" in u for u in urls), \
            "Boutique sidebar link must be filtered out"
        assert not any("facebook.com" in u for u in urls), \
            "Sidebar Facebook link must be filtered out"

    def test_extract_subpages_returns_titles(self, tools):
        """Chaque subpage doit avoir un titre lisible depuis le h3 parent ou le text du link."""
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(YEAR_PAGE_HTML, "html.parser")
        subpages = tools._extract_devoir_tn_subpages(soup)

        # Au moins 3 subpages trouvées
        assert len(subpages) >= 3
        for sp in subpages:
            assert sp.get("title"), f"subpage missing title: {sp}"
            assert sp.get("url"), f"subpage missing url: {sp}"
            # Title should not be the placeholder
            assert sp["title"] != "Sans titre"

    def test_extract_documents_from_subpage(self, tools):
        """Sur une sub-page, l'extracteur doit retourner les vrais liens PDF/document."""
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(SUBPAGE_HTML, "html.parser")
        docs = tools._extract_devoir_tn_documents(soup)

        urls = [d["url"] for d in docs]
        # Real PDFs
        assert any("dev1.pdf" in u for u in urls)
        assert any("dev2.pdf" in u for u in urls)
        assert any("dev3.pdf" in u for u in urls)
        # Sidebar noise must be filtered
        assert not any("tadris.tn" in u for u in urls)
        assert not any("/boutique/" in u for u in urls)

    def test_two_level_crawl_end_to_end(self, tools, monkeypatch):
        """End-to-end: year page → sub-pages → documents. Mock HTTP responses."""
        # Mock session.get to return different HTML for year page vs sub-pages.
        # Year page URL path = /primaire/<file>.html  (2 slashes after host)
        # Sub-page  URL path = /primaire/<file>/<sub>/<file>.html  (4+ slashes)
        from unittest.mock import MagicMock

        def mock_get(url, **kwargs):
            resp = MagicMock()
            resp.raise_for_status = lambda: None
            if "/primaire/" in url and url.endswith(".html"):
                # Distinguish year page (no further sub-folders) from sub-page
                # by counting path segments after /primaire/.
                after_primaire = url.split("/primaire/", 1)[1]
                if after_primaire.count("/") == 0:
                    # Year page: /primaire/<file>.html
                    resp.content = YEAR_PAGE_HTML.encode("utf-8")
                else:
                    # Sub-page: /primaire/<file>/<sub>/<file>.html
                    resp.content = SUBPAGE_HTML.encode("utf-8")
            else:
                resp.content = SUBPAGE_HTML.encode("utf-8")
            return resp

        monkeypatch.setattr(tools.session, "get", mock_get)

        results, errors = tools._search_devoir_tn(
            level="4eme-annee-primaire", subject="francais",
        )

        # Should have crawled year page → sub-pages → found real documents
        assert len(results) > 0, "Should find documents via 2-level crawl"
        # No sidebar noise
        for r in results:
            assert "tadris.tn" not in r["url"], f"Tadris.TN in result: {r}"
            assert "/boutique/" not in r["url"], f"Boutique in result: {r}"

    def test_search_devoirs_primaire_filters_sidebar(self, tools, monkeypatch):
        """Bug A fix: _search_devoir_tn(level=primaire) ne doit retourner AUCUN
        sidebar noise (Tadris.TN, boutique, facebook) après le crawl 2-level."""
        from unittest.mock import MagicMock

        def mock_get(url, **kwargs):
            resp = MagicMock()
            resp.raise_for_status = lambda: None
            if "/primaire/" in url and url.endswith(".html"):
                after_primaire = url.split("/primaire/", 1)[1]
                if after_primaire.count("/") == 0:
                    resp.content = YEAR_PAGE_HTML.encode("utf-8")
                else:
                    resp.content = SUBPAGE_HTML.encode("utf-8")
            else:
                resp.content = SUBPAGE_HTML.encode("utf-8")
            return resp

        monkeypatch.setattr(tools.session, "get", mock_get)
        monkeypatch.setattr(tools.valves, "max_results_per_site", 5)

        results, errors = tools._search_devoir_tn(
            level="primaire", subject="francais",
        )

        for r in results:
            assert "tadris.tn" not in r["url"], f"Tadris.TN sidebar leak: {r}"
            assert "/boutique/" not in r["url"], f"Boutique sidebar leak: {r}"
            assert "facebook.com" not in r["url"], f"Facebook sidebar leak: {r}"
