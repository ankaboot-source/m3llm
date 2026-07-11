"""
Unit tests for json2docx plugin
"""

import json
import os
import tempfile
import threading
import io
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

import pytest


def _free_port():
    """Find a free TCP port by binding to port 0."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _SupabaseStorageHandler(BaseHTTPRequestHandler):
    """Minimal Supabase Storage API simulator for upload tests."""

    bucket_exists = False
    bucket_check_status = 200
    bucket_check_body = b"{}"
    create_bucket_status = 201
    upload_status = 200
    requests_log: list = []

    def _respond(self, status, body=b"{}", content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _log(self, method, path, status):
        if self.requests_log is not None:
            self.requests_log.append({"method": method, "path": path, "status": status})

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/storage/v1/bucket/"):
            self._log("GET", self.path, self.bucket_check_status)
            self._respond(self.bucket_check_status, self.bucket_check_body)
        else:
            self._log("GET", self.path, 404)
            self._respond(404, b"{}")

    def do_POST(self):
        parsed = urlparse(self.path)
        content_length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(content_length)
        if self.path == "/storage/v1/bucket":
            self.bucket_exists = True
            self._log("POST", self.path, self.create_bucket_status)
            self._respond(self.create_bucket_status, b"{}")
        elif parsed.path.startswith("/storage/v1/object/"):
            self._log("POST", self.path, self.upload_status)
            self._respond(self.upload_status, b"{}")
        else:
            self._log("POST", self.path, 404)
            self._respond(404, b"{}")

    def log_message(self, format, *args):
        pass


@pytest.fixture
def fake_supabase():
    """Start a local HTTP server that mimics Supabase Storage.

    Yields a dict with ``url`` and ``reset`` helper. The handler class
    attributes are reset before each test so tests don't leak state.
    """
    port = _free_port()
    server = HTTPServer(("127.0.0.1", port), _SupabaseStorageHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    log = []
    _SupabaseStorageHandler.bucket_exists = False
    _SupabaseStorageHandler.bucket_check_status = 200
    _SupabaseStorageHandler.bucket_check_body = b"{}"
    _SupabaseStorageHandler.create_bucket_status = 201
    _SupabaseStorageHandler.upload_status = 200
    _SupabaseStorageHandler.requests_log = log

    def reset():
        log.clear()
        _SupabaseStorageHandler.bucket_exists = False
        _SupabaseStorageHandler.bucket_check_status = 200
        _SupabaseStorageHandler.bucket_check_body = b"{}"
        _SupabaseStorageHandler.create_bucket_status = 201
        _SupabaseStorageHandler.upload_status = 200

    yield {"url": f"http://127.0.0.1:{port}", "reset": reset, "log": log}
    server.shutdown()


@pytest.fixture
def tools():
    """Create a Tools instance with a tmp output dir."""
    from json2docx import Tools
    t = Tools()
    t.valves.default_output_dir = tempfile.mkdtemp(prefix="json2docx_test_")
    return t


@pytest.fixture
def output_path():
    """Yield a tmp path for a DOCX file and clean up after."""
    fd, path = tempfile.mkstemp(suffix=".docx", prefix="json2docx_test_")
    os.close(fd)
    yield path
    if os.path.exists(path):
        os.remove(path)


def all_paragraphs(doc):
    """Yield every paragraph in the document, recursing into table cells.

    ``doc.paragraphs`` only returns body-level paragraphs; content that lives
    inside table cells (e.g. fiche section frames, nested tables) is hidden
    unless we recurse. Useful for asserting on rendered text or per-paragraph
    formatting (bidi, borders, breaks) regardless of nesting depth.
    """
    for p in doc.paragraphs:
        yield p
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    yield p
                for nested in cell.tables:
                    for nrow in nested.rows:
                        for ncell in nrow.cells:
                            for np in ncell.paragraphs:
                                yield np


class TestValves:
    def test_default_output_dir(self, tools):
        assert tools.valves.default_output_dir.startswith("/tmp") or \
               tools.valves.default_output_dir.startswith("/var/folders")

    def test_default_font(self, tools):
        assert tools.valves.default_font == "Calibri"

    def test_default_font_size(self, tools):
        assert tools.valves.default_font_size_pt == 11


class TestTemplateAliases:
    def test_resume_canonical(self, tools):
        assert tools._canonical_template_name("resume") == "resume"
        assert tools._canonical_template_name("cv") == "resume"

    def test_cover_letter_canonical(self, tools):
        assert tools._canonical_template_name("cover_letter") == "cover_letter"
        assert tools._canonical_template_name("coverletter") == "cover_letter"
        assert tools._canonical_template_name("lm") == "cover_letter"
        assert tools._canonical_template_name("lettre_motivation") == "cover_letter"

    def test_unknown_template(self, tools):
        assert tools._canonical_template_name("nope") is None
        assert tools._canonical_template_name("") is None

    def test_list_templates(self, tools):
        names = tools.list_templates()
        assert "resume" in names
        assert "cover_letter" in names

    def test_fiche_canonical(self, tools):
        assert tools._canonical_template_name("fiche") == "fiche"
        assert tools._canonical_template_name("sheet") == "fiche"
        assert tools._canonical_template_name("info_sheet") == "fiche"

    def test_list_templates_includes_fiche(self, tools):
        names = tools.list_templates()
        assert "fiche" in names


class TestGenerateDocxCoverLetter:
    def test_french_returns_path(self, tools, output_path):
        content = {
            "language": "fr",
            "name": "Ali Ben Ali",
            "contact_lines": ["ali@email.com", "Tunis"],
            "date": "01/06/2026",
            "recipient": ["TechCorp", "Tunis"],
            "subject": "Candidature au poste de Dev",
            "body_paragraphs": [
                "Madame, Monsieur,",
                "Candidature pour le poste de **Dev**.",
            ],
            "signature": "Ali Ben Ali",
        }
        result = tools.generate_docx("cover_letter", content, output_path=output_path)
        assert result == output_path
        assert os.path.exists(output_path)
        assert os.path.getsize(output_path) > 1000
        # DOCX = ZIP → PK magic bytes
        with open(output_path, "rb") as f:
            assert f.read(2) == b"PK"

    def test_arabic_runs_without_error(self, tools, output_path):
        content = {
            "language": "ar",
            "name": "محمد بن محمد",
            "contact_lines": ["تونس"],
            "date": "01/06/2026",
            "recipient": ["السيد/ة مدير/ة الموارد البشرية"],
            "subject": "الموضوع: طلب توظيف",
            "body_paragraphs": ["يشرفني التقدم لشغل منصب **مطور**."],
            "signature": "محمد بن محمد",
        }
        result = tools.generate_docx("cover_letter", content, output_path=output_path)
        assert result == output_path
        assert os.path.exists(output_path)

    def test_accepts_json_string(self, tools, output_path):
        content_dict = {
            "language": "fr",
            "name": "X",
            "contact_lines": ["y"],
            "body_paragraphs": ["Bonjour"],
            "signature": "X",
        }
        result = tools.generate_docx("cover_letter", json.dumps(content_dict), output_path=output_path)
        assert result == output_path

    def test_invalid_json_returns_error(self, tools, output_path):
        result = tools.generate_docx("cover_letter", "not json {{{", output_path=output_path)
        assert result.startswith("{")
        assert "error" in json.loads(result)

    def test_unknown_template_returns_error(self, tools, output_path):
        result = tools.generate_docx("nonexistent", {}, output_path=output_path)
        assert result.startswith("{")
        assert "error" in json.loads(result)

    def test_empty_content_returns_error(self, tools, output_path):
        result = tools.generate_docx("cover_letter", [], output_path=output_path)
        assert result.startswith("{")
        assert "error" in json.loads(result)

    def test_auto_output_path(self, tools):
        content = {"language": "fr", "name": "Auto", "body_paragraphs": ["Hi"]}
        result = tools.generate_docx("cover_letter", content)
        assert not result.startswith("{")
        assert os.path.exists(result)
        os.remove(result)

    def test_extra_data_json_error_is_actionable(self, tools, output_path):
        """'Extra data' JSON errors must include a hint telling the model how
        to self-correct (trailing text after the JSON object)."""
        result = tools.generate_docx(
            "cover_letter", '{"name": "X"} extra garbage', output_path=output_path
        )
        assert result.startswith("{")
        payload = json.loads(result)
        assert "error" in payload
        assert "Extra data" in payload["error"]
        assert "trailing text" in payload["error"]

    def test_schema_mismatch_suggests_fiche(self, tools, output_path):
        """Sending exercises/lessons content to cover_letter must return a
        clear error suggesting the 'fiche' template, not a silent empty doc."""
        content = {"exercises": [{"chapter": "S1", "items": ["q1"]}]}
        result = tools.generate_docx("cover_letter", content, output_path=output_path)
        assert result.startswith("{")
        payload = json.loads(result)
        assert "error" in payload
        assert "cover_letter" in payload["error"]
        assert "fiche" in payload["error"]

    def test_schema_mismatch_foreign_keys(self, tools, output_path):
        """Foreign keys only (no expected key) → error even for fiche."""
        content = {"exercises": [{"chapter": "S1", "items": []}]}
        result = tools.generate_docx("fiche", content, output_path=output_path)
        assert result.startswith("{")
        payload = json.loads(result)
        assert "error" in payload
        assert "fiche" in payload["error"]

    def test_minimal_content_still_renders(self, tools, output_path):
        """Permissive check: a single expected key (e.g. just 'name') must
        still render, not trigger a schema error."""
        result = tools.generate_docx("resume", {"name": "Solo"}, output_path=output_path)
        assert result == output_path
        assert os.path.exists(output_path)


class TestGenerateDocxResume:
    def test_resume_returns_path(self, tools, output_path):
        content = {
            "name": "May Riley",
            "contact_lines": ["email", "phone"],
            "sections": [
                {"heading": "Profile", "content": [
                    {"type": "paragraph", "text": "Experienced manager."},
                ]},
                {"heading": "Experience", "content": [
                    {"type": "entry", "title": "Manager | Co", "bullets": ["Did X", "Did Y"]},
                ]},
                {"heading": "Skills", "content": [
                    {"type": "skills_columns", "columns": [
                        ["Python", "Django"],
                        ["React", "Vue"],
                    ]},
                ]},
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path
        assert os.path.exists(output_path)
        assert os.path.getsize(output_path) > 1000

    def test_resume_alias_cv(self, tools, output_path):
        content = {"name": "Test", "sections": []}
        result = tools.generate_docx("cv", content, output_path=output_path)
        assert result == output_path
        assert os.path.exists(output_path)


class TestCoverLetterTemplate:
    """The cover-letter template is bundled in ``templates/cover_letter.docx``."""

    def test_template_file_exists(self):
        from pathlib import Path
        path = Path(__file__).parent / "templates" / "cover_letter.docx"
        assert path.is_file(), f"Missing bundled template: {path}"
        assert path.stat().st_size > 5000  # ~25 KB expected

    def test_cover_letter_uses_title_subtitle_heading_styles(self, tools, output_path):
        """The bundled template provides Title / Subtitle / Heading 2 styles;
        the renderer must use them so the design carries through."""
        from docx import Document

        tools.generate_docx(
            "cover_letter",
            {
                "language": "fr",
                "name": "Test Name",
                "contact_lines": ["Paris", "test@x.fr"],
                "date": "01/06/2026",
                "subject": "Candidature",
                "body_paragraphs": ["Madame, Monsieur,", "Texte du corps."],
                "signature": "Test Name",
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        styles_used = {p.style.name for p in doc.paragraphs if p.text.strip()}
        assert "Title" in styles_used, "name should be styled as Title"
        assert "Subtitle" in styles_used, "contact line should be styled as Subtitle"
        assert "Heading 2" in styles_used, "date and subject should be Heading 2"

    def test_cover_letter_has_divider_table(self, tools, output_path):
        """The m3llm divider (single-cell table with top border) must appear
        between the contact block and the date."""
        from docx import Document

        tools.generate_docx(
            "cover_letter",
            {
                "language": "fr",
                "name": "Test",
                "contact_lines": ["Paris"],
                "date": "01/06/2026",
                "body_paragraphs": ["Bonjour"],
                "signature": "Test",
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        # At least one table (the divider)
        assert len(doc.tables) >= 1
        # The divider table has a top border in m3llm Deep Mocha #4A3A30
        tbl = doc.tables[0]
        tblPr = tbl._element.find(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tblPr"
        )
        assert tblPr is not None
        tblBorders = tblPr.find(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tblBorders"
        )
        assert tblBorders is not None, "divider must declare table borders"
        top = tblBorders.find(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}top"
        )
        assert top is not None
        assert top.get(
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}color"
        ) == "4A3A30"

    def test_cover_letter_page_is_a4(self, tools, output_path):
        """m3llm standardises on A4 (210×297 mm = 11906×16838 DXA) for both
        resume and cover letter. Verify via the section's pgSz element."""
        from docx import Document
        from docx.oxml.ns import qn

        tools.generate_docx(
            "cover_letter",
            {"name": "T", "body_paragraphs": ["Hi"]},
            output_path=output_path,
        )
        doc = Document(output_path)
        sectPr = doc.sections[0]._sectPr
        pgSz = sectPr.find(qn("w:pgSz"))
        assert pgSz.get(qn("w:w")) == "11906"
        assert pgSz.get(qn("w:h")) == "16838"


class TestContentRendering:
    """Validate the actual rendered DOCX content."""

    def test_cover_letter_contains_name_and_signature(self, tools, output_path):
        from docx import Document

        content = {
            "language": "fr",
            "name": "UniqueNameMarker",
            "contact_lines": [],
            "body_paragraphs": ["UniqueBodyMarker"],
            "signature": "UniqueSignatureMarker",
        }
        tools.generate_docx("cover_letter", content, output_path=output_path)
        doc = Document(output_path)
        all_text = "\n".join(p.text for p in doc.paragraphs)
        assert "UniqueNameMarker" in all_text
        assert "UniqueBodyMarker" in all_text
        assert "UniqueSignatureMarker" in all_text
        # ** markers should be stripped
        assert "**" not in all_text

    def test_resume_uses_title_style(self, tools, output_path):
        from docx import Document

        content = {
            "name": "ResumeName",
            "sections": [
                {"heading": "SectionOne", "content": [
                    {"type": "entry", "title": "JobTitle", "bullets": ["BulletOne"]},
                ]},
            ],
        }
        tools.generate_docx("resume", content, output_path=output_path)
        doc = Document(output_path)
        # First paragraph should be Title style
        assert doc.paragraphs[0].style.name == "Title"
        assert doc.paragraphs[0].text == "ResumeName"
        # Find a heading 1 and a list bullet (built-in python-docx names)
        style_names = [p.style.name for p in doc.paragraphs]
        assert "Heading 1" in style_names
        assert "List Bullet" in style_names

    def test_resume_role_appears_under_name(self, tools, output_path):
        """The optional ``role`` field renders as a subtitle directly under the name."""
        from docx import Document

        content = {
            "name": "TargetName",
            "role": "Senior Product Manager — CRM/CDP",
            "sections": [],
        }
        tools.generate_docx("resume", content, output_path=output_path)
        doc = Document(output_path)
        # First paragraph: name in Title style
        assert doc.paragraphs[0].style.name == "Title"
        assert doc.paragraphs[0].text == "TargetName"
        # Second paragraph: role subtitle (not Title, not Heading)
        role_p = doc.paragraphs[1]
        assert "Senior Product Manager" in role_p.text
        assert role_p.style.name not in ("Title", "Heading 1", "Heading 2")

    def test_resume_arabic_rtl_alignment(self, tools, output_path):
        """``language='ar'`` switches every paragraph to right-aligned + bidi."""
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn

        content = {
            "language": "ar",
            "name": "اسم تجريبي",
            "contact_lines": ["تونس", "+216"],
            "sections": [
                {"heading": "الخبرة", "content": [
                    {"type": "entry", "title": "دور — شركة", "bullets": ["إنجاز ١", "إنجاز ٢"]},
                ]},
            ],
        }
        tools.generate_docx("resume", content, output_path=output_path)
        doc = Document(output_path)
        # Title should be right-aligned + bidi
        title_p = doc.paragraphs[0]
        assert title_p.alignment == WD_ALIGN_PARAGRAPH.RIGHT
        assert title_p._p.find(qn("w:pPr")) is not None
        assert title_p._p.find(qn("w:pPr")).find(qn("w:bidi")) is not None
        # Every non-empty paragraph should be RTL
        for p in doc.paragraphs:
            if p.text.strip():
                assert p.alignment == WD_ALIGN_PARAGRAPH.RIGHT, f"'{p.text[:30]}' not RTL"
                pPr = p._p.find(qn("w:pPr"))
                assert pPr is not None and pPr.find(qn("w:bidi")) is not None


class TestReusability:
    """Ensure the plugin can be called from another module (not just OpenWebUI)."""

    def test_direct_import(self):
        from json2docx import Tools
        t = Tools()
        assert t is not None
        assert hasattr(t, "generate_docx")
        assert hasattr(t, "list_templates")

    def test_repeated_calls_dont_accumulate(self, tools, output_path):
        """Calling generate_docx multiple times should not concatenate content."""
        from docx import Document

        content1 = {"language": "fr", "name": "First", "body_paragraphs": ["First body"]}
        tools.generate_docx("cover_letter", content1, output_path=output_path)
        doc1 = Document(output_path)
        text1 = "\n".join(p.text for p in doc1.paragraphs)

        content2 = {"language": "fr", "name": "Second", "body_paragraphs": ["Second body"]}
        tools.generate_docx("cover_letter", content2, output_path=output_path)
        doc2 = Document(output_path)
        text2 = "\n".join(p.text for p in doc2.paragraphs)

        # Second call's output should NOT contain "First"
        assert "First" not in text2 or "First body" not in text2
        assert "Second" in text2


class TestFicheTemplate:
    """The fiche template is built programmatically with a page border."""

    def test_fiche_page_is_a4(self, tools, output_path):
        from docx import Document
        from docx.oxml.ns import qn

        tools.generate_docx(
            "fiche",
            {"title": "Test", "sections": []},
            output_path=output_path,
        )
        doc = Document(output_path)
        sectPr = doc.sections[0]._sectPr
        pgSz = sectPr.find(qn("w:pgSz"))
        assert pgSz.get(qn("w:w")) == "11906"
        assert pgSz.get(qn("w:h")) == "16838"

    def test_fiche_has_page_border(self, tools, output_path):
        from docx import Document
        from docx.oxml.ns import qn

        tools.generate_docx(
            "fiche",
            {"title": "Test", "sections": []},
            output_path=output_path,
        )
        doc = Document(output_path)
        sectPr = doc.sections[0]._sectPr
        pgBorders = sectPr.find(qn("w:pgBorders"))
        assert pgBorders is not None, "fiche must have a page border"
        assert pgBorders.get(qn("w:offsetFrom")) == "page"
        # All four sides present, thin, Deep Mocha color
        for side in ("top", "left", "bottom", "right"):
            border = pgBorders.find(qn(f"w:{side}"))
            assert border is not None, f"missing page border side: {side}"
            assert border.get(qn("w:color")) == "4A3A30"
            assert border.get(qn("w:val")) == "single"
            assert border.get(qn("w:sz")) == "6", f"{side} border not thin (sz=6)"

    def test_fiche_renders_title_and_subtitle(self, tools, output_path):
        from docx import Document

        tools.generate_docx(
            "fiche",
            {
                "title": "Conseils pour nourrisson",
                "subtitle": "Guide pratique pour jeunes parents",
                "sections": [],
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        texts = [p.text for p in doc.paragraphs if p.text.strip()]
        assert "Conseils pour nourrisson" in texts
        assert "Guide pratique pour jeunes parents" in texts
        # Title should use the Title style
        title_p = next(p for p in doc.paragraphs if p.text == "Conseils pour nourrisson")
        assert title_p.style.name == "Title"
        # Subtitle should use the Subtitle style
        subtitle_p = next(p for p in doc.paragraphs if p.text == "Guide pratique pour jeunes parents")
        assert subtitle_p.style.name == "Subtitle"

    def test_fiche_section_has_thick_frame(self, tools, output_path):
        """Each section is wrapped in a 1×1 table with a thick Deep Mocha border."""
        from docx import Document
        from docx.oxml.ns import qn

        tools.generate_docx(
            "fiche",
            {
                "title": "Test",
                "sections": [
                    {"heading": "Sommeil", "content": [
                        {"type": "paragraph", "text": "Dormez bien."},
                    ]},
                ],
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        # At least one table (the section frame)
        assert len(doc.tables) >= 1
        frame = doc.tables[0]
        # 1×1 table
        assert len(frame.rows) == 1
        assert len(frame.columns) == 1
        # Thick border (w:sz="18" ≈ 2.25pt) in Deep Mocha on all sides
        tblPr = frame._element.find(qn("w:tblPr"))
        assert tblPr is not None
        tblBorders = tblPr.find(qn("w:tblBorders"))
        assert tblBorders is not None, "section frame must declare borders"
        for side in ("top", "left", "bottom", "right"):
            border = tblBorders.find(qn(f"w:{side}"))
            assert border is not None, f"missing frame border side: {side}"
            assert border.get(qn("w:sz")) == "18", f"{side} border not thick (sz=18)"
            assert border.get(qn("w:color")) == "4A3A30"
        # Cell padding (tcMar) — ~150 twips per side
        tcPr = frame.cell(0, 0)._tc.find(qn("w:tcPr"))
        assert tcPr is not None
        tcMar = tcPr.find(qn("w:tcMar"))
        assert tcMar is not None, "section frame must have cell padding"
        for side in ("top", "left", "bottom", "right"):
            mar = tcMar.find(qn(f"w:{side}"))
            assert mar is not None, f"missing tcMar side: {side}"
            assert mar.get(qn("w:w")) == "150"
            assert mar.get(qn("w:type")) == "dxa"
        # Heading text appears inside the frame cell
        cell_text = frame.cell(0, 0).text
        assert "Sommeil" in cell_text
        assert "Dormez bien." in cell_text

    def test_fiche_footer_has_avatar_and_brand_text(self, tools, output_path):
        """Footer: chechia avatar (InlineShape) + brand text in section footer.

        The footer now lives in ``section.footer`` (repeats on every page)
        rather than being appended to the body. It contains the chechia
        avatar, the French line 'Généré par m3llm.cafe', and the Arabic
        line 'صنع بواسطة m3llm.cafe' (which replaced the old English
        'Generated by m3llm.cafe').
        """
        from docx import Document
        from pathlib import Path

        # Ensure the avatar asset exists for this test
        chechia = Path(__file__).parent / "templates" / "chechia.png"
        assert chechia.is_file(), "chechia.png must exist for footer test"

        tools.generate_docx(
            "fiche",
            {"title": "Test", "sections": []},
            output_path=output_path,
        )
        doc = Document(output_path)
        # Avatar image lives in the section footer — doc.inline_shapes only
        # counts body-level shapes, so check the footer XML for <w:drawing>.
        footer = doc.sections[0].footer
        footer_xml = footer._element.xml
        assert "<w:drawing" in footer_xml or "w:drawing" in footer_xml, \
            "footer must embed the chechia avatar (no <w:drawing> in footer)"
        # Branded text appears in the section footer paragraphs
        footer_text = "\n".join(p.text for p in footer.paragraphs)
        assert "Généré par m3llm.cafe" in footer_text
        assert "صنع بواسطة m3llm.cafe" in footer_text
        # The old English line must NOT be present anymore
        assert "Generated by m3llm.cafe" not in footer_text

    def test_fiche_footer_text_only_when_avatar_missing(self, tools, output_path, monkeypatch):
        """If chechia.png is missing, footer renders text only — no error."""
        from docx import Document
        from pathlib import Path

        # Point TEMPLATES_DIR to a temp dir with no chechia.png
        import json2docx.json2docx as j2d
        fake_dir = Path(output_path).parent / "no_templates"
        fake_dir.mkdir(exist_ok=True)
        monkeypatch.setattr(j2d, "TEMPLATES_DIR", fake_dir)

        result = tools.generate_docx(
            "fiche",
            {"title": "Test", "sections": []},
            output_path=output_path,
        )
        assert result == output_path, "should not return an error"
        doc = Document(output_path)
        footer = doc.sections[0].footer
        footer_text = "\n".join(p.text for p in footer.paragraphs)
        assert "Généré par m3llm.cafe" in footer_text
        assert "صنع بواسطة m3llm.cafe" in footer_text
        # No inline shapes (avatar missing)
        assert len(doc.inline_shapes) == 0

    def test_fiche_arabic_rtl_alignment(self, tools, output_path):
        """``language='ar'`` switches title + section content to RTL.

        Footer brand text stays CENTER-aligned (it's a signature) but
        still gets bidi markup. The footer now lives in the section
        footer (repeats on every page), so it is checked separately
        from the body paragraphs.
        """
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn

        tools.generate_docx(
            "fiche",
            {
                "language": "ar",
                "title": "نصائح للرضع",
                "subtitle": "دليل عملي",
                "sections": [
                    {"heading": "النوم", "content": [
                        {"type": "paragraph", "text": "نم جيداً."},
                        {"type": "bullets", "items": ["نقطة ١", "نقطة ٢"]},
                    ]},
                ],
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        # Title should be right-aligned + bidi
        title_p = doc.paragraphs[0]
        assert title_p.alignment == WD_ALIGN_PARAGRAPH.RIGHT
        pPr = title_p._p.find(qn("w:pPr"))
        assert pPr is not None and pPr.find(qn("w:bidi")) is not None

        # Footer brand text — centered + bidi (NOT right-aligned).
        # The footer now lives in section.footer (repeats on every page)
        # rather than being appended to the body, so we check it there.
        footer_texts = {"Généré par m3llm.cafe", "صنع بواسطة m3llm.cafe"}
        footer = doc.sections[0].footer
        for p in footer.paragraphs:
            if not p.text.strip():
                continue
            pPr = p._p.find(qn("w:pPr"))
            assert pPr is not None, f"footer '{p.text[:30]}' missing pPr"
            assert pPr.find(qn("w:bidi")) is not None, \
                f"footer '{p.text[:30]}' missing bidi"
            if p.text in footer_texts:
                assert p.alignment == WD_ALIGN_PARAGRAPH.CENTER, \
                    f"footer '{p.text}' should be CENTER, got {p.alignment}"

        # Every non-empty body paragraph should have bidi and be
        # RIGHT-aligned. Recurse into table cells — section content
        # (heading "النوم", body "نم جيداً.", bullets "نقطة ١"/"نقطة ٢")
        # lives inside the section frame, not in doc.paragraphs.
        for p in all_paragraphs(doc):
            if not p.text.strip():
                continue
            pPr = p._p.find(qn("w:pPr"))
            assert pPr is not None, f"'{p.text[:30]}' missing pPr"
            assert pPr.find(qn("w:bidi")) is not None, \
                f"'{p.text[:30]}' missing bidi"
            assert p.alignment == WD_ALIGN_PARAGRAPH.RIGHT, \
                f"'{p.text[:30]}' not RTL (expected RIGHT, got {p.alignment})"

    def test_fiche_renders_all_content_types(self, tools, output_path):
        """paragraph, bullets, table, divider, page_break all render inside frames."""
        from docx import Document
        from docx.oxml.ns import qn

        tools.generate_docx(
            "fiche",
            {
                "title": "Test",
                "sections": [
                    {"heading": "Section A", "content": [
                        {"type": "paragraph", "text": "ParaText"},
                        {"type": "bullets", "items": ["BulletOne", "BulletTwo"]},
                        {"type": "table", "rows": [["a", "b"], ["c", "d"]]},
                        {"type": "divider"},
                        {"type": "page_break"},
                        {"type": "paragraph", "text": "AfterBreak"},
                    ]},
                    {"heading": "Section B", "content": [
                        {"type": "paragraph", "text": "SecondSection"},
                    ]},
                ],
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        all_text = "\n".join(p.text for p in all_paragraphs(doc))
        # Paragraph text
        assert "ParaText" in all_text
        # Bullet text
        assert "BulletOne" in all_text
        assert "BulletTwo" in all_text
        # Section headings
        assert "Section A" in all_text
        assert "Section B" in all_text
        assert "SecondSection" in all_text
        # Paragraph that follows a page break must still render
        assert "AfterBreak" in all_text
        # Two section frames (2 top-level tables)
        assert len(doc.tables) == 2
        # The nested table inside Section A's frame cell: 2 rows × 2 cols
        nested = doc.tables[0].cell(0, 0).tables[0]
        assert len(nested.rows) == 2
        assert len(nested.columns) == 2
        # Nested table cell values
        assert nested.cell(0, 0).text == "a"
        assert nested.cell(0, 1).text == "b"
        assert nested.cell(1, 0).text == "c"
        assert nested.cell(1, 1).text == "d"
        # Divider rendered: at least one paragraph in a section frame cell
        # carries a w:pBdr / w:bottom border.
        divider_found = False
        for p in all_paragraphs(doc):
            pPr = p._p.find(qn("w:pPr"))
            if pPr is None:
                continue
            pBdr = pPr.find(qn("w:pBdr"))
            if pBdr is None:
                continue
            if pBdr.find(qn("w:bottom")) is not None:
                divider_found = True
                break
        assert divider_found, "divider block must render as a paragraph with w:bottom border"
        # Page break rendered: at least one paragraph in a section frame cell
        # contains a w:br element with w:type="page".
        page_break_found = False
        for p in all_paragraphs(doc):
            for br in p._p.iter(qn("w:br")):
                if br.get(qn("w:type")) == "page":
                    page_break_found = True
                    break
            if page_break_found:
                break
        assert page_break_found, "page_break block must render as a w:br with w:type=page"

    def test_fiche_markdown_links_and_bold(self, tools, output_path):
        """Markdown ``[text](url)`` links and ``**bold**`` render as real
        hyperlinks / bold runs — not raw markdown text.

        Regression test for the bug where ``[Tekiano](https://...)`` appeared
        verbatim in the generated DOCX. The fix added ``_add_markdown_runs``
        which splits paragraph/bullet text on link and bold markers and
        builds proper ``<w:hyperlink>`` elements + bold runs.
        """
        from docx import Document
        from docx.oxml.ns import qn

        tools.generate_docx(
            "fiche",
            {
                "title": "Links",
                "sections": [
                    {"heading": "Sources", "content": [
                        {"type": "paragraph",
                         "text": "Article from [Tekiano](https://www.tekiano.com/article) today."},
                        {"type": "bullets", "items": [
                            "Read **important** news",
                            "See [MosaïqueFM](https://www.mosaiquefm.net/)",
                        ]},
                    ]},
                ],
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        all_text = "\n".join(p.text for p in all_paragraphs(doc))

        # 1. Raw markdown must NOT appear verbatim
        assert "[Tekiano]" not in all_text, \
            "raw markdown link text '[Tekiano]' should be parsed, not literal"
        assert "](https://" not in all_text, \
            "raw markdown URL syntax '](https://' should not appear"

        # 2. The link text and URL target should be present
        assert "Tekiano" in all_text
        assert "MosaïqueFM" in all_text

        # 3. At least one real <w:hyperlink> element exists in the document
        hyperlinks = doc.element.body.iter(qn("w:hyperlink"))
        assert any(True for _ in hyperlinks), \
            "markdown links must produce <w:hyperlink> elements"

        # 4. Bold text: **important** → bold run with text "important"
        bold_found = False
        for p in all_paragraphs(doc):
            for run in p.runs:
                if run.text == "important" and run.bold:
                    bold_found = True
                    break
            if bold_found:
                break
        assert bold_found, \
            "'**important**' must render as a bold run with text 'important'"

    def test_fiche_alias_sheet(self, tools, output_path):
        """The 'sheet' alias resolves to 'fiche'."""
        result = tools.generate_docx(
            "sheet",
            {"title": "Alias", "sections": []},
            output_path=output_path,
        )
        assert result == output_path
        assert os.path.exists(output_path)

    def test_fiche_alias_info_sheet(self, tools, output_path):
        """The 'info_sheet' alias resolves to 'fiche'."""
        result = tools.generate_docx(
            "info_sheet",
            {"title": "Alias", "sections": []},
            output_path=output_path,
        )
        assert result == output_path
        assert os.path.exists(output_path)

    def test_fiche_minimal_content(self, tools, output_path):
        """A fiche with only a title and no sections still generates valid DOCX."""
        result = tools.generate_docx(
            "fiche",
            {"title": "Minimal"},
            output_path=output_path,
        )
        assert result == output_path
        assert os.path.getsize(output_path) > 1000
        with open(output_path, "rb") as f:
            assert f.read(2) == b"PK"  # DOCX = ZIP

    def test_fiche_empty_sections_list(self, tools, output_path):
        """Empty sections list → title + footer only, no error."""
        result = tools.generate_docx(
            "fiche",
            {"title": "Empty", "sections": []},
            output_path=output_path,
        )
        assert result == output_path

    def test_fiche_accepts_json_string(self, tools, output_path):
        """Content can be passed as a JSON string."""
        import json as _json
        content = {"title": "JSON", "sections": [{"heading": "S", "content": [
            {"type": "paragraph", "text": "Hi"},
        ]}]}
        result = tools.generate_docx("fiche", _json.dumps(content), output_path=output_path)
        assert result == output_path

    def test_fiche_multiple_sections_each_has_frame(self, tools, output_path):
        """Multiple sections → multiple 1×1 frame tables."""
        from docx import Document

        tools.generate_docx(
            "fiche",
            {
                "title": "Multi",
                "sections": [
                    {"heading": "S1", "content": [{"type": "paragraph", "text": "A"}]},
                    {"heading": "S2", "content": [{"type": "paragraph", "text": "B"}]},
                    {"heading": "S3", "content": [{"type": "paragraph", "text": "C"}]},
                ],
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        frame_tables = [t for t in doc.tables if len(t.rows) == 1 and len(t.columns) == 1]
        assert len(frame_tables) >= 3, "each section must have its own frame"

    def test_fiche_alias_sheet(self, tools, output_path):
        """The 'sheet' alias resolves to 'fiche'."""
        result = tools.generate_docx(
            "sheet",
            {"title": "Alias", "sections": []},
            output_path=output_path,
        )
        assert result == output_path
        assert os.path.exists(output_path)

    def test_fiche_alias_info_sheet(self, tools, output_path):
        """The 'info_sheet' alias resolves to 'fiche'."""
        result = tools.generate_docx(
            "info_sheet",
            {"title": "Alias", "sections": []},
            output_path=output_path,
        )
        assert result == output_path
        assert os.path.exists(output_path)

    def test_fiche_minimal_content(self, tools, output_path):
        """A fiche with only a title and no sections still generates valid DOCX."""
        result = tools.generate_docx(
            "fiche",
            {"title": "Minimal"},
            output_path=output_path,
        )
        assert result == output_path
        assert os.path.getsize(output_path) > 1000
        with open(output_path, "rb") as f:
            assert f.read(2) == b"PK"  # DOCX = ZIP

    def test_fiche_empty_sections_list(self, tools, output_path):
        """Empty sections list → title + footer only, no error."""
        result = tools.generate_docx(
            "fiche",
            {"title": "Empty", "sections": []},
            output_path=output_path,
        )
        assert result == output_path

    def test_fiche_accepts_json_string(self, tools, output_path):
        """Content can be passed as a JSON string."""
        import json as _json
        content = {"title": "JSON", "sections": [{"heading": "S", "content": [
            {"type": "paragraph", "text": "Hi"},
        ]}]}
        result = tools.generate_docx("fiche", _json.dumps(content), output_path=output_path)
        assert result == output_path

    def test_fiche_multiple_sections_each_has_frame(self, tools, output_path):
        """Multiple sections → multiple 1×1 frame tables."""
        from docx import Document

        tools.generate_docx(
            "fiche",
            {
                "title": "Multi",
                "sections": [
                    {"heading": "S1", "content": [{"type": "paragraph", "text": "A"}]},
                    {"heading": "S2", "content": [{"type": "paragraph", "text": "B"}]},
                    {"heading": "S3", "content": [{"type": "paragraph", "text": "C"}]},
                ],
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        # 3 section frames = 3 tables (no nested tables in this case)
        frame_tables = [t for t in doc.tables if len(t.rows) == 1 and len(t.columns) == 1]
        assert len(frame_tables) >= 3, "each section must have its own frame"


class _FakeSession:
    """Minimal stand-in for ``requests.Session`` used by the image tests."""

    def __init__(self, calls, get_fn):
        self._calls = calls
        self._get_fn = get_fn

    def get(self, url, timeout=15):
        return self._get_fn(url, timeout=timeout)


class _ExplodingSession:
    """Session whose ``.get(...)`` always raises — used to assert graceful fallback."""

    def get(self, url, timeout=15):  # pragma: no cover — defensive
        raise RuntimeError(f"simulated network failure for {url}")


class TestImageBlock:
    """Validate the ``image`` content block type in resume and fiche templates.

    The image block downloads a raster image from a URL via
    ``self.session.get`` and embeds it as a centered picture (with an
    optional italic caption). SVG URLs and network errors must fall back
    to a placeholder paragraph so DOCX generation never crashes.
    """

    @staticmethod
    def _make_tiny_png() -> bytes:
        """Return a 1×1 red PNG (decodable by python-docx's add_picture)."""
        import struct
        import zlib

        sig = b"\x89PNG\r\n\x1a\n"

        def _chunk(name: bytes, data: bytes) -> bytes:
            crc = zlib.crc32(name + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + name + data + struct.pack(">I", crc)

        # IHDR: 1x1, 8-bit RGB
        ihdr_data = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
        # IDAT: 1 RGB pixel (red) preceded by a filter byte
        idat_data = zlib.compress(b"\x00\xff\x00\x00")
        return sig + _chunk(b"IHDR", ihdr_data) + _chunk(b"IDAT", idat_data) + _chunk(b"IEND", b"")

    def _install_fake_session(self, tools, *, body=None, raise_status=False):
        """Replace ``tools.session`` with a stub returning ``body`` for any URL.

        Returns the list that records every URL passed to ``.get`` so tests
        can assert the renderer hit the right endpoint(s).
        """
        if body is None:
            body = self._make_tiny_png()
        calls = []

        def _fake_get(url, timeout=15):
            calls.append(url)

            class _Resp:
                def __init__(self, content):
                    self.content = content
                    self.headers = {"Content-Type": "image/png"}

                def raise_for_status(self):
                    if raise_status:
                        raise RuntimeError("simulated HTTP error")

            return _Resp(body)

        tools.session = _FakeSession(calls, _fake_get)
        return calls

    def test_resume_image_block_embeds_raster(self, tools, output_path):
        """A raster URL produces a paragraph with an embedded inline shape."""
        from docx import Document

        calls = self._install_fake_session(tools)

        content = {
            "name": "Imagery",
            "sections": [
                {"heading": "Gallery", "content": [
                    {"type": "image",
                     "url": "https://example.com/photo.png",
                     "width_cm": 8,
                     "alt": "A scenic view"},
                ]},
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path
        assert calls == ["https://example.com/photo.png"]
        doc = Document(output_path)
        # An inline picture was embedded.
        assert len(doc.inline_shapes) >= 1, "raster image must embed an inline shape"
        # The alt text was rendered as an italic caption below the image.
        all_text = "\n".join(p.text for p in doc.paragraphs)
        assert "A scenic view" in all_text
        caption_para = [p for p in doc.paragraphs if p.text == "A scenic view"]
        assert caption_para, "caption paragraph missing"
        assert any(r.italic for r in caption_para[0].runs), "caption run must be italic"

    def test_resume_image_svg_falls_back_to_placeholder(self, tools, output_path):
        """An SVG URL does not crash; it renders an italic placeholder."""
        from docx import Document

        # session.get must NOT be called for SVG (we skip the network round-trip).
        # Use an exploding session to verify the SVG branch never reaches the network.
        tools.session = _ExplodingSession()

        content = {
            "name": "Svg",
            "sections": [
                {"heading": "H", "content": [
                    {"type": "image",
                     "url": "https://example.com/vector.svg",
                     "alt": "vector graphic"},
                ]},
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path
        doc = Document(output_path)
        all_text = "\n".join(p.text for p in doc.paragraphs)
        assert "vector graphic" in all_text
        assert "[Illustration:" in all_text
        # No network call was made (SVG branch never reaches self.session.get).
        # And no inline shape was added.
        assert len(doc.inline_shapes) == 0

    def test_resume_image_svg_without_alt(self, tools, output_path):
        """An SVG URL with no alt text still renders a generic placeholder."""
        from docx import Document

        tools.session = _ExplodingSession()

        content = {
            "name": "SvgNoAlt",
            "sections": [
                {"heading": "H", "content": [
                    {"type": "image", "url": "https://example.com/vector.svg"},
                ]},
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path
        doc = Document(output_path)
        all_text = "\n".join(p.text for p in doc.paragraphs)
        assert "[Illustration]" in all_text

    def test_resume_image_empty_url_is_skipped(self, tools, output_path):
        """An empty ``url`` is silently skipped — no paragraph, no error."""
        from docx import Document

        content = {
            "name": "NoImage",
            "sections": [
                {"heading": "H", "content": [
                    {"type": "image", "url": "", "alt": "should not appear"},
                ]},
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path
        doc = Document(output_path)
        all_text = "\n".join(p.text for p in doc.paragraphs)
        assert "should not appear" not in all_text
        assert len(doc.inline_shapes) == 0

    def test_resume_image_unreachable_url_falls_back(self, tools, output_path):
        """A network/HTTP error produces a placeholder, not a crash."""
        from docx import Document

        tools.session = _ExplodingSession()

        content = {
            "name": "Broken",
            "sections": [
                {"heading": "H", "content": [
                    {"type": "image",
                     "url": "https://example.com/missing.png",
                     "alt": "missing art"},
                ]},
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path
        doc = Document(output_path)
        all_text = "\n".join(p.text for p in doc.paragraphs)
        assert "missing art" in all_text
        # No inline shape — only the placeholder paragraph was added.
        assert len(doc.inline_shapes) == 0

    def test_fiche_image_block_embeds_raster(self, tools, output_path):
        """The image block also works inside a fiche section frame (cell)."""
        from docx import Document

        calls = self._install_fake_session(tools)

        content = {
            "title": "WithImage",
            "sections": [
                {"heading": "Section", "content": [
                    {"type": "image",
                     "url": "https://example.com/diagram.png",
                     "width_cm": 12,
                     "alt": "Diagram"},
                ]},
            ],
        }
        result = tools.generate_docx("fiche", content, output_path=output_path)
        assert result == output_path
        assert calls == ["https://example.com/diagram.png"]
        doc = Document(output_path)
        assert len(doc.inline_shapes) >= 1, "fiche image must embed an inline shape"
        all_text = "\n".join(p.text for p in all_paragraphs(doc))
        assert "Diagram" in all_text

    def test_nested_image_form(self, tools, output_path):
        """The LLM sometimes sends image fields nested under an ``image`` key.

        The renderer must accept both flat and nested forms so the model
        can send whichever shape it produces without silently dropping the
        picture.
        """
        import zipfile

        calls = self._install_fake_session(tools)

        nested_block = {
            "type": "image",
            "image": {
                "url": "https://example.com/nested.png",
                "width_cm": 8,
                "alt": "nested caption",
            },
            "text": "ignored extra field",
        }
        content = {
            "name": "Nested",
            "sections": [
                {"heading": "Gallery", "content": [nested_block]},
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path
        # The nested URL was extracted and used for the network call.
        assert calls == ["https://example.com/nested.png"]
        # An image was embedded in the package (word/media/...).
        with zipfile.ZipFile(output_path) as zf:
            media_names = [n for n in zf.namelist() if n.startswith("word/media/")]
        assert media_names, "nested-form image must embed into word/media/"

    def test_image_webp_is_converted_to_png(self, tools, output_path):
        """Hosts like Wikimedia serve WebP to Chrome-impersonating clients.

        python-docx cannot embed WebP, so the renderer must convert non-PNG /
        non-JPEG rasters to PNG via PIL before embedding. This test feeds a
        real WebP blob through the fake session and asserts an inline shape
        is produced (i.e. the conversion succeeded).
        """
        from docx import Document
        from PIL import Image

        # Build a 2×2 red WebP in memory.
        img = Image.new("RGB", (2, 2), (255, 0, 0))
        webp_buf = io.BytesIO()
        img.save(webp_buf, format="WEBP")
        webp_bytes = webp_buf.getvalue()

        calls = self._install_fake_session(tools, body=webp_bytes)
        # Override the fake response Content-Type to image/webp.
        original_get = tools.session.get

        def _webp_get(url, timeout=15):
            resp = original_get(url, timeout=timeout)
            resp.headers = {"Content-Type": "image/webp"}
            return resp

        tools.session.get = _webp_get

        content = {
            "name": "Webp",
            "sections": [
                {"heading": "H", "content": [
                    {"type": "image",
                     "url": "https://example.com/flag.webp",
                     "width_cm": 6,
                     "alt": "webp flag"},
                ]},
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path
        doc = Document(output_path)
        assert len(doc.inline_shapes) >= 1, "WebP must be converted to PNG and embedded"


class TestUploadToSupabase:
    """Validate _upload_to_supabase bucket check/create behavior."""

    def _docx_path(self):
        fd, path = tempfile.mkstemp(suffix=".docx", prefix="json2docx_upload_")
        os.close(fd)
        with open(path, "wb") as f:
            f.write(b"PK fake docx bytes")
        return path

    def test_400_bucket_not_found_triggers_create(self, tools, fake_supabase):
        """When GET bucket returns 400 with 'Bucket not found' body, the
        plugin must still attempt to create the bucket and upload the file.
        """
        _SupabaseStorageHandler.bucket_check_status = 400
        _SupabaseStorageHandler.bucket_check_body = json.dumps({
            "statusCode": "404",
            "error": "Bucket not found",
            "message": "Bucket not found",
        }).encode()

        local_path = self._docx_path()
        try:
            result = tools._upload_to_supabase(
                local_path=local_path,
                filename="test.docx",
                supabase_url=fake_supabase["url"],
                supabase_key="fake-key",
            )
        finally:
            if os.path.exists(local_path):
                os.remove(local_path)

        assert result == (
            f"{fake_supabase['url']}/storage/v1/object/public/m3llm-docs/test.docx"
        )
        log = fake_supabase["log"]
        assert any(r["method"] == "GET" and "/storage/v1/bucket/m3llm-docs" in r["path"] for r in log)
        assert any(r["method"] == "POST" and r["path"] == "/storage/v1/bucket" for r in log)
        assert any(r["method"] == "POST" and "/storage/v1/object/m3llm-docs/test.docx" in r["path"] for r in log)

    def test_404_bucket_not_found_triggers_create(self, tools, fake_supabase):
        """A genuine HTTP 404 must still trigger bucket creation."""
        _SupabaseStorageHandler.bucket_check_status = 404
        _SupabaseStorageHandler.bucket_check_body = b'{"message":"Bucket not found"}'

        local_path = self._docx_path()
        try:
            result = tools._upload_to_supabase(
                local_path=local_path,
                filename="test.docx",
                supabase_url=fake_supabase["url"],
                supabase_key="fake-key",
            )
        finally:
            if os.path.exists(local_path):
                os.remove(local_path)

        assert result == (
            f"{fake_supabase['url']}/storage/v1/object/public/m3llm-docs/test.docx"
        )
        assert any(r["method"] == "POST" and r["path"] == "/storage/v1/bucket" for r in fake_supabase["log"])

    def test_other_400_errors_still_fail(self, tools, fake_supabase):
        """A 400 that does NOT indicate a missing bucket must still error."""
        _SupabaseStorageHandler.bucket_check_status = 400
        _SupabaseStorageHandler.bucket_check_body = json.dumps({
            "statusCode": "400",
            "error": "Bad Request",
            "message": "Invalid bucket id",
        }).encode()

        local_path = self._docx_path()
        try:
            result = tools._upload_to_supabase(
                local_path=local_path,
                filename="test.docx",
                supabase_url=fake_supabase["url"],
                supabase_key="fake-key",
            )
        finally:
            if os.path.exists(local_path):
                os.remove(local_path)

        assert isinstance(result, dict)
        assert "error" in result
        assert "Bucket not found" not in result["error"]
        assert any(r["method"] == "GET" for r in fake_supabase["log"])
        assert not any(r["method"] == "POST" and r["path"] == "/storage/v1/bucket" for r in fake_supabase["log"])

    def test_public_url_uses_supabase_public_project_url_env(self, tools, fake_supabase, monkeypatch):
        """When SUPABASE_PUBLIC_PROJECT_URL env var is set, generate_docx must use it
        to build the public download URL while still using SUPABASE_URL for API calls.
        """
        public_host = "https://docs.m3llm.cafe"
        monkeypatch.setenv("SUPABASE_URL", fake_supabase["url"])
        monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "fake-key")
        monkeypatch.setenv("SUPABASE_PUBLIC_PROJECT_URL", public_host)

        content = {"title": "Test", "sections": []}
        result = tools.generate_docx("fiche", content)

        assert result.startswith(public_host)
        assert "/storage/v1/object/public/m3llm-docs/" in result
        # API calls went to the internal/fake URL (bucket check + upload)
        assert any(r["method"] == "GET" and "/storage/v1/bucket/m3llm-docs" in r["path"] for r in fake_supabase["log"])
        assert any(r["method"] == "POST" and "/storage/v1/object/" in r["path"] for r in fake_supabase["log"])

    def test_public_url_falls_back_to_supabase_url(self, tools, fake_supabase, monkeypatch):
        """When SUPABASE_PUBLIC_PROJECT_URL is not set, generate_docx falls back to SUPABASE_URL."""
        monkeypatch.setenv("SUPABASE_URL", fake_supabase["url"])
        monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "fake-key")
        monkeypatch.delenv("SUPABASE_PUBLIC_PROJECT_URL", raising=False)

        content = {"title": "Test", "sections": []}
        result = tools.generate_docx("fiche", content)

        assert result.startswith(fake_supabase["url"])


class TestNestedBlockForm:
    """Regression tests for the nested block form bug.

    The model frequently sends content blocks as ``{"<type>": {<fields>}}``
    (e.g. ``{"entry": {"title": ..., "bullets": [...]}}``) instead of the
    flat form ``{"type": "<type>", <fields>}``. Without ``_normalize_block``
    the type-inference falls through to ``paragraph`` with empty ``text``,
    producing an empty DOCX. These tests lock in the fix.
    """

    def test_resume_nested_entry_renders_title_and_bullets(self, tools, output_path):
        """``{"entry": {"title":..., "bullets":[...]}}`` must render as an entry."""
        content = {
            "name": "Test User",
            "sections": [
                {
                    "heading": "Experience",
                    "content": [
                        {
                            "entry": {
                                "title": "DevOps Engineer | Contoso",
                                "bullets": ["Kubernetes cluster setup", "CI/CD pipeline"],
                            }
                        }
                    ],
                }
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path

        from docx import Document
        doc = Document(output_path)
        texts = [p.text for p in all_paragraphs(doc)]
        assert any("DevOps Engineer" in t for t in texts), "Entry title not rendered"
        assert any("Kubernetes cluster setup" in t for t in texts), "Bullet 1 not rendered"
        assert any("CI/CD pipeline" in t for t in texts), "Bullet 2 not rendered"

    def test_resume_nested_skills_columns_renders_table(self, tools, output_path):
        """``{"skills_columns": {"columns": [[...], ...]}}`` must render the skills table."""
        content = {
            "name": "Test User",
            "sections": [
                {
                    "heading": "Skills",
                    "content": [
                        {
                            "skills_columns": {
                                "columns": [
                                    ["Linux", "Bash"],
                                    ["Docker", "Kubernetes"],
                                ]
                            }
                        }
                    ],
                }
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path

        from docx import Document
        doc = Document(output_path)
        texts = [p.text for p in all_paragraphs(doc)]
        assert any("Linux" in t for t in texts), "Skill 'Linux' not rendered"
        assert any("Docker" in t for t in texts), "Skill 'Docker' not rendered"

    def test_resume_nested_bullets_renders_items(self, tools, output_path):
        """``{"bullets": {"items": [...]}}`` must render as a bullet list."""
        content = {
            "name": "Test User",
            "sections": [
                {
                    "heading": "Languages",
                    "content": [
                        {"bullets": {"items": ["Arabic", "French", "English"]}},
                    ],
                }
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path

        from docx import Document
        doc = Document(output_path)
        texts = [p.text for p in all_paragraphs(doc)]
        assert any("Arabic" in t for t in texts), "Bullet 'Arabic' not rendered"
        assert any("French" in t for t in texts), "Bullet 'French' not rendered"
        assert any("English" in t for t in texts), "Bullet 'English' not rendered"

    def test_resume_nested_paragraph_renders_text(self, tools, output_path):
        """``{"paragraph": {"text": "..."}}`` must render the paragraph text."""
        content = {
            "name": "Test User",
            "sections": [
                {
                    "heading": "Summary",
                    "content": [
                        {"paragraph": {"text": "A short summary line."}},
                    ],
                }
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path

        from docx import Document
        doc = Document(output_path)
        texts = [p.text for p in all_paragraphs(doc)]
        assert any("A short summary line." in t for t in texts), "Paragraph text not rendered"

    def test_fiche_nested_entry_renders_title_and_bullets(self, tools, output_path):
        """Fiche template must also flatten nested blocks.

        Fiche doesn't support ``entry`` blocks, so we test with ``bullets``
        nested form which is a supported fiche block type.
        """
        content = {
            "title": "Fiche Test",
            "sections": [
                {
                    "heading": "Section 1",
                    "content": [
                        {"bullets": {"items": ["Point 1", "Point 2"]}},
                    ],
                }
            ],
        }
        result = tools.generate_docx("fiche", content, output_path=output_path)
        assert result == output_path

        from docx import Document
        doc = Document(output_path)
        texts = [p.text for p in all_paragraphs(doc)]
        assert any("Point 1" in t for t in texts), "Fiche bullet 1 not rendered"
        assert any("Point 2" in t for t in texts), "Fiche bullet 2 not rendered"

    def test_flat_form_still_works(self, tools, output_path):
        """Flat form ``{"type": "entry", ...}`` must still render correctly."""
        content = {
            "name": "Test User",
            "sections": [
                {
                    "heading": "Experience",
                    "content": [
                        {
                            "type": "entry",
                            "title": "Flat Form Role",
                            "bullets": ["Flat bullet"],
                        }
                    ],
                }
            ],
        }
        result = tools.generate_docx("resume", content, output_path=output_path)
        assert result == output_path

        from docx import Document
        doc = Document(output_path)
        texts = [p.text for p in all_paragraphs(doc)]
        assert any("Flat Form Role" in t for t in texts), "Flat entry title not rendered"
        assert any("Flat bullet" in t for t in texts), "Flat bullet not rendered"
