# Fiche Template Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a reusable `fiche` template to the `json2docx` plugin that generates branded A4 informational sheets with a thin page border, thick section frames, and a chechia avatar footer.

**Architecture:** Programmatic template (like `resume`) — no bundled `.docx`. Page border via `pgBorders` XML in `sectPr`. Section frames via 1×1 tables with thick cell borders + `tcMar` padding. Avatar footer via `doc.add_picture()` with graceful fallback. New methods on the existing `Tools` class; aliases registered in `TEMPLATE_ALIASES`; dispatch wired in `_get_template()` and `_render()`.

**Tech Stack:** python-docx, OOXML (`OxmlElement`/`qn`), pytest, m3llm brand palette constants.

**Spec:** `docs/superpowers/specs/2026-07-04-fiche-template-design.md`

---

## File Structure

| File | Responsibility | Action |
|---|---|---|
| `plugins/tools/json2docx/json2docx.py` | All template logic (builder, renderer, helpers) | Modify |
| `plugins/tools/json2docx/templates/chechia.png` | Avatar image asset | Create (copy) |
| `plugins/tools/json2docx/test_unit.py` | Unit tests for fiche template | Modify |

No new Python files. All logic lives as methods on the existing `Tools` class in `json2docx.py`, following the `resume`/`cover_letter` pattern.

---

### Task 1: Copy avatar asset + register aliases + wire dispatch stubs

**Files:**
- Create: `plugins/tools/json2docx/templates/chechia.png` (copy from `openweb-ui/static/static/m3llm-chechia.png`)
- Modify: `plugins/tools/json2docx/json2docx.py:56-63` (TEMPLATE_ALIASES), `:177-179` (list_templates), `:208-230` (_get_template), `:426-433` (_render)

- [ ] **Step 1: Copy the chechia avatar into the templates dir**

```bash
cp openweb-ui/static/static/m3llm-chechia.png plugins/tools/json2docx/templates/chechia.png
```

Verify:
```bash
test -f plugins/tools/json2docx/templates/chechia.png && echo OK
```

- [ ] **Step 2: Write the failing tests for aliases + list_templates**

Add to `plugins/tools/json2docx/test_unit.py`, inside `class TestTemplateAliases:` (after `test_list_templates`, around line 61):

```python
    def test_fiche_canonical(self, tools):
        assert tools._canonical_template_name("fiche") == "fiche"
        assert tools._canonical_template_name("sheet") == "fiche"
        assert tools._canonical_template_name("info_sheet") == "fiche"

    def test_list_templates_includes_fiche(self, tools):
        names = tools.list_templates()
        assert "fiche" in names
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestTemplateAliases::test_fiche_canonical plugins/tools/json2docx/test_unit.py::TestTemplateAliases::test_list_templates_includes_fiche -v`
Expected: FAIL (`_canonical_template_name("fiche")` returns `None`, `"fiche"` not in list)

- [ ] **Step 4: Add aliases to TEMPLATE_ALIASES**

In `plugins/tools/json2docx/json2docx.py`, replace the `TEMPLATE_ALIASES` dict (lines 56-63) with:

```python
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
```

- [ ] **Step 5: Update list_templates()**

In `plugins/tools/json2docx/json2docx.py`, replace the `list_templates` method (lines 177-179) with:

```python
    def list_templates(self) -> List[str]:
        """Return the list of canonical template names this plugin supports."""
        return sorted({"resume", "cover_letter", "fiche"})
```

- [ ] **Step 6: Add fiche branch to _get_template()**

In `plugins/tools/json2docx/json2docx.py`, in `_get_template()` (around line 216-221), add the `fiche` branch before the `else`:

```python
        if canonical_name not in self._template_cache:
            if canonical_name == "resume":
                self._template_cache[canonical_name] = self._build_resume_template()
            elif canonical_name == "cover_letter":
                self._template_cache[canonical_name] = self._build_cover_letter_template()
            elif canonical_name == "fiche":
                self._template_cache[canonical_name] = self._build_fiche_template()
            else:
                raise ValueError(f"No builder registered for template '{canonical_name}'")
```

- [ ] **Step 7: Add fiche branch to _render()**

In `plugins/tools/json2docx/json2docx.py`, in `_render()` (around line 426-433), add the `fiche` branch before the `else`:

```python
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
```

- [ ] **Step 8: Add stub builder + renderer so dispatch doesn't crash**

Add these stub methods at the end of the `Tools` class in `plugins/tools/json2docx/json2docx.py` (after `_add_rich_paragraph`, around line 782). These will be filled in by later tasks:

```python
    # -----------------------------------------------------------------------
    # Fiche template — branded A4 info sheet with section frames + avatar footer
    # -----------------------------------------------------------------------

    def _build_fiche_template(self) -> Document:
        """Fiche template: A4 with page border, Title/Subtitle/Heading styles."""
        doc = Document()
        self._shared_setup(doc)
        # Styles + page border added in Task 2
        return doc

    def _render_fiche(self, doc: Document, content: Dict[str, Any]) -> None:
        """Render a fiche (info sheet) from JSON content."""
        # Implemented in Task 3
        pass
```

- [ ] **Step 9: Run tests to verify they pass**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestTemplateAliases -v`
Expected: PASS (all alias + list_templates tests green)

- [ ] **Step 10: Commit**

```bash
git add plugins/tools/json2docx/templates/chechia.png plugins/tools/json2docx/json2docx.py plugins/tools/json2docx/test_unit.py
git commit -m "feat(json2docx): register fiche template aliases + copy chechia avatar"
```

---

### Task 2: Build fiche template with page border + styles

**Files:**
- Modify: `plugins/tools/json2docx/json2docx.py` (`_build_fiche_template`, new `_add_page_border`)
- Test: `plugins/tools/json2docx/test_unit.py`

- [ ] **Step 1: Write the failing test for page border + A4**

Add a new test class at the end of `plugins/tools/json2docx/test_unit.py`:

```python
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
        # All four sides present, Deep Mocha color
        for side in ("top", "left", "bottom", "right"):
            border = pgBorders.find(qn(f"w:{side}"))
            assert border is not None, f"missing page border side: {side}"
            assert border.get(qn("w:color")) == "4A3A30"
            assert border.get(qn("w:val")) == "single"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestFicheTemplate -v`
Expected: FAIL (`pgBorders` not found — stub builder doesn't add a border)

- [ ] **Step 3: Implement _add_page_border()**

Add this method to the `Tools` class in `plugins/tools/json2docx/json2docx.py` (right before `_build_fiche_template`):

```python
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
        # pgBorders must come before w:cols, w:formProt, w:vAlign, etc.
        # Inserting right after pgSz/pgMar is safest — append to sectPr.
        sectPr.append(pgBorders)
```

- [ ] **Step 4: Implement _build_fiche_template() with styles + page border**

Replace the stub `_build_fiche_template` in `plugins/tools/json2docx/json2docx.py` with:

```python
    def _build_fiche_template(self) -> Document:
        """Fiche template: A4 with thin page border, Title/Subtitle/Heading styles.

        Visual identity:
        - Title: 24pt Deep Mocha with bottom border (like resume but mocha)
        - Subtitle: 12pt muted, no border
        - Heading (section titles inside frames): 13pt Deep Mocha
        - Body: 11pt Dark Coffee via Normal style (set by _shared_setup)
        - List Bullet: 10pt Dark Coffee
        - Page border: thin (0.75pt) Deep Mocha around the whole page
        """
        doc = Document()
        self._shared_setup(doc)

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
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestFicheTemplate -v`
Expected: PASS (A4 dimensions correct, pgBorders present with Deep Mocha color)

- [ ] **Step 6: Commit**

```bash
git add plugins/tools/json2docx/json2docx.py plugins/tools/json2docx/test_unit.py
git commit -m "feat(json2docx): fiche template builder with page border + styles"
```

---

### Task 3: Render fiche title/subtitle + section frames

**Files:**
- Modify: `plugins/tools/json2docx/json2docx.py` (`_render_fiche`, new `_render_fiche_section`)
- Test: `plugins/tools/json2docx/test_unit.py`

- [ ] **Step 1: Write the failing test for title + section frames**

Add to `class TestFicheTemplate:` in `plugins/tools/json2docx/test_unit.py`:

```python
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
        # Heading text appears inside the frame cell
        cell_text = frame.cell(0, 0).text
        assert "Sommeil" in cell_text
        assert "Dormez bien." in cell_text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestFicheTemplate::test_fiche_renders_title_and_subtitle plugins/tools/json2docx/test_unit.py::TestFicheTemplate::test_fiche_section_has_thick_frame -v`
Expected: FAIL (stub `_render_fiche` does nothing — no title, no tables)

- [ ] **Step 3: Implement _render_fiche()**

Replace the stub `_render_fiche` in `plugins/tools/json2docx/json2docx.py` with:

```python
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

        # Footer: avatar + branded text
        self._add_fiche_footer(doc, rtl=is_rtl)
```

- [ ] **Step 4: Implement _render_fiche_section()**

Add this method right after `_render_fiche` in `plugins/tools/json2docx/json2docx.py`:

```python
    def _render_fiche_section(self, doc: Document, section: Dict[str, Any], rtl: bool = False) -> None:
        """Render one section as a 1×1 table with a thick Deep Mocha border.

        The heading is the first paragraph inside the cell, followed by the
        content blocks. Cell padding (``tcMar``) gives the text breathing
        room inside the frame.
        """
        table = doc.add_table(rows=1, cols=1)
        cell = table.cell(0, 0)

        # Thick Deep Mocha border on all four sides (w:sz="18" ≈ 2.25pt)
        tblPr = table._element.find(qn("w:tblPr"))
        if tblPr is None:
            tblPr = OxmlElement("w:tblPr")
            table._element.insert(0, tblPr)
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

        # Spacer paragraph after the frame so consecutive frames don't touch
        spacer = doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(6)
        spacer.paragraph_format.space_before = Pt(0)
```

- [ ] **Step 5: Implement _render_fiche_block()**

Add this method right after `_render_fiche_section` in `plugins/tools/json2docx/json2docx.py`. It renders content blocks into a table cell (not the document body), reusing the same block types as resume:

```python
    def _render_fiche_block(self, cell, block: Dict[str, Any], rtl: bool = False) -> None:
        """Render a single content block inside a fiche section frame cell.

        Supports the same block types as ``_render_resume_block`` but adds
        paragraphs to the cell instead of the document body: ``paragraph``,
        ``bullets``, ``table``, ``divider``, ``page_break``.
        """
        btype = block.get("type", "paragraph")

        if btype == "paragraph":
            text = block.get("text", "")
            p = cell.add_paragraph(str(text))
            if rtl:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                self._set_rtl(p)

        elif btype == "bullets":
            for bullet in block.get("items", []) or []:
                p = cell.add_paragraph(str(bullet), style="List Bullet")
                if rtl:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    self._set_rtl(p)

        elif btype == "table":
            rows = block.get("rows", []) or []
            if not rows:
                return
            # Add a nested table inside the cell
            inner = cell.add_table(rows=len(rows), cols=len(rows[0]))
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    inner.cell(r, c).text = str(value)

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

        # Unknown block types silently skipped — defensive default
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestFicheTemplate -v`
Expected: PASS (title/subtitle render, section frame is 1×1 table with thick border + heading inside cell)

- [ ] **Step 7: Commit**

```bash
git add plugins/tools/json2docx/json2docx.py plugins/tools/json2docx/test_unit.py
git commit -m "feat(json2docx): fiche renderer with title/subtitle + section frames"
```

---

### Task 4: Avatar footer with branded text

**Files:**
- Modify: `plugins/tools/json2docx/json2docx.py` (new `_add_fiche_footer`)
- Test: `plugins/tools/json2docx/test_unit.py`

- [ ] **Step 1: Write the failing test for footer**

Add to `class TestFicheTemplate:` in `plugins/tools/json2docx/test_unit.py`:

```python
    def test_fiche_footer_has_avatar_and_brand_text(self, tools, output_path):
        """Footer: chechia avatar (InlineShape) + 'Généré par m3llm.cafe' text."""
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
        # Inline shapes (images) — at least one (the avatar)
        assert len(doc.inline_shapes) >= 1, "footer must embed the chechia avatar"
        # Branded text appears in paragraphs
        all_text = "\n".join(p.text for p in doc.paragraphs)
        assert "Généré par m3llm.cafe" in all_text
        assert "Generated by m3llm.cafe" in all_text

    def test_fiche_footer_text_only_when_avatar_missing(self, tools, output_path, monkeypatch):
        """If chechia.png is missing, footer renders text only — no error."""
        from docx import Document
        from pathlib import Path

        # Point TEMPLATES_DIR to a temp dir with no chechia.png
        import json2docx
        fake_dir = Path(output_path).parent / "no_templates"
        fake_dir.mkdir(exist_ok=True)
        monkeypatch.setattr(json2docx, "TEMPLATES_DIR", fake_dir)

        result = tools.generate_docx(
            "fiche",
            {"title": "Test", "sections": []},
            output_path=output_path,
        )
        assert result == output_path, "should not return an error"
        doc = Document(output_path)
        all_text = "\n".join(p.text for p in doc.paragraphs)
        assert "Généré par m3llm.cafe" in all_text
        # No inline shapes (avatar missing)
        assert len(doc.inline_shapes) == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestFicheTemplate::test_fiche_footer_has_avatar_and_brand_text plugins/tools/json2docx/test_unit.py::TestFicheTemplate::test_fiche_footer_text_only_when_avatar_missing -v`
Expected: FAIL (no footer rendered yet — `_add_fiche_footer` is referenced but not defined)

- [ ] **Step 3: Implement _add_fiche_footer()**

Add this method right after `_render_fiche_block` in `plugins/tools/json2docx/json2docx.py`:

```python
    def _add_fiche_footer(self, doc: Document, rtl: bool = False) -> None:
        """Render the fiche footer: centered chechia avatar + branded text.

        Layout (all centered):
        - Chechia avatar (~2cm wide)
        - "Généré par m3llm.cafe" (9pt Deep Mocha)
        - "Generated by m3llm.cafe" (9pt Deep Mocha)

        Graceful fallback: if ``templates/chechia.png`` is missing, the
        avatar is skipped and only the text lines render — no error raised.
        """
        # Spacer before the footer
        spacer = doc.add_paragraph()
        spacer.paragraph_format.space_before = Pt(12)
        spacer.paragraph_format.space_after = Pt(0)

        # Avatar — centered, ~2cm wide. Graceful fallback if missing.
        chechia_path = TEMPLATES_DIR / "chechia.png"
        if chechia_path.is_file():
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run()
            run.add_picture(str(chechia_path), width=Cm(2))

        # "Généré par m3llm.cafe" — French
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("Généré par m3llm.cafe")
        run.font.size = Pt(9)
        run.font.color.rgb = COLOR_DEEP_MOCHA
        p.paragraph_format.space_after = Pt(0)
        if rtl:
            self._set_rtl(p)

        # "Generated by m3llm.cafe" — English/Arabic line
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run("Generated by m3llm.cafe")
        run.font.size = Pt(9)
        run.font.color.rgb = COLOR_DEEP_MOCHA
        p.paragraph_format.space_after = Pt(0)
        if rtl:
            self._set_rtl(p)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestFicheTemplate -v`
Expected: PASS (avatar InlineShape present, brand text present, fallback works when png missing)

- [ ] **Step 5: Commit**

```bash
git add plugins/tools/json2docx/json2docx.py plugins/tools/json2docx/test_unit.py
git commit -m "feat(json2docx): fiche footer with chechia avatar + branded text"
```

---

### Task 5: RTL support + content block rendering tests

**Files:**
- Modify: `plugins/tools/json2docx/test_unit.py` (add RTL + content tests)

- [ ] **Step 1: Write the RTL test**

Add to `class TestFicheTemplate:` in `plugins/tools/json2docx/test_unit.py`:

```python
    def test_fiche_arabic_rtl_alignment(self, tools, output_path):
        """``language='ar'`` switches title + section content to RTL."""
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
        # Every non-empty paragraph in the body should be RTL
        for p in doc.paragraphs:
            if p.text.strip():
                assert p.alignment == WD_ALIGN_PARAGRAPH.RIGHT, f"'{p.text[:30]}' not RTL"
                pPr = p._p.find(qn("w:pPr"))
                assert pPr is not None and pPr.find(qn("w:bidi")) is not None
```

- [ ] **Step 2: Write the content block rendering test**

Add to `class TestFicheTemplate:` in `plugins/tools/json2docx/test_unit.py`:

```python
    def test_fiche_renders_all_content_types(self, tools, output_path):
        """paragraph, bullets, table, divider, page_break all render inside frames."""
        from docx import Document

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
                    ]},
                    {"heading": "Section B", "content": [
                        {"type": "paragraph", "text": "SecondSection"},
                    ]},
                ],
            },
            output_path=output_path,
        )
        doc = Document(output_path)
        all_text = "\n".join(p.text for p in doc.paragraphs)
        # Paragraph text
        assert "ParaText" in all_text
        # Bullet text
        assert "BulletOne" in all_text
        assert "BulletTwo" in all_text
        # Section headings
        assert "Section A" in all_text
        assert "Section B" in all_text
        assert "SecondSection" in all_text
        # Two section frames (2 tables) + 1 nested table inside Section A = 3 tables
        assert len(doc.tables) >= 3
        # The nested table has 2 rows × 2 cols
        nested = doc.tables[1]  # first table inside first section frame
        assert len(nested.rows) == 2
        assert len(nested.columns) == 2
```

- [ ] **Step 3: Run the new tests**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestFicheTemplate::test_fiche_arabic_rtl_alignment plugins/tools/json2docx/test_unit.py::TestFicheTemplate::test_fiche_renders_all_content_types -v`
Expected: PASS (RTL already handled in `_render_fiche`/`_render_fiche_block`; content types already implemented in Task 3)

- [ ] **Step 4: Commit**

```bash
git add plugins/tools/json2docx/test_unit.py
git commit -m "test(json2docx): fiche RTL + all content block types"
```

---

### Task 6: Full test suite + edge cases

**Files:**
- Modify: `plugins/tools/json2docx/test_unit.py` (edge case tests)

- [ ] **Step 1: Write edge case tests**

Add to `class TestFicheTemplate:` in `plugins/tools/json2docx/test_unit.py`:

```python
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
```

- [ ] **Step 2: Run the full fiche test suite**

Run: `pytest plugins/tools/json2docx/test_unit.py::TestFicheTemplate -v`
Expected: PASS (all fiche tests green)

- [ ] **Step 3: Run the entire json2docx test suite to check for regressions**

Run: `pytest plugins/tools/json2docx/test_unit.py -v`
Expected: PASS (all existing resume/cover_letter tests still green + all fiche tests green)

- [ ] **Step 4: Commit**

```bash
git add plugins/tools/json2docx/test_unit.py
git commit -m "test(json2docx): fiche edge cases + alias + minimal content"
```

---

### Task 7: Update docstring + final verification

**Files:**
- Modify: `plugins/tools/json2docx/json2docx.py:1-7` (module docstring), `:102-125` (generate_docx docstring)

- [ ] **Step 1: Update the module docstring**

In `plugins/tools/json2docx/json2docx.py`, replace lines 1-7 with:

```python
"""
title: json2docx
author: M3LLM Team
description: Generate DOCX files from structured JSON content using named templates (resume, cover_letter, fiche). Reusable by other tools/skills.
requirements: python-docx
version: 1.1.0
"""
```

- [ ] **Step 2: Update the generate_docx docstring**

In `plugins/tools/json2docx/json2docx.py`, in the `generate_docx` docstring (around line 108-114), update the `template_name` description to include `fiche`:

```python
        Args:
            template_name: One of ``"resume"``, ``"cover_letter"``, ``"fiche"``
                (or aliases ``"coverletter"``, ``"lm"``, ``"lettre_motivation"``,
                ``"cv"``, ``"sheet"``, ``"info_sheet"``). The agent does not
                need to know any file path — templates live inside the plugin.
```

- [ ] **Step 3: Run the full test suite one final time**

Run: `pytest plugins/tools/json2docx/test_unit.py -v`
Expected: PASS (all tests green, no regressions)

- [ ] **Step 4: Verify the chechia asset is tracked**

Run: `git status plugins/tools/json2docx/templates/chechia.png`
Expected: file is staged/committed (not untracked)

- [ ] **Step 5: Commit**

```bash
git add plugins/tools/json2docx/json2docx.py
git commit -m "docs(json2docx): update docstrings for fiche template"
```

---

## Self-Review Checklist

- [x] **Spec coverage:** Page border (Task 2), section frames (Task 3), avatar footer (Task 4), RTL (Task 5), generic JSON shape (Task 3), aliases (Task 1), tests (Tasks 1-6) — all spec requirements covered.
- [x] **Placeholder scan:** No TBD/TODO. Every code step has complete implementation.
- [x] **Type consistency:** `_render_fiche`, `_render_fiche_section`, `_render_fiche_block`, `_add_fiche_footer`, `_add_page_border`, `_build_fiche_template` — names consistent across all tasks.
- [x] **Method signatures match:** `_render_fiche_section(doc, section, rtl=False)`, `_render_fiche_block(cell, block, rtl=False)`, `_add_fiche_footer(doc, rtl=False)` — used consistently.
