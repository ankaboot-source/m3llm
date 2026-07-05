"""
title: docx2pdf
author: M3LLM Team
description: Convert DOCX files to PDF via PdfItDown (pure Rust, office2pdf+typst). Fast (~0.8s), preserves hyperlinks, tables, and body text including Arabic/RTL. Reusable by other tools/skills (e.g. pédagogue fiche de révision). Auto-uploads to Supabase Storage when configured.
requirements: pdfitdown, requests
version: 2.0.0
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any, Optional

import requests
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Plugin metadata
# ---------------------------------------------------------------------------

PLUGIN_DIR = Path(__file__).parent


class Tools:
    """Convert DOCX files to PDF using PdfItDown (pure Rust, no LibreOffice).

    PdfItDown v4 wraps the ``office2pdf`` Rust crate powered by Typst.
    It is ~5x faster than LibreOffice headless and preserves hyperlinks,
    tables, and body-level Arabic/RTL text. Section footer content
    (images + RTL text) is a known limitation — see
    https://github.com/developer0hye/office2pdf/issues/189.

    The plugin always uploads to Supabase Storage when configured and
    returns the public URL. When Supabase is not configured, a temp PDF
    is generated and its local path is returned (cleaned up on next call).

    Other m3llm tools can import this class directly and call
    ``convert_to_pdf(docx_path)`` synchronously, or invoke it as an
    OpenWebUI tool via the async ``convert_docx_to_pdf`` method.
    """

    class Valves(BaseModel):
        supabase_url: str = Field(
            default="",
            description="Supabase project URL (e.g. http://kong:8000). When set together with supabase_service_role_key, generated PDF files are auto-uploaded to Supabase Storage and the public URL is returned.",
        )
        supabase_public_url: str = Field(
            default="",
            description="Public base URL of the Supabase project (e.g. https://db.m3llm.cafe). Defaults to supabase_url when empty.",
        )
        supabase_service_role_key: str = Field(
            default="",
            description="Supabase service-role key used to authenticate Storage uploads. Required for auto-upload.",
        )
        bucket_name: str = Field(
            default="m3llm-docs",
            description="Supabase Storage bucket name for generated PDF files. Created if it does not exist.",
        )

    def __init__(self):
        self.valves = self.Valves()
        self.session = requests.Session()
        self._converter = None
        self._last_temp_pdf: Optional[str] = None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_converter(self):
        """Lazily import and cache the PdfItDown Converter."""
        if self._converter is None:
            from pdfitdown.pdfconversion import Converter
            self._converter = Converter()
        return self._converter

    def _upload_to_supabase(self, pdf_path: str, original_name: str = "") -> str:
        """Upload the PDF to Supabase Storage and return the public URL."""
        url = self.valves.supabase_url.rstrip("/")
        public_url = (self.valves.supabase_public_url or url).rstrip("/")
        key = self.valves.supabase_service_role_key
        bucket = self.valves.bucket_name
        if not url or not key:
            return pdf_path  # not configured → return local path

        filename = original_name or os.path.basename(pdf_path)
        object_path = f"pdfs/{filename}"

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

    def _cleanup_last_temp(self) -> None:
        """Remove the previous temp PDF if it still exists."""
        if self._last_temp_pdf and os.path.isfile(self._last_temp_pdf):
            try:
                os.remove(self._last_temp_pdf)
            except OSError:
                pass
        self._last_temp_pdf = None

    # ------------------------------------------------------------------
    # Public API (synchronous — reusable by other tools)
    # ------------------------------------------------------------------

    def convert_to_pdf(self, docx_path: str) -> str:
        """Convert a DOCX file to PDF using PdfItDown.

        No ``output_path`` parameter — the PDF is always written to a
        temp directory, then uploaded to Supabase Storage (returning the
        public URL) when configured, or the temp path is returned
        otherwise.

        Args:
            docx_path: Absolute path to the source .docx file.

        Returns:
            Supabase public URL when configured, otherwise the temp PDF
            local path.

        Raises:
            FileNotFoundError: when the source DOCX does not exist.
            RuntimeError: when the conversion fails.
        """
        src = Path(docx_path)
        if not src.is_file():
            raise FileNotFoundError(f"DOCX source not found: {docx_path}")

        converter = self._get_converter()

        # Clean up the previous temp PDF (only keep one around at a time)
        self._cleanup_last_temp()

        # Write the PDF to a temp directory
        tmp_dir = tempfile.mkdtemp(prefix="docx2pdf_")
        pdf_path = str(Path(tmp_dir) / (src.stem + ".pdf"))

        try:
            converter.convert(str(src), pdf_path, overwrite=True)
        except Exception as exc:
            raise RuntimeError(f"PdfItDown conversion failed: {exc}") from exc

        if not os.path.isfile(pdf_path):
            raise RuntimeError(f"Conversion produced no PDF at {pdf_path}")

        # Derive a readable filename for Supabase from the DOCX stem
        readable_name = src.stem + ".pdf"

        # Upload to Supabase when configured
        if self.valves.supabase_url and self.valves.supabase_service_role_key:
            try:
                public_url = self._upload_to_supabase(pdf_path, readable_name)
                # Clean up the temp file after successful upload
                try:
                    os.remove(pdf_path)
                    os.rmdir(tmp_dir)
                except OSError:
                    pass
                return public_url
            except Exception:
                # Upload failure → return the temp path as fallback
                self._last_temp_pdf = pdf_path
                return pdf_path

        # Supabase not configured → return temp path, remember for cleanup
        self._last_temp_pdf = pdf_path
        return pdf_path

    # ------------------------------------------------------------------
    # OpenWebUI async tool method
    # ------------------------------------------------------------------

    async def convert_docx_to_pdf(
        self,
        docx_path: str,
        __event_call__: Any = None,
    ) -> str:
        """Convert a DOCX file to PDF. Preserves hyperlinks, tables, and body text.

        Uses PdfItDown (pure Rust, ~0.8s per conversion). The PDF is
        uploaded to Supabase Storage and the public URL is returned when
        Supabase valves are configured; otherwise a temp file path is
        returned.

        Args:
            docx_path: Absolute path to the source .docx file (typically
                the path returned by ``generate_docx``).

        Returns:
            Supabase public URL when configured, otherwise a temp PDF
            path. On error: ``{"error": "..."}``.
        """
        try:
            return self.convert_to_pdf(docx_path)
        except Exception as exc:
            return f'{{"error": "{exc}"}}'


# Convenience: allow ``python docx2pdf.py path.docx`` for CLI testing.
if __name__ == "__main__":  # pragma: no cover
    import sys

    if len(sys.argv) < 2:
        print("Usage: python docx2pdf.py <file.docx>")
        sys.exit(1)
    tool = Tools()
    out = tool.convert_to_pdf(sys.argv[1])
    print(out)