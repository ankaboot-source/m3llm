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


# ── Stubs (devoirplus, bacweb, tunitests) ──────────────────────────

class TestStubs:
    def test_devoirplus_stub_returns_error(self, tools):
        results, errors = tools._search_devoirplus()
        assert results == []
        assert len(errors) == 1
        assert "SPA" in errors[0]["error"] or "scraping" in errors[0]["error"].lower()

    def test_bacweb_stub_returns_error(self, tools):
        results, errors = tools._search_bacweb()
        assert results == []
        assert len(errors) == 1
        assert "SSL" in errors[0]["error"] or "inaccessible" in errors[0]["error"].lower()

    def test_tunitests_stub_returns_error(self, tools):
        results, errors = tools._search_tunitests()
        assert results == []
        assert len(errors) == 1
        assert "interactif" in errors[0]["error"].lower() or "tunitests" in errors[0]["error"].lower()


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


# ── Valves defaults ────────────────────────────────────────────────

class TestValves:
    def test_default_valves(self, tools):
        assert tools.valves.max_results_per_site == 10
        assert tools.valves.timeout_seconds == 15
        assert "devoirat" in tools.valves.enabled_sites
        assert "devoir_tn" in tools.valves.enabled_sites
        assert "tunisiecollege" in tools.valves.enabled_sites
        assert "reviserbac" in tools.valves.enabled_sites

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