"""Unit tests for scripts/collect_administrative.py (offline, no network).

Run with: python -m pytest scripts/test_unit_collect.py -v
"""
from __future__ import annotations

import re
import sys
from datetime import date
from importlib import import_module
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))


@pytest.fixture
def coll():
    return import_module("collect_administrative")


class _FakeResponse:
    def __init__(self, text: str, status_code: int = 200):
        self.text, self.status_code = text, status_code
    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _FakeSession:
    def __init__(self, pages: dict[str, str]):
        self.pages = pages
    def get(self, url: str, timeout: int = 0):
        slug = url.rsplit("/", 1)[-1]
        return _FakeResponse(self.pages.get(slug, ""), 200 if slug in self.pages else 404)


LISTING_HTML = (
    '<html><body>'
    '<a href="/fr/procedures/delivrance-cin">CIN</a>'
    '<a href="/fr/procedures/mariage-civil">M</a>'
    '<a href="/fr/procedures/foo">F</a>'
    '<a href="/fr/procedures/delivrance-cin">dup</a>'
    '<a href="/fr/other">skip</a>'
    '</body></html>'
)
PROCEDURE_HTML = """<html><body><h1>Délivrance de la CIN</h1>
<h2>Résumé</h2><p>Obtention de la carte d'identité.</p>
<h2>Pré-requis</h2><ul><li>Être tunisien</li><li>Avoir 18 ans</li></ul>
<h2>Pièces à fournir</h2><ul><li>Photo</li><li>Justificatif de domicile</li></ul>
<h2>Étapes</h2><ol><li>Déposer le dossier</li><li>Retirer la CIN</li></ol>
<h2>Recours</h2><ul><li>Tribunal administratif</li></ul>
<h2>Dernière mise à jour</h2><p>15/03/2025</p>
</body></html>"""
class TestDomainMapping:
    CASES = [
        ("delivrance-cin", "Délivrance CIN", "etat_civil"),
        ("mariage-civil", "Mariage civil", "etat_civil"),
        ("declaration-impot", "Impôt", "fiscalite"),
        ("immatriculation-cnss", "CNSS", "securite_sociale"),
        ("permis-construire", "Permis de construire", "foncier_urbanisme"),
        ("inscription-universite", "Université", "education"),
        ("permis-conduire", "Permis de conduire", "transport_permis"),
        ("controle-technique", "Contrôle technique", "transport_permis"),
        ("creation-entreprise", "Entreprise", "entreprise"),
        ("registre-commerce", "Registre de commerce", "entreprise"),
    ]
    @pytest.mark.parametrize("slug,title,expected", CASES)
    def test_keyword_match(self, coll, slug, title, expected):
        assert coll.map_domain(slug, title) == expected
    def test_fallback_to_autres(self, coll):
        assert coll.map_domain("xyz-abc-123", "Foo bar baz") == "autres"
    def test_fallback_logs_warning(self, coll, caplog):
        with caplog.at_level("WARNING", logger="collect_administrative"):
            coll.map_domain("xyz", "Foo bar")
        assert any("No domain match" in m for m in caplog.messages)


class TestSlugToFilename:
    @pytest.mark.parametrize("slug,expected", [
        ("delivrance-cin", "delivrance-cin"),
        ("  ", "procedure"),
    ])
    def test_basic(self, coll, slug, expected):
        assert coll.slug_to_filename(slug) == expected
    def test_unsafe_chars_collapsed(self, coll):
        assert coll.slug_to_filename("foo/bar baz?") == "foo-bar-baz"

def _make_proc(coll, pieces=None, **overrides):
    return coll.Procedure(
        slug="delivrance-cin", title="Délivrance de la CIN",
        summary="Obtention de la carte d'identité nationale.",
        prerequis=["Tunisien", "18 ans"],
        pieces=pieces if pieces is not None else ["Photo", "Justificatif de domicile"],
        etapes=["Déposer le dossier", "Retirer la CIN"],
        recours=["Tribunal administratif"],
        date_publication="2025-03-15", **overrides,
    )


class TestFicheGeneration:
    REQUIRED = (
        "titre:", "domaine:", "organisme:", "source_url:",
        "reference_juridique:", "date_publication:", "date_collecte:",
        "duree:", "frais:", "lieu:", "pour_aller_plus_loin:",
    )
    NEEDLES = (
        "# Délivrance de la CIN", "## Pré-requis", "## Pièces à fournir",
        "## Procédure", "1. Déposer le dossier",
        "## Recours en cas de refus", "## Pour aller plus loin", "idaraty.tn",
    )
    def test_front_matter_has_all_required_fields(self, coll):
        front = coll.build_front_matter(_make_proc(coll))
        assert front.startswith("---\n") and front.rstrip().endswith("---")
        for f in self.REQUIRED:
            assert f in front, f"Missing YAML field: {f}"
        assert f"date_collecte: {date.today().isoformat()}" in front
        assert "domaine: etat_civil" in front
    def test_yaml_escape_quotes_dangerous_strings(self, coll):
        out = coll._yaml_escape("Title: with colon")
        assert out.startswith('"') and out.endswith('"')
    def test_fiche_includes_all_sections(self, coll):
        for n in self.NEEDLES:
            assert n in coll.build_fiche(_make_proc(coll))
    def test_fiche_omits_pieces_when_empty(self, coll):
        assert "## Pièces à fournir" not in coll.build_fiche(_make_proc(coll, pieces=[]))
    def test_fiche_inserts_placeholder_when_no_existing(self, coll, tmp_path):
        fiche = coll.build_fiche(_make_proc(coll), existing_path=tmp_path / "missing.md")
        assert "SECTION MANUELLE" in fiche and coll.CONSEILS_HEADER in fiche


class TestConseilsPreservation:
    @staticmethod
    def _existing_md(coll) -> str:
        return (
            "---\ntitre: Old\ndomaine: etat_civil\n---\n\n# Old\n\n## Pré-requis\n- x\n\n"
            f"{coll.CONSEILS_HEADER}\n"
            "Gardez le récépissé — c'est la seule preuve de dépôt.\n"
            "Arrivez tôt pour éviter la file.\n\n"
            "## Pour aller plus loin\n- [link](https://idaraty.tn)\n"
        )
    def test_conseils_extracted_from_existing(self, coll):
        body = coll.extract_conseils(self._existing_md(coll))
        assert body and body.startswith(coll.CONSEILS_HEADER)
        assert "récépissé" in body and "Arrivez tôt" in body
        assert "Pour aller plus loin" not in body
    def test_conseils_not_in_existing_returns_none(self, coll):
        assert coll.extract_conseils("---\nfoo: bar\n---\n\n# T\n\n## Pré-requis\n- x\n") is None
    def test_regenerate_preserves_existing_conseils(self, coll, tmp_path):
        path = tmp_path / "etat_civil" / "delivrance-cin.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self._existing_md(coll), encoding="utf-8")
        new_fiche = coll.build_fiche(_make_proc(coll), existing_path=path)
        assert "récépissé" in new_fiche and "Arrivez tôt" in new_fiche
        assert "SECTION MANUELLE" not in new_fiche
    def test_regenerate_inserts_placeholder_when_missing(self, coll, tmp_path):
        path = tmp_path / "etat_civil" / "delivrance-cin.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "---\ntitre: x\ndomaine: etat_civil\n---\n\n# x\n\n## Pré-requis\n- a\n",
            encoding="utf-8",
        )
        assert "SECTION MANUELLE" in coll.build_fiche(_make_proc(coll), existing_path=path)


class TestHtmlParsing:
    def test_listing_extracts_unique_procedure_slugs(self, coll):
        soup = BeautifulSoup(LISTING_HTML, "html.parser")
        pattern = re.compile(r"^/fr/procedures/([a-z0-9][a-z0-9\-]*)/?$")
        found: set[str] = set()
        for a in soup.find_all("a", href=True):
            href = a.get("href")
            if not isinstance(href, str):
                continue
            m = pattern.match(href)
            if m:
                found.add(m.group(1))
        assert found == {"delivrance-cin", "mariage-civil", "foo"}
    def test_parse_procedure_extracts_sections(self, coll):
        proc = coll.parse_procedure("delivrance-cin", PROCEDURE_HTML)
        assert proc.title == "Délivrance de la CIN"
        assert "carte d'identité" in proc.summary
        assert proc.prerequis == ["Être tunisien", "Avoir 18 ans"]
        assert proc.pieces == ["Photo", "Justificatif de domicile"]
        assert proc.etapes == ["Déposer le dossier", "Retirer la CIN"]
        assert proc.recours == ["Tribunal administratif"]
        assert proc.date_publication == "2025-03-15"
    def test_process_procedure_writes_file(self, coll, tmp_path, monkeypatch):
        monkeypatch.setattr(coll, "OUTPUT_ROOT", tmp_path)
        out = coll.process_procedure(
            _FakeSession({"delivrance-cin": PROCEDURE_HTML}),
            "delivrance-cin", dry_run=False, verbose=False,
        )
        assert out is not None and out.exists()
        content = out.read_text(encoding="utf-8")
        assert "# Délivrance de la CIN" in content
        assert "domaine: etat_civil" in content

