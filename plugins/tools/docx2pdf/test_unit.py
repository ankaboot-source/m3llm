"""Unit tests for the docx2pdf tool plugin (v3.0.0 — URL-based API).

The tool accepts a Supabase Storage public URL pointing to a .docx file,
downloads it, converts it to PDF via PdfItDown, uploads the PDF to Supabase,
and returns the public PDF URL.

Tests use a local HTTP server to simulate Supabase Storage (both for
downloading the source DOCX and for uploading the generated PDF).
"""

import http.server
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlparse

# Make the plugin importable
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from plugins.tools.docx2pdf.docx2pdf import Tools
from plugins.tools.json2docx.json2docx import Tools as Json2DocxTools


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------

def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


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


class _StorageHandler(http.server.BaseHTTPRequestHandler):
    """Minimal Supabase Storage API simulator.

    Serves:
    - GET /storage/v1/object/public/{bucket}/{path}  → returns the stored DOCX bytes
    - POST /storage/v1/bucket                        → create bucket (idempotent)
    - POST /storage/v1/object/{bucket}/{path}        → upload (stores bytes in memory)
    """

    storage: dict = {}  # path → bytes (class-level, reset per test)
    bucket_created: bool = False

    def _respond(self, status, body=b"{}", content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        # Public object download: /storage/v1/object/public/{bucket}/{path}
        if parsed.path.startswith("/storage/v1/object/public/"):
            key = parsed.path[len("/storage/v1/object/public/"):]
            data = self.storage.get(key)
            if data is None:
                self._respond(404, b'{"error":"not found"}')
            else:
                self._respond(200, data, "application/octet-stream")
        else:
            self._respond(404, b"{}")

    def do_POST(self):
        parsed = urlparse(self.path)
        content_length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(content_length)

        if parsed.path == "/storage/v1/bucket":
            self.bucket_created = True
            self._respond(201, b'{"id":"m3llm-docs"}')
        elif parsed.path.startswith("/storage/v1/object/"):
            key = parsed.path[len("/storage/v1/object/"):]
            self.storage[key] = body
            self._respond(200, b'{"Key":"' + key.encode() + b'"}')
        else:
            self._respond(404, b"{}")

    def log_message(self, *args):
        pass  # silence


class _StorageServer:
    """Context manager for the simulated Supabase Storage server."""

    def __init__(self):
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.server = http.server.HTTPServer(
            ("127.0.0.1", self.port), _StorageHandler
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        _StorageHandler.storage = {}
        _StorageHandler.bucket_created = False
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    def upload_docx(self, filename: str, docx_bytes: bytes) -> str:
        """Store a DOCX in the simulated storage and return its public URL."""
        key = f"m3llm-docs/{filename}"
        _StorageHandler.storage[key] = docx_bytes
        return f"{self.url}/storage/v1/object/public/{key}"

    def get_uploaded_pdf(self, filename: str) -> bytes:
        """Retrieve an uploaded PDF from the simulated storage."""
        key = f"m3llm-docs/pdfs/{filename}"
        return _StorageHandler.storage.get(key, b"")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestValves(unittest.TestCase):
    """Tests for Valves configuration."""

    def test_default_valves(self):
        tool = Tools()
        self.assertEqual(tool.valves.bucket_name, "m3llm-docs")
        self.assertEqual(tool.valves.supabase_url, "")
        self.assertEqual(tool.valves.supabase_public_url, "")
        self.assertEqual(tool.valves.supabase_service_role_key, "")

    def test_custom_valves(self):
        tool = Tools()
        tool.valves.bucket_name = "custom-bucket"
        self.assertEqual(tool.valves.bucket_name, "custom-bucket")


class TestValidateSupabaseUrl(unittest.TestCase):
    """Tests for _validate_supabase_url."""

    def setUp(self):
        self.tool = Tools()
        self.tool.valves.supabase_public_url = "https://db.m3llm.cafe"
        self.tool.valves.supabase_url = "http://kong:8000"
        self.tool.valves.supabase_service_role_key = "fake-key"

    def test_valid_supabase_url_accepted(self):
        url = "https://db.m3llm.cafe/storage/v1/object/public/m3llm-docs/fiche_test.docx"
        # Should not raise
        self.tool._validate_supabase_url(url)

    def test_wrong_host_rejected(self):
        url = "https://evil.com/storage/v1/object/public/m3llm-docs/fiche.docx"
        with self.assertRaises(ValueError) as ctx:
            self.tool._validate_supabase_url(url)
        self.assertIn("does not match", str(ctx.exception))

    def test_non_storage_path_rejected(self):
        url = "https://db.m3llm.cafe/some/other/path/fiche.docx"
        with self.assertRaises(ValueError) as ctx:
            self.tool._validate_supabase_url(url)
        self.assertIn("Supabase Storage public URL", str(ctx.exception))

    def test_no_supabase_configured_rejected(self):
        tool = Tools()
        tool.valves.supabase_url = ""
        tool.valves.supabase_public_url = ""
        with self.assertRaises(ValueError) as ctx:
            tool._validate_supabase_url("https://example.com/storage/v1/object/public/x/doc.docx")
        self.assertIn("not configured", str(ctx.exception))

    def test_env_var_fallback_for_validation(self):
        """When valves are empty, env vars should be used as fallback."""
        tool = Tools()
        tool.valves.supabase_url = ""
        tool.valves.supabase_public_url = ""
        url = "https://db.m3llm.cafe/storage/v1/object/public/m3llm-docs/fiche.docx"
        with patch.dict(os.environ, {
            "SUPABASE_URL": "http://kong:8000",
            "SUPABASE_PUBLIC_PROJECT_URL": "https://db.m3llm.cafe",
            "SUPABASE_SERVICE_ROLE_KEY": "fake-key",
        }):
            # Should not raise — env vars provide the config
            tool._validate_supabase_url(url)
            resolved = tool._resolve_supabase_config()
            self.assertEqual(resolved[0], "http://kong:8000")
            self.assertEqual(resolved[1], "https://db.m3llm.cafe")
            self.assertEqual(resolved[2], "fake-key")

    def test_valves_take_priority_over_env(self):
        """Valves should take priority over env vars."""
        tool = Tools()
        tool.valves.supabase_url = "http://valve-url"
        tool.valves.supabase_public_url = "https://valve-public"
        tool.valves.supabase_service_role_key = "valve-key"
        with patch.dict(os.environ, {
            "SUPABASE_URL": "http://env-url",
            "SUPABASE_PUBLIC_PROJECT_URL": "https://env-public",
            "SUPABASE_SERVICE_ROLE_KEY": "env-key",
        }):
            resolved = tool._resolve_supabase_config()
            self.assertEqual(resolved[0], "http://valve-url")
            self.assertEqual(resolved[1], "https://valve-public")
            self.assertEqual(resolved[2], "valve-key")

    def test_falls_back_to_supabase_url_host(self):
        """When supabase_public_url is empty, supabase_url host is used."""
        tool = Tools()
        tool.valves.supabase_public_url = ""
        tool.valves.supabase_url = "http://kong:8000"
        # URL with host "kong" should be accepted
        url = "http://kong:8000/storage/v1/object/public/m3llm-docs/fiche.docx"
        tool._validate_supabase_url(url)  # should not raise

    def test_invalid_url_rejected(self):
        url = "not-a-url"
        with self.assertRaises(ValueError) as ctx:
            self.tool._validate_supabase_url(url)
        self.assertIn("no host", str(ctx.exception).lower())


class TestConvertToPdf(unittest.TestCase):
    """End-to-end tests for convert_to_pdf using a simulated Supabase server."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="docx2pdf_test_")
        self.server = _StorageServer()
        self.server.__enter__()
        self.tool = Tools()
        self.tool.valves.supabase_url = self.server.url
        self.tool.valves.supabase_public_url = self.server.url
        self.tool.valves.supabase_service_role_key = "fake-key"

    def tearDown(self):
        self.server.__exit__(None, None, None)
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_full_pipeline_returns_pdf_url(self):
        """Generate DOCX → upload to simulated storage → convert → get PDF URL."""
        # 1. Generate a DOCX
        docx_path = _make_sample_docx(str(Path(self.tmpdir) / "sample.docx"))
        with open(docx_path, "rb") as fh:
            docx_bytes = fh.read()

        # 2. Upload it to the simulated storage
        docx_url = self.server.upload_docx("sample.docx", docx_bytes)

        # 3. Convert
        pdf_url = self.tool.convert_to_pdf(docx_url)

        # 4. Verify the returned URL
        self.assertIn("/storage/v1/object/public/m3llm-docs/pdfs/", pdf_url)
        self.assertTrue(pdf_url.endswith(".pdf"))

        # 5. Verify the PDF was actually uploaded
        pdf_filename = pdf_url.split("/")[-1]
        pdf_bytes = self.server.get_uploaded_pdf(pdf_filename)
        self.assertGreater(len(pdf_bytes), 500, "Uploaded PDF is too small")
        # PDF magic bytes
        self.assertEqual(pdf_bytes[:4], b"%PDF")

    def test_wrong_host_raises_value_error(self):
        docx_url = "https://evil.com/storage/v1/object/public/m3llm-docs/fiche.docx"
        with self.assertRaises(ValueError):
            self.tool.convert_to_pdf(docx_url)

    def test_non_storage_url_raises_value_error(self):
        docx_url = f"{self.server.url}/some/other/path.docx"
        with self.assertRaises(ValueError):
            self.tool.convert_to_pdf(docx_url)

    def test_download_failure_raises_runtime_error(self):
        """A URL that points to a non-existent object should fail at download."""
        docx_url = f"{self.server.url}/storage/v1/object/public/m3llm-docs/nonexistent.docx"
        with self.assertRaises(RuntimeError) as ctx:
            self.tool.convert_to_pdf(docx_url)
        self.assertIn("download", str(ctx.exception).lower())


class TestAsyncToolMethod(unittest.TestCase):
    """Tests for the async convert_docx_to_pdf OpenWebUI method."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="docx2pdf_async_")
        self.server = _StorageServer()
        self.server.__enter__()
        self.tool = Tools()
        self.tool.valves.supabase_url = self.server.url
        self.tool.valves.supabase_public_url = self.server.url
        self.tool.valves.supabase_service_role_key = "fake-key"

    def tearDown(self):
        self.server.__exit__(None, None, None)
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_async_returns_pdf_url(self):
        import asyncio

        docx_path = _make_sample_docx(str(Path(self.tmpdir) / "async.docx"))
        with open(docx_path, "rb") as fh:
            docx_bytes = fh.read()
        docx_url = self.server.upload_docx("async.docx", docx_bytes)

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(
                self.tool.convert_docx_to_pdf(docx_url)
            )
        finally:
            loop.close()

        self.assertIn("/storage/v1/object/public/", result)
        self.assertTrue(result.endswith(".pdf"))

    def test_async_error_returns_json(self):
        import asyncio

        # Invalid URL → should return {"error": "..."}
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(
                self.tool.convert_docx_to_pdf("https://evil.com/storage/v1/object/public/x/y.docx")
            )
        finally:
            loop.close()

        self.assertIn("error", result)
        parsed = json.loads(result)
        self.assertIn("error", parsed)


class TestEndToEndFicheToPdf(unittest.TestCase):
    """End-to-end: json2docx fiche → simulated Supabase → docx2pdf PDF."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="e2e_fiche_")
        self.server = _StorageServer()
        self.server.__enter__()
        self.docx_tool = Json2DocxTools()
        self.pdf_tool = Tools()
        self.pdf_tool.valves.supabase_url = self.server.url
        self.pdf_tool.valves.supabase_public_url = self.server.url
        self.pdf_tool.valves.supabase_service_role_key = "fake-key"

    def tearDown(self):
        self.server.__exit__(None, None, None)
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_fiche_with_markdown_links_to_pdf(self):
        """Full pipeline: fiche JSON with markdown links → DOCX → Supabase → PDF."""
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
        # 1. Generate DOCX
        docx_path = self.docx_tool.generate_docx(
            "fiche", content, output_path=str(Path(self.tmpdir) / "e2e.docx")
        )
        with open(docx_path, "rb") as fh:
            docx_bytes = fh.read()

        # 2. Upload to simulated storage
        docx_url = self.server.upload_docx("e2e.docx", docx_bytes)

        # 3. Convert to PDF
        pdf_url = self.pdf_tool.convert_to_pdf(docx_url)

        # 4. Verify
        self.assertIn("/storage/v1/object/public/m3llm-docs/pdfs/", pdf_url)
        pdf_filename = pdf_url.split("/")[-1]
        pdf_bytes = self.server.get_uploaded_pdf(pdf_filename)
        self.assertGreater(len(pdf_bytes), 500)
        self.assertEqual(pdf_bytes[:4], b"%PDF")

    def test_arabic_fiche_to_pdf(self):
        """Arabic RTL fiche → DOCX → Supabase → PDF (body Arabic preserved)."""
        content = {
            "language": "ar",
            "title": "مراجعة شاملة",
            "subtitle": "اختبار شامل",
            "sections": [
                {"heading": "النقاط الرئيسية", "content": [
                    {"type": "bullets", "items": [
                        "النقطة الأولى",
                        "النقطة الثانية **مهمة**",
                    ]},
                ]},
            ],
        }
        docx_path = self.docx_tool.generate_docx(
            "fiche", content, output_path=str(Path(self.tmpdir) / "arabic.docx")
        )
        with open(docx_path, "rb") as fh:
            docx_bytes = fh.read()
        docx_url = self.server.upload_docx("arabic.docx", docx_bytes)

        pdf_url = self.pdf_tool.convert_to_pdf(docx_url)
        self.assertIn("/storage/v1/object/public/m3llm-docs/pdfs/", pdf_url)
        pdf_filename = pdf_url.split("/")[-1]
        pdf_bytes = self.server.get_uploaded_pdf(pdf_filename)
        self.assertGreater(len(pdf_bytes), 500)
        self.assertEqual(pdf_bytes[:4], b"%PDF")


if __name__ == "__main__":
    unittest.main()