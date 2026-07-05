"""Unit tests for the docx2pdf tool plugin (PdfItDown-based, no output_path)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Make the plugin importable
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

# PdfItDown is a dependency — skip all conversion tests if not installed
try:
    from pdfitdown.pdfconversion import Converter
    PDFITDOWN_AVAILABLE = True
except ImportError:
    PDFITDOWN_AVAILABLE = False

from plugins.tools.docx2pdf.docx2pdf import Tools
from plugins.tools.json2docx.json2docx import Tools as Json2DocxTools


def _pdf_text(pdf_path: str) -> str:
    """Extract text from a PDF using pdftotext (poppler)."""
    try:
        out = subprocess.run(
            ["pdftotext", pdf_path, "-"],
            capture_output=True, timeout=30, check=False,
        )
        return out.stdout.decode("utf-8", errors="ignore")
    except (FileNotFoundError, subprocess.SubprocessError):
        return ""


def _make_sample_docx(path: str) -> str:
    """Generate a small DOCX with json2docx for conversion tests."""
    tool = Json2DocxTools()
    content = {
        "title": "Test Fiche — docx2pdf",
        "subtitle": "Unit test document",
        "sections": [
            {
                "heading": "Points clés",
                "content": [
                    {"type": "bullets", "items": [
                        "Premier point important",
                        "Deuxième point avec **gras**",
                        "Lien vers [Tekiano](https://www.tekiano.com)",
                    ]},
                ],
            },
            {
                "heading": "Exemple",
                "content": [
                    {"type": "paragraph", "text": "Ceci est un paragraphe de test."},
                ],
            },
        ],
    }
    return tool.generate_docx("fiche", content, output_path=path)


class TestValves(unittest.TestCase):
    """Tests for Valves configuration."""

    def test_default_valves(self):
        tool = Tools()
        self.assertEqual(tool.valves.bucket_name, "m3llm-docs")
        self.assertEqual(tool.valves.supabase_url, "")
        self.assertEqual(tool.valves.supabase_service_role_key, "")

    def test_no_output_dir_valve(self):
        """v2.0 removed output_path — no default_output_dir valve."""
        tool = Tools()
        self.assertFalse(hasattr(tool.valves, "default_output_dir"))
        self.assertFalse(hasattr(tool.valves, "soffice_path"))


class TestConvertToPdf(unittest.TestCase):
    """Tests for the convert_to_pdf method (no output_path parameter)."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="docx2pdf_test_")
        self.tool = Tools()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_basic_conversion_returns_pdf(self):
        docx_path = _make_sample_docx(str(Path(self.tmpdir) / "sample.docx"))
        result = self.tool.convert_to_pdf(docx_path)
        # Without Supabase, returns a temp path
        self.assertTrue(result.endswith(".pdf"))
        self.assertTrue(os.path.isfile(result), f"PDF not created at {result}")
        size = os.path.getsize(result)
        self.assertGreater(size, 1000, "PDF too small — likely empty/corrupt")

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_no_output_path_parameter(self):
        """convert_to_pdf must NOT accept output_path (v2.0 breaking change)."""
        import inspect
        sig = inspect.signature(Tools.convert_to_pdf)
        params = list(sig.parameters.keys())
        self.assertEqual(params, ["self", "docx_path"],
                         f"convert_to_pdf should only take docx_path, got {params}")

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_missing_source_raises(self):
        with self.assertRaises(FileNotFoundError):
            self.tool.convert_to_pdf("/nonexistent/path/file.docx")

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_conversion_preserves_hyperlinks(self):
        """Hyperlinks should be preserved in the PDF (annotation URIs)."""
        docx_path = _make_sample_docx(str(Path(self.tmpdir) / "links.docx"))
        pdf_path = self.tool.convert_to_pdf(docx_path)
        with open(pdf_path, "rb") as fh:
            data = fh.read()
        self.assertIn(b"tekiano.com", data.lower(),
                      "Hyperlink URL not found in PDF — links may not be preserved")

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_conversion_preserves_body_text(self):
        """Body text should be extractable from the PDF."""
        docx_path = _make_sample_docx(str(Path(self.tmpdir) / "body.docx"))
        pdf_path = self.tool.convert_to_pdf(docx_path)
        text = _pdf_text(pdf_path)
        self.assertIn("Test Fiche", text)
        self.assertIn("Points clés", text)

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_conversion_preserves_brand_text(self):
        """The FR footer text should be in the PDF (AR footer is a known limitation)."""
        docx_path = _make_sample_docx(str(Path(self.tmpdir) / "brand.docx"))
        pdf_path = self.tool.convert_to_pdf(docx_path)
        text = _pdf_text(pdf_path)
        self.assertIn("m3llm.cafe", text,
                      "Brand text 'm3llm.cafe' not found in PDF text layer")

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_temp_cleanup_on_second_call(self):
        """Second conversion should clean up the first temp PDF."""
        docx1 = _make_sample_docx(str(Path(self.tmpdir) / "first.docx"))
        result1 = self.tool.convert_to_pdf(docx1)
        self.assertTrue(os.path.isfile(result1))
        docx2 = _make_sample_docx(str(Path(self.tmpdir) / "second.docx"))
        result2 = self.tool.convert_to_pdf(docx2)
        self.assertTrue(os.path.isfile(result2))
        # First temp should be cleaned up
        self.assertFalse(os.path.isfile(result1),
                         "First temp PDF should be cleaned up after second call")


class TestAsyncToolMethod(unittest.TestCase):
    """Tests for the async convert_docx_to_pdf OpenWebUI method."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="docx2pdf_async_")
        self.tool = Tools()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_async_method_returns_pdf(self):
        import asyncio
        docx_path = _make_sample_docx(str(Path(self.tmpdir) / "async.docx"))
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(
                self.tool.convert_docx_to_pdf(docx_path)
            )
        finally:
            loop.close()
        self.assertTrue(result.endswith(".pdf"))
        self.assertTrue(os.path.isfile(result))

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_async_method_no_output_path_param(self):
        """Async method must NOT accept output_path."""
        import inspect
        sig = inspect.signature(self.tool.convert_docx_to_pdf)
        params = list(sig.parameters.keys())
        self.assertNotIn("output_path", params)

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_async_method_error_returns_json(self):
        import asyncio
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(
                self.tool.convert_docx_to_pdf("/nonexistent/file.docx")
            )
        finally:
            loop.close()
        self.assertIn("error", result)


class TestEndToEndFicheToPdf(unittest.TestCase):
    """End-to-end: json2docx fiche → docx2pdf PDF with hyperlinks + brand."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="e2e_fiche_")
        self.docx_tool = Json2DocxTools()
        self.pdf_tool = Tools()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_fiche_with_markdown_links_to_pdf(self):
        """Full pipeline: fiche JSON with markdown links → DOCX → PDF."""
        content = {
            "title": "Fiche de révision — Test E2E",
            "subtitle": "Test end-to-end",
            "sections": [
                {"heading": "Sources", "content": [
                    {"type": "bullets", "items": [
                        "Article [Tekiano](https://www.tekiano.com/article1)",
                        "Radio [MosaïqueFM](https://www.mosaiquefm.net)",
                    ]},
                ]},
                {"heading": "Résumé", "content": [
                    {"type": "paragraph", "text": "Un paragraphe avec **gras** pour tester."},
                ]},
            ],
        }
        docx_path = self.docx_tool.generate_docx(
            "fiche", content, output_path=str(Path(self.tmpdir) / "e2e.docx")
        )
        self.assertTrue(os.path.isfile(docx_path))
        pdf_path = self.pdf_tool.convert_to_pdf(docx_path)
        self.assertTrue(os.path.isfile(pdf_path))
        # Hyperlinks preserved (URLs in PDF annotation URIs — binary-safe)
        with open(pdf_path, "rb") as fh:
            data = fh.read()
        self.assertIn(b"tekiano.com", data.lower())
        self.assertIn(b"mosaiquefm.net", data.lower())
        # Brand text preserved (extracted via pdftotext)
        text = _pdf_text(pdf_path)
        self.assertIn("m3llm.cafe", text)

    @unittest.skipUnless(PDFITDOWN_AVAILABLE, "pdfitdown not installed")
    def test_arabic_fiche_body_text_preserved(self):
        """Arabic body text should be preserved in the PDF (footer AR is a known limitation)."""
        content = {
            "language": "ar",
            "title": "مراجعة شاملة",
            "sections": [
                {"heading": "التعريف", "content": [
                    {"type": "paragraph", "text": "التركيب الضوئي عملية حيوية."},
                    {"type": "bullets", "items": ["الماء", "ثاني أكسيد الكربون", "الضوء"]},
                ]},
            ],
        }
        docx_path = self.docx_tool.generate_docx(
            "fiche", content, output_path=str(Path(self.tmpdir) / "ar.docx")
        )
        pdf_path = self.pdf_tool.convert_to_pdf(docx_path)
        text = _pdf_text(pdf_path)
        # Arabic body text should be present
        self.assertTrue(any(ord(c) > 0x600 for c in text),
                        "No Arabic characters found in PDF text — body Arabic should be preserved")


if __name__ == "__main__":
    unittest.main()