"""
title: docx2pdf
author: M3LLM Team
description: Convert a DOCX file (given its Supabase Storage URL) to PDF via PdfItDown (pure Rust, office2pdf+typst). Downloads the DOCX, converts (~0.8s), uploads the PDF to Supabase Storage, and returns the public PDF URL. Validates that the input URL is a m3llm Supabase URL.
requirements: pdfitdown, requests
version: 3.0.0
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

import requests
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Plugin metadata
# ---------------------------------------------------------------------------

PLUGIN_DIR = Path(__file__).parent


class Tools:
    """Convert a DOCX Supabase URL to a PDF Supabase URL using PdfItDown.

    The tool accepts a **Supabase Storage public URL** pointing to a .docx
    file (typically the URL returned by ``generate_docx``), downloads it,
    converts it to PDF via PdfItDown (pure Rust, ~0.8s), uploads the PDF
    to Supabase Storage, and returns the public PDF URL.

    The input URL is validated to ensure it comes from the m3llm Supabase
    project (host must match ``supabase_public_url`` or ``supabase_url``).

    PdfItDown v4 wraps the ``office2pdf`` Rust crate powered by Typst.
    It preserves hyperlinks, tables, and body-level Arabic/RTL text.
    Section footer content (images + RTL text) is a known limitation —
    see https://github.com/developer0hye/office2pdf/issues/189.
    """

    class Valves(BaseModel):
        supabase_url: str = Field(
            default="",
            description="Supabase project URL (e.g. http://kong:8000). Used for Storage API calls (bucket check + upload).",
        )
        supabase_public_url: str = Field(
            default="",
            description="Public base URL of the Supabase project (e.g. https://db.m3llm.cafe). Used to validate input DOCX URLs and to build the output PDF URL. Defaults to supabase_url when empty.",
        )
        supabase_service_role_key: str = Field(
            default="",
            description="Supabase service-role key used to authenticate Storage uploads. Required for the tool to work.",
        )
        bucket_name: str = Field(
            default="m3llm-docs",
            description="Supabase Storage bucket name for generated PDF files. Created if it does not exist.",
        )

    def __init__(self):
        self.valves = self.Valves()
        self.session = requests.Session()
        self._converter = None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_converter(self):
        """Lazily import and cache the PdfItDown Converter."""
        if self._converter is None:
            from pdfitdown.pdfconversion import Converter
            self._converter = Converter()
        return self._converter

    def _resolve_supabase_config(self):
        """Resolve Supabase config from valves, falling back to env vars.

        Mirrors json2docx: valves take priority, then os.environ.
        Returns (supabase_url, supabase_public_url, supabase_key, bucket).
        """
        url = self.valves.supabase_url or os.environ.get("SUPABASE_URL", "")
        public_url = (
            self.valves.supabase_public_url
            or os.environ.get("SUPABASE_PUBLIC_PROJECT_URL", "")
            or url
        )
        key = (
            self.valves.supabase_service_role_key
            or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        )
        bucket = self.valves.bucket_name or "m3llm-docs"
        return url, public_url, key, bucket

    def _validate_supabase_url(self, docx_url: str) -> None:
        """Validate that ``docx_url`` is a m3llm Supabase Storage URL.

        Checks that the URL host matches the configured
        ``supabase_public_url`` (or ``supabase_url`` as fallback) and
        that the path looks like a Supabase Storage public object path
        (``/storage/v1/object/public/...``).

        Raises:
            ValueError: when the URL is not a valid m3llm Supabase URL.
        """
        _url, public_url, _key, _bucket = self._resolve_supabase_config()
        expected_base = (public_url or "").rstrip("/")
        if not expected_base:
            raise ValueError(
                "Supabase is not configured (supabase_url/supabase_public_url "
                "empty). Cannot validate the input URL."
            )

        expected_host = urlparse(expected_base).hostname or ""
        parsed = urlparse(docx_url)
        url_host = parsed.hostname or ""

        if not url_host:
            raise ValueError(f"Invalid URL (no host): {docx_url}")

        if expected_host and url_host != expected_host:
            raise ValueError(
                f"URL host '{url_host}' does not match the configured "
                f"Supabase host '{expected_host}'. Only m3llm Supabase "
                f"URLs are accepted."
            )

        # Check the path looks like a Supabase Storage public URL
        if "/storage/v1/object/public/" not in (parsed.path or ""):
            raise ValueError(
                f"URL does not look like a Supabase Storage public URL "
                f"(expected '/storage/v1/object/public/...' in path): {docx_url}"
            )

    def _download_docx(self, docx_url: str) -> str:
        """Download the DOCX from the URL to a temp file. Returns the path."""
        tmp_dir = tempfile.mkdtemp(prefix="docx2pdf_dl_")
        # Derive filename from URL path
        parsed = urlparse(docx_url)
        filename = os.path.basename(parsed.path) or "document.docx"
        if not filename.endswith(".docx"):
            filename += ".docx"
        tmp_path = str(Path(tmp_dir) / filename)
        try:
            resp = self.session.get(docx_url, timeout=30)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise RuntimeError(f"Failed to download DOCX from {docx_url}: {exc}") from exc
        with open(tmp_path, "wb") as fh:
            fh.write(resp.content)
        return tmp_path

    def _upload_to_supabase(self, pdf_path: str, readable_name: str) -> str:
        """Upload the PDF to Supabase Storage and return the public URL."""
        url, public_url, key, bucket = self._resolve_supabase_config()
        url = url.rstrip("/")
        public_url = public_url.rstrip("/")
        if not url or not key:
            raise RuntimeError(
                "Supabase not configured (supabase_url or "
                "supabase_service_role_key empty). Cannot upload PDF."
            )

        object_path = f"pdfs/{readable_name}"

        # Ensure bucket exists (idempotent — ignore errors, likely exists)
        try:
            self.session.post(
                f"{url}/storage/v1/bucket",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                json={"id": bucket, "name": bucket, "public": True},
                timeout=15,
            )
        except requests.RequestException:
            pass

        with open(pdf_path, "rb") as fh:
            resp = self.session.post(
                f"{url}/storage/v1/object/{bucket}/{object_path}",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/pdf",
                    "x-upsert": "true",
                },
                data=fh,
                timeout=60,
            )
        if resp.status_code >= 400:
            raise RuntimeError(
                f"Supabase upload failed ({resp.status_code}): {resp.text[:200]}"
            )
        return f"{public_url}/storage/v1/object/public/{bucket}/{object_path}"

    # ------------------------------------------------------------------
    # Public API (synchronous — reusable by other tools)
    # ------------------------------------------------------------------

    def convert_to_pdf(self, docx_url: str) -> str:
        """Convert a DOCX Supabase URL to a PDF Supabase URL.

        Downloads the DOCX from the given Supabase Storage public URL,
        converts it to PDF via PdfItDown, uploads the PDF to Supabase
        Storage, and returns the public PDF URL.

        Args:
            docx_url: Supabase Storage public URL of the source .docx
                file (typically the URL returned by ``generate_docx``).

        Returns:
            Supabase public URL of the generated PDF.

        Raises:
            ValueError: when the URL is not a valid m3llm Supabase URL.
            RuntimeError: when the download or conversion or upload fails.
        """
        # 1. Validate the input URL
        self._validate_supabase_url(docx_url)

        # 2. Download the DOCX to a temp file
        docx_path = self._download_docx(docx_url)
        tmp_dir = os.path.dirname(docx_path)
        src = Path(docx_path)

        try:
            # 3. Convert to PDF via PdfItDown
            converter = self._get_converter()
            pdf_path = str(Path(tmp_dir) / (src.stem + ".pdf"))
            try:
                converter.convert(str(src), pdf_path, overwrite=True)
            except Exception as exc:
                raise RuntimeError(f"PdfItDown conversion failed: {exc}") from exc

            if not os.path.isfile(pdf_path):
                raise RuntimeError(f"Conversion produced no PDF at {pdf_path}")

            # 4. Upload the PDF to Supabase
            readable_name = src.stem + ".pdf"
            return self._upload_to_supabase(pdf_path, readable_name)
        finally:
            # Clean up the temp directory (DOCX + PDF)
            try:
                import shutil
                shutil.rmtree(tmp_dir, ignore_errors=True)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # OpenWebUI async tool method
    # ------------------------------------------------------------------

    async def convert_docx_to_pdf(
        self,
        docx_url: str,
        __event_call__: Any = None,
    ) -> str:
        """Convert a DOCX Supabase URL to a PDF Supabase URL.

        Downloads the .docx from the given Supabase Storage public URL
        (the URL returned by ``generate_docx``), converts it to PDF via
        PdfItDown (pure Rust, ~0.8s), uploads the PDF to Supabase
        Storage, and returns the public PDF URL.

        Args:
            docx_url: Supabase Storage public URL of the source .docx
                (e.g. ``https://db.m3llm.cafe/storage/v1/object/public/m3llm-docs/fiche_...docx``).

        Returns:
            Supabase public URL of the generated PDF.
            On error: ``{"error": "..."}``.
        """
        try:
            return self.convert_to_pdf(docx_url)
        except Exception as exc:
            return f'{{"error": "{exc}"}}'


# Convenience: allow ``python docx2pdf.py <url>`` for CLI testing.
if __name__ == "__main__":  # pragma: no cover
    import sys

    if len(sys.argv) < 2:
        print("Usage: python docx2pdf.py <docx_supabase_url>")
        sys.exit(1)
    tool = Tools()
    out = tool.convert_to_pdf(sys.argv[1])
    print(out)