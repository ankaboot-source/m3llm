"""
title: json2docx
author: M3LLM Team
description: Generate DOCX files from structured JSON content using named templates (resume, cover_letter). Reusable by other tools/skills. Auto-uploads to Supabase Storage when configured.
requirements: python-docx, curl_cffi, Pillow
version: 1.1.0
"""

from __future__ import annotations

import io
import json
import os
import random
import re
import string
import time
import unicodedata
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from curl_cffi import requests

# python-docx's ``add_paragraph(text, style=...)`` internally calls
# ``document_part.get_style_id(name, ...)`` which fires a deprecation
# warning every call. We resolve styles by name throughout, so the warning
# is noise — silence it. (python-docx 1.2 plans to remove style_id lookup.)
warnings.filterwarnings(
    "ignore",
    message="style lookup by style_id is deprecated",
    category=UserWarning,
)

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Plugin metadata
# ---------------------------------------------------------------------------

PLUGIN_DIR = Path(__file__).parent
TEMPLATES_DIR = PLUGIN_DIR / "templates"

# m3llm brand palette (from AGENTS.md). Use sparingly — most styling comes
# from the templates, but cover-letter defaults rely on these constants.
COLOR_DARK = RGBColor(0x3D, 0x2B, 0x20)       # Dark Coffee #3d2b20
COLOR_DEEP_MOCHA = RGBColor(0x4A, 0x3A, 0x30)  # Deep Mocha  #4a3a30
COLOR_MUTED = RGBColor(0x8A, 0x7A, 0x6A)       # Muted brown for secondary text
COLOR_BORDER = RGBColor(0xD4, 0xC4, 0xB4)      # Pale Oak
COLOR_LINEN = RGBColor(0xF5, 0xEF, 0xE6)       # Linen
COLOR_SOFT_LINEN = RGBColor(0xEB, 0xE4, 0xDA)  # Soft Linen


# Aliases for template names. Primary names come first.
TEMPLATE_ALIASES = {
    "coverletter": "cover_letter",
    "cover_letter": "cover_letter",
    "lm": "cover_letter",
    "lettre_motivation": "cover_letter",
    "cv": "resume",
    "resume": "resume",
    "fiche": "fiche",
    "sheet": "fiche",
    "info_sheet": "fiche",
}


# ---------------------------------------------------------------------------
# Tools class — exposed to OpenWebUI as a tool
# ---------------------------------------------------------------------------


class Tools:
    """Generate DOCX files from structured JSON content using named templates.

    The plugin is self-contained: templates are built programmatically on
    first use (using python-docx + m3llm brand styling) and cached in memory.
    Other m3llm tools can either call this as an OpenWebUI tool, or import
    the class directly and call ``generate_docx(...)`` synchronously.
    """

    class Valves(BaseModel):
        default_output_dir: str = Field(
            default="/tmp",
            description="Default directory for generated DOCX files when output_path is not provided.",
        )
        default_font: str = Field(
            default="Calibri",
            description="Default font family for body text in generated documents.",
        )
        default_font_size_pt: int = Field(
            default=11,
            description="Default body-text font size in points.",
        )
        supabase_url: str = Field(
            default="",
            description="Supabase project URL (e.g. http://kong:8000). When set together with supabase_service_role_key, generated DOCX files are auto-uploaded to Supabase Storage and the public URL is returned instead of a local path.",
        )
        supabase_public_url: str = Field(
            default="",
            description="Public base URL of the Supabase project (e.g. https://db.m3llm.cafe). Used to build the public download URL. Defaults to supabase_url when empty.",
        )
        supabase_service_role_key: str = Field(
            default="",
            description="Supabase service-role key used to authenticate Storage uploads. Required for auto-upload.",
        )
        bucket_name: str = Field(
            default="m3llm-docs",
            description="Supabase Storage bucket name for generated DOCX files. Created if it does not exist.",
        )

    def __init__(self):
        self.valves = self.Valves()
        self._template_cache: Dict[str, Document] = {}
        # curl_cffi impersonates a real browser TLS fingerprint + headers,
        # bypassing Cloudflare / anti-bot blocks that silently break image
        # embedding (Wikimedia, etc.) and API calls. The sync Session is
        # API-compatible with `requests.Session` (.get/.post/.content/...).
        self.session = requests.Session(impersonate="chrome120")

    # -----------------------------------------------------------------------
    # Public API
    # -----------------------------------------------------------------------

    def generate_docx(
        self,
        template_name: str,
        content: Union[str, Dict[str, Any]],
        output_path: str = "",
    ) -> str:
        """Generate a DOCX file from JSON content using a named template.

        Args:
            template_name: One of the templates below (aliases accepted). The
                agent does not need to know any file path — templates live
                inside the plugin.

                - ``"resume"`` (aliases: ``"cv"``) — CV / resume.
                   Content keys: ``name`` (str), ``role`` (str, optional),
                   ``language`` (str, optional — ``"ar"``/``"he"``/``"fa"``/``"ur"`` → RTL),
                   ``contact_lines`` (list[str]), ``sections`` (list of
                   ``{heading, content: [block, ...]}``).
                   Block types: ``paragraph`` (``{text}``), ``entry``
                   (``{title, bullets}``), ``bullets`` (``{items}``),
                   ``skills_columns`` (``{columns: [[...], ...]}``),
                   ``table`` (``{rows: [[...], ...]}``), ``image``
                   (``{url, width_cm, alt}`` — raster only, SVG falls
                   back to a placeholder), ``divider``, ``page_break``,
                   ``writing_space`` (``{lines, line_height_cm}`` —
                   blank ruled lines for handwriting, e.g. cahier de
                   vacances).

                - ``"cover_letter"`` (aliases: ``"coverletter"``, ``"lm"``,
                   ``"lettre_motivation"``) — cover letter / lettre de
                   motivation.
                   Content keys: ``language`` (``"fr"`` default, ``"ar"`` →
                   RTL), ``name`` (str), ``contact_lines`` (list[str]),
                   ``date`` (str), ``recipient`` (list[str]),
                   ``subject`` (str), ``body_paragraphs`` (list[str]),
                   ``closing`` (str, optional), ``signature`` (str).
                   ``**bold**`` markers in subject/body/recipient/signature
                   render as real bold runs.

                - ``"fiche"`` (aliases: ``"sheet"``, ``"info_sheet"``) —
                   branded info / revision sheet (fiche de révision, cours,
                   exercices, etc.). Use this for any educational or
                   structured content that is NOT a CV or cover letter.
                   Content keys: ``title`` (str), ``subtitle`` (str, optional),
                   ``language`` (str, optional — ``"ar"``/``"he"``/``"fa"``/``"ur"`` → RTL),
                   ``sections`` (list of ``{heading, content: [block, ...]}``).
                   Block types: same as ``resume`` (``paragraph``, ``bullets``,
                   ``table``, ``image``, ``divider``, ``page_break``,
                   ``writing_space``).

            content: Either a JSON string or a Python dict describing the
                document body. When passing a JSON string, it must be a single
                valid JSON object — no text before or after the object, no
                trailing commas, no concatenated objects. If the model is
                unsure the JSON is clean, pass a Python dict instead.
            output_path: Absolute path where the DOCX should be written.
                If empty, a path under ``valves.default_output_dir`` is
                generated automatically.

        Returns:
            On success: when Supabase is configured
            (``valves.supabase_url`` + ``valves.supabase_service_role_key``
            both set), the **public URL** of the uploaded file on Supabase
            Storage is returned. Otherwise, the absolute ``output_path`` to
            the generated local file is returned.
            On failure: a JSON string ``{"error": "..."}`` describing what
            went wrong.
        """
        # --- Validate template_name ---
        canonical = self._canonical_template_name(template_name)
        if canonical is None:
            return json.dumps(
                {
                    "error": (
                        f"Unknown template '{template_name}'. "
                        f"Available: {sorted(set(TEMPLATE_ALIASES.keys()))}"
                    )
                },
                ensure_ascii=False,
            )

        # --- Parse content ---
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except json.JSONDecodeError as exc:
                hint = ""
                if "Extra data" in str(exc):
                    hint = (
                        " — there is trailing text after the JSON object. "
                        "Send a single JSON object with nothing before or after it."
                    )
                elif "Expecting" in str(exc) or "unterminated" in str(exc).lower():
                    hint = (
                        " — the JSON is incomplete or malformed. Re-send the "
                        "full content as a single valid JSON object."
                    )
                return json.dumps(
                    {"error": f"Invalid JSON content: {exc}{hint}"},
                    ensure_ascii=False,
                )
        if not isinstance(content, dict):
            return json.dumps(
                {"error": "content must be a JSON object (dict)."},
                ensure_ascii=False,
            )

        # --- Schema sanity check per template ---
        # Permissive: we only fail when the content is clearly incompatible
        # with the requested template (no expected key present AND foreign
        # keys present). This lets the model self-correct instead of silently
        # producing an empty document.
        schema_error = self._check_template_schema(canonical, content)
        if schema_error:
            return json.dumps({"error": schema_error}, ensure_ascii=False)

        # --- Resolve output_path ---
        if not output_path:
            os.makedirs(self.valves.default_output_dir, exist_ok=True)
            output_path = os.path.join(
                self.valves.default_output_dir,
                f"{canonical}_{int(time.time() * 1000)}.docx",
            )
        output_path = os.path.abspath(output_path)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # --- Build (or load) template + render ---
        try:
            document = self._get_template(canonical)
            self._render(document, canonical, content)
            document.save(output_path)
        except Exception as exc:  # noqa: BLE001 — user-facing error envelope
            return json.dumps(
                {"error": f"Failed to generate DOCX: {exc}"},
                ensure_ascii=False,
            )

        # --- Auto-upload to Supabase Storage when configured ---
        supabase_url = self.valves.supabase_url or os.environ.get("SUPABASE_URL", "")
        supabase_public_url = (
            self.valves.supabase_public_url
            or os.environ.get("SUPABASE_PUBLIC_PROJECT_URL", "")
        )
        supabase_key = (
            self.valves.supabase_service_role_key
            or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        )
        if supabase_url and supabase_key:
            # Derive a readable identifier from the content to prefix the filename.
            title_hint = ""
            if isinstance(content, dict):
                title_hint = (
                    content.get("title")
                    or content.get("name")
                    or content.get("subject")
                    or ""
                )
            filename = self._build_storage_filename(canonical, title_hint)
            upload_result = self._upload_to_supabase(
                output_path, filename, supabase_url, supabase_key, supabase_public_url
            )
            if isinstance(upload_result, dict):
                # Error envelope — return as JSON string for the caller.
                return json.dumps(upload_result, ensure_ascii=False)
            return upload_result  # public URL string

        return output_path

    def list_templates(self) -> List[str]:
        """Return the list of canonical template names this plugin supports."""
        return sorted({"resume", "cover_letter", "fiche"})

    # -----------------------------------------------------------------------
    # Supabase Storage upload helpers
    # -----------------------------------------------------------------------

    @staticmethod
    def _random_suffix(length: int = 5) -> str:
        """Return a short random alphanumeric suffix (mirrors career_tunisia)."""
        return "".join(random.choices(string.ascii_letters + string.digits, k=length))

    @staticmethod
    def _sanitize_filename(text: str) -> str:
        """Normalize ``text`` to an ASCII filename-safe slug.

        Mirrors career_tunisia._sanitize_filename: NFKD normalize, drop
        non-ASCII, replace remaining non ``[a-zA-Z0-9_-]`` runs with ``_``,
        then strip leading/trailing ``_`` / ``-``.
        """
        if not text:
            return ""
        normalized = unicodedata.normalize("NFKD", str(text))
        ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", ascii_text).strip("_-")
        return slug

    def _build_storage_filename(self, canonical: str, title_hint: str) -> str:
        """Build a collision-resistant DOCX filename for Supabase Storage.

        Pattern: ``{canonical}_{sanitized_title}_{YYYYMMDD}_{suffix}.docx``
        Falls back to just ``{canonical}_{suffix}.docx`` when no title hint.
        """
        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        slug = self._sanitize_filename(title_hint)
        suffix = self._random_suffix()
        if slug:
            return f"{canonical}_{slug}_{date_str}_{suffix}.docx"
        return f"{canonical}_{date_str}_{suffix}.docx"

    def _upload_to_supabase(
        self,
        local_path: str,
        filename: str,
        supabase_url: str,
        supabase_key: str,
        supabase_public_url: str = "",
    ) -> Union[str, Dict[str, str]]:
        """Upload ``local_path`` to Supabase Storage and return its public URL.

        Mirrors career_tunisia's flow: ensure the bucket exists (create it
        if missing), then PUT the bytes into Storage, then return the public
        URL. On failure, returns ``{"error": "..."}``.
        """
        bucket = self.valves.bucket_name or "m3llm-docs"
        public_base = supabase_public_url or supabase_url
        supabase_url = supabase_url.rstrip("/")
        public_base = public_base.rstrip("/")
        headers = {"Authorization": f"Bearer {supabase_key}"}

        def _is_bucket_not_found(resp: requests.Response) -> bool:
            """Return True when the response indicates the bucket is missing.

            Supabase Storage may return either HTTP 404 or HTTP 400 with a
            JSON body whose ``error``/``message`` fields say "Bucket not found".
            """
            if resp.status_code == 404:
                return True
            if resp.status_code != 400:
                return False
            try:
                body = resp.json()
            except ValueError:
                body = {}
            text = " ".join(
                str(body.get(k, "")) for k in ("error", "message", "statusCode")
            ).lower()
            return "bucket not found" in text

        # --- Ensure bucket exists (create if missing) ---
        try:
            bucket_check = self.session.get(
                f"{supabase_url}/storage/v1/bucket/{bucket}",
                headers=headers,
                timeout=15,
            )
            if _is_bucket_not_found(bucket_check):
                create = self.session.post(
                    f"{supabase_url}/storage/v1/bucket",
                    headers={**headers, "Content-Type": "application/json"},
                    json={"id": bucket, "name": bucket, "public": True},
                    timeout=15,
                )
                if create.status_code not in (200, 201):
                    return {
                        "error": (
                            f"Failed to create Supabase bucket '{bucket}': "
                            f"HTTP {create.status_code} — {create.text[:200]}"
                        )
                    }
            elif bucket_check.status_code >= 400:
                return {
                    "error": (
                        f"Supabase bucket check failed: "
                        f"HTTP {bucket_check.status_code} — {bucket_check.text[:200]}"
                    )
                }
        except requests.RequestsError as exc:
            return {"error": f"Supabase bucket check error: {exc}"}

        # --- Upload the DOCX bytes ---
        try:
            with open(local_path, "rb") as fh:
                doc_bytes = fh.read()
        except OSError as exc:
            return {"error": f"Could not read generated DOCX: {exc}"}

        upload_headers = {
            **headers,
            "Content-Type": (
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            ),
        }
        try:
            upload = self.session.post(
                f"{supabase_url}/storage/v1/object/{bucket}/{filename}",
                headers=upload_headers,
                data=doc_bytes,
                timeout=30,
            )
        except requests.RequestsError as exc:
            return {"error": f"Supabase upload error: {exc}"}

        if upload.status_code not in (200, 201):
            return {
                "error": (
                    f"Supabase upload failed: HTTP {upload.status_code} — "
                    f"{upload.text[:200]}"
                )
            }

        public_url = (
            f"{public_base}/storage/v1/object/public/{bucket}/{filename}"
        )
        return public_url

    def _set_rtl(self, paragraph) -> None:
        """Mark a paragraph as right-to-left (Arabic/Hebrew/Persian/Urdu).

        ``ParagraphFormat.bidi = True`` is a setter-only property that
        python-docx 1.2 silently no-ops for some paragraph styles (notably
        ``Title`` and ``Heading 1``), so we write the ``<w:bidi/>`` element
        directly into ``<w:pPr>``. Word reads it correctly regardless.
        """
        pPr = paragraph._p.get_or_add_pPr()
        if pPr.find(qn("w:bidi")) is None:
            bidi = OxmlElement("w:bidi")
            # bidi must come after pStyle, numPr, spacing, ind, jc, rPr
            # per the OOXML schema; appending is safe because we never
            # set those properties in a conflicting order.
            pPr.append(bidi)

    def _add_hyperlink(self, paragraph, url: str, text: str, color_hex: str = "0563C1") -> None:
        """Add a clickable external hyperlink to ``paragraph``.

        python-docx has no public hyperlink API, so we build the OOXML
        manually: a ``<w:hyperlink>`` element with a relationship to the
        URL, containing a styled ``<w:r>`` (blue + underline, the standard
        Word hyperlink look).
        """
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        from docx.opc.part import PartFactory  # noqa: F401 — ensure opc import

        part = paragraph.part
        r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)

        hyperlink = OxmlElement("w:hyperlink")
        hyperlink.set(qn("r:id"), r_id)

        new_run = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")

        # Hyperlink style (blue + underline)
        color = OxmlElement("w:color")
        color.set(qn("w:val"), color_hex)
        rPr.append(color)

        underline = OxmlElement("w:u")
        underline.set(qn("w:val"), "single")
        rPr.append(underline)

        new_run.append(rPr)

        text_element = OxmlElement("w:t")
        text_element.text = text
        text_element.set(qn("xml:space"), "preserve")
        new_run.append(text_element)

        hyperlink.append(new_run)
        paragraph._p.append(hyperlink)

    # Regex matching Markdown links: [text](url) and bold **text**.
    # Used by ``_add_markdown_runs`` to split a string into typed segments.
    _MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
    _MD_BOLD_RE = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)

    def _add_markdown_runs(
        self,
        paragraph,
        text: str,
        base_size_pt: int = 11,
        color: Optional[RGBColor] = None,
        bold_default: bool = False,
    ) -> None:
        """Parse Markdown ``**bold**`` and ``[text](url)`` links into runs.

        Splits ``text`` on link markers first, then on bold markers within
        each non-link segment. Links become real Word hyperlinks (blue +
        underline); bold markers become bold runs. Plain text becomes a
        normal run. ``color`` and ``base_size_pt`` apply to every run.
        """
        # Split on links first, keeping the link tokens.
        link_parts = self._MD_LINK_RE.split(text)
        # re.split with one capture group yields: [text_before, link_text,
        # link_url, text_after, link_text, link_url, ...]. Iterate in steps
        # of 3: (plain, link_text, link_url).
        i = 0
        while i < len(link_parts):
            plain = link_parts[i]
            link_text = link_parts[i + 1] if i + 1 < len(link_parts) else None
            link_url = link_parts[i + 2] if i + 2 < len(link_parts) else None

            # Render the plain segment (may contain **bold**).
            if plain:
                self._add_bold_runs(
                    paragraph, plain, base_size_pt, color, bold_default
                )

            # Render the link segment as a real hyperlink.
            if link_text and link_url:
                self._add_hyperlink(paragraph, link_url, link_text)
                # Apply font size/color to the hyperlink run we just added.
                # The run is the last <w:r> inside the appended <w:hyperlink>.
                hyper = paragraph._p.findall(qn("w:hyperlink"))[-1]
                run_el = hyper.find(qn("w:r"))
                if run_el is not None:
                    rPr = run_el.find(qn("w:rPr"))
                    if rPr is None:
                        rPr = OxmlElement("w:rPr")
                        run_el.insert(0, rPr)
                    sz = OxmlElement("w:sz")
                    sz.set(qn("w:val"), str(int(base_size_pt * 2)))
                    rPr.append(sz)
                    if color is not None:
                        # Override the default hyperlink blue with the
                        # caller's color only when explicitly requested
                        # (color != None). We keep the blue hyperlink
                        # color by default for recognizability.
                        pass  # keep blue for links

            i += 3

    def _add_bold_runs(
        self,
        paragraph,
        text: str,
        base_size_pt: int = 11,
        color: Optional[RGBColor] = None,
        bold_default: bool = False,
    ) -> None:
        """Split ``text`` on ``**bold**`` markers and add runs to ``paragraph``.

        Newlines (``\\n``) inside a run are converted to real Word line
        breaks (``<w:br/>``) so multi-line paragraph text renders on
        separate lines instead of being collapsed to a single line by
        Word/LibreOffice (which ignores literal newlines inside ``<w:t>``).
        """
        parts = self._MD_BOLD_RE.split(text)
        # re.split with one capture group yields: [plain, bold_inner, plain, ...]
        for j, part in enumerate(parts):
            if not part:
                continue
            is_bold = (j % 2 == 1) or bold_default
            # Split on newlines and add a line break between segments so
            # multi-line text (e.g. fill-in-the-blank exercises) renders
            # on separate lines instead of one collapsed line.
            lines = part.split("\n")
            for k, line in enumerate(lines):
                if k > 0:
                    br_run = paragraph.add_run()
                    br_run.add_break(WD_BREAK.LINE)
                    if is_bold:
                        br_run.bold = True
                if line:
                    run = paragraph.add_run(line)
                    run.font.size = Pt(base_size_pt)
                    if color is not None:
                        run.font.color.rgb = color
                    if is_bold:
                        run.bold = True

    # -----------------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------------

    def _canonical_template_name(self, name: str) -> Optional[str]:
        """Map a user-provided template name to its canonical form."""
        if not name:
            return None
        key = name.strip().lower().replace(" ", "_")
        return TEMPLATE_ALIASES.get(key)

    def _get_template(self, canonical_name: str) -> Document:
        """Return a fresh Document pre-styled for the given template.

        Templates are built programmatically (no .docx assets shipped) and
        cached per-template so repeated calls are cheap. The cache returns
        a clone so concurrent renders don't mutate each other's content.
        """
        if canonical_name not in self._template_cache:
            if canonical_name == "resume":
                self._template_cache[canonical_name] = self._build_resume_template()
            elif canonical_name == "cover_letter":
                self._template_cache[canonical_name] = self._build_cover_letter_template()
            elif canonical_name == "fiche":
                self._template_cache[canonical_name] = self._build_fiche_template()
            else:
                raise ValueError(f"No builder registered for template '{canonical_name}'")
        # Return a deep-enough copy: re-using python-docx Document objects
        # across renders would accumulate state. A fresh Document() loaded
        # from a BytesIO is the safest approach.
        from io import BytesIO

        buf = BytesIO()
        self._template_cache[canonical_name].save(buf)
        buf.seek(0)
        return Document(buf)

    # -----------------------------------------------------------------------
    # Template builders — define the visual identity of each template
    # -----------------------------------------------------------------------

    def _shared_setup(
        self,
        doc: Document,
        page_width_cm: float = 21.0,   # A4 (210mm)
        page_height_cm: float = 29.7,  # A4 (297mm)
        top_cm: float = 2.0,
        right_cm: float = 2.0,
        bottom_cm: float = 2.0,
        left_cm: float = 2.0,
    ) -> None:
        """Apply page setup and default font to a new Document.

        Defaults are A4 (210×297 mm) — m3llm standardises on A4 across all
        generated documents to match European/African print conventions.
        Override per-call for US Letter etc. via the keyword arguments.
        """
        section = doc.sections[0]
        section.page_width = Cm(page_width_cm)
        section.page_height = Cm(page_height_cm)
        section.top_margin = Cm(top_cm)
        section.right_margin = Cm(right_cm)
        section.bottom_margin = Cm(bottom_cm)
        section.left_margin = Cm(left_cm)

        normal = doc.styles["Normal"]
        normal.font.name = self.valves.default_font
        normal.font.size = Pt(self.valves.default_font_size_pt)
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        normal.paragraph_format.line_spacing = 1.15

        # Set the East Asian / complex-script font as well so that the
        # Word "Font" dialog shows the right name for non-Latin text.
        rpr = normal.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        rfonts.set(qn("w:ascii"), self.valves.default_font)
        rfonts.set(qn("w:hAnsi"), self.valves.default_font)
        rfonts.set(qn("w:cs"), self.valves.default_font)

    def _ensure_paragraph_style(
        self,
        doc: Document,
        style_name: str,
        size_pt: int,
        color: RGBColor,
        space_before_pt: int = 12,
        space_after_pt: int = 6,
        bold: bool = True,
        based_on: Optional[str] = None,
    ) -> None:
        """Override (or create) a paragraph style with m3llm branding.

        ``style_name`` must be the user-visible style name (e.g. ``"Title"``,
        ``"heading 1"``, ``"List Bullet"``). python-docx's built-in heading
        styles use lowercase "heading N" and a space in "List Bullet".
        """
        styles = doc.styles
        existing_names = {s.name for s in styles}
        if style_name in existing_names:
            style = styles[style_name]
        else:
            style = styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
            if based_on and based_on in existing_names:
                style.base_style = styles[based_on]
        style.font.name = self.valves.default_font
        style.font.size = Pt(size_pt)
        style.font.bold = bold
        style.font.color.rgb = color
        style.paragraph_format.space_before = Pt(space_before_pt)
        style.paragraph_format.space_after = Pt(space_after_pt)
        style.paragraph_format.keep_with_next = True

        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        rfonts.set(qn("w:ascii"), self.valves.default_font)
        rfonts.set(qn("w:hAnsi"), self.valves.default_font)
        rfonts.set(qn("w:cs"), self.valves.default_font)

    def _ensure_border_below_style(self, doc: Document, style_name: str, color_hex: str) -> None:
        """Attach a bottom border to a paragraph style (used for the title)."""
        style = doc.styles[style_name]
        ppr = style.element.get_or_add_pPr()
        # Remove existing bottom border to avoid duplicates
        for existing in ppr.findall(qn("w:pBdr")):
            ppr.remove(existing)
        pBdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "12")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), color_hex)
        pBdr.append(bottom)
        ppr.append(pBdr)

    def _build_resume_template(self) -> Document:
        """Resume template: Title with bottom border, Heading1/2 sections, ListBullet."""
        doc = Document()
        self._shared_setup(doc)

        # Title (Name with accent bottom border)
        self._ensure_paragraph_style(
            doc,
            style_name="Title",
            size_pt=24,
            color=COLOR_DARK,
            space_before_pt=0,
            space_after_pt=4,
            bold=True,
        )
        self._ensure_border_below_style(doc, "Title", "4A3A30")

        # Contact line (single muted paragraph)
        self._ensure_paragraph_style(
            doc,
            style_name="Contact",
            size_pt=10,
            color=COLOR_MUTED,
            space_before_pt=0,
            space_after_pt=12,
            bold=False,
            based_on="Normal",
        )

        # Heading 1 (section headings)
        self._ensure_paragraph_style(
            doc,
            style_name="Heading 1",
            size_pt=13,
            color=COLOR_DEEP_MOCHA,
            space_before_pt=12,
            space_after_pt=4,
            bold=True,
        )
        self._ensure_border_below_style(doc, "heading 1", "D4C4B4")

        # Heading 2 (job titles, degrees)
        self._ensure_paragraph_style(
            doc,
            style_name="Heading 2",
            size_pt=11,
            color=COLOR_DARK,
            space_before_pt=8,
            space_after_pt=2,
            bold=True,
        )

        # List Bullet (built-in style name is "List Bullet" with a space)
        self._ensure_paragraph_style(
            doc,
            style_name="List Bullet",
            size_pt=10,
            color=COLOR_DARK,
            space_before_pt=0,
            space_after_pt=2,
            bold=False,
        )
        # Reduce indent on List Bullet
        bullet_style = doc.styles["List Bullet"]
        bullet_style.paragraph_format.left_indent = Cm(0.6)

        return doc

    def _build_cover_letter_template(self) -> Document:
        """Cover-letter template: loads the bundled ``templates/cover_letter.docx``.

        The bundled template ships in the repo (A4, white background, m3llm
        Deep Mocha accent line, Title / Subtitle / Heading 2 styles). Loading
        it preserves the original visual design while letting us render any
        cover-letter JSON content on top.

        Falls back to a fresh ``Document()`` if the template file is missing
        (e.g. during partial test runs in a stripped checkout).
        """
        template_path = TEMPLATES_DIR / "cover_letter.docx"
        if template_path.is_file():
            return Document(str(template_path))
        doc = Document()
        self._shared_setup(doc)
        return doc

    # -----------------------------------------------------------------------
    # Renderers — map JSON content to python-docx calls
    # -----------------------------------------------------------------------

    # Expected top-level keys per template. Used by ``_check_template_schema``
    # to give the model an actionable error when it sends the wrong shape
    # (e.g. ``{"exercises": ...}`` to ``cover_letter``) instead of silently
    # rendering an empty document.
    _TEMPLATE_EXPECTED_KEYS: Dict[str, set] = {
        "resume": {"name", "role", "language", "contact_lines", "contact", "sections"},
        "cover_letter": {
            "language", "name", "contact_lines", "date", "recipient",
            "subject", "body_paragraphs", "closing", "signature",
        },
        "fiche": {"title", "subtitle", "language", "sections"},
    }

    def _check_template_schema(self, canonical: str, content: Dict[str, Any]) -> Optional[str]:
        """Permissive schema sanity check.

        Returns an error message string if the content is clearly incompatible
        with the requested template, otherwise ``None`` (let the renderer
        proceed). We only fail when **none** of the expected keys are present
        **and** at least one foreign key is present — this avoids false
        positives on minimal-but-valid content (e.g. ``{"name": "X"}`` for a
        resume) while catching gross mismatches (e.g. ``{"exercises": ...}``
        sent to ``cover_letter``).
        """
        expected = self._TEMPLATE_EXPECTED_KEYS.get(canonical)
        if not expected:
            return None  # unknown template — handled elsewhere
        present = set(content.keys())
        if present & expected:
            return None  # at least one expected key → let the renderer run
        # No expected key present. If the content is also empty, let it render
        # (the renderer will just produce a near-empty doc, which is fine).
        if not present:
            return None
        # Foreign keys only → clear mismatch. Suggest the right template.
        foreign = sorted(present)
        # Try to suggest a better template based on the foreign keys.
        suggestion = ""
        if "exercises" in present or "chapters" in present or "lessons" in present:
            suggestion = " Use the 'fiche' template for exercises / lessons / revision sheets."
        elif "title" in present and "sections" in present:
            suggestion = " Use the 'fiche' template for titled structured content."
        return (
            f"Template '{canonical}' expects one of these keys: "
            f"{sorted(expected)}, but received: {foreign}.{suggestion}"
        )

    def _render(self, doc: Document, canonical: str, content: Dict[str, Any]) -> None:
        """Dispatch to the right renderer based on template name."""
        if canonical == "resume":
            self._render_resume(doc, content)
        elif canonical == "cover_letter":
            self._render_cover_letter(doc, content)
        elif canonical == "fiche":
            self._render_fiche(doc, content)
        else:
            raise ValueError(f"No renderer registered for template '{canonical}'")

    def _render_resume(self, doc: Document, content: Dict[str, Any]) -> None:
        """Render a resume from JSON content."""
        # Detect RTL language (Arabic / Hebrew / Persian / Urdu). When set, every
        # paragraph gets ``bidi=True`` and right-aligned so the document flows
        # the way the reader expects.
        language = (content.get("language") or "").lower()
        is_rtl = language in ("ar", "arabic", "arabe", "he", "hebrew", "fa", "ur")

        # Name (Title)
        name = content.get("name")
        if name:
            p = doc.add_paragraph(name, style="Title")
            if is_rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        # Role subtitle — placed directly under the name, above the contact line.
        # Lets the same resume be re-targeted to a specific job offer without
        # touching the underlying profile data.
        role = content.get("role")
        if role:
            p = doc.add_paragraph()
            run = p.add_run(str(role))
            run.bold = True
            run.font.size = Pt(12)
            run.font.color.rgb = COLOR_DEEP_MOCHA
            if is_rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)
            p.paragraph_format.space_after = Pt(4)

        # Contact (single line OR list)
        contact_lines = content.get("contact_lines")
        if contact_lines:
            p = doc.add_paragraph(" | ".join(str(line) for line in contact_lines), style="Contact")
            if is_rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)
        else:
            contact = content.get("contact")
            if contact:
                p = doc.add_paragraph(str(contact), style="Contact")
                if is_rtl:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    self._set_rtl(p)

        # Sections
        for section in content.get("sections", []):
            if not isinstance(section, dict):
                continue
            heading = section.get("heading")
            if heading:
                p = doc.add_paragraph(str(heading), style="Heading1")
                if is_rtl:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    self._set_rtl(p)

            for block in section.get("content", []):
                if isinstance(block, dict):
                    self._render_resume_block(doc, block, rtl=is_rtl)

    # Known block type names. Used by ``_normalize_block`` to detect the
    # nested form (``{"entry": {...}}``) the model sometimes emits instead
    # of the flat form (``{"type": "entry", ...}``).
    _KNOWN_BLOCK_TYPES = frozenset({
        "paragraph", "entry", "bullets", "skills_columns", "table",
        "image", "divider", "page_break", "writing_space",
    })

    @classmethod
    def _normalize_block(cls, block: Dict[str, Any]) -> Dict[str, Any]:
        """Flatten a nested-form block into the flat form the renderer expects.

        The model frequently sends blocks as ``{"<type>": {<fields>}}``
        (e.g. ``{"entry": {"title": ..., "bullets": [...]}}``) instead of
        the flat form ``{"type": "<type>", <fields>}``. Without this
        normalization the type-inference fallback below sees only the
        outer key (``"entry"``) and falls through to ``paragraph`` with
        an empty ``text`` — producing an empty DOCX.

        This method detects the nested form (a single key matching a
        known block type whose value is a dict) and merges the inner dict
        into the block with ``type`` set explicitly. Blocks already in
        flat form are returned unchanged.
        """
        if "type" in block:
            return block  # already flat
        # Look for a single key matching a known block type with a dict value.
        for key in list(block.keys()):
            if key in cls._KNOWN_BLOCK_TYPES and isinstance(block[key], dict):
                inner = block[key]
                merged = {**inner, "type": key}
                # Preserve any sibling keys the model may have added
                # alongside the nested block (rare, but defensive).
                for k, v in block.items():
                    if k != key and k not in merged:
                        merged[k] = v
                return merged
        return block

    def _render_resume_block(self, doc: Document, block: Dict[str, Any], rtl: bool = False) -> None:
        """Render a single resume content block.

        ``rtl`` (right-to-left) switches paragraph alignment and BiDi for
        Arabic / Hebrew resumes. Defaults to ``False`` so existing call
        sites that pre-date this argument keep their left-to-left layout.
        """
        block = self._normalize_block(block)
        btype = block.get("type")
        if not btype:
            # Infer type from keys when the model omits "type".
            # This is the most common cause of empty DOCX output: the LLM
            # sends {"title": "...", "bullets": [...]} without "type": "entry",
            # and the old default ("paragraph") silently dropped the bullets.
            if "bullets" in block and "title" in block:
                btype = "entry"
            elif "items" in block:
                btype = "bullets"
            elif "columns" in block:
                btype = "skills_columns"
            elif "rows" in block:
                btype = "table"
            else:
                btype = "paragraph"

        if btype == "paragraph":
            text = block.get("text", "")
            p = doc.add_paragraph()
            self._add_markdown_runs(
                p, str(text),
                base_size_pt=11,
                color=COLOR_DARK,
            )
            if rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        elif btype == "entry":
            # Subheading line: "Restaurant Manager | Contoso | Sept 20XX – Present"
            title = block.get("title")
            if title:
                p = doc.add_paragraph(str(title), style="Heading2")
                if rtl:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    self._set_rtl(p)
            for bullet in block.get("bullets", []) or []:
                p = doc.add_paragraph(str(bullet), style="ListBullet")
                if rtl:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    self._set_rtl(p)

        elif btype == "bullets":
            for bullet in block.get("items", []) or []:
                p = doc.add_paragraph(str(bullet), style="ListBullet")
                if rtl:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    self._set_rtl(p)

        elif btype == "skills_columns":
            cols = block.get("columns", []) or []
            cols = [c for c in cols if c]
            if not cols:
                return
            table = doc.add_table(rows=1, cols=len(cols))
            for i, items in enumerate(cols):
                cell = table.cell(0, i)
                # Remove default empty paragraph
                cell._element.clear_content()
                for item in items:
                    doc.add_paragraph  # noqa: B018 — touch to keep linter happy
                    p = cell.add_paragraph(str(item), style="ListBullet")
                    if rtl:
                        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                        self._set_rtl(p)

        elif btype == "table":
            # Generic 2D table
            rows = block.get("rows", []) or []
            if not rows:
                return
            table = doc.add_table(rows=len(rows), cols=len(rows[0]))
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    table.cell(r, c).text = str(value)

        elif btype == "image":
            self._add_image_block(doc, block, add_paragraph_fn=doc.add_paragraph, rtl=rtl)

        elif btype == "divider":
            p = doc.add_paragraph()
            pPr = p._p.get_or_add_pPr()
            pBdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "6")
            bottom.set(qn("w:space"), "1")
            bottom.set(qn("w:color"), "D4C4B4")
            pBdr.append(bottom)
            pPr.append(pBdr)

        elif btype == "page_break":
            from docx.enum.text import WD_BREAK

            p = doc.add_paragraph()
            run = p.add_run()
            run.add_break(WD_BREAK.PAGE)

        elif btype == "writing_space":
            self._add_writing_space(doc, block, add_paragraph_fn=doc.add_paragraph, rtl=rtl)

        # Unknown block types are silently skipped — defensive default.

    def _render_cover_letter(self, doc: Document, content: Dict[str, Any]) -> None:
        """Render a cover letter (French or Arabic) from JSON content."""
        # Strip the template's example body content (paragraphs + tables) but
        # preserve ``<w:sectPr>`` (page setup) so each call produces clean
        # output without leftover "Danielle Brasseur" placeholders etc.
        body = doc.element.body
        for child in list(body):
            if child.tag.endswith("}sectPr"):
                continue
            body.remove(child)

        language = (content.get("language") or "fr").lower()
        is_arabic = language in ("ar", "arabic", "arabe")

        # --- Header block: name + contact ---
        name = content.get("name")
        if name:
            p = doc.add_paragraph(str(name), style="Title")
            if is_arabic:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        # Contact: collapse ``contact_lines`` into a single Subtitle paragraph
        # (matches the template's "Danielle Brasseur / 4567 8th Avenue…" style).
        contact_lines = content.get("contact_lines", []) or []
        if contact_lines:
            contact_text = " | ".join(str(line) for line in contact_lines)
            p = doc.add_paragraph(contact_text, style="Subtitle")
            if is_arabic:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        # --- m3llm divider line (single-cell table with top border) ---
        self._add_divider(doc)

        # --- Date ---
        date_text = content.get("date")
        if date_text:
            p = doc.add_paragraph(str(date_text), style="Heading 2")
            if is_arabic:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                self._set_rtl(p)
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT

        # Spacer between date and recipient
        if content.get("recipient"):
            doc.add_paragraph()

        # --- Recipient ---
        for line in content.get("recipient", []) or []:
            self._add_rich_paragraph(
                doc,
                str(line),
                base_size=11,
                color=COLOR_MUTED,
                bold_default=False,
                rtl=is_arabic,
                alignment=(
                    WD_ALIGN_PARAGRAPH.RIGHT if is_arabic else WD_ALIGN_PARAGRAPH.LEFT
                ),
                space_after_pt=2,
            )

        # Spacer between recipient and body
        if content.get("subject") or content.get("body_paragraphs"):
            doc.add_paragraph()

        # --- Subject (greeting) ---
        subject = content.get("subject")
        if subject:
            p = doc.add_paragraph(str(subject), style="Heading 2")
            if is_arabic:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        if content.get("body_paragraphs"):
            doc.add_paragraph()

        # --- Body paragraphs ---
        for paragraph_text in content.get("body_paragraphs", []) or []:
            self._add_rich_paragraph(
                doc,
                str(paragraph_text),
                base_size=11,
                color=COLOR_DARK,
                bold_default=False,
                rtl=is_arabic,
                alignment=WD_ALIGN_PARAGRAPH.JUSTIFY,
                space_after_pt=6,
            )

        # --- Closing ---
        closing = content.get("closing")
        if closing:
            p = doc.add_paragraph()
            run = p.add_run(str(closing))
            run.font.size = Pt(11)
            run.font.color.rgb = COLOR_MUTED
            run.italic = True
            if is_arabic:
                self._set_rtl(p)
            p.paragraph_format.space_after = Pt(6)

        # --- Signature ---
        signature = content.get("signature") or name
        if signature:
            # Strip **bold** markers — the signature is always rendered bold
            # anyway, so the markers add visual noise if left in.
            sig_text = re.sub(r"\*\*(.*?)\*\*", r"\1", str(signature))
            p = doc.add_paragraph()
            run = p.add_run(sig_text)
            run.bold = True
            run.font.size = Pt(11)
            run.font.color.rgb = COLOR_DARK
            if is_arabic:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                self._set_rtl(p)
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.paragraph_format.space_after = Pt(0)

    def _add_divider(self, doc: Document) -> None:
        """Insert an m3llm-branded horizontal divider line.

        Implementation: a single-cell, zero-border-padding table whose
        only visible element is a top border in Deep Mocha ``#4A3A30``.
        Matches the design of the bundled ``templates/cover_letter.docx``
        while staying self-contained — no reliance on the template's
        existing divider table.
        """
        from docx.oxml import OxmlElement as _Oxml
        from docx.oxml.ns import qn as _qn
        from docx.shared import Twips as _Twips

        table = doc.add_table(rows=1, cols=1)
        # Zero out all cell padding so the line is flush.
        for cell in table._cells:
            tcPr = cell._tc.get_or_add_tcPr()
            tcMar = _Oxml("w:tcMar")
            for side in ("top", "bottom", "left", "right"):
                node = _Oxml(f"w:{side}")
                node.set(_qn("w:w"), "0")
                node.set(_qn("w:type"), "dxa")
                tcMar.append(node)
            tcPr.append(tcMar)
        # Make the row short so the divider doesn't take vertical space.
        tr = table.rows[0]._tr
        trPr = tr.get_or_add_trPr()
        trHeight = _Oxml("w:trHeight")
        trHeight.set(_qn("w:val"), "60")  # ~3pt tall
        trHeight.set(_qn("w:hRule"), "exact")
        trPr.append(trHeight)
        # Top border on the row (Word renders borders per-row).
        tblPr = table._element.find(_qn("w:tblPr"))
        tblBorders = _Oxml("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            border = _Oxml(f"w:{side}")
            if side == "top":
                border.set(_qn("w:val"), "single")
                border.set(_qn("w:sz"), "24")
                border.set(_qn("w:space"), "0")
                border.set(_qn("w:color"), "4A3A30")
            else:
                border.set(_qn("w:val"), "nil")
            tblBorders.append(border)
        tblPr.append(tblBorders)

    def _add_rich_paragraph(
        self,
        doc: Document,
        text: str,
        base_size: int,
        color: RGBColor,
        bold_default: bool = False,
        rtl: bool = False,
        alignment: Optional[int] = None,
        space_after_pt: int = 6,
    ) -> None:
        """Add a paragraph that parses **bold** markdown markers into runs."""
        p = doc.add_paragraph()
        parts = re.split(r"(\*\*.*?\*\*)", text)
        for part in parts:
            if not part:
                continue
            if part.startswith("**") and part.endswith("**") and len(part) >= 4:
                is_bold = True
                segment = part[2:-2]
            else:
                is_bold = bold_default
                segment = part
            # Split on newlines and insert real Word line breaks so
            # multi-line body paragraphs render on separate lines.
            lines = segment.split("\n")
            for k, line in enumerate(lines):
                if k > 0:
                    br_run = p.add_run()
                    br_run.add_break(WD_BREAK.LINE)
                    if is_bold:
                        br_run.bold = True
                if line:
                    run = p.add_run(line)
                    run.font.size = Pt(base_size)
                    run.font.color.rgb = color
                    if is_bold:
                        run.bold = True

        if alignment is not None:
            p.alignment = alignment
        if rtl:
            self._set_rtl(p)
        p.paragraph_format.space_after = Pt(space_after_pt)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        p.paragraph_format.line_spacing = 1.15

    # -----------------------------------------------------------------------
    # Fiche template — branded A4 info sheet with section frames + avatar footer
    # -----------------------------------------------------------------------

    def _add_page_border(self, doc: Document) -> None:
        """Inject a thin Deep Mocha page border into the document's sectPr.

        Uses ``<w:pgBorders w:offsetFrom="page">`` with ``w:sz="6"`` (0.75pt)
        on all four sides. This is thinner than the section-frame borders
        (``w:sz="18"`` ≈ 2.25pt) so the page border reads as a subtle frame
        while section frames are the dominant visual containers.
        """
        sectPr = doc.sections[0]._sectPr
        # Remove any existing pgBorders to avoid duplicates on re-build
        for existing in sectPr.findall(qn("w:pgBorders")):
            sectPr.remove(existing)
        pgBorders = OxmlElement("w:pgBorders")
        pgBorders.set(qn("w:offsetFrom"), "page")
        for side in ("top", "left", "bottom", "right"):
            border = OxmlElement(f"w:{side}")
            border.set(qn("w:val"), "single")
            border.set(qn("w:sz"), "6")
            border.set(qn("w:space"), "24")
            border.set(qn("w:color"), "4A3A30")
            pgBorders.append(border)
        # CT_SectPr schema requires pgBorders to come before w:cols and
        # w:docGrid. Insert immediately after w:pgMar (which _shared_setup
        # always sets) so the element order stays schema-valid.
        pgMar = sectPr.find(qn("w:pgMar"))
        if pgMar is not None:
            pgMar.addnext(pgBorders)
        else:
            # Fallback: if pgMar is somehow absent, append at the end.
            # Word will still read it, but this is a defensive default.
            sectPr.append(pgBorders)

    def _build_fiche_template(self) -> Document:
        """Fiche template: A4 with thin page border, Title/Subtitle/Heading styles.

        Visual identity:
        - Title: 24pt Deep Mocha with bottom border (like resume but mocha)
        - Subtitle: 12pt muted, no border
        - Heading (section titles inside frames): 13pt Deep Mocha
        - Body: 11pt Dark Coffee via Normal style (set by _shared_setup)
        - List Bullet: 10pt Dark Coffee
        - Page border: thin (0.75pt) Deep Mocha around the whole page
        - Footer: chechia avatar + brand text in the Word section footer
          (repeats on every page). Bottom margin enlarged to 3cm to leave
          room for the avatar + two text lines.
        """
        doc = Document()
        # Bottom margin = 3cm (instead of the default 2cm) so the footer
        # band has room for the chechia avatar (~1.2cm) + 2 text lines.
        self._shared_setup(doc, bottom_cm=3.0)

        # Title — large, Deep Mocha, with a bottom border accent
        self._ensure_paragraph_style(
            doc,
            style_name="Title",
            size_pt=24,
            color=COLOR_DEEP_MOCHA,
            space_before_pt=0,
            space_after_pt=4,
            bold=True,
        )
        self._ensure_border_below_style(doc, "Title", "4A3A30")

        # Subtitle — muted, sits under the title
        self._ensure_paragraph_style(
            doc,
            style_name="Subtitle",
            size_pt=12,
            color=COLOR_MUTED,
            space_before_pt=0,
            space_after_pt=12,
            bold=False,
            based_on="Normal",
        )

        # Heading 1 — section headings (rendered inside section frames)
        self._ensure_paragraph_style(
            doc,
            style_name="Heading 1",
            size_pt=13,
            color=COLOR_DEEP_MOCHA,
            space_before_pt=0,
            space_after_pt=4,
            bold=True,
        )

        # List Bullet — for bullet content inside sections
        self._ensure_paragraph_style(
            doc,
            style_name="List Bullet",
            size_pt=10,
            color=COLOR_DARK,
            space_before_pt=0,
            space_after_pt=2,
            bold=False,
        )
        bullet_style = doc.styles["List Bullet"]
        bullet_style.paragraph_format.left_indent = Cm(0.6)

        # Page border — thin Deep Mocha frame around the whole A4 page
        self._add_page_border(doc)

        return doc

    def _render_fiche(self, doc: Document, content: Dict[str, Any]) -> None:
        """Render a fiche (info sheet) from JSON content.

        Layout: Title → Subtitle → [section frames] → footer (avatar + brand).
        Each section is wrapped in a 1×1 table with a thick Deep Mocha border
        (the section frame). Content blocks inside sections reuse the same
        types as the resume template (paragraph, bullets, table, divider,
        page_break).
        """
        language = (content.get("language") or "").lower()
        is_rtl = language in ("ar", "arabic", "arabe", "he", "hebrew", "fa", "ur")

        # Title
        title = content.get("title")
        if title:
            p = doc.add_paragraph(str(title), style="Title")
            if is_rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        # Subtitle
        subtitle = content.get("subtitle")
        if subtitle:
            p = doc.add_paragraph(str(subtitle), style="Subtitle")
            if is_rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        # Sections — each wrapped in its own frame
        for section in content.get("sections", []):
            if not isinstance(section, dict):
                continue
            self._render_fiche_section(doc, section, rtl=is_rtl)

        # Footer: chechia avatar + branded text in the Word section footer
        # (repeats on every page). Set up once here, not at body end.
        self._add_fiche_footer(doc, rtl=is_rtl)

    def _render_fiche_section(self, doc: Document, section: Dict[str, Any], rtl: bool = False) -> None:
        """Render one section as a 1×1 table with a thick Deep Mocha border.

        The heading is the first paragraph inside the cell, followed by the
        content blocks. Cell padding (``tcMar``) gives the text breathing
        room inside the frame.

        **Table width is set explicitly** (``tblW`` in DXA) so that PDF
        converters like office2pdf/typst (PdfItDown) calculate nested table
        widths correctly. Without explicit widths, nested tables (content
        tables inside the 1×1 frame cell) overflow the page in typst-based
        renderers. A4 content width = 11906 - 2×1134 (margins) = 9638 DXA.
        """
        # A4 page width (11906 DXA) - left margin (1134) - right margin (1134)
        # = 9638 DXA content width. The section frame spans the full content
        # width so nested tables can be constrained to the same value minus
        # the frame's cell padding (150 twips × 2 = 300 DXA).
        PAGE_CONTENT_WIDTH_DXA = 9638
        FRAME_CELL_PADDING_DXA = 300  # 150 twips × 2 sides
        INNER_TABLE_WIDTH_DXA = PAGE_CONTENT_WIDTH_DXA - FRAME_CELL_PADDING_DXA

        table = doc.add_table(rows=1, cols=1)
        cell = table.cell(0, 0)

        # Set explicit table width (full content width) so PdfItDown/typst
        # doesn't let the frame overflow the page.
        tblPr = table._element.find(qn("w:tblPr"))
        # Remove any existing tblW to avoid duplicates
        for existing in tblPr.findall(qn("w:tblW")):
            tblPr.remove(existing)
        tblW = OxmlElement("w:tblW")
        tblW.set(qn("w:w"), str(PAGE_CONTENT_WIDTH_DXA))
        tblW.set(qn("w:type"), "dxa")
        # tblW must come before tblBorders per CT_TblPr schema order
        tblBorders_existing = tblPr.find(qn("w:tblBorders"))
        if tblBorders_existing is not None:
            tblBorders_existing.addprevious(tblW)
        else:
            tblPr.append(tblW)

        # Thick Deep Mocha border on all four sides (w:sz="18" ≈ 2.25pt).
        # ``doc.add_table`` always creates ``w:tblPr`` for us, so we can read
        # it directly — no need for a defensive None branch.
        # Remove existing tblBorders to avoid duplicates
        for existing in tblPr.findall(qn("w:tblBorders")):
            tblPr.remove(existing)
        tblBorders = OxmlElement("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            border = OxmlElement(f"w:{side}")
            if side in ("top", "left", "bottom", "right"):
                border.set(qn("w:val"), "single")
                border.set(qn("w:sz"), "18")
                border.set(qn("w:space"), "0")
                border.set(qn("w:color"), "4A3A30")
            else:
                border.set(qn("w:val"), "nil")
            tblBorders.append(border)
        # CT_TblPr schema requires ``tblBorders`` to come before ``tblLook``.
        # Insert before ``tblLook`` if present; otherwise append as fallback.
        tblLook = tblPr.find(qn("w:tblLook"))
        if tblLook is not None:
            tblLook.addprevious(tblBorders)
        else:
            tblPr.append(tblBorders)

        # Cell padding (tcMar) — ~150 twips ≈ 0.26cm on each side
        tcPr = cell._tc.get_or_add_tcPr()
        for existing in tcPr.findall(qn("w:tcMar")):
            tcPr.remove(existing)
        tcMar = OxmlElement("w:tcMar")
        for side in ("top", "left", "bottom", "right"):
            node = OxmlElement(f"w:{side}")
            node.set(qn("w:w"), "150")
            node.set(qn("w:type"), "dxa")
            tcMar.append(node)
        tcPr.append(tcMar)

        # Set explicit cell width to match the table width
        for existing in tcPr.findall(qn("w:tcW")):
            tcPr.remove(existing)
        tcW = OxmlElement("w:tcW")
        tcW.set(qn("w:w"), str(PAGE_CONTENT_WIDTH_DXA))
        tcW.set(qn("w:type"), "dxa")
        tcPr.append(tcW)

        # Store the inner table width on the cell for nested tables to use
        cell._inner_table_width_dxa = INNER_TABLE_WIDTH_DXA

        # Clear the default empty paragraph in the cell
        cell._element.clear_content()

        # Heading — first paragraph inside the cell
        heading = section.get("heading")
        if heading:
            p = cell.add_paragraph(str(heading), style="Heading 1")
            if rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        # Content blocks — reuse resume block renderer but add to the cell
        for block in section.get("content", []):
            if isinstance(block, dict):
                self._render_fiche_block(cell, block, rtl=rtl)

        # CT_Tc schema requires ≥1 block-level element. If the section has no
        # heading and no content, ``clear_content()`` leaves the cell empty
        # — add a placeholder paragraph to keep it schema-valid.
        if not cell.paragraphs:
            cell.add_paragraph()

        # Spacer paragraph after the frame so consecutive frames don't touch
        spacer = doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(6)
        spacer.paragraph_format.space_before = Pt(0)

    def _render_fiche_block(self, cell, block: Dict[str, Any], rtl: bool = False) -> None:
        """Render a single content block inside a fiche section frame cell.

        Supports the same block types as ``_render_resume_block`` but adds
        paragraphs to the cell instead of the document body: ``paragraph``,
        ``bullets``, ``table``, ``divider``, ``page_break``.

        Markdown parsing: ``paragraph`` and ``bullets`` blocks parse
        ``**bold**`` and ``[text](url)`` markers into real Word runs and
        clickable hyperlinks (blue + underline). This keeps fiche content
        readable instead of showing raw ``[Tekiano](https://...)`` text.
        """
        block = self._normalize_block(block)
        btype = block.get("type")
        if not btype:
            # Infer type from keys when the model omits "type".
            # Same defensive inference as _render_resume_block — prevents
            # the model's {"items": [...]} (no type) from rendering as an
            # empty paragraph.
            if "bullets" in block and "title" in block:
                btype = "entry"
            elif "items" in block:
                btype = "bullets"
            elif "columns" in block:
                btype = "skills_columns"
            elif "rows" in block:
                btype = "table"
            else:
                btype = "paragraph"

        if btype == "paragraph":
            text = block.get("text", "")
            p = cell.add_paragraph()
            self._add_markdown_runs(
                p, str(text),
                base_size_pt=self.valves.default_font_size_pt,
                color=COLOR_DARK,
            )
            if rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        elif btype == "bullets":
            for bullet in block.get("items", []) or []:
                p = cell.add_paragraph(style="List Bullet")
                self._add_markdown_runs(
                    p, str(bullet),
                    base_size_pt=10,
                    color=COLOR_DARK,
                )
                if rtl:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    self._set_rtl(p)

        elif btype == "table":
            rows = block.get("rows", []) or []
            if not rows:
                return
            # Add a nested table inside the cell
            inner = cell.add_table(rows=len(rows), cols=len(rows[0]))
            # Set explicit table width so PdfItDown/typst doesn't overflow.
            # Use the inner table width stored on the cell by the section
            # frame, or fall back to a safe default (9000 DXA ≈ 15.8cm).
            inner_width = getattr(cell, "_inner_table_width_dxa", 9000)
            inner_tblPr = inner._element.find(qn("w:tblPr"))
            if inner_tblPr is not None:
                for existing in inner_tblPr.findall(qn("w:tblW")):
                    inner_tblPr.remove(existing)
                inner_tblW = OxmlElement("w:tblW")
                inner_tblW.set(qn("w:w"), str(inner_width))
                inner_tblW.set(qn("w:type"), "dxa")
                inner_tblPr.append(inner_tblW)
            # Set explicit column widths (equal split) + cell widths
            num_cols = len(rows[0])
            col_width = inner_width // num_cols
            # Set column widths via tblGrid
            tblGrid = inner._element.find(qn("w:tblGrid"))
            if tblGrid is not None:
                for existing in tblGrid.findall(qn("w:gridCol")):
                    tblGrid.remove(existing)
                for _ in range(num_cols):
                    gridCol = OxmlElement("w:gridCol")
                    gridCol.set(qn("w:w"), str(col_width))
                    tblGrid.append(gridCol)
            # Set cell widths
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    inner_cell = inner.cell(r, c)
                    inner_cell.text = str(value)
                    # Set explicit cell width
                    inner_tcPr = inner_cell._tc.get_or_add_tcPr()
                    for existing in inner_tcPr.findall(qn("w:tcW")):
                        inner_tcPr.remove(existing)
                    inner_tcW = OxmlElement("w:tcW")
                    inner_tcW.set(qn("w:w"), str(col_width))
                    inner_tcW.set(qn("w:type"), "dxa")
                    inner_tcPr.append(inner_tcW)

        elif btype == "image":
            self._add_image_block(cell, block, add_paragraph_fn=cell.add_paragraph, rtl=rtl)

        elif btype == "divider":
            p = cell.add_paragraph()
            pPr = p._p.get_or_add_pPr()
            pBdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "6")
            bottom.set(qn("w:space"), "1")
            bottom.set(qn("w:color"), "D4C4B4")
            pBdr.append(bottom)
            pPr.append(pBdr)

        elif btype == "page_break":
            from docx.enum.text import WD_BREAK

            p = cell.add_paragraph()
            run = p.add_run()
            run.add_break(WD_BREAK.PAGE)

        elif btype == "writing_space":
            self._add_writing_space(cell, block, add_paragraph_fn=cell.add_paragraph, rtl=rtl)

        # Unknown block types silently skipped — defensive default

    @staticmethod
    def _normalize_image_bytes(raw: bytes, content_type: str) -> io.BytesIO:
        """Return a BytesIO stream that python-docx can embed.

        python-docx only supports PNG and JPEG. Hosts like Wikimedia serve
        WebP to Chrome-impersonating clients (curl_cffi), so any non-PNG /
        non-JPEG raster is converted to PNG via PIL. If PIL is unavailable
        or the bytes aren't a decodable image, the raw stream is returned
        and the caller's ``add_picture`` will raise (caught upstream).
        """
        ct = (content_type or "").split(";")[0].strip().lower()
        if ct in ("image/png", "image/jpeg", "image/jpg"):
            return io.BytesIO(raw)
        # Try PIL conversion for WebP / GIF / TIFF / BMP / anything else.
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(raw))
            # Flatten RGBA → RGB on white, so the PNG embeds cleanly in DOCX.
            if img.mode in ("RGBA", "LA", "P"):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "P":
                    img = img.convert("RGBA")
                bg.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
                img = bg
            elif img.mode != "RGB":
                img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            return buf
        except Exception:  # noqa: BLE001 — fall back to raw bytes
            return io.BytesIO(raw)

    def _add_image_block(
        self,
        container: Any,
        block: Dict[str, Any],
        add_paragraph_fn: Any,
        rtl: bool = False,
    ) -> None:
        """Download an image from a URL and embed it in the document.

        Shared helper used by both ``_render_resume_block`` (where the
        container is the document body) and ``_render_fiche_block`` (where
        the container is a table cell). The ``add_paragraph_fn`` is either
        ``doc.add_paragraph`` or ``cell.add_paragraph`` depending on context.

        Block shape (flat form, preferred)::

            {"type": "image",
             "url": "https://example.com/foo.png",
             "width_cm": 10,        # optional, default 10
             "alt": "caption text"}  # optional, rendered as italic caption

        Nested form also accepted (the model sometimes sends this)::

            {"type": "image",
             "image": {"url": "...", "width_cm": 10, "alt": "..."},
             "text": "..."}

        Behaviour:
            - Empty ``url`` → silently skipped.
            - ``.svg`` URLs → python-docx cannot embed SVG, so the alt
              text (or a generic placeholder) is rendered as italic text
              instead of crashing.
            - Any network/HTTP error → falls back to a placeholder
              paragraph so DOCX generation never aborts.
        """
        # Accept both flat form ({"url": ...}) and nested form ({"image": {"url": ...}})
        if "image" in block and isinstance(block["image"], dict):
            nested = block["image"]
            block = {**block, **nested}

        url = (block.get("url") or "").strip()
        if not url:
            return

        width_cm = block.get("width_cm", 10)
        alt_text = str(block.get("alt") or "").strip()

        # SVG isn't supported by python-docx — fall back to a placeholder
        # line so the document still generates cleanly.
        url_path = url.lower().split("?", 1)[0]
        if url_path.endswith(".svg"):
            p = add_paragraph_fn()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(
                f"[Illustration: {alt_text}]" if alt_text else "[Illustration]"
            )
            run.italic = True
            if rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)
            return

        try:
            resp = self.session.get(url, timeout=15)
            resp.raise_for_status()
            raw = resp.content
            content_type = ""
            try:
                content_type = (resp.headers.get("Content-Type") or "").lower()
            except (AttributeError, KeyError):
                content_type = ""
            # python-docx only embeds PNG and JPEG. Hosts like Wikimedia
            # serve WebP to Chrome-impersonating clients (curl_cffi), so
            # normalize any other raster to PNG via PIL before embedding.
            stream = self._normalize_image_bytes(raw, content_type)
            p = add_paragraph_fn()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run()
            run.add_picture(stream, width=Cm(width_cm))
            if alt_text:
                cap = add_paragraph_fn()
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap_run = cap.add_run(alt_text)
                cap_run.italic = True
                cap_run.font.size = Pt(9)
                if rtl:
                    cap.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    self._set_rtl(cap)
            if rtl:
                self._set_rtl(p)
        except Exception:  # noqa: BLE001 — never crash DOCX generation
            p = add_paragraph_fn()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(
                f"[Illustration: {alt_text}]" if alt_text else "[Illustration non disponible]"
            )
            run.italic = True
            if rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

    def _add_writing_space(
        self,
        container: Any,
        block: Dict[str, Any],
        add_paragraph_fn: Any,
        rtl: bool = False,
    ) -> None:
        """Render N blank ruled lines for handwriting (cahier de vacances).

        Each line is an empty paragraph with:
            - exact line height = ``line_height_cm`` (default 0.8cm)
            - no space before/after
            - a subtle Pale Oak bottom border (Seyilines / réglures)

        Block shape::

            {"type": "writing_space",
             "lines": 6,            # optional, default 6
             "line_height_cm": 0.8} # optional, default 0.8

        Defensive defaults: non-int / non-positive ``lines`` → 6;
        non-positive ``line_height_cm`` → 0.8. The block is silently
        skipped when ``lines`` resolves to 0 or negative.
        """
        # --- Resolve parameters defensively ---
        try:
            lines = int(block.get("lines", 6))
        except (TypeError, ValueError):
            lines = 6
        if lines <= 0:
            return
        try:
            line_height_cm = float(block.get("line_height_cm", 0.8))
        except (TypeError, ValueError):
            line_height_cm = 0.8
        if line_height_cm <= 0:
            line_height_cm = 0.8

        # 1cm ≈ 28.3464567pt. EXACT line spacing so the rendered height
        # matches ``line_height_cm`` regardless of font metrics.
        line_height_pt = Pt(line_height_cm * 28.35)

        for _ in range(lines):
            p = add_paragraph_fn()
            pf = p.paragraph_format
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            pf.line_spacing = line_height_pt

            # Subtle bottom border (Pale Oak) for the ruled line.
            pPr = p._p.get_or_add_pPr()
            pBdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "4")
            bottom.set(qn("w:space"), "0")
            bottom.set(qn("w:color"), "D4C4B4")
            pBdr.append(bottom)
            pPr.append(pBdr)

            if rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

    def _add_fiche_footer(self, doc: Document, rtl: bool = False) -> None:
        """Set up the fiche footer as a real Word section footer (every page).

        Layout (all centered, in the page footer area):
        - Chechia avatar (~1.2cm wide — small so it fits the footer band)
        - "Généré par m3llm.cafe" (9pt Deep Mocha)
        - "صنع بواسطة m3llm.cafe" (9pt Deep Mocha, Arabic)

        The footer is attached to ``section.footer`` so Word repeats it on
        every page automatically — no need to manually insert it at the end
        of the body. The bottom margin is enlarged in ``_build_fiche_template``
        to leave room for the avatar + two text lines.

        Graceful fallback: if ``templates/chechia.png`` is missing, the
        avatar is skipped and only the text lines render — no error raised.
        """
        section = doc.sections[0]
        footer = section.footer
        # Clear any existing footer content so re-renders don't accumulate.
        for p in list(footer.paragraphs):
            p._element.getparent().remove(p._element)

        # Avatar — centered, ~1.2cm wide (small for the footer band).
        chechia_path = TEMPLATES_DIR / "chechia.png"
        if chechia_path.is_file():
            p = footer.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.space_before = Pt(0)
            run = p.add_run()
            run.add_picture(str(chechia_path), width=Cm(1.2))

        # "Généré par m3llm.cafe" — French
        p = footer.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("Généré par m3llm.cafe")
        run.font.size = Pt(9)
        run.font.color.rgb = COLOR_DEEP_MOCHA
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        if rtl:
            self._set_rtl(p)

        # "صنع بواسطة m3llm.cafe" — Arabic line (replaces the old English
        # "Generated by m3llm.cafe"). Always rendered with bidi so the
        # Arabic script shapes correctly even in LTR documents.
        p = footer.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("صنع بواسطة m3llm.cafe")
        run.font.size = Pt(9)
        run.font.color.rgb = COLOR_DEEP_MOCHA
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        self._set_rtl(p)